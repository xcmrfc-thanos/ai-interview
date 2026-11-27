"""Copilot 裸 WebSocket（契约 §6 骨架：鉴权 + ready）。"""

from __future__ import annotations

import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.auth.session_store import SESSION_COOKIE, session_store
from app.observability.metrics import metrics

router = APIRouter(tags=["copilot-ws"])


def _session_from_websocket(websocket: WebSocket):
    token = websocket.cookies.get(SESSION_COOKIE)
    return session_store.get(token)


@router.websocket("/ws/copilot")
async def copilot_ws(websocket: WebSocket):
    session = _session_from_websocket(websocket)
    if session is None or session.role != "applicant":
        # 契约：未登录不升级；Starlette 用 close 表达拒绝
        await websocket.close(code=4401)
        return

    await websocket.accept()
    metrics.copilot_connections += 1
    try:
        await websocket.send_text(json.dumps({"event": "ready"}, ensure_ascii=False))
        while True:
            message = await websocket.receive()
            if message.get("type") == "websocket.disconnect":
                break
            if "text" in message and message["text"] is not None:
                try:
                    payload = json.loads(message["text"])
                except json.JSONDecodeError:
                    await websocket.send_text(
                        json.dumps(
                            {"event": "error", "message": "无效 JSON", "text": "无效 JSON"},
                            ensure_ascii=False,
                        )
                    )
                    continue
                event = payload.get("event")
                if event == "copilot_end":
                    await websocket.send_text(json.dumps({"event": "ending"}, ensure_ascii=False))
                    await websocket.send_text(json.dumps({"event": "ended"}, ensure_ascii=False))
                    break
                if event in {"copilot_start", "copilot_pause", "copilot_resume", "copilot_set_speaker"}:
                    # 完整运行时后续接入；骨架先 ACK 控制意图，避免前端空等
                    await websocket.send_text(
                        json.dumps(
                            {
                                "event": "error",
                                "message": "Copilot 运行时尚未接入（骨架阶段）",
                                "text": "Copilot 运行时尚未接入（骨架阶段）",
                            },
                            ensure_ascii=False,
                        )
                    )
                    continue
                await websocket.send_text(
                    json.dumps(
                        {
                            "event": "error",
                            "message": f"未知控制帧: {event}",
                            "text": f"未知控制帧: {event}",
                        },
                        ensure_ascii=False,
                    )
                )
            # 二进制音频帧：骨架丢弃，待 ASR 接入
    except WebSocketDisconnect:
        pass
    finally:
        metrics.copilot_connections = max(0, metrics.copilot_connections - 1)
