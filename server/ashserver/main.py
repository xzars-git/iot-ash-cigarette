"""Builds the FastAPI app and wires the modules together: Settings → Store, LinkStatus → routes, mqtt_link.

Where it sits
-------------
    __main__.py ──▶ create_app(settings) ──▶ app.state: settings, store, link, vision
                                         └─ lifespan: start mqtt_link.run() as a task, cancel it on shutdown;
                                                      start vision (ASH_VISION=1) off the event loop, stop it

Why the store opens in create_app and not in the lifespan: tests can build the app and call the API with
no broker (FastAPI's TestClient only runs the lifespan inside a `with` block).
"""
import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from . import mqtt_link
from .api.routes import router
from .store.db import Store
from .vision import Vision

log = logging.getLogger(__name__)


def create_app(settings):
    """The server app for these settings. The MQTT link starts when the app starts serving."""

    @asynccontextmanager
    async def lifespan(app):
        task = asyncio.create_task(mqtt_link.run(settings, app.state.store, app.state.link))
        if settings.vision:
            await asyncio.to_thread(app.state.vision.start, settings)   # camera check + model load: seconds
        yield
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task
        await asyncio.to_thread(app.state.vision.stop)
        app.state.store.close()

    app = FastAPI(title="Ash Sweeper server", lifespan=lifespan)
    app.state.settings = settings
    app.state.store = Store(settings.db_path)
    app.state.link = mqtt_link.LinkStatus()
    app.state.vision = Vision()
    app.include_router(router)
    return app
