"""REST API for the dashboard and the phone. Build step 1: status and telemetry (read only).

Where it sits
-------------
    dashboard ──HTTP──▶ routes ──(asyncio.to_thread)──▶ Store
                               ├──▶ LinkStatus (is the broker connected?)
                               └──▶ Vision.reason (camera and model running, or why not)

Commands ("Clean now", stop) arrive with the mission in build step 4 and go to the mission runner, never
straight to MQTT (docs/backend-blueprint.md, section 1). The token check is the trust boundary for the LAN.
"""
import asyncio
import secrets
import time

from fastapi import APIRouter, Depends, HTTPException, Query, Request


def require_token(request: Request):
    """Reject the call unless it carries "Authorization: Bearer <ASH_API_TOKEN>" (skipped when no token is set)."""
    token = request.app.state.settings.api_token
    if not token:
        return
    sent = request.headers.get("authorization", "")
    if not secrets.compare_digest(sent, f"Bearer {token}"):   # constant time: no guessing by response time
        raise HTTPException(status_code=401, detail="missing or wrong token")


router = APIRouter(prefix="/api", dependencies=[Depends(require_token)])


@router.get("/status")
async def status(request: Request):
    """Broker link, vision (ok, or why not), and every robot with online / state / newest telemetry."""
    app = request.app
    robots = await asyncio.to_thread(app.state.store.robots)
    link = app.state.link
    return {"server_time": time.time(),
            "broker": {"connected": link.connected, "error": link.last_error},
            "vision": {"ok": not app.state.vision.reason, "reason": app.state.vision.reason},
            "robots": robots}


@router.get("/telemetry")
async def telemetry(request: Request, robot: str, since: float = 0.0, limit: int = Query(1000, ge=1, le=10000)):
    """Telemetry rows of one robot newer than since (unix seconds), oldest first: the series for the charts."""
    rows = await asyncio.to_thread(request.app.state.store.telemetry, robot, since, limit)
    return {"robot": robot, "rows": rows}
