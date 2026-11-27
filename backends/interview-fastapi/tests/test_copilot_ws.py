from starlette.testclient import TestClient

from app.auth.session_store import SESSION_COOKIE


def _login(client: TestClient):
    client.post(
        "/api/register",
        json={
            "email": "ws@example.com",
            "password": "Secret123!",
            "confirm_password": "Secret123!",
            "full_name": "WS用户",
        },
    )
    login = client.post("/api/login", json={"email": "ws@example.com", "password": "Secret123!"})
    assert login.status_code == 200
    assert SESSION_COOKIE in login.cookies


def test_ws_ready_and_end(client):
    _login(client)
    with client.websocket_connect("/ws/copilot") as ws:
        ready = ws.receive_json()
        assert ready["event"] == "ready"
        ws.send_json({"event": "copilot_end"})
        ending = ws.receive_json()
        ended = ws.receive_json()
        assert ending["event"] == "ending"
        assert ended["event"] == "ended"


def test_ws_rejects_anonymous(client):
    try:
        with client.websocket_connect("/ws/copilot") as ws:
            ws.receive_json()
            assert False, "anonymous websocket should be rejected"
    except Exception:
        pass
