"""werkzeug 兼容密码哈希（对齐 Flask utils/auth_security.py / Java PasswordHash）。"""

from __future__ import annotations

import hmac

from werkzeug.security import check_password_hash, generate_password_hash

HASH_PREFIXES = ("scrypt:", "pbkdf2:")


def hash_password(password: str) -> str:
    return generate_password_hash(password)


def password_needs_upgrade(stored_password: str | None) -> bool:
    return not str(stored_password or "").startswith(HASH_PREFIXES)


def verify_password(stored_password: str | None, provided_password: str | None) -> bool:
    stored = str(stored_password or "")
    provided = str(provided_password or "")
    if password_needs_upgrade(stored):
        return hmac.compare_digest(stored, provided)
    return check_password_hash(stored, provided)
