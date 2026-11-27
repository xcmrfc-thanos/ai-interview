"""健康 / 就绪 / 指标（契约 §7 观测）。"""

from __future__ import annotations

from fastapi import APIRouter, Response

from app.db.engine import ping_db
from app.observability.metrics import metrics

router = APIRouter(tags=["ready"])


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready")
def ready(response: Response) -> dict:
    db_ok = ping_db()
    # ASR 后续接入；骨架阶段标记为未就绪但不阻塞纯 API 开发
    payload = {
        "ready": db_ok,
        "db": db_ok,
        "asr": False,
        "asr_provider": "none",
    }
    if not db_ok:
        response.status_code = 503
    return payload


@router.get("/metrics")
def metrics_endpoint() -> dict:
    return metrics.snapshot()
