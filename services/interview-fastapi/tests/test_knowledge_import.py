import json
import time

from sqlalchemy import event

from app.auth.session_store import SESSION_TTL_SECONDS, SessionStore
from app.db.engine import get_engine
from tests.test_core_api import _register_and_login


def _import(client, items, filename="items.json"):
    payload = json.dumps(items, ensure_ascii=False).encode("utf-8")
    return client.post(
        "/api/knowledge/import",
        files={"file": (filename, payload, "application/json")},
    )


def test_import_counts_and_stats(client):
    _register_and_login(client, "import@example.com")
    items = [{"title": f"题目{i}", "question": f"问题{i}"} for i in range(5)]
    items.append({"title": "", "question": ""})  # 缺标题 → failed

    first = _import(client, items)
    assert first.status_code == 200
    assert first.json()["result"] == {"created": 5, "updated": 0, "skipped": 0, "failed": 1}

    # 再导一次：全部命中已存在条目
    second = _import(client, items[:5])
    assert second.json()["result"] == {"created": 0, "updated": 5, "skipped": 0, "failed": 0}

    item_id = client.get("/api/knowledge").json()["items"][0]["item_id"]
    client.patch(f"/api/knowledge/{item_id}", json={"is_enabled": False})
    status = client.get("/api/knowledge").json()["knowledge_status"]
    assert status == {"total": 5, "enabled": 4, "enhancement_enabled": True}


def test_import_duplicate_within_one_file_updates_instead_of_failing(client):
    _register_and_login(client, "dup@example.com")
    items = [
        {"title": "Redis 持久化", "question": "RDB 与 AOF", "standard_answer": "v1"},
        {"title": "Redis 持久化", "question": "RDB 与 AOF", "standard_answer": "v2"},
    ]
    response = _import(client, items)
    assert response.status_code == 200
    assert response.json()["result"] == {"created": 1, "updated": 1, "skipped": 0, "failed": 0}
    listed = client.get("/api/knowledge").json()["items"]
    assert [item["standard_answer"] for item in listed] == ["v2"]


def test_import_uses_constant_number_of_selects(client):
    _register_and_login(client, "nplus1@example.com")
    _import(client, [{"title": f"旧{i}", "question": f"旧{i}"} for i in range(20)])

    statements = []

    def _record(_conn, _cursor, statement, *_args):
        if statement.lstrip().upper().startswith("SELECT") and "knowledge_items" in statement:
            statements.append(statement)

    engine = get_engine()
    event.listen(engine, "before_cursor_execute", _record)
    try:
        items = [{"title": f"旧{i}", "question": f"旧{i}"} for i in range(20)]
        items += [{"title": f"新{i}", "question": f"新{i}"} for i in range(20)]
        response = _import(client, items)
    finally:
        event.remove(engine, "before_cursor_execute", _record)
    assert response.json()["result"]["created"] == 20
    assert response.json()["result"]["updated"] == 20
    assert len(statements) == 1


def test_session_store_sweeps_abandoned_tokens(monkeypatch):
    store = SessionStore()
    stale = store.create(1, "applicant", "旧")
    now = time.time() + SESSION_TTL_SECONDS + 7200
    monkeypatch.setattr(time, "time", lambda: now)
    fresh = store.create(2, "applicant", "新")
    assert stale not in store._sessions
    assert store.get(fresh) is not None
