"""Server settings, read once at start from ASH_* environment variables (defaults suit a dev PC).

Where it sits: main.py builds Settings.from_env() and hands it to every module, so no module reads the
environment by itself and tests can pass their own Settings.
"""
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    broker_host: str = "localhost"
    broker_port: int = 1883
    db_path: Path = Path("data/ashserver.db")
    http_host: str = "127.0.0.1"   # LAN address only when the phone / dashboard need it, never 0.0.0.0 by default
    http_port: int = 8000
    api_token: str = ""            # empty = no token check (dev only); set it before opening the API to the LAN
    heartbeat_s: float = 1.0       # the robot stops after 3 s without one

    @classmethod
    def from_env(cls):
        """Settings with every ASH_<FIELD> variable that is set, e.g. ASH_BROKER_HOST=192.168.1.10."""
        env = os.environ
        return cls(
            broker_host=env.get("ASH_BROKER_HOST", cls.broker_host),
            broker_port=int(env.get("ASH_BROKER_PORT", cls.broker_port)),
            db_path=Path(env.get("ASH_DB_PATH", cls.db_path)),
            http_host=env.get("ASH_HTTP_HOST", cls.http_host),
            http_port=int(env.get("ASH_HTTP_PORT", cls.http_port)),
            api_token=env.get("ASH_API_TOKEN", cls.api_token),
            heartbeat_s=float(env.get("ASH_HEARTBEAT_S", cls.heartbeat_s)),
        )
