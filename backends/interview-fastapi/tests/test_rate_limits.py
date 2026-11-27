"""登录 / 注册限流（与 Flask tests/routes/test_rate_limits.py 同一组断言）。"""

from fastapi.testclient import TestClient

from app.db.engine import init_engine, sqlite_url_from_path
from app.db.models import Base
from app.main import create_app


def _client(tmp_path, host):
    url = sqlite_url_from_path(tmp_path / "rl.db")
    Base.metadata.create_all(init_engine(url))
    return TestClient(create_app(database_url=url), client=(host, 50000))


def _register(client, email):
    return client.post("/api/register", json={
        "email": email, "password": "Pass-1234", "confirm_password": "Pass-1234", "full_name": "测试",
    })


def test_login_locks_after_five_failures_even_for_correct_password(tmp_path):
    with _client(tmp_path, "203.0.113.5") as client:
        assert _register(client, "lock@example.com").status_code == 201
        for _ in range(5):
            assert client.post("/api/login", json={"email": "lock@example.com", "password": "bad"}).status_code == 401

        locked = client.post("/api/login", json={"email": "lock@example.com", "password": "Pass-1234"})

        assert locked.status_code == 429
        assert locked.headers["Retry-After"] == "900"
        body = locked.json()
        assert body["success"] is False
        assert body["error_code"] == "RATE_LIMITED"
        assert "分钟后再试" in body["message"]
    with TestClient(client.app, client=("198.51.100.7", 50000)) as other:
        assert other.post("/api/login", json={"email": "lock@example.com", "password": "Pass-1234"}).status_code == 200


def test_register_limited_per_ip_but_not_for_loopback(tmp_path):
    with _client(tmp_path, "203.0.113.5") as client:
        for index in range(5):
            assert _register(client, f"r{index}@example.com").status_code == 201
        blocked = _register(client, "r5@example.com")
        assert blocked.status_code == 429
        assert blocked.json()["error_code"] == "RATE_LIMITED"
    with TestClient(client.app, client=("127.0.0.1", 50000)) as local:
        assert _register(local, "r6@example.com").status_code == 201
