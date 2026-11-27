from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.db.engine import init_engine, sqlite_url_from_path
from app.db.models import Base
from app.main import create_app


@pytest.fixture()
def client(tmp_path):
    db_path = tmp_path / "test.db"
    url = sqlite_url_from_path(db_path)
    engine = init_engine(url)
    Base.metadata.create_all(engine)
    with TestClient(create_app(database_url=url)) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def _reset_abuse_guard():
    """限流计数在进程内存：每个测试前后清空。"""
    from app.abuse_guard import guard

    guard.clear()
    yield
    guard.clear()
