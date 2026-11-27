"""FastAPI 入口（对标 InterviewServerApplication）。"""

from __future__ import annotations

import os

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.auth.deps import ApplicantSession, DbSession
from app.config import load_settings
from app.db.engine import init_engine
from app.web import build_api_router
from app.web.copilot_ws import router as copilot_ws_router
from app.security import secret_key_problem
from app.web.resumes import serve_upload


def create_app(database_url: str | None = None) -> FastAPI:
    settings = load_settings()
    problem = secret_key_problem(settings.app_secret_key)
    if problem:
        # 占位 / 过短的密钥等于公开：可解密库里加密保存的 LLM API Key
        raise RuntimeError(f"拒绝启动：{problem}")
    init_engine(database_url)

    app = FastAPI(
        title="interview-fastapi",
        description="与 backends/interview-server（Feat）平行的 FastAPI 实现",
        version="0.1.0",
    )
    app.state.settings = settings

    cors_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]
    if cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=cors_origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    @app.exception_handler(RequestValidationError)
    async def validation_handler(_: Request, exc: RequestValidationError):
        msg = "参数缺失或非法"
        if exc.errors():
            loc = exc.errors()[0].get("loc", ())
            if loc:
                msg = f"参数非法: {'.'.join(str(x) for x in loc if x != 'body')}"
        return JSONResponse(status_code=400, content={"success": False, "message": msg})

    @app.exception_handler(HTTPException)
    async def http_exception_handler(_: Request, exc: HTTPException):
        detail = exc.detail
        if isinstance(detail, dict) and "success" in detail:
            return JSONResponse(status_code=exc.status_code, content=detail)
        message = detail if isinstance(detail, str) else "请求失败"
        return JSONResponse(
            status_code=exc.status_code,
            content={"success": False, "message": message},
        )

    app.include_router(build_api_router())
    app.include_router(copilot_ws_router)

    @app.get("/uploads/{filename}")
    def uploads(filename: str, session: ApplicantSession, db: DbSession):
        return serve_upload(session, db, filename)

    return app


app = create_app()
