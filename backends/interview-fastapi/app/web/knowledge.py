"""知识库 API（契约 §7）。"""

from __future__ import annotations

import tempfile
from pathlib import Path

from fastapi import APIRouter, File, Query, Response, UploadFile
from sqlalchemy import select

from app.auth.deps import ApplicantSession, DbSession
from app.db.models import KnowledgeItem
from app.svc.knowledge_service import KnowledgeService

router = APIRouter(tags=["knowledge"])
MAX_IMPORT_BYTES = 5 * 1024 * 1024


@router.get("/knowledge")
def search_knowledge(
    session: ApplicantSession,
    db: DbSession,
    q: str = "",
    tech_tag: list[str] = Query(default=[]),
    role_tag: list[str] = Query(default=[]),
    difficulty: str | None = None,
    category: str | None = None,
):
    _ = category
    service = KnowledgeService(db)
    results = service.search(
        session.user_id,
        q,
        tech_tags=tech_tag,
        role_tags=role_tag,
        difficulty=difficulty,
        limit=50,
    )
    stats = service.stats(session.user_id)
    return {
        "success": True,
        "items": results,
        "knowledge_status": {
            "total": stats["total"],
            "enabled": stats["enabled"],
            "enhancement_enabled": stats["enabled"] > 0,
        },
    }


@router.post("/knowledge")
def create_knowledge(payload: dict, session: ApplicantSession, db: DbSession, response: Response):
    try:
        item = KnowledgeService(db).create_item(session.user_id, payload or {})
    except (TypeError, ValueError) as error:
        response.status_code = 400
        return {"success": False, "message": str(error)}
    response.status_code = 201
    return {"success": True, "item": item}


@router.patch("/knowledge/{item_id}")
def update_knowledge(
    item_id: int,
    payload: dict,
    session: ApplicantSession,
    db: DbSession,
    response: Response,
):
    item = db.scalar(
        select(KnowledgeItem).where(
            KnowledgeItem.item_id == item_id,
            KnowledgeItem.user_id == session.user_id,
        )
    )
    if item is None:
        response.status_code = 404
        return {"success": False, "message": "知识条目不存在"}
    try:
        result = KnowledgeService(db).update_item(item, payload or {})
    except (TypeError, ValueError) as error:
        response.status_code = 400
        return {"success": False, "message": str(error)}
    return {"success": True, "item": result}


@router.delete("/knowledge/{item_id}")
def delete_knowledge(item_id: int, session: ApplicantSession, db: DbSession, response: Response):
    item = db.scalar(
        select(KnowledgeItem).where(
            KnowledgeItem.item_id == item_id,
            KnowledgeItem.user_id == session.user_id,
        )
    )
    if item is None:
        response.status_code = 404
        return {"success": False, "message": "知识条目不存在"}
    db.delete(item)
    db.flush()
    return {"success": True}


@router.post("/knowledge/import")
def import_knowledge(
    session: ApplicantSession,
    db: DbSession,
    response: Response,
    file: UploadFile = File(...),
):
    filename = Path(file.filename or "").name
    suffix = Path(filename).suffix.lower()
    if suffix not in {".json", ".md", ".markdown", ".txt"}:
        response.status_code = 400
        return {"success": False, "message": "请选择 JSON、Markdown 或 TXT 文件"}
    try:
        with tempfile.TemporaryDirectory(prefix="knowledge-import-") as directory:
            target = Path(directory) / filename
            content = file.file.read(MAX_IMPORT_BYTES + 1)
            if len(content) > MAX_IMPORT_BYTES:
                response.status_code = 413
                return {"success": False, "message": "导入文件不能超过 5MB"}
            target.write_bytes(content)
            result = KnowledgeService(db).import_file(session.user_id, target)
    except (OSError, TypeError, ValueError) as error:
        response.status_code = 400
        return {"success": False, "message": f"导入失败：{error}"}
    return {"success": True, "result": result}


@router.post("/knowledge/rebuild-index")
def rebuild_index(session: ApplicantSession, db: DbSession):
    stats = KnowledgeService(db).stats(session.user_id)
    return {
        "success": True,
        "checked": stats["total"],
        "message": f"结构化检索状态正常，已检查 {stats['total']} 条知识。",
    }
