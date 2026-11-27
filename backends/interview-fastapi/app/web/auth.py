"""认证路由：register / login / logout / check_role（契约 §1）。"""

from __future__ import annotations

import os
from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, Cookie, Depends, Request, Response
from pydantic import BaseModel
from sqlalchemy import select

from app import abuse_guard
from app.auth.deps import DbSession, current_session
from app.auth.session_store import SESSION_COOKIE, SESSION_TTL_SECONDS, session_store
from app.db.models import Applicant, User
from app.db.password import hash_password, password_needs_upgrade, verify_password

router = APIRouter(tags=["auth"])


class RegisterBody(BaseModel):
    email: str
    password: str
    confirm_password: str
    role: str = "applicant"
    full_name: str = ""
    gender: str | None = None
    birthdate: str | None = None
    education_level: str | None = None
    work_years: int | str | None = 0
    expected_position: str = ""
    expected_salary: int | str | None = 0


class LoginBody(BaseModel):
    email: str
    password: str
    remember: Any = None


def _fail(response: Response, status: int, message: str) -> dict[str, Any]:
    response.status_code = status
    return {"success": False, "message": message}


def _set_session_cookie(response: Response, token: str, max_age: int | None) -> None:
    secure = os.getenv("COOKIE_SECURE", "").lower() in {"1", "true", "yes"}
    response.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        max_age=max_age,
        path="/",
        httponly=True,
        samesite="lax",
        secure=secure,
    )


def _clear_session_cookie(response: Response) -> None:
    secure = os.getenv("COOKIE_SECURE", "").lower() in {"1", "true", "yes"}
    response.delete_cookie(
        key=SESSION_COOKIE,
        path="/",
        httponly=True,
        samesite="lax",
        secure=secure,
    )


def _as_int(value: Any, default: int = 0) -> int:
    if value is None or value == "":
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


@router.post("/register")
def register(body: RegisterBody, db: DbSession, request: Request, response: Response):
    email = (body.email or "").strip()
    password = body.password or ""
    confirm = body.confirm_password or ""
    role = body.role or "applicant"
    ip = abuse_guard.request_client_ip(request)
    limited = abuse_guard.guard.register_blocked(ip)
    if limited:
        return abuse_guard.limited_body(response, limited)

    if password != confirm:
        return _fail(response, 400, "两次输入的密码不一致")
    if role not in {"applicant", "company"}:
        return _fail(response, 400, "无效的角色")
    if role == "company":
        return _fail(response, 403, "企业端暂未开放，请使用求职者账号登录")
    if not email or not password:
        return _fail(response, 400, "邮箱和密码不能为空")

    exists = db.scalar(select(User).where(User.email == email))
    if exists is not None:
        return _fail(response, 409, "该邮箱已被注册，请使用其他邮箱")

    birthdate_value = (body.birthdate or "").strip()
    birthdate: date | None = None
    if birthdate_value:
        try:
            birthdate = date.fromisoformat(birthdate_value)
        except ValueError:
            return _fail(response, 400, "出生日期格式无效，请使用 YYYY-MM-DD")

    gender = (body.gender or "").strip() or None
    education_level = (body.education_level or "").strip() or None

    user = User(email=email, password=hash_password(password), role="applicant")
    db.add(user)
    db.flush()
    db.add(
        Applicant(
            user_id=user.user_id,
            full_name=body.full_name or "",
            gender=gender,
            birthdate=birthdate,
            education_level=education_level,
            work_years=_as_int(body.work_years, 0),
            expected_position=body.expected_position or "",
            expected_salary=_as_int(body.expected_salary, 0),
        )
    )
    db.flush()
    abuse_guard.guard.register_succeeded(ip)
    response.status_code = 201
    return {"success": True}


@router.post("/login")
def login(body: LoginBody, db: DbSession, request: Request, response: Response):
    email = (body.email or "").strip()
    password = body.password or ""
    ip = abuse_guard.request_client_ip(request)
    # 先判锁定再校验密码：锁定期间连正确密码也拒绝，否则暴力破解可以继续试
    limited = abuse_guard.guard.login_blocked(email, ip)
    if limited:
        return abuse_guard.limited_body(response, limited)
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(user.password, password):
        abuse_guard.guard.login_failed(email, ip)
        return _fail(response, 401, "邮箱或密码错误")
    abuse_guard.guard.login_succeeded(email, ip)
    if user.role != "applicant":
        return _fail(response, 403, "企业端暂未开放，请使用求职者账号登录")

    if password_needs_upgrade(user.password):
        user.password = hash_password(password)
        db.flush()

    applicant = db.scalar(select(Applicant).where(Applicant.user_id == user.user_id))
    full_name = applicant.full_name if applicant else ""
    token = session_store.create(user.user_id, user.role, full_name)

    remember_on = (
        str(body.remember).lower() in {"1", "true", "yes", "on"}
        if body.remember is not None
        else False
    )
    _set_session_cookie(response, token, SESSION_TTL_SECONDS if remember_on else None)
    return {"success": True, "role": "applicant"}


@router.post("/logout")
def logout(
    response: Response,
    ai_session: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
):
    session_store.destroy(ai_session)
    _clear_session_cookie(response)
    return {"success": True}


@router.get("/check_role")
def check_role(
    response: Response,
    session=Depends(current_session),
):
    if session is None:
        response.status_code = 401
        return {"success": False, "message": "用户未登录", "role": None}
    return {"success": True, "role": session.role}
