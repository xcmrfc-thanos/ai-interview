"""简历 AI 分析后台任务（无 LLM Key 时本地完成桩）。"""

from __future__ import annotations

import logging
import os
import threading

from sqlalchemy import select

from app.db.engine import get_session_factory
from app.db.models import Resume

logger = logging.getLogger(__name__)


def _parsed_payload(resume: Resume) -> dict:
    value = resume.parsed_data
    if isinstance(value, dict):
        return dict(value)
    return {}


def run_resume_analysis(resume_id: int) -> None:
    factory = get_session_factory()
    db = factory()
    try:
        resume = db.get(Resume, resume_id)
        if resume is None:
            return
        payload = _parsed_payload(resume)
        payload.update({"analysis_status": "analyzing", "analysis_error": ""})
        resume.parsed_data = payload
        db.commit()

        if not os.getenv("LLM_API_KEY", "").strip():
            # 骨架：无 Key 时以本地关键词结果直接完成，避免前端轮询卡死
            payload.update(
                {
                    "status": "ready",
                    "analysis_status": "completed",
                    "ai_analysis": {
                        "summary": "本地提取完成（未配置 LLM_API_KEY，跳过模型分析）",
                        "keywords": payload.get("keywords", []),
                    },
                }
            )
        else:
            # LLM 调用后续接入；当前同样先完成本地结果，避免阻塞主路径
            payload.update(
                {
                    "status": "ready",
                    "analysis_status": "completed",
                    "ai_analysis": {
                        "summary": "本地提取完成（模型深度分析待接入）",
                        "keywords": payload.get("keywords", []),
                    },
                }
            )
        resume.parsed_data = payload
        db.commit()
    except Exception as error:  # noqa: BLE001
        logger.exception("resume analysis failed: %s", resume_id)
        try:
            resume = db.get(Resume, resume_id)
            if resume is not None:
                payload = _parsed_payload(resume)
                payload.update({"analysis_status": "failed", "analysis_error": str(error)})
                resume.parsed_data = payload
                db.commit()
        except Exception:  # noqa: BLE001
            db.rollback()
    finally:
        db.close()


def start_resume_analysis(resume_id: int) -> None:
    threading.Thread(target=run_resume_analysis, args=(resume_id,), daemon=True).start()
