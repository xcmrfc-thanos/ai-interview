"""个人资料与声纹（契约 §2）。"""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, File, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
from sqlalchemy import select

from app.auth.deps import ApplicantSession, DbSession
from app.config import load_settings
from app.db.models import Applicant, User, VoiceProfile, utc_now
from app.db.password import hash_password

router = APIRouter(tags=["users"])
AUDIO_EXTENSIONS = {".m4a", ".mp3", ".mp4", ".ogg", ".wav", ".webm"}
MAX_VOICE_BYTES = 10 * 1024 * 1024


class UpdateUserBody(BaseModel):
    full_name: str | None = None
    email: str | None = None
    phone: str | None = None
    expected_position: str | None = None
    expected_salary: int | str | None = None
    work_years: int | str | None = None
    password: str | None = None


def _user_payload(user: User, applicant: Applicant) -> dict:
    return {
        "full_name": applicant.full_name,
        "email": user.email,
        "phone": applicant.phone,
        "expected_position": applicant.expected_position,
        "expected_salary": applicant.expected_salary,
        "work_years": applicant.work_years,
    }


def _voice_dir() -> Path:
    settings = load_settings()
    upload = Path(settings.database_path).parent.parent / "uploads"
    # 优先环境 UPLOAD_DIR
    import os

    directory = Path(os.getenv("UPLOAD_DIR", str(upload))) / "voice_profiles"
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def _voice_payload(profile: VoiceProfile | None) -> dict:
    if profile is None:
        return {"available": False, "audio_url": None, "original_filename": None, "updated_at": None}
    return {
        "available": True,
        "audio_url": "/api/users/voice-profile/audio",
        "original_filename": profile.original_filename,
        "updated_at": profile.updated_at.isoformat() if profile.updated_at else None,
    }


def _load_user(db, user_id: int):
    user = db.get(User, user_id)
    applicant = db.scalar(select(Applicant).where(Applicant.user_id == user_id))
    return user, applicant


@router.get("/users")
def get_user(session: ApplicantSession, db: DbSession, response: Response):
    user, applicant = _load_user(db, session.user_id)
    if user is None or applicant is None:
        response.status_code = 404
        return {"success": False, "message": "用户不存在"}
    return {"success": True, "user": _user_payload(user, applicant)}


@router.post("/users/update")
def update_user(body: UpdateUserBody, session: ApplicantSession, db: DbSession, response: Response):
    user, applicant = _load_user(db, session.user_id)
    if user is None or applicant is None:
        response.status_code = 404
        return {"success": False, "message": "用户不存在"}

    if body.full_name is not None:
        applicant.full_name = body.full_name
    if body.email is not None:
        user.email = body.email
    if body.phone is not None:
        applicant.phone = body.phone
    if body.expected_position is not None:
        applicant.expected_position = body.expected_position
    if body.expected_salary is not None and body.expected_salary != "":
        try:
            applicant.expected_salary = int(body.expected_salary)
        except (TypeError, ValueError):
            pass
    if body.work_years is not None and body.work_years != "":
        try:
            applicant.work_years = int(body.work_years)
        except (TypeError, ValueError):
            pass
    if body.password:
        user.password = hash_password(body.password)
    db.flush()
    return {"success": True, "user": _user_payload(user, applicant)}


@router.get("/users/voice-profile")
def get_voice_profile(session: ApplicantSession, db: DbSession):
    profile = db.scalar(select(VoiceProfile).where(VoiceProfile.user_id == session.user_id))
    return {"success": True, "voice_profile": _voice_payload(profile)}


@router.get("/users/voice-profile/audio")
def voice_audio(session: ApplicantSession, db: DbSession):
    profile = db.scalar(select(VoiceProfile).where(VoiceProfile.user_id == session.user_id))
    if profile is None:
        return JSONResponse(
            status_code=404,
            content={"success": False, "message": "尚未录入语音"},
        )
    path = _voice_dir() / profile.storage_name
    if not path.is_file():
        return JSONResponse(
            status_code=404,
            content={"success": False, "message": "尚未录入语音"},
        )
    return FileResponse(path, media_type=profile.mime_type)


@router.post("/users/voice-profile")
def save_voice_profile(
    session: ApplicantSession,
    db: DbSession,
    response: Response,
    audio: UploadFile = File(...),
):
    filename = audio.filename or ""
    suffix = Path(filename).suffix.lower()
    if suffix not in AUDIO_EXTENSIONS:
        response.status_code = 400
        return {"success": False, "message": "不支持的音频格式"}
    data = audio.file.read(MAX_VOICE_BYTES + 1)
    if not data or len(data) > MAX_VOICE_BYTES:
        response.status_code = 400
        return {"success": False, "message": "音频为空或超过 10MB"}

    storage_name = f"{session.user_id}_{uuid4().hex}{suffix}"
    target = _voice_dir() / storage_name
    target.write_bytes(data)

    profile = db.scalar(select(VoiceProfile).where(VoiceProfile.user_id == session.user_id))
    if profile is None:
        profile = VoiceProfile(
            user_id=session.user_id,
            storage_name=storage_name,
            original_filename=Path(filename).name,
            mime_type=audio.content_type or "application/octet-stream",
        )
        db.add(profile)
    else:
        old = _voice_dir() / profile.storage_name
        if old.is_file():
            old.unlink(missing_ok=True)
        profile.storage_name = storage_name
        profile.original_filename = Path(filename).name
        profile.mime_type = audio.content_type or "application/octet-stream"
        profile.updated_at = utc_now()
    db.flush()
    response.status_code = 201
    return {"success": True, "voice_profile": _voice_payload(profile)}


@router.delete("/users/voice-profile")
def delete_voice_profile(session: ApplicantSession, db: DbSession):
    profile = db.scalar(select(VoiceProfile).where(VoiceProfile.user_id == session.user_id))
    if profile is not None:
        path = _voice_dir() / profile.storage_name
        if path.is_file():
            path.unlink(missing_ok=True)
        db.delete(profile)
        db.flush()
    return {"success": True, "voice_profile": {"available": False}}
