"""登录 / 注册限流与 LLM 配额的路由级行为（HTTP 429 + Retry-After + error_code）。"""

import os

import pytest

from tests.routes.test_mock_interview import build_app as build_mock_app
from tests.routes.test_mock_interview import login as session_login

REMOTE = {"REMOTE_ADDR": "203.0.113.5"}


@pytest.fixture()
def client():
    import app as application

    application.app.config.update(TESTING=True)
    with application.app.test_client() as test_client:
        yield test_client


def _register(client, email, environ=REMOTE):
    return client.post("/api/register", json={
        "email": email, "password": "Pass-1234", "confirm_password": "Pass-1234", "full_name": "测试",
    }, environ_base=environ)


def test_login_locks_after_five_failures_even_for_correct_password(client):
    assert _register(client, "lock@example.com").status_code == 201
    for _ in range(5):
        wrong = client.post("/api/login", json={"email": "lock@example.com", "password": "bad"}, environ_base=REMOTE)
        assert wrong.status_code == 401

    locked = client.post("/api/login", json={"email": "lock@example.com", "password": "Pass-1234"}, environ_base=REMOTE)

    assert locked.status_code == 429
    assert locked.headers["Retry-After"] == "900"
    body = locked.get_json()
    assert body["success"] is False
    assert body["error_code"] == "RATE_LIMITED"
    assert "分钟后再试" in body["message"]
    # 换一个来源 IP 不受影响（防止攻击者借此锁死受害者的所有登录）
    other = client.post("/api/login", json={"email": "lock@example.com", "password": "Pass-1234"},
                        environ_base={"REMOTE_ADDR": "198.51.100.7"})
    assert other.status_code == 200


def test_register_limited_per_ip_but_not_for_loopback(client):
    for index in range(5):
        assert _register(client, f"r{index}@example.com").status_code == 201
    blocked = _register(client, "r5@example.com")
    assert blocked.status_code == 429
    assert blocked.get_json()["error_code"] == "RATE_LIMITED"
    # 回环直连（本机开发 / 未配置可信代理头）不计 IP 维度
    assert _register(client, "r6@example.com", environ={"REMOTE_ADDR": "127.0.0.1"}).status_code == 201


def test_llm_quota_returns_429_for_non_admin(monkeypatch):
    monkeypatch.setitem(os.environ, "ADMIN_EMAILS", "someone-else@example.com")
    monkeypatch.setitem(os.environ, "LLM_USER_PER_MINUTE", "1")
    app = build_mock_app()
    test_client = app.test_client()
    session_login(test_client, user_id=1)

    first = test_client.post("/api/mock-interviews", json={"plan_id": 21})
    second = test_client.post("/api/mock-interviews", json={"plan_id": 21})

    assert first.status_code == 201
    assert second.status_code == 429
    assert second.get_json()["error_code"] == "LLM_RATE_LIMITED"
    assert int(second.headers["Retry-After"]) >= 1


def test_llm_quota_does_not_apply_to_admin(monkeypatch):
    monkeypatch.setitem(os.environ, "ADMIN_EMAILS", "one@example.com")
    monkeypatch.setitem(os.environ, "LLM_USER_PER_MINUTE", "1")
    app = build_mock_app()
    test_client = app.test_client()
    session_login(test_client, user_id=1)

    assert test_client.post("/api/mock-interviews", json={"plan_id": 21}).status_code == 201
    assert test_client.post("/api/mock-interviews", json={"plan_id": 21}).status_code == 201
