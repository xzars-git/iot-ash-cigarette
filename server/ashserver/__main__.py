"""Start the server: `python -m ashserver` from the server/ folder (settings: ASH_* variables, see config.py).

Why not `uvicorn ashserver.main:app`: on Windows the MQTT client (paho, under aiomqtt) needs the selector
event loop, and uvicorn would pick the proactor loop. Running uvicorn's Server inside our own loop fixes that.
"""
import asyncio
import logging
import sys

import uvicorn

from .config import Settings
from .main import create_app


def main():
    """Configure logging, pick the event loop, serve until Ctrl-C."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    settings = Settings.from_env()
    server = uvicorn.Server(uvicorn.Config(create_app(settings), host=settings.http_host, port=settings.http_port))
    try:
        asyncio.run(server.serve())
    except KeyboardInterrupt:
        pass   # uvicorn shuts down cleanly first, then re-raises Ctrl-C; no traceback needed


if __name__ == "__main__":
    main()
