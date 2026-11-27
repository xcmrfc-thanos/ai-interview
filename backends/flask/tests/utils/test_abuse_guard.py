from datetime import datetime

from utils.abuse_guard import (
    LLM_QUOTA_EXCEEDED,
    LLM_RATE_LIMITED,
    LOGIN_MAX_FAILURES_PER_ACCOUNT,
    LOGIN_MAX_FAILURES_PER_IP,
    RATE_LIMITED,
    REGISTER_MAX_PER_IP,
    AbuseGuard,
    client_ip,
)


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def _guard(env=None, clock=None, now=None):
    return AbuseGuard(clock=clock or Clock(), now=now or (lambda: datetime(2026, 11, 27, 23, 0, 0)), env=env or {})


def test_login_locks_account_after_five_failures_until_oldest_failure_expires():
    clock = Clock()
    guard = _guard(clock=clock)
    for _ in range(LOGIN_MAX_FAILURES_PER_ACCOUNT - 1):
        guard.login_failed("A@example.com", "203.0.113.5")
    assert guard.login_blocked("a@example.com", "203.0.113.5") is None

    guard.login_failed("a@example.com", "203.0.113.5")
    limited = guard.login_blocked("a@example.com", "203.0.113.5")

    assert limited.error_code == RATE_LIMITED
    assert limited.retry_after == 15 * 60
    assert "15 分钟" in limited.message
    # 其他 IP 上的同一账号、同一 IP 上的其他账号都不受影响
    assert guard.login_blocked("a@example.com", "198.51.100.7") is None
    assert guard.login_blocked("b@example.com", "203.0.113.5") is None
    clock.t += 15 * 60
    assert guard.login_blocked("a@example.com", "203.0.113.5") is None


def test_login_success_clears_account_failures():
    guard = _guard()
    for _ in range(LOGIN_MAX_FAILURES_PER_ACCOUNT - 1):
        guard.login_failed("a@example.com", None)
    guard.login_succeeded("a@example.com", None)
    guard.login_failed("a@example.com", None)

    assert guard.login_blocked("a@example.com", None) is None


def test_login_ip_dimension_blocks_spraying_across_accounts():
    guard = _guard()
    for index in range(LOGIN_MAX_FAILURES_PER_IP):
        guard.login_failed(f"user{index}@example.com", "203.0.113.5")

    assert guard.login_blocked("fresh@example.com", "203.0.113.5").error_code == RATE_LIMITED
    # 不计 IP 维度时（回环直连）只按账号
    assert guard.login_blocked("fresh@example.com", None) is None


def test_register_limits_successful_signups_per_ip_only():
    guard = _guard()
    for _ in range(REGISTER_MAX_PER_IP):
        assert guard.register_blocked("203.0.113.5") is None
        guard.register_succeeded("203.0.113.5")

    assert guard.register_blocked("203.0.113.5").error_code == RATE_LIMITED
    assert guard.register_blocked(None) is None


def test_llm_per_minute_limit_and_window_recovery():
    clock = Clock()
    guard = _guard(env={"LLM_USER_PER_MINUTE": "2", "LLM_USER_DAILY_LIMIT": "0"}, clock=clock)

    assert guard.acquire_llm(7) is None
    assert guard.acquire_llm(7) is None
    limited = guard.acquire_llm(7)

    assert limited.error_code == LLM_RATE_LIMITED
    assert limited.retry_after == 60
    assert guard.acquire_llm(8) is None  # 按用户计数
    clock.t += 60
    assert guard.acquire_llm(7) is None


def test_llm_daily_quota_resets_next_day_and_rejected_calls_do_not_consume_minute_window():
    day = {"now": datetime(2026, 11, 27, 23, 0, 0)}
    guard = _guard(env={"LLM_USER_PER_MINUTE": "3", "LLM_USER_DAILY_LIMIT": "2"}, now=lambda: day["now"])

    assert guard.acquire_llm(7) is None
    assert guard.acquire_llm(7) is None
    limited = guard.acquire_llm(7)

    assert limited.error_code == LLM_QUOTA_EXCEEDED
    assert limited.retry_after == 3600  # 距本地零点
    assert "2 次" in limited.message
    day["now"] = datetime(2026, 11, 28, 0, 0, 1)
    # 被日配额拒绝的那次没有占用分钟额度：3 次/分钟里只用了 2 次
    assert guard.acquire_llm(7) is None


def test_llm_admin_is_exempt_and_only_checked_when_limit_is_hit():
    calls = []

    def is_admin():
        calls.append(1)
        return True

    guard = _guard(env={"LLM_USER_PER_MINUTE": "1", "LLM_USER_DAILY_LIMIT": "0"})
    assert guard.acquire_llm(1, is_admin=is_admin) is None
    assert calls == []
    assert guard.acquire_llm(1, is_admin=is_admin) is None
    assert calls == [1]


def test_llm_zero_means_unlimited_and_bad_values_fall_back_to_defaults():
    guard = _guard(env={"LLM_USER_PER_MINUTE": "0", "LLM_USER_DAILY_LIMIT": "0"})
    assert all(guard.acquire_llm(7) is None for _ in range(500))

    fallback = _guard(env={"LLM_USER_PER_MINUTE": "abc", "LLM_USER_DAILY_LIMIT": ""})
    results = [fallback.acquire_llm(7) for _ in range(21)]
    assert results[-1].error_code == LLM_RATE_LIMITED  # 默认 20 次/分钟


def test_client_ip_ignores_proxy_headers_unless_trusted_and_from_proxy():
    spoofed = {"X-Real-IP": "198.51.100.9", "X-Forwarded-For": "198.51.100.9"}

    assert client_ip("127.0.0.1", {}, env={}) is None
    assert client_ip("127.0.0.1", spoofed, env={}) is None
    assert client_ip("203.0.113.5", spoofed, env={}) == "203.0.113.5"
    # 信任代理头，但对端是公网地址：说明请求没经过反代，头可能是伪造的
    assert client_ip("203.0.113.5", spoofed, env={"TRUST_PROXY_HEADERS": "1"}) == "203.0.113.5"
    assert client_ip("127.0.0.1", spoofed, env={"TRUST_PROXY_HEADERS": "1"}) == "198.51.100.9"
    assert client_ip("10.0.0.2", {"X-Forwarded-For": "1.2.3.4, 198.51.100.9"},
                     env={"TRUST_PROXY_HEADERS": "1"}) == "198.51.100.9"
    assert client_ip(None, spoofed, env={"TRUST_PROXY_HEADERS": "1"}) is None


def test_client_ip_unwraps_ipv4_mapped_ipv6():
    assert client_ip("::ffff:127.0.0.1", {}, env={}) is None
    assert client_ip("::ffff:203.0.113.5", {}, env={}) == "203.0.113.5"
    assert client_ip("::1", {"X-Real-IP": "198.51.100.9"}, env={"TRUST_PROXY_HEADERS": "1"}) == "198.51.100.9"
