"""Server settings, read once at start from ASH_* environment variables (defaults suit a dev PC).

Where it sits: main.py builds Settings.from_env() and hands it to every module, so no module reads the
environment by itself and tests can pass their own Settings.
"""
import os
from dataclasses import dataclass, fields
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    broker_host: str = "localhost"
    broker_port: int = 1883
    db_path: Path = Path("data/ashserver.db")
    http_host: str = "127.0.0.1"   # LAN address only when the phone / dashboard need it, never 0.0.0.0 by default
    http_port: int = 8000
    web_dist: Path = REPO / "web/dist"   # the built web app (cd web; npm run build), served at /
    api_token: str = ""            # empty = no token check (dev only); set it before opening the API to the LAN
    heartbeat_s: float = 1.0       # the robot stops after 3 s without one
    # vision (build step 3). Off by default: it loads torch and opens the webcam, which tests and MQTT work skip.
    vision: bool = False
    camera_name: str = "C615"      # picked by name (the calibration is for this webcam); "" = use camera_index
    camera_index: int = 0          # `python -m ashserver.vision --probe` lists every camera with its index
    weights: Path = REPO / "ml/ash-webcam/model/model-ash-detector.pt"   # run 5; see that folder's README
    calibration: Path = REPO / "server/calibration/c615-1080p.json"
    conf: float = 0.25             # the best on val (ml/tools/tune_conf.py)
    imgsz: int = 1280              # the size run 5 was trained at
    roof_height_mm: float = 0.0    # marker height above the desk: 0 while the paper marker lies on it
    marker_offset_forward_mm: float = 0.0   # marker centre from the robot's turning centre, measured on the robot
    marker_offset_left_mm: float = 0.0
    # simulation (needs vision and Mosquitto): a virtual robot cleans the real ash the webcam sees
    sim: bool = False
    # both off by default: they change what the machine does while nobody is looking. Turn them on once the first
    # real runs are trusted (ASH_PATROL_MINUTES=15, ASH_CAMERA_IDLE_S=300).
    patrol_minutes: float = 0.0    # every N minutes the server checks the desk by itself; 0 = never
    patrol_clean: bool = True      # a patrol that sees ash starts a job (trigger "auto"); false = only raise an alert
    camera_idle_s: float = 0.0     # the webcam sleeps after this many seconds nobody asked for a picture; 0 = always on

    @property
    def marker_offset_mm(self):
        """(forward, left) of the marker from the robot's turning centre, as localize.desk_point takes it."""
        return self.marker_offset_forward_mm, self.marker_offset_left_mm

    @classmethod
    def from_env(cls):
        """Settings with every ASH_<FIELD> variable that is set, e.g. ASH_BROKER_HOST=192.168.1.10, ASH_VISION=1.
        Each value is trimmed and converted to its field's type (bool: 1/true/yes)."""
        values = {}
        for field in fields(cls):
            raw = os.environ.get(f"ASH_{field.name.upper()}")
            if raw is not None:
                raw = raw.strip()   # cmd's `set ASH_SIM=1 && ...` keeps the space before && in the value
                values[field.name] = raw.lower() in ("1", "true", "yes") if field.type is bool else field.type(raw)
        return cls(**values)
