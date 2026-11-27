"""对称加密盒：对齐根目录 utils/secret_box.py。"""

from __future__ import annotations

import base64
import hashlib
import os


def _fernet():
    secret = os.getenv("CONFIG_ENCRYPTION_KEY", "").strip() or os.getenv("APP_SECRET_KEY", "").strip()
    if not secret:
        return None
    from cryptography.fernet import Fernet

    key = base64.urlsafe_b64encode(hashlib.sha256(secret.encode("utf-8")).digest())
    return Fernet(key)


def encrypt_secret(plain: str) -> str | None:
    box = _fernet()
    if box is None or not plain:
        return None
    return box.encrypt(plain.encode("utf-8")).decode("ascii")


def decrypt_secret(token: str | None) -> str | None:
    box = _fernet()
    if box is None or not token:
        return None
    try:
        return box.decrypt(token.encode("ascii")).decode("utf-8")
    except Exception:  # noqa: BLE001
        return None


def mask_secret(plain: str | None) -> str:
    if not plain:
        return ""
    tail = plain[-4:] if len(plain) >= 8 else "****"
    return f"****{tail}"
