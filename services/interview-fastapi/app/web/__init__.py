"""HTTP 路由层（对标 interview-server/.../web）。"""

from fastapi import APIRouter

from app.web.auth import router as auth_router
from app.web.copilot import router as copilot_router
from app.web.knowledge import router as knowledge_router
from app.web.plans import router as plans_router
from app.web.ready import router as ready_router
from app.web.resumes import router as resumes_router
from app.web.settings import router as settings_router
from app.web.users import router as users_router


def build_api_router() -> APIRouter:
    api = APIRouter(prefix="/api")
    api.include_router(ready_router)
    api.include_router(auth_router)
    api.include_router(users_router)
    api.include_router(settings_router)
    api.include_router(knowledge_router)
    api.include_router(plans_router)
    api.include_router(resumes_router)
    api.include_router(copilot_router)
    return api
