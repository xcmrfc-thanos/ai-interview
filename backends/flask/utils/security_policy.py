"""跨后端一致的安全策略（Java SecurityPolicy、FastAPI app/security.py 同规则）。

1. 管理员：ADMIN_EMAILS（逗号分隔）中的账号；未配置时为最早注册的账号（user_id 最小）。
   只有管理员能修改全站共用的 LLM 配置——它持有服务端 API Key，任何注册用户都能改等于把密钥交出去。
2. LLM base_url：只允许 https；主机解析出的地址不得是内网 / 回环 / 链路本地 / 云元数据地址（防 SSRF 与密钥外泄）。
   本地模型（Ollama 等）需显式设置 LLM_ALLOW_PRIVATE_BASE_URL=1 才放行 http 与内网地址。
3. APP_SECRET_KEY 不得使用 .env.example 的占位值或过短的值。
"""

import ipaddress
import os
import socket
from urllib.parse import urlparse

PLACEHOLDER_SECRETS = {"replace-with-a-long-random-value", "changeme", "secret", "dev", "test"}
MIN_SECRET_LENGTH = 16


def allow_private_base_url():
    return os.getenv("LLM_ALLOW_PRIVATE_BASE_URL", "").strip().lower() in {"1", "true", "yes", "on"}


def _is_private(address):
    ip = ipaddress.ip_address(address)
    return (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved
            or ip.is_multicast or ip.is_unspecified)


def validate_base_url(value, resolver=socket.getaddrinfo):
    """校验通过返回 None，否则返回中文错误信息。"""
    if not value:
        return None
    parsed = urlparse(value)
    allow_private = allow_private_base_url()
    if parsed.scheme not in ("https", "http") or not parsed.hostname:
        return "Base URL 必须是完整的 http(s):// 地址"
    if parsed.username or parsed.password:
        return "Base URL 不能包含账号密码"
    if parsed.scheme == "http" and not allow_private:
        return "Base URL 必须使用 https（本地模型请在 .env 设置 LLM_ALLOW_PRIVATE_BASE_URL=1）"
    if allow_private:
        return None
    try:
        infos = resolver(parsed.hostname, parsed.port or 443, proto=socket.IPPROTO_TCP)
    except (socket.gaierror, UnicodeError):
        return "Base URL 的主机名无法解析"
    for info in infos:
        if _is_private(info[4][0]):
            return "Base URL 不能指向内网、回环或元数据地址"
    return None


def secret_key_problem(secret):
    """APP_SECRET_KEY 不安全时返回原因，否则 None。"""
    value = (secret or "").strip()
    if not value:
        return None  # 未配置：调用方使用随机密钥并告警
    if value.lower() in PLACEHOLDER_SECRETS:
        return "APP_SECRET_KEY 仍是示例占位值"
    if len(value) < MIN_SECRET_LENGTH:
        return f"APP_SECRET_KEY 过短（至少 {MIN_SECRET_LENGTH} 个字符）"
    return None


def admin_emails():
    return {item.strip().lower() for item in os.getenv("ADMIN_EMAILS", "").split(",") if item.strip()}


def is_admin_user(user_id):
    from models import db
    from models.User import User

    user = db.session.get(User, user_id) if user_id else None
    if user is None:
        return False
    configured = admin_emails()
    if configured:
        return (user.email or "").lower() in configured
    first = User.query.order_by(User.user_id.asc()).first()
    return first is not None and first.user_id == user.user_id
