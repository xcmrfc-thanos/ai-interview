import time
from pathlib import Path

from app.auth.session_store import SESSION_COOKIE


def _login(client, email="resume@example.com"):
    password = "Secret123!"
    client.post(
        "/api/register",
        json={
            "email": email,
            "password": password,
            "confirm_password": password,
            "full_name": "简历用户",
        },
    )
    login = client.post("/api/login", json={"email": email, "password": password})
    assert login.status_code == 200
    assert SESSION_COOKIE in login.cookies
    return client


def test_resume_upload_list_status(client, tmp_path, monkeypatch):
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    _login(client)

    resume_file = tmp_path / "cv.txt"
    resume_file.write_text("Python FastAPI Redis Docker 工程师", encoding="utf-8")

    with resume_file.open("rb") as handle:
        uploaded = client.post(
            "/api/resumes",
            files={"file": ("cv.txt", handle, "text/plain")},
            data={"storage_name": "my-resume"},
        )
    assert uploaded.status_code == 201, uploaded.text
    body = uploaded.json()
    assert body["success"] is True
    resume_id = body["resume_id"]
    assert "Python" in body["resume_data"]["keywords"]

    # 等待后台分析桩完成
    status = None
    for _ in range(20):
        status = client.get(f"/api/resumes/{resume_id}/status")
        assert status.status_code == 200
        if status.json()["analysis_status"] == "completed":
            break
        time.sleep(0.05)
    assert status is not None
    assert status.json()["analysis_status"] == "completed"

    listed = client.get("/api/resumes")
    assert listed.status_code == 200
    assert any(item["resume_id"] == resume_id for item in listed.json()["resumes"])

    served = client.get("/uploads/my-resume.txt")
    assert served.status_code == 200


def test_copilot_session_lifecycle(client, tmp_path, monkeypatch):
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    _login(client, "copilot@example.com")

    resume_file = tmp_path / "cv2.txt"
    resume_file.write_text("Java Spring", encoding="utf-8")
    with resume_file.open("rb") as handle:
        uploaded = client.post(
            "/api/resumes",
            files={"file": ("cv2.txt", handle, "text/plain")},
            data={"storage_name": "copilot-resume"},
        )
    resume_id = uploaded.json()["resume_id"]

    plan = client.post(
        "/api/interview-plans",
        json={
            "company_name": "Acme",
            "position_name": "后端",
            "job_description": "Java",
            "resume_id": resume_id,
        },
    )
    assert plan.status_code == 201
    plan_id = plan.json()["plan"]["plan_id"]

    created = client.post("/api/copilot/sessions", json={"plan_id": plan_id})
    assert created.status_code == 201, created.text
    session_id = created.json()["session"]["session_id"]
    assert created.json()["warning"]["code"] == "PREPARATION_OUTDATED"

    paused = client.post(f"/api/copilot/sessions/{session_id}/pause")
    assert paused.status_code == 200
    assert paused.json()["session"]["status"] == "paused"

    resumed = client.post(f"/api/copilot/sessions/{session_id}/resume")
    assert resumed.status_code == 200
    assert resumed.json()["session"]["status"] == "running"

    ended = client.post(f"/api/copilot/sessions/{session_id}/end")
    assert ended.status_code == 200
    assert ended.json()["session"]["status"] == "ended"

    again = client.post(f"/api/copilot/sessions/{session_id}/resume")
    assert again.status_code == 409
