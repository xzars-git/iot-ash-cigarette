"""/ws: the live event stream for the web app (every events.Hub event, as JSON, newest last).

Where it sits:  Hub ──queue──▶ live() ──WebSocket──▶ web app (Dashboard, Simulation 3D view and panels)

The first message is {"type": "hello", "mission": ..., "sim": ...}, so a page that opens mid-job draws the right
state before the next event. A browser cannot put a header on a WebSocket, so the token comes as ?token=.
"""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from .routes import token_ok

router = APIRouter()


@router.websocket("/ws")
async def live(websocket: WebSocket, token: str = ""):
    state = websocket.app.state
    if not token_ok(websocket.app, f"Bearer {token}" if token else ""):
        await websocket.close(code=1008)   # policy violation: missing or wrong token
        return
    await websocket.accept()
    with state.hub.listen() as queue:
        try:
            await websocket.send_json({"type": "hello", "mission": state.runner.snapshot(), "sim": state.settings.sim})
            while True:
                await websocket.send_json(await queue.get())
        except WebSocketDisconnect:
            pass   # the tab closed; leaving the with block unsubscribes the queue
