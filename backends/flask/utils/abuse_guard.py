"""登录 / 注册防滥用与按用户的 LLM 调用配额（与 Java AbuseGuard、FastAPI app/abuse_guard.py 同一规则）。

规则：
- 登录：同一账号 + 同一来源 IP 15 分钟内失败 5 次 → 锁定，直到最早那次失败满 15 分钟；
  同一来源 IP 15 分钟内失败 30 次 → 同样锁定。锁定期间正确密码也拒绝（否则锁定没有意义），
  登录成功清零该账号 + IP 的失败计数。
- 注册：同一来源 IP 每小时最多成功注册 5 个账号。
- LLM：每个用户每分钟 LLM_USER_PER_MINUTE 次（默认 20）、每天 LLM_USER_DAILY_LIMIT 次（默认 300），
  0 = 不限。计数单位是一次 AI 操作（一次实时回答、一次准备包生成、一次评分……），被拒绝的不计。
  管理员不受限：只在触顶时才判断是否管理员，正常路径不查库。
- 来源 IP：默认取 TCP 对端地址。回环地址不计 IP 维度：本机开发时就是自己；未配置可信代理头的
  本机反代后面，所有用户都是 127.0.0.1，按 IP 计数会让一个人输错就锁住所有人。
  反代部署设 TRUST_PROXY_HEADERS=1，并让 nginx 设置 `proxy_set_header X-Real-IP $remote_addr;`，
  此时仅当对端是回环 / 内网地址（即请求确实来自反代）才采用 X-Real-IP，直连的客户端无法伪造。

计数在进程内存：与 SQLite 单实例部署一致，重启清零；多实例部署需改为 Redis 等共享存储。
"""

from __future__ import annotations

import ipaddress
import math
import os
import threading
import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta

LOGIN_WINDOW_S = 15 * 60
LOGIN_MAX_FAILURES_PER_ACCOUNT = 5
LOGIN_MAX_FAILURES_PER_IP = 30
REGISTER_WINDOW_S = 60 * 60
REGISTER_MAX_PER_IP = 5
LLM_MINUTE_WINDOW_S = 60
DEFAULT_LLM_PER_MINUTE = 20
DEFAULT_LLM_DAILY = 300
# 单个计数表的 key 上限：超过时先清过期 key，仍超过再整表清空（宁可放过也不让内存无界增长）
MAX_KEYS = 100_000

RATE_LIMITED = "RATE_LIMITED"
LLM_RATE_LIMITED = "LLM_RATE_LIMITED"
LLM_QUOTA_EXCEEDED = "LLM_QUOTA_EXCEEDED"


@dataclass(frozen=True)
class Limited:
    error_code: str
    message: str
    retry_after: int

    def body(self):
        return {
            "success": False,
            "message": self.message,
            "error_code": self.error_code,
            "retry_after": self.retry_after,
        }


class SlidingWindow:
    """滑动窗口日志：每个 key 只保留最近 limit 个事件时间戳，内存 = key 数 × limit。"""

    def __init__(self, window_s, clock=time.monotonic):
        self.window_s = window_s
        self._clock = clock
        self._events = {}
        self._lock = threading.Lock()

    def retry_after(self, key, limit):
        with self._lock:
            return self._retry_after_locked(key, limit, self._clock())

    def hit(self, key, limit):
        with self._lock:
            self._append_locked(key, limit, self._clock())

    def try_acquire(self, key, limit):
        """未达上限则计一次并返回 0，否则返回需等待的秒数。"""
        with self._lock:
            now = self._clock()
            wait = self._retry_after_locked(key, limit, now)
            if not wait:
                self._append_locked(key, limit, now)
            return wait

    def reset(self, key):
        with self._lock:
            self._events.pop(key, None)

    def clear(self):
        with self._lock:
            self._events.clear()

    def _retry_after_locked(self, key, limit, now):
        events = self._events.get(key)
        if not events:
            return 0
        while events and now - events[0] >= self.window_s:
            events.popleft()
        if not events:
            del self._events[key]
            return 0
        if len(events) < limit:
            return 0
        return max(1, math.ceil(events[0] + self.window_s - now))

    def _append_locked(self, key, limit, now):
        if key not in self._events and len(self._events) >= MAX_KEYS:
            expired = [k for k, ev in self._events.items() if not ev or now - ev[-1] >= self.window_s]
            for k in expired:
                del self._events[k]
            if len(self._events) >= MAX_KEYS:
                self._events.clear()
        events = self._events.setdefault(key, deque())
        events.append(now)
        while len(events) > limit:
            events.popleft()


class DailyCounter:
    """按服务器本地日期计数，跨天自动归零。"""

    def __init__(self, now=datetime.now):
        self._now = now
        self._counts = {}
        self._lock = threading.Lock()

    def try_acquire(self, key, limit):
        """未达上限则计一次并返回 0，否则返回距本地零点的秒数。"""
        with self._lock:
            now = self._now()
            today = now.date()
            day, count = self._counts.get(key, (today, 0))
            if day != today:
                count = 0
            if count >= limit:
                midnight = datetime.combine(today + timedelta(days=1), datetime.min.time())
                return max(1, math.ceil((midnight - now).total_seconds()))
            if key not in self._counts and len(self._counts) >= MAX_KEYS:
                stale = [k for k, (d, _) in self._counts.items() if d != today]
                for k in stale:
                    del self._counts[k]
                if len(self._counts) >= MAX_KEYS:
                    self._counts.clear()
            self._counts[key] = (today, count + 1)
            return 0

    def clear(self):
        with self._lock:
            self._counts.clear()


def _int_env(env, name, default):
    raw = str(env.get(name, "") or "").strip()
    if not raw:
        return default
    try:
        return max(0, int(raw))
    except ValueError:
        return default


def _minutes(seconds):
    return max(1, math.ceil(seconds / 60))


class AbuseGuard:
    def __init__(self, clock=time.monotonic, now=datetime.now, env=os.environ):
        self._env = env
        self.login_account = SlidingWindow(LOGIN_WINDOW_S, clock)
        self.login_ip = SlidingWindow(LOGIN_WINDOW_S, clock)
        self.register_ip = SlidingWindow(REGISTER_WINDOW_S, clock)
        self.llm_minute = SlidingWindow(LLM_MINUTE_WINDOW_S, clock)
        self.llm_daily = DailyCounter(now)

    # ---- 登录 ----
    @staticmethod
    def _account_key(email, ip):
        return f"{str(email or '').strip().lower()}|{ip or '-'}"

    def login_blocked(self, email, ip):
        wait = self.login_account.retry_after(self._account_key(email, ip), LOGIN_MAX_FAILURES_PER_ACCOUNT)
        if ip:
            wait = max(wait, self.login_ip.retry_after(ip, LOGIN_MAX_FAILURES_PER_IP))
        if not wait:
            return None
        return Limited(RATE_LIMITED, f"登录失败次数过多，请 {_minutes(wait)} 分钟后再试", wait)

    def login_failed(self, email, ip):
        self.login_account.hit(self._account_key(email, ip), LOGIN_MAX_FAILURES_PER_ACCOUNT)
        if ip:
            self.login_ip.hit(ip, LOGIN_MAX_FAILURES_PER_IP)

    def login_succeeded(self, email, ip):
        self.login_account.reset(self._account_key(email, ip))

    # ---- 注册 ----
    def register_blocked(self, ip):
        if not ip:
            return None
        wait = self.register_ip.retry_after(ip, REGISTER_MAX_PER_IP)
        if not wait:
            return None
        return Limited(RATE_LIMITED, f"注册过于频繁，请 {_minutes(wait)} 分钟后再试", wait)

    def register_succeeded(self, ip):
        if ip:
            self.register_ip.hit(ip, REGISTER_MAX_PER_IP)

    # ---- LLM 配额 ----
    def acquire_llm(self, user_id, is_admin=lambda: False):
        """计一次 AI 操作；超限返回 Limited（管理员除外），否则 None。"""
        per_minute = _int_env(self._env, "LLM_USER_PER_MINUTE", DEFAULT_LLM_PER_MINUTE)
        daily = _int_env(self._env, "LLM_USER_DAILY_LIMIT", DEFAULT_LLM_DAILY)
        key = str(user_id)
        if per_minute:
            wait = self.llm_minute.retry_after(key, per_minute)
            if wait:
                return None if is_admin() else Limited(
                    LLM_RATE_LIMITED, f"AI 调用过于频繁，请 {wait} 秒后再试", wait)
        if daily:
            wait = self.llm_daily.try_acquire(key, daily)
            if wait:
                return None if is_admin() else Limited(
                    LLM_QUOTA_EXCEEDED, f"今日 AI 调用次数已达上限（{daily} 次），请明天再试", wait)
        # 两项都通过才计入分钟窗口：被日配额拒绝的请求不占分钟额度
        if per_minute:
            self.llm_minute.hit(key, per_minute)
        return None

    def clear(self):
        for table in (self.login_account, self.login_ip, self.register_ip, self.llm_minute, self.llm_daily):
            table.clear()


def _truthy(value):
    return str(value or "").strip().lower() in {"1", "true", "yes", "on"}


# 反代所在的网段：回环 + RFC 1918 + IPv6 唯一本地地址。显式列出而不用 is_private，
# 后者把文档保留段（203.0.113.0/24 等）也算作私有，与 Java isSiteLocalAddress 口径不一致
_PROXY_NETWORKS = tuple(ipaddress.ip_network(net) for net in (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7",
))


def _parse_ip(value):
    try:
        ip = ipaddress.ip_address(str(value or "").strip())
    except ValueError:
        return None
    if ip.version == 6 and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return ip


def _is_proxy_peer(ip):
    return ip.is_loopback or any(ip in net for net in _PROXY_NETWORKS if net.version == ip.version)


def client_ip(remote_addr, headers, env=os.environ):
    """用于限流的来源 IP；None = 不计 IP 维度（回环直连）。规则见模块说明。"""
    peer = _parse_ip(remote_addr)
    if peer is None:
        return None
    if _truthy(env.get("TRUST_PROXY_HEADERS")) and _is_proxy_peer(peer):
        forwarded = headers.get("X-Real-IP") or (headers.get("X-Forwarded-For") or "").split(",")[-1]
        real = _parse_ip(forwarded)
        if real is not None:
            return None if real.is_loopback else str(real)
    return None if peer.is_loopback else str(peer)


guard = AbuseGuard()


# ---- Flask 适配 ----
def limited_response(limited):
    from flask import jsonify

    response = jsonify(limited.body())
    response.status_code = 429
    response.headers["Retry-After"] = str(limited.retry_after)
    return response


def request_client_ip():
    from flask import request

    return client_ip(request.remote_addr, request.headers)


def acquire_llm_for(user_id):
    """计一次该用户的 AI 操作；超限返回 Limited，否则 None。需在 app context 内调用（管理员判断要查库）。"""
    from utils import security_policy

    return guard.acquire_llm(user_id, is_admin=lambda: security_policy.is_admin_user(user_id))
