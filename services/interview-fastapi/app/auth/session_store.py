"""内存会话：cookie token → 用户信息（对齐 Java SessionStore）。"""

from __future__ import annotations

import secrets
import threading
import time
from dataclasses import dataclass

SESSION_COOKIE = "ai_session"
SESSION_TTL_SECONDS = 7 * 24 * 3600


@dataclass(frozen=True)
class SessionData:
    user_id: int
    role: str
    full_name: str
    created_at: float


class SessionStore:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._sessions: dict[str, SessionData] = {}

    def create(self, user_id: int, role: str, full_name: str) -> str:
        token = secrets.token_urlsafe(32)
        data = SessionData(user_id=user_id, role=role, full_name=full_name or "", created_at=time.time())
        with self._lock:
            self._sessions[token] = data
        return token

    def get(self, token: str | None) -> SessionData | None:
        if not token:
            return None
        with self._lock:
            data = self._sessions.get(token)
            if data is None:
                return None
            if time.time() - data.created_at > SESSION_TTL_SECONDS:
                self._sessions.pop(token, None)
                return None
            return data

    def destroy(self, token: str | None) -> None:
        if not token:
            return
        with self._lock:
            self._sessions.pop(token, None)


session_store = SessionStore()
