"""模型设置：GET/PUT /api/settings/llm。"""

from __future__ import annotations

import os

from fastapi import APIRouter, Response
from pydantic import BaseModel

from app.auth.deps import ApplicantSession, DbSession
from app.db.models import LlmConfig, utc_now
from app import security
from app.svc.secret_box import decrypt_secret, encrypt_secret, mask_secret

router = APIRouter(tags=["settings"])
_TEXT_FIELDS = ("provider", "base_url", "model", "copilot_model", "think_model")


class LlmSettingsBody(BaseModel):
    provider: str | None = None
    base_url: str | None = None
    model: str | None = None
    copilot_model: str | None = None
    think_model: str | None = None
    api_key: str | None = None
    clear_api_key: bool | None = None


@router.get("/settings/llm")
def get_llm_settings(session: ApplicantSession, db: DbSession):
    row = db.get(LlmConfig, 1)
    payload = {
        "provider": "",
        "base_url": "",
        "model": "",
        "copilot_model": "",
        "think_model": "",
        "has_api_key": False,
        "api_key_masked": "",
        "api_key_source": "none",
        "updated_at": None,
    }
    if row is not None:
        payload.update(
            {
                "provider": row.provider or "",
                "base_url": row.base_url or "",
                "model": row.model or "",
                "copilot_model": row.copilot_model or "",
                "think_model": row.think_model or "",
                "updated_at": row.updated_at.isoformat() if row.updated_at else None,
            }
        )
    db_key = decrypt_secret(row.api_key_enc) if row is not None else None
    if db_key:
        payload["has_api_key"] = True
        payload["api_key_masked"] = mask_secret(db_key)
        payload["api_key_source"] = "database"
    else:
        env_key = os.getenv("LLM_API_KEY", "")
        payload["has_api_key"] = bool(env_key)
        payload["api_key_masked"] = mask_secret(env_key)
        payload["api_key_source"] = "environment" if env_key else "none"
    payload["can_edit"] = security.is_admin_user(db, session.user_id)
    return {"success": True, "config": payload}


@router.put("/settings/llm")
def update_llm_settings(
    body: LlmSettingsBody,
    session: ApplicantSession,
    db: DbSession,
    response: Response,
):
    # 全站共用一行配置且持有服务端 API Key：只有管理员能改
    if not security.is_admin_user(db, session.user_id):
        response.status_code = 403
        return {"success": False, "message": "只有管理员可以修改模型配置"}
    row = db.get(LlmConfig, 1)
    if row is None:
        row = LlmConfig(id=1)
        db.add(row)

    data = body.model_dump(exclude_unset=True)
    for field in _TEXT_FIELDS:
        if field in data:
            value = str(data.get(field) or "").strip()
            if field == "base_url":
                problem = security.validate_base_url(value)
                if problem:
                    response.status_code = 400
                    return {"success": False, "message": problem}
            if field == "provider":
                value = value.lower()
            setattr(row, field, value)

    if data.get("clear_api_key"):
        row.api_key_enc = None
    api_key = str(data.get("api_key") or "").strip()
    if api_key:
        token = encrypt_secret(api_key)
        if token is None:
            response.status_code = 400
            return {
                "success": False,
                "message": "未配置加密密钥（.env 需设置 CONFIG_ENCRYPTION_KEY 或 APP_SECRET_KEY），拒绝明文保存 API Key",
            }
        row.api_key_enc = token

    row.updated_at = utc_now()
    db.flush()
    return {"success": True}
