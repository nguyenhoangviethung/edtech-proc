from __future__ import annotations

import json

import websockets


async def send_event(ws_url: str, payload: dict) -> None:
    async with websockets.connect(ws_url) as websocket:
        await websocket.send(json.dumps(payload))
