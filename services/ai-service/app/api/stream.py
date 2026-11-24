"""WS /ai/tasks/{task_id}/stream?token=... : replay everything stored, then push what is recorded next (REQ-AI-14).

New messages are found by polling the recorder's collection, so a message can never be missed between replay and live.
"""
from __future__ import annotations

import asyncio
import time

from api_contract import ApiError
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from ..domain.security import decode_token
from ..domain.stream import replay, state_change, wire

router = APIRouter(tags=["ai"])


@router.websocket("/ai/tasks/{task_id}/stream")
async def stream(websocket: WebSocket, task_id: str, token: str = ""):
    state, settings = websocket.app.state, websocket.app.state.settings
    await websocket.accept()  # accepted first: a refusal before accept would reach a browser as a bare 1006
    try:
        caller = decode_token(settings, token)
        if caller.role != "guest":
            raise ApiError.forbidden("guests only")
    except ApiError:
        return await websocket.close(code=4401)
    try:
        task = await asyncio.to_thread(state.tasks.get, task_id)
        if task is None or task["guest_id"] != caller.sub:  # another guest's task looks the same as an unknown one
            return await websocket.close(code=4404)
        rows = await asyncio.to_thread(state.tasks.messages, task_id)
        for item in replay(task, rows):
            await websocket.send_json(item)
        last_seq = max((r["seq"] or 0 for r in rows), default=0)
        seen_states, last_ping = len(task["state_history"]), time.monotonic()
        while True:
            try:  # also how a client disconnect is noticed
                await asyncio.wait_for(websocket.receive_text(), timeout=settings.ws_poll_seconds)
            except TimeoutError:
                pass
            task = await asyncio.to_thread(state.tasks.get, task_id)
            for r in await asyncio.to_thread(state.tasks.messages_after, task_id, last_seq):
                await websocket.send_json(wire(r) | {"replay": False})
                last_seq = max(last_seq, r["seq"] or 0)
            for entry in task["state_history"][seen_states:]:
                await websocket.send_json(state_change(entry) | {"replay": False})
            seen_states = len(task["state_history"])
            if time.monotonic() - last_ping >= settings.ws_ping_seconds:
                await websocket.send_json({"type": "ping"})
                last_ping = time.monotonic()
    except WebSocketDisconnect:
        return
    except Exception:  # the store failed: tell the client, then close, so it reconnects and replays
        await websocket.send_json({"type": "error", "message": "stream interrupted"})
        await websocket.close(code=1011)
