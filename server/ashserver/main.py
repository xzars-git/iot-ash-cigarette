"""Builds the FastAPI app and wires the modules together.

Where it sits
-------------
    __main__.py ──▶ create_app(settings) ──▶ app.state: settings, store, hub, link, vision, runner, patrol (+ world, sim_vision)
                                         ├─ routes: /api (REST), /ws, and / = the built web app (web/dist) when present
                                         └─ lifespan: start vision (ASH_VISION=1) off the event loop, then the
                                            tasks: mqtt_link.run, the mission runner, the patrol (ASH_PATROL_MINUTES), the
                                            camera's sleep (ASH_CAMERA_IDLE_S) and the sim robot (ASH_SIM=1);
                                            cancel them and stop vision on shutdown

Wiring: the link hands robot messages to the runner (a listener); the runner measures through `measure`, which
is the real VisionService or, in simulation, SimVision wrapped around it. Nothing else changes in sim mode.
Why the store opens in create_app and not in the lifespan: tests can build the app and call the API with
no broker (FastAPI's TestClient only runs the lifespan inside a `with` block).
"""
import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from . import mqtt_link
from .api import routes, ws
from .events import Hub
from .mission.runner import Runner
from .patrol import Patrol
from .sim import robot as sim_robot
from .sim.vision import SimVision
from .sim.world import World
from .store.db import Store
from .vision import Vision

JOB_PHOTO_WIDTH = 640

log = logging.getLogger(__name__)


def create_app(settings):
    """The server app for these settings. The background tasks start when the app starts serving."""

    @asynccontextmanager
    async def lifespan(app):
        state = app.state
        if settings.vision or settings.sim:
            await asyncio.to_thread(state.vision.start, settings)   # camera check + model load: seconds
        jobs = [mqtt_link.run(settings, state.store, state.link), state.runner.run()]
        if settings.patrol_minutes > 0:
            jobs.append(state.patrol.run())
        if settings.camera_idle_s > 0 and not state.vision.reason:   # nothing to put to sleep when vision did not start
            jobs.append(state.vision.keep_camera(settings.camera_idle_s))
        if settings.sim:
            state.sim_vision = SimVision(state.vision.service, state.world, state.hub)
            jobs.append(sim_robot.run(settings, sim_robot.SimRobot(state.world, state.hub)))
        tasks = [asyncio.create_task(job) for job in jobs]
        yield
        for task in tasks:
            task.cancel()
        for task in tasks:
            with contextlib.suppress(asyncio.CancelledError):
                await task
        await asyncio.to_thread(state.vision.stop)
        state.store.close()

    app = FastAPI(title="Ash Sweeper server", lifespan=lifespan)
    state = app.state
    state.settings, state.store, state.hub, state.vision = settings, Store(settings.db_path), Hub(), Vision()
    state.world, state.sim_vision = World(), None
    state.checking = False   # a phone photo is on the model: Clean now waits (api/routes.py check_desk)
    state.link = mqtt_link.Link(state.hub)

    async def measure():
        return await (state.sim_vision or state.vision.service).measure_async()

    async def photo():   # a job's "before" picture: 640 px keeps it ~50 kB in the database
        return await asyncio.to_thread(state.vision.frame_jpeg, JOB_PHOTO_WIDTH)

    state.runner = Runner(state.store, state.hub, state.link, measure, photo)
    state.patrol = Patrol(settings, state, measure)
    state.link.listeners.append(state.runner.on_robot_message)
    app.include_router(routes.router)
    app.include_router(ws.router)
    if settings.web_dist.is_dir():   # mounted last: /api and /ws are matched first, everything else is the web app
        app.mount("/", StaticFiles(directory=settings.web_dist, html=True), name="web")
    else:
        log.info("no web app at %s (cd web; npm run build): API only", settings.web_dist)
    return app
