"""Copilot 会话 REST（契约 §5）。"""

from __future__ import annotations

from fastapi import APIRouter, Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.auth.deps import ApplicantSession, DbSession
from app.db.models import CopilotSession, CopilotTurn, InterviewPlan, PreparationPack, utc_now

router = APIRouter(tags=["copilot"])


class CreateSessionBody(BaseModel):
    plan_id: int


def _turn_dict(turn: CopilotTurn) -> dict:
    return {
        "turn_id": turn.turn_id,
        "turn_number": turn.turn_number,
        "status": turn.status,
        "partial_transcript": turn.partial_transcript,
        "transcript": turn.transcript,
        "speaker": turn.speaker,
        "answer_points": turn.answer_points or [],
        "reference_answer": turn.reference_answer,
        "follow_up": turn.follow_up,
        "knowledge_item_ids": turn.knowledge_item_ids or [],
        "created_at": turn.created_at.isoformat() if turn.created_at else None,
        "completed_at": turn.completed_at.isoformat() if turn.completed_at else None,
    }


def _session_dict(session: CopilotSession, include_turns: bool = False) -> dict:
    value = {
        "session_id": session.session_id,
        "plan_id": session.plan_id,
        "resume_id": session.resume_id,
        "preparation_pack_id": session.preparation_pack_id,
        "status": session.status,
        "last_client_sequence": session.last_client_sequence,
        "current_turn_number": session.current_turn_number,
        "created_at": session.created_at.isoformat() if session.created_at else None,
        "updated_at": session.updated_at.isoformat() if session.updated_at else None,
        "ended_at": session.ended_at.isoformat() if session.ended_at else None,
    }
    if include_turns:
        value["turns"] = [_turn_dict(turn) for turn in session.turns]
    return value


def _owned_plan(db, user_id: int, plan_id: int) -> InterviewPlan | None:
    return db.scalar(
        select(InterviewPlan).where(
            InterviewPlan.plan_id == plan_id,
            InterviewPlan.user_id == user_id,
        )
    )


def _owned_session(db, user_id: int, session_id: int, with_turns: bool = False) -> CopilotSession | None:
    # 只有详情接口需要 turns；pause/resume/end 只改状态列，不必把整场轮次都加载出来
    query = select(CopilotSession).where(
        CopilotSession.session_id == session_id,
        CopilotSession.user_id == user_id,
    )
    if with_turns:
        query = query.options(selectinload(CopilotSession.turns))
    return db.scalar(query)


@router.post("/copilot/sessions")
def create_session(body: CreateSessionBody, session: ApplicantSession, db: DbSession, response: Response):
    plan = _owned_plan(db, session.user_id, body.plan_id)
    if plan is None:
        response.status_code = 404
        return {"success": False, "message": "资源不存在"}
    if plan.status != "active" or not plan.resume_id:
        response.status_code = 409
        return {"success": False, "message": "面试计划未启用或未关联简历"}

    pack = db.scalar(
        select(PreparationPack)
        .where(PreparationPack.plan_id == plan.plan_id)
        .order_by(PreparationPack.version.desc())
    )
    copilot_session = CopilotSession(
        user_id=session.user_id,
        plan_id=plan.plan_id,
        resume_id=plan.resume_id,
        preparation_pack_id=pack.pack_id if pack else None,
        status="created",
    )
    plan.last_used_at = utc_now()
    db.add(copilot_session)
    db.flush()
    payload = {"success": True, "session": _session_dict(copilot_session)}
    if not pack or pack.status != "confirmed" or plan.preparation_status == "outdated":
        payload["warning"] = {
            "code": "PREPARATION_OUTDATED",
            "message": "准备包尚未确认或已过期，可以继续启动，但回答上下文可能不完整。",
        }
    response.status_code = 201
    return payload


@router.get("/copilot/sessions/{session_id}")
def get_session(session_id: int, session: ApplicantSession, db: DbSession, response: Response):
    copilot_session = _owned_session(db, session.user_id, session_id, with_turns=True)
    if copilot_session is None:
        response.status_code = 404
        return {"success": False, "message": "资源不存在"}
    return {"success": True, "session": _session_dict(copilot_session, include_turns=True)}


@router.post("/copilot/sessions/{session_id}/pause")
def pause_session(session_id: int, session: ApplicantSession, db: DbSession, response: Response):
    copilot_session = _owned_session(db, session.user_id, session_id)
    if copilot_session is None:
        response.status_code = 404
        return {"success": False, "message": "资源不存在"}
    if copilot_session.status != "ended":
        copilot_session.status = "paused"
        copilot_session.updated_at = utc_now()
        db.flush()
    return {"success": True, "session": _session_dict(copilot_session)}


@router.post("/copilot/sessions/{session_id}/resume")
def resume_session(session_id: int, session: ApplicantSession, db: DbSession, response: Response):
    copilot_session = _owned_session(db, session.user_id, session_id)
    if copilot_session is None:
        response.status_code = 404
        return {"success": False, "message": "资源不存在"}
    if copilot_session.status == "ended":
        response.status_code = 409
        return {"success": False, "message": "已结束的会话不能继续"}
    copilot_session.status = "running"
    copilot_session.updated_at = utc_now()
    db.flush()
    return {"success": True, "session": _session_dict(copilot_session)}


@router.post("/copilot/sessions/{session_id}/end")
def end_session(session_id: int, session: ApplicantSession, db: DbSession, response: Response):
    copilot_session = _owned_session(db, session.user_id, session_id)
    if copilot_session is None:
        response.status_code = 404
        return {"success": False, "message": "资源不存在"}
    if copilot_session.status != "ended":
        copilot_session.status = "ended"
        copilot_session.ended_at = utc_now()
        copilot_session.updated_at = utc_now()
        db.flush()
    return {"success": True, "session": _session_dict(copilot_session)}
