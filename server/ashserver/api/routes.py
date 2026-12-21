"""REST API for the web app and the phone: status, telemetry, jobs, alerts, and the two commands.

Where it sits
-------------
    web app ──HTTP──▶ routes ──(asyncio.to_thread)──▶ Store
                             ├──▶ Link (is the broker connected?), Vision.reason (camera and model, or why not)
                             └──▶ Runner.clean_now / stop: commands go to the mission, never straight to MQTT
                                  (docs/backend-blueprint.md, section 1), so its safety rules always apply

The token check is the trust boundary for the LAN.
"""
import asyncio
import base64
import secrets
import time
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response

from ..clips import MAX_CLIP_BYTES, ClipError, check_clip
from ..store.insights import build_insights
from ..vision.photo import MAX_BYTES, PhotoError


def token_ok(app, sent):
    """True when no token is set (dev only) or `sent` is "Bearer <ASH_API_TOKEN>". Constant time: no guessing
    the token by response time. Also used by /ws, where the browser cannot set headers."""
    token = app.state.settings.api_token
    return not token or secrets.compare_digest(sent or "", f"Bearer {token}")


def require_token(request: Request):
    """Reject the call unless it carries "Authorization: Bearer <ASH_API_TOKEN>"."""
    if not token_ok(request.app, request.headers.get("authorization")):
        raise HTTPException(status_code=401, detail="missing or wrong token")


router = APIRouter(prefix="/api", dependencies=[Depends(require_token)])


@router.get("/status")
async def status(request: Request):
    """Broker link, vision (ok, or why not), the mission, the patrol (null when off) and every robot with online / state /
    newest telemetry."""
    state = request.app.state
    robots = await asyncio.to_thread(state.store.robots)
    return {"server_time": time.time(),
            "broker": {"connected": state.link.connected, "error": state.link.last_error},
            "vision": {"ok": not state.vision.reason, "reason": state.vision.reason},
            "mission": state.runner.snapshot(),
            "sim": state.settings.sim,
            "patrol": state.patrol.info(),
            "robots": robots}


@router.get("/telemetry")
async def telemetry(request: Request, robot: str, since: float = 0.0, limit: int = Query(1000, ge=1, le=10000)):
    """Telemetry rows of one robot newer than since (unix seconds), oldest first: the series for the charts."""
    rows = await asyncio.to_thread(request.app.state.store.telemetry, robot, since, limit)
    return {"robot": robot, "rows": rows}


@router.get("/jobs")
async def jobs(request: Request, limit: int = Query(20, ge=1, le=500)):
    """The newest cleaning jobs first."""
    return {"jobs": await asyncio.to_thread(request.app.state.store.jobs, limit)}


@router.get("/insights")
async def insights(request: Request, source: Literal["all", "real", "sim"] = "all", days: int = Query(30, ge=1, le=365),
                   tz: int = Query(0, ge=-43200, le=50400)):
    """The history as numbers for the Insights page: job results, ash cleaned, speed, a per-day series, why jobs failed,
    battery per job, and the air by hour of day. `source` picks the real robot, the simulated one or both; `tz` is the
    viewer's offset from UTC in seconds (the browser's), so days and hours match their clock."""
    return await asyncio.to_thread(build_insights, request.app.state.store, source, days, tz, time.time())


@router.get("/alerts")
async def alerts(request: Request, limit: int = Query(20, ge=1, le=500)):
    """The newest alerts first."""
    return {"alerts": await asyncio.to_thread(request.app.state.store.alerts, limit)}


@router.post("/clips", status_code=201)
async def add_clip(request: Request, node: str = Query(pattern=r"^[a-z0-9-]{1,32}$"), fps: float = Query(gt=0, le=60),
                   trigger_frame: int = Query(ge=0), gas: int | None = None):
    """A sensor node's clip: a few seconds of camera frames around a gas alarm (wire format: ashserver/clips.py). `node` is its id,
    `fps` the frame rate, `trigger_frame` the frame where the alarm went off, `gas` the sensor reading. → {"id"}. 400 for a
    body that is not a clip, 413 over the size cap. It also raises an alert, so the owner sees it on Records."""
    body = await read_capped(request, MAX_CLIP_BYTES, what="clip")
    try:
        frames = check_clip(body)
    except ClipError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    if trigger_frame >= frames:
        raise HTTPException(status_code=400, detail=f"trigger_frame {trigger_frame} is past the last of {frames} frames")
    state, now = request.app.state, time.time()
    clip_id = await asyncio.to_thread(state.store.add_clip, node, now, fps, frames, trigger_frame, gas, body)
    reading = f" (reading {gas})" if gas is not None else ""
    text = f"Gas detected by {node}{reading}: replay #{clip_id} is on Records"
    await asyncio.to_thread(state.store.add_alert, now, text)
    state.hub.publish("alert", text=text)
    return {"id": clip_id}


@router.get("/clips")
async def clips(request: Request, limit: int = Query(20, ge=1, le=200)):
    """The newest gas clips first, without their pictures."""
    return {"clips": await asyncio.to_thread(request.app.state.store.clips, limit)}


@router.get("/clips/{clip_id}/data")
async def clip_data(request: Request, clip_id: int):
    """One clip's bytes in the wire format (ashserver/clips.py); the web app's player decodes the frames. 404 when there is none."""
    data = await asyncio.to_thread(request.app.state.store.clip_data, clip_id)
    if data is None:
        raise HTTPException(status_code=404, detail="no such clip")
    return Response(data, media_type="application/octet-stream", headers={"Cache-Control": "private, max-age=86400"})


@router.get("/frame.jpg")
async def frame(request: Request, width: int | None = Query(None, ge=160, le=3840)):
    """The webcam's newest picture with the last measurement's ash outlines (JPEG), `width` px wide when given,
    for the Live view. 503 with the reason when vision is off. Encoded off the event loop; never cached."""
    vision = request.app.state.vision
    if vision.reason:
        raise HTTPException(status_code=503, detail=f"vision not ready: {vision.reason}")
    jpeg = await asyncio.to_thread(vision.frame_jpeg, width)
    if jpeg is None:
        raise HTTPException(status_code=503, detail="no camera picture yet")
    return Response(jpeg, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@router.get("/camera")
async def camera(request: Request):
    """The lens and the paper marker's pose, so the web app can draw the 3D robot onto the webcam picture.
    503 with the reason when vision is not ready or the marker was never seen."""
    state = request.app.state
    if state.vision.reason:
        raise HTTPException(status_code=503, detail=f"vision not ready: {state.vision.reason}")
    view = await state.vision.camera_view()
    if view is None:
        raise HTTPException(status_code=503, detail="marker not seen yet")
    return {**view, "roof_mm": state.settings.roof_height_mm}


@router.post("/jobs", status_code=202)
async def clean_now(request: Request, trigger: Literal["manual", "phone"] = "manual"):
    """"Clean now": start a job. `trigger` says what asked for it (the phone sends "phone" after a photo check). 409
    with the reason when it cannot start (no vision, no broker, a job runs, no robot). Checked up front so the button
    says why, instead of a job that aborts 10 s later."""
    state = request.app.state
    require_vision(state)
    if not state.link.connected:
        raise HTTPException(status_code=409, detail="broker not connected")
    if state.runner.mission.phase != "IDLE":
        raise HTTPException(status_code=409, detail="a job is already running")
    if state.checking:
        raise HTTPException(status_code=409, detail="a photo is being checked: try again in a moment")
    state.runner.clean_now(await online_robot(state), trigger)
    return {"accepted": True}


@router.post("/check")
async def check_desk(request: Request):
    """Is there ash on the desk? The body is a photo (JPEG or PNG, whatever its Content-Type says), e.g. from the phone.
    The same model as the webcam looks at it; nothing moves. → {ash, patches, best_conf, photo}: `photo` is the picture
    with the ash outlined, as base64 JPEG. 409 when vision is not ready, a job runs, or another photo is being checked
    (the model is one at a time and a job's measurement must not wait behind a check), 400 for a photo that cannot be
    read, 413 for one that is too big. It starts no job: the phone asks for one next. While a photo is checked,
    Clean now says 409 too."""
    state = request.app.state
    require_vision(state)
    if state.runner.mission.phase != "IDLE":
        raise HTTPException(status_code=409, detail="a job is running: check again when it ends")
    data = await read_capped(request, MAX_BYTES)
    if state.checking:
        raise HTTPException(status_code=409, detail="another photo is being checked: try again in a moment")
    state.checking = True   # only around the model call: a stalled upload must not block Clean now
    try:
        result = await state.vision.service.check_photo_async(data)
    except PhotoError as error:
        raise HTTPException(status_code=error.status, detail=str(error)) from error
    finally:
        state.checking = False
    return {"ash": result.patches > 0, "patches": result.patches, "best_conf": result.best_conf,
            "photo": base64.b64encode(result.jpeg).decode()}


def require_vision(state):
    """409 with the reason when the camera and model are not running."""
    if state.vision.reason:
        raise HTTPException(status_code=409, detail=f"vision not ready: {state.vision.reason}")


async def read_capped(request, limit, what="photo"):
    """The request body, refused with 413 as soon as it passes `limit` bytes. Read in pieces and counted: the Content-Length
    header is only a hint (a chunked body has none, and a client can lie), so it is not what the cap trusts."""
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > limit:
        raise HTTPException(status_code=413, detail=f"{what} is too big")
    body = bytearray()
    async for piece in request.stream():
        body += piece
        if len(body) > limit:
            raise HTTPException(status_code=413, detail=f"{what} is too big")
    if not body:
        raise HTTPException(status_code=400, detail=f"no {what} in the request")
    return bytes(body)


@router.get("/jobs/{job_id}/photo.jpg")
async def job_photo(request: Request, job_id: int):
    """A job's "before" picture: the webcam at its first good measurement, ash outlined. 404 when it has none."""
    jpeg = await asyncio.to_thread(request.app.state.store.job_photo, job_id)
    if jpeg is None:
        raise HTTPException(status_code=404, detail="no picture for this job")
    return Response(jpeg, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=86400"})


@router.post("/stop", status_code=202)
async def stop(request: Request):
    """Stop at once. Always accepted while a robot is online: the stop goes out even when no job runs."""
    state = request.app.state
    state.runner.stop(state.runner.robot_id or await online_robot(state))
    return {"accepted": True}


async def online_robot(state):
    """The robot to command: the first online one (one robot for now). 409 when none is online."""
    robot = await asyncio.to_thread(state.store.online_robot_id)
    if robot is None:
        raise HTTPException(status_code=409, detail="no robot online")
    return robot


@router.get("/map")
async def desk_map(request: Request):
    """Simulation: robot pose, swept spots and the ash points (desk frame, cm). {"sim": false} otherwise."""
    sim_vision = request.app.state.sim_vision
    return {"sim": True, **sim_vision.snapshot()} if sim_vision else {"sim": False}


@router.post("/sim/reset")
async def sim_reset(request: Request):
    """Simulation: robot back on the marker, nothing swept (after you pour new ash). 409 outside sim or mid-job."""
    state = request.app.state
    if state.sim_vision is None or state.runner.mission.phase != "IDLE":
        raise HTTPException(status_code=409, detail="only in simulation, between jobs")
    state.world.reset()
    state.hub.publish("world", **state.sim_vision.snapshot())
    return {"reset": True}
