"""/ws: the live event stream for the web app (every events.Hub event, as JSON, newest last).

Where it sits:  Hub ──queue──▶ live() ──WebSocket──▶ web app (Dashboard, Simulation 3D view and panels)

The first message is {"type": "hello", "mission": ..., "sim": ...}, so a page that opens mid-job draws the right
state before the next event. A browser cannot put a header on a WebSocket, so the token comes as ?token=.
"""
import asyncio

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
    # Watch for the close while waiting for events: otherwise a closed tab is only noticed at the next send, and
    # on a quiet server that may be never (a zombie queue, and a Ctrl-C that waits for this handler forever).
    closed = asyncio.create_task(_until_closed(websocket))
    with state.hub.listen() as queue:
        try:
            await websocket.send_json({"type": "hello", "mission": state.runner.snapshot(), "sim": state.settings.sim})
            while not closed.done():
                event = asyncio.create_task(queue.get())
                await asyncio.wait((event, closed), return_when=asyncio.FIRST_COMPLETED)
                if not event.done():
                    event.cancel()
                    break
                await websocket.send_json(event.result())
        except WebSocketDisconnect:
            pass   # the tab closed mid-send; leaving the with block unsubscribes the queue
        finally:
            closed.cancel()


async def _until_closed(websocket):
    """Returns when the browser closes the socket (anything it sends is ignored)."""
    while (await websocket.receive())["type"] != "websocket.disconnect":
        pass
