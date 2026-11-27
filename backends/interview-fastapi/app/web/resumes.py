"""简历 API（契约 §3）。"""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

MAX_RESUME_BYTES = 10 * 1024 * 1024

from fastapi import APIRouter, BackgroundTasks, File, Form, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import select
from werkzeug.utils import secure_filename

from app.auth.deps import ApplicantSession, DbSession
from app.config import load_settings
from app.db.models import Applicant, Resume
from app.svc.resume_analyzer import run_resume_analysis
from app.svc.resume_extraction import extract_resume_document

router = APIRouter(tags=["resumes"])
ALLOWED_EXTENSIONS = {".docx", ".doc", ".txt", ".pdf"}


def _payload(resume: Resume) -> dict:
    value = resume.parsed_data
    return dict(value) if isinstance(value, dict) else {}


def _applicant(db, user_id: int) -> Applicant | None:
    return db.scalar(select(Applicant).where(Applicant.user_id == user_id))


def _owned_resume(db, user_id: int, resume_id: int) -> Resume | None:
    applicant = _applicant(db, user_id)
    if applicant is None:
        return None
    return db.scalar(
        select(Resume).where(
            Resume.resume_id == resume_id,
            Resume.applicant_id == applicant.applicant_id,
        )
    )


def _list_item(resume: Resume) -> dict:
    payload = _payload(resume)
    return {
        "id": resume.resume_id,
        "resume_id": resume.resume_id,
        "filename": resume.filename,
        "upload_date": resume.upload_date.isoformat() if resume.upload_date else None,
        "file_url": resume.file_url,
        "status": payload.get("status", "uploaded"),
        "analysis_status": payload.get("analysis_status", "pending"),
        "analysis_error": payload.get("analysis_error", ""),
        "keywords": payload.get("keywords", []),
    }


@router.post("/resumes")
def upload_resume(
    session: ApplicantSession,
    db: DbSession,
    response: Response,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    storage_name: str = Form(...),
):
    if not file.filename:
        response.status_code = 400
        return {"success": False, "message": "没有文件部分"}
    if not (storage_name or "").strip():
        response.status_code = 400
        return {"success": False, "message": "没有提供文件名"}

    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        response.status_code = 400
        return {"success": False, "message": "仅支持 PDF 或 DOCX 文件"}

    safe_stem = secure_filename(storage_name.strip())
    if not safe_stem:
        response.status_code = 400
        return {"success": False, "message": "仅支持 PDF 或 DOCX 文件"}
    safe_name = f"{safe_stem}{ext}"

    applicant = _applicant(db, session.user_id)
    if applicant is None:
        response.status_code = 404
        return {"success": False, "message": "申请人资料不存在"}

    upload_dir = load_settings().upload_dir
    # 磁盘文件名带申请人 id + 随机串：上传目录全员共用，只用用户填的名字会被同名上传覆盖
    target = upload_dir / f"{applicant.applicant_id}-{uuid4().hex[:8]}-{safe_name}"
    content = file.file.read(MAX_RESUME_BYTES + 1)
    if len(content) > MAX_RESUME_BYTES:
        response.status_code = 413
        return {"success": False, "message": "简历文件不能超过 10MB"}
    if not content:
        response.status_code = 500
        return {"success": False, "message": "文件保存失败"}
    target.write_bytes(content)

    extraction = extract_resume_document(target)
    extraction["format_hint"] = ext.lstrip(".")
    resume = Resume(
        applicant_id=applicant.applicant_id,
        file_url=str(target.resolve()),
        filename=safe_name,
        parsed_data=extraction,
    )
    db.add(resume)
    db.flush()
    resume_id = resume.resume_id
    # 等请求 commit 后再跑，避免后台读不到刚插入的行
    background_tasks.add_task(run_resume_analysis, resume_id)
    response.status_code = 201
    return {
        "success": True,
        "message": "文件已上传，本地关键词已提取，AI 分析在后台进行",
        "file_url": resume.file_url,
        "resume_id": resume_id,
        "resume_data": extraction,
        "status": extraction.get("status", "uploaded"),
        "analysis_status": "pending",
    }


@router.get("/resumes")
def list_resumes(session: ApplicantSession, db: DbSession):
    applicant = _applicant(db, session.user_id)
    if applicant is None:
        return {"success": True, "resumes": []}
    resumes = db.scalars(
        select(Resume).where(Resume.applicant_id == applicant.applicant_id)
    ).all()
    return {"success": True, "resumes": [_list_item(item) for item in resumes]}


@router.get("/resumes/{resume_id}/status")
def resume_status(resume_id: int, session: ApplicantSession, db: DbSession, response: Response):
    resume = _owned_resume(db, session.user_id, resume_id)
    if resume is None:
        response.status_code = 404
        return {"success": False, "message": "简历不存在"}
    payload = _payload(resume)
    return {
        "success": True,
        "resume_id": resume.resume_id,
        "status": payload.get("status", "uploaded"),
        "analysis_status": payload.get("analysis_status", "pending"),
        "analysis_error": payload.get("analysis_error", ""),
        "keywords": payload.get("keywords", []),
    }


def serve_upload(session: ApplicantSession, db: DbSession, filename: str):
    if not filename or ".." in filename or "/" in filename or "\\" in filename:
        return JSONResponse(status_code=404, content={"success": False, "message": "简历不存在"})
    applicant = _applicant(db, session.user_id)
    if applicant is None:
        return JSONResponse(status_code=404, content={"success": False, "message": "简历不存在"})
    # 按磁盘文件名（file_url 的文件名）匹配本人的简历；兼容旧数据按显示名匹配
    resumes = db.scalars(select(Resume).where(Resume.applicant_id == applicant.applicant_id)).all()
    resume = next((r for r in resumes if Path(r.file_url or "").name == filename), None) or next(
        (r for r in resumes if r.filename == filename), None
    )
    if resume is None:
        return JSONResponse(status_code=404, content={"success": False, "message": "简历不存在"})
    path = Path(resume.file_url)
    if not path.is_file():
        path = load_settings().upload_dir / Path(resume.file_url or filename).name
    if not path.is_file():
        return JSONResponse(status_code=404, content={"success": False, "message": "简历不存在"})
    return FileResponse(path)
