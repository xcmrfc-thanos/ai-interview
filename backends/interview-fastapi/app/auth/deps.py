"""FastAPI 依赖：当前会话 / 求职者鉴权。"""

from __future__ import annotations

from typing import Annotated

from fastapi import Cookie, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.session_store import SESSION_COOKIE, SessionData, session_store
from app.db.engine import db_session

DbSession = Annotated[Session, Depends(db_session)]


def current_session(
    ai_session: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> SessionData | None:
    return session_store.get(ai_session)


def require_applicant(
    session: Annotated[SessionData | None, Depends(current_session)] = None,
) -> SessionData:
    if session is not None and session.role == "applicant":
        return session
    raise HTTPException(
        status_code=401,
        detail={"success": False, "message": "无权访问"},
    )


ApplicantSession = Annotated[SessionData, Depends(require_applicant)]
