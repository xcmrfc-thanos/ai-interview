from app.auth.session_store import SESSION_COOKIE


def test_register_login_check_role_logout(client):
    email = "fastapi_user@example.com"
    password = "Secret123!"

    reg = client.post(
        "/api/register",
        json={
            "email": email,
            "password": password,
            "confirm_password": password,
            "full_name": "测试用戶",
            "role": "applicant",
        },
    )
    assert reg.status_code == 201
    assert reg.json()["success"] is True

    dup = client.post(
        "/api/register",
        json={
            "email": email,
            "password": password,
            "confirm_password": password,
            "full_name": "测试用戶",
        },
    )
    assert dup.status_code == 409

    bad = client.post("/api/login", json={"email": email, "password": "wrong"})
    assert bad.status_code == 401

    login = client.post("/api/login", json={"email": email, "password": password})
    assert login.status_code == 200
    assert login.json() == {"success": True, "role": "applicant"}
    assert SESSION_COOKIE in login.cookies

    role = client.get("/api/check_role")
    assert role.status_code == 200
    assert role.json() == {"success": True, "role": "applicant"}

    logout = client.post("/api/logout")
    assert logout.status_code == 200
    assert logout.json()["success"] is True

    role2 = client.get("/api/check_role")
    assert role2.status_code == 401


def test_password_mismatch(client):
    resp = client.post(
        "/api/register",
        json={
            "email": "a@b.com",
            "password": "x",
            "confirm_password": "y",
        },
    )
    assert resp.status_code == 400
    assert resp.json()["success"] is False
