"""SQLAlchemy 引擎与会话工厂。"""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings, load_settings

_engine: Engine | None = None
_SessionLocal: sessionmaker[Session] | None = None


def sqlite_url_from_path(path: Path | str) -> str:
    p = Path(path).resolve()
    return f"sqlite:///{p.as_posix()}"


def resolve_database_url(settings: Settings | None = None) -> str:
    settings = settings or load_settings()
    raw = settings.ai_interview_database_url
    if raw:
        if raw.startswith("sqlite:") or raw.startswith("postgresql:"):
            return raw
        return sqlite_url_from_path(raw)
    return sqlite_url_from_path(settings.database_path)


def _apply_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
    # 与 Java SqlitePragmas 对齐：WAL 让读写不互斥（后台简历分析提交时不阻塞请求读），
    # synchronous=NORMAL 在 WAL 下仍保证崩溃一致性；busy 等待沿用 sqlite3 默认 timeout=5s。
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
    finally:
        cursor.close()


def init_engine(database_url: str | None = None) -> Engine:
    global _engine, _SessionLocal
    url = database_url or resolve_database_url()
    if url.startswith("sqlite"):
        _engine = create_engine(url, connect_args={"check_same_thread": False})
        event.listen(_engine, "connect", _apply_sqlite_pragmas)
    else:
        _engine = create_engine(url, pool_pre_ping=True)
    _SessionLocal = sessionmaker(bind=_engine, autoflush=False, autocommit=False)
    return _engine


def get_engine() -> Engine:
    if _engine is None:
        return init_engine()
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    if _SessionLocal is None:
        init_engine()
    assert _SessionLocal is not None
    return _SessionLocal


def db_session() -> Generator[Session, None, None]:
    factory = get_session_factory()
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def ping_db() -> bool:
    try:
        with get_engine().connect() as conn:
            return conn.execute(text("SELECT 1")).scalar() == 1
    except Exception:
        return False
