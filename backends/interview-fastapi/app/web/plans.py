"""面试计划 API（契约 §4，准备包 LLM 生成后续接入）。"""

from __future__ import annotations

from fastapi import APIRouter, Response
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.auth.deps import ApplicantSession, DbSession
from app.db.models import InterviewPlan, utc_now

router = APIRouter(tags=["interview-plans"])
REQUIRED_FIELDS = ("company_name", "position_name", "job_description")


class PlanCreateBody(BaseModel):
    company_name: str
    position_name: str
    job_description: str
    resume_id: int | None = None
    extra_requirements: str | None = None
    level: str | None = None
    tech_tags: list[str] = Field(default_factory=list)


class PlanPatchBody(BaseModel):
    company_name: str | None = None
    position_name: str | None = None
    job_description: str | None = None
    resume_id: int | None = None
    extra_requirements: str | None = None
    level: str | None = None
    tech_tags: list[str] | None = None


def _plan_dict(plan: InterviewPlan) -> dict:
    return {
        "plan_id": plan.plan_id,
        "user_id": plan.user_id,
        "resume_id": plan.resume_id,
        "company_name": plan.company_name,
        "position_name": plan.position_name,
        "job_description": plan.job_description,
        "extra_requirements": plan.extra_requirements,
        "level": plan.level,
        "tech_tags": plan.tech_tags or [],
        "status": plan.status,
        "preparation_status": plan.preparation_status,
        "created_at": plan.created_at.isoformat() if plan.created_at else None,
        "updated_at": plan.updated_at.isoformat() if plan.updated_at else None,
        "packs": [],
    }


def _owned_plan(db, user_id: int, plan_id: int) -> InterviewPlan | None:
    return db.scalar(
        select(InterviewPlan).where(
            InterviewPlan.plan_id == plan_id,
            InterviewPlan.user_id == user_id,
        )
    )


@router.get("/interview-plans")
def list_plans(session: ApplicantSession, db: DbSession):
    plans = db.scalars(
        select(InterviewPlan)
        .where(InterviewPlan.user_id == session.user_id)
        .order_by(InterviewPlan.updated_at.desc())
    ).all()
    return {"success": True, "plans": [_plan_dict(plan) for plan in plans]}


@router.post("/interview-plans")
def create_plan(body: PlanCreateBody, session: ApplicantSession, db: DbSession, response: Response):
    data = body.model_dump()
    missing = [field for field in REQUIRED_FIELDS if not data.get(field)]
    if missing:
        response.status_code = 400
        return {"success": False, "message": f"缺少字段: {', '.join(missing)}"}

    plan = InterviewPlan(
        user_id=session.user_id,
        company_name=body.company_name,
        position_name=body.position_name,
        job_description=body.job_description,
        resume_id=body.resume_id,
        extra_requirements=body.extra_requirements,
        level=body.level,
        tech_tags=body.tech_tags or [],
        preparation_status="pending" if not body.resume_id else "pending",
    )
    db.add(plan)
    db.flush()
    next_action = "attach_resume" if not body.resume_id else "poll_preparation"
    # 准备包 LLM 未接入：有简历时仍返回 attach/poll 语义占位
    if body.resume_id:
        plan.preparation_status = "pending"
        next_action = "retry_preparation"
    response.status_code = 201
    return {
        "success": True,
        "plan": _plan_dict(plan),
        "preparation": None,
        "next_action": next_action,
    }


@router.get("/interview-plans/{plan_id}")
def get_plan(plan_id: int, session: ApplicantSession, db: DbSession, response: Response):
    plan = _owned_plan(db, session.user_id, plan_id)
    if plan is None:
        response.status_code = 404
        return {"success": False, "message": "计划不存在"}
    return {"success": True, "plan": _plan_dict(plan)}


@router.patch("/interview-plans/{plan_id}")
def patch_plan(
    plan_id: int,
    body: PlanPatchBody,
    session: ApplicantSession,
    db: DbSession,
    response: Response,
):
    plan = _owned_plan(db, session.user_id, plan_id)
    if plan is None:
        response.status_code = 404
        return {"success": False, "message": "计划不存在"}
    data = body.model_dump(exclude_unset=True)
    source_changed = False
    for key, value in data.items():
        if getattr(plan, key) != value:
            source_changed = True
        setattr(plan, key, value)
    if source_changed:
        plan.preparation_status = "outdated"
    plan.updated_at = utc_now()
    db.flush()
    return {"success": True, "plan": _plan_dict(plan)}


@router.delete("/interview-plans/{plan_id}")
def delete_plan(plan_id: int, session: ApplicantSession, db: DbSession, response: Response):
    plan = _owned_plan(db, session.user_id, plan_id)
    if plan is None:
        response.status_code = 404
        return {"success": False, "message": "计划不存在"}
    plan.status = "archived"
    plan.updated_at = utc_now()
    db.flush()
    return {"success": True, "plan": _plan_dict(plan)}
