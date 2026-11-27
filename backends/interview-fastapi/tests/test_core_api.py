from app.auth.session_store import SESSION_COOKIE


def _register_and_login(client, email="core@example.com"):
    password = "Secret123!"
    client.post(
        "/api/register",
        json={
            "email": email,
            "password": password,
            "confirm_password": password,
            "full_name": "核心用户",
        },
    )
    login = client.post("/api/login", json={"email": email, "password": password})
    assert login.status_code == 200
    assert SESSION_COOKIE in login.cookies
    return client


def test_users_and_settings(client, monkeypatch):
    monkeypatch.setenv("APP_SECRET_KEY", "test-secret-key-for-settings")
    _register_and_login(client, "user@example.com")

    me = client.get("/api/users")
    assert me.status_code == 200
    assert me.json()["user"]["full_name"] == "核心用户"

    updated = client.post(
        "/api/users/update",
        json={"full_name": "改名用户", "expected_position": "后端"},
    )
    assert updated.status_code == 200
    assert updated.json()["user"]["full_name"] == "改名用户"

    settings = client.get("/api/settings/llm")
    assert settings.status_code == 200
    assert settings.json()["success"] is True

    put = client.put(
        "/api/settings/llm",
        json={"provider": "dashscope", "model": "qwen-plus", "api_key": "sk-test-key-123456"},
    )
    assert put.status_code == 200
    assert put.json()["success"] is True


def test_knowledge_and_plans(client):
    _register_and_login(client, "plan@example.com")

    created = client.post(
        "/api/knowledge",
        json={"title": "Flask 上下文", "question": "解释 Flask 请求上下文", "tech_tags": ["Flask"]},
    )
    assert created.status_code == 201
    item_id = created.json()["item"]["item_id"]

    listed = client.get("/api/knowledge", params={"q": "Flask"})
    assert listed.status_code == 200
    assert listed.json()["knowledge_status"]["total"] >= 1

    deleted = client.delete(f"/api/knowledge/{item_id}")
    assert deleted.status_code == 200

    plan = client.post(
        "/api/interview-plans",
        json={
            "company_name": "Acme",
            "position_name": "后端工程师",
            "job_description": "负责 FastAPI 服务",
            "tech_tags": ["Python", "FastAPI"],
        },
    )
    assert plan.status_code == 201
    body = plan.json()
    assert body["next_action"] == "attach_resume"
    plan_id = body["plan"]["plan_id"]

    got = client.get(f"/api/interview-plans/{plan_id}")
    assert got.status_code == 200
    assert got.json()["plan"]["company_name"] == "Acme"

    archived = client.delete(f"/api/interview-plans/{plan_id}")
    assert archived.status_code == 200
    assert archived.json()["plan"]["status"] == "archived"


def test_llm_settings_admin_only_and_base_url_validated(client, monkeypatch):
    monkeypatch.setenv("APP_SECRET_KEY", "test-secret-key-for-settings")
    monkeypatch.delenv("ADMIN_EMAILS", raising=False)
    _register_and_login(client, "first-admin@example.com")  # 最早注册 = 管理员
    assert client.get("/api/settings/llm").json()["config"]["can_edit"] is True
    bad = client.put("/api/settings/llm", json={"base_url": "http://169.254.169.254/latest"})
    assert bad.status_code == 400

    _register_and_login(client, "second@example.com")
    assert client.get("/api/settings/llm").json()["config"]["can_edit"] is False
    assert client.put("/api/settings/llm", json={"model": "x"}).status_code == 403
