from __future__ import annotations

import uuid

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import ValidationError

from app.core.config import get_settings
from app.schemas.ws import ProctoringEvent

router = APIRouter(prefix="/ws", tags=["websocket"])
settings = get_settings()


@router.websocket("/proctoring/{attempt_id}")
async def proctoring_stream(websocket: WebSocket, attempt_id: uuid.UUID) -> None:
    await websocket.accept()

    try:
        while True:
            payload = await websocket.receive_json()
            try:
                event = ProctoringEvent.model_validate(payload)
            except ValidationError as exc:
                await websocket.send_json(
                    {
                        "status": "invalid_payload",
                        "errors": exc.errors(),
                    }
                )
                continue

            await websocket.send_json(
                {
                    "status": "received",
                    "attempt_id": str(attempt_id),
                    "risk_score": event.risk_score,
                    "is_high_risk": event.risk_score >= settings.risk_score_threshold,
                }
            )
    except WebSocketDisconnect:
        return
