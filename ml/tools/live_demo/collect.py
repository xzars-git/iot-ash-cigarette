"""What each purpose collects and where its photos go. Pure rules, no Qt, unit-tested.

Where it sits
-------------
    collector.py (save) ─▶ photo_target(purpose, raw_dirs, session, ...) ─▶ <repo>/<folder>/<NAME>_<stamp>.jpg
    collect_panel.py    ─▶ list_sessions / next_day_name (the session picker)

The ash folders come from ml/<model>/model.json raw_dirs, the same file dedupe.py reads, so the two cannot
disagree. The chessboard and ArUco folders are deliberately NOT in raw_dirs: dedupe.py walks every raw_dirs
entry into the ash dataset, and board or marker photos must never become ash training data.
"""
import json
import re
from datetime import datetime
from pathlib import Path
from typing import NamedTuple

CALIBRATION_SIZE = (1920, 1080)   # the server's resolution; a lens calibration fits exactly one resolution


class Purpose(NamedTuple):
    """One thing the window can do. folder=None: the ash folders from model.json. size=None: any camera mode."""
    id: str
    label: str
    prefix: str
    folder: str | None
    size: tuple | None
    min_change: float   # settle: how different from the last photo a scene must be to count as new
    hint: str


TEST = Purpose("test", "Test model", "", None, None, 0.0, "")
PURPOSES = (
    TEST,
    Purpose("ash", "Ash photos", "CAP", None, None, 0.001,   # a few dark specks are a new scene
            "Drop ash, pull your hand away. The bar fills while the desk is still, then it saves."),
    Purpose("chessboard", "Chessboard", "CHESS", "Dataset Cigarattes Ash/Layouting Chessboard", CALIBRATION_SIZE,
            0.02,   # the board must move to a new pose, not just shift a little
            "Move the board to a new spot and hold it still. Cover the centre, every corner and every edge."),
    Purpose("aruco", "ArUco", "ARUCO", "Dataset Cigarattes Ash/ArUco Webcam", CALIBRATION_SIZE, 0.005,
            "Put the marker on a measured spot, type the spot, step out of the picture."),
)
BY_ID = {p.id: p for p in PURPOSES}

NAME_RULE = re.compile(r"^[A-Za-z0-9_-]+$")   # session and spot names become file and folder names


def raw_dirs(model_dir):
    """The model's raw photo folders from ml/<model>/model.json (repo-relative)."""
    return json.loads((Path(model_dir) / "model.json").read_text(encoding="utf-8"))["raw_dirs"]


def stamp(moment=None):
    """Local time as YYYYMMDD_HHMMSS, the name format dedupe.py parses."""
    return f"{moment or datetime.now():%Y%m%d_%H%M%S}"


def is_valid_session(name):
    return bool(NAME_RULE.match(name))


def is_valid_spot(spot):
    """Empty is fine (no spot in the name); otherwise the same characters as a session."""
    return spot == "" or is_valid_session(spot)


def split_of(session):
    """"train", "val" or "test": the val- and test- prefixes pin the split (dataset.py forced_split reads them)."""
    return next((s for s in ("test", "val") if session.startswith(f"{s}-")), "train")


def with_split(session, split):
    """The session name with the prefix for `split`, and no other split prefix."""
    bare = re.sub(r"^(test|val)-", "", session)
    return bare if split == "train" else f"{split}-{bare}"


def base_folder(purpose, raw_dirs):
    """Repo-relative folder that holds this purpose's session folders."""
    return raw_dirs["live"] if purpose.id == "ash" else purpose.folder


def photo_target(purpose, raw_dirs, session, when, clean=False, spot=""):
    """Repo-relative path of the next photo.
    Ash clean photos of a Training session go to the clean folder as LIVE_*; in a val-/test- session they stay
    in the session (as CAP_*), because moving them out would leak them into training."""
    if purpose.id == "ash" and clean and split_of(session) == "train":
        return Path(raw_dirs["clean"]) / f"LIVE_{when}.jpg"
    tail = f"_{spot}" if purpose.id == "aruco" and spot else ""
    return Path(base_folder(purpose, raw_dirs)) / session / f"{purpose.prefix}_{when}{tail}.jpg"


def count_photos(folder):
    """JPEGs in a folder; 0 when it does not exist. Only looks, never creates."""
    folder = Path(folder)
    if not folder.is_dir():
        return 0
    return sum(1 for f in folder.iterdir() if f.suffix.lower() in (".jpg", ".jpeg"))


def list_sessions(folder):
    """Session folders under `folder` → [(name, photo count)], sorted by name; [] when there are none yet."""
    folder = Path(folder)
    if not folder.is_dir():
        return []
    return [(d.name, count_photos(d)) for d in sorted(folder.iterdir()) if d.is_dir()]


def next_day_name(names):
    """The first day-NN not used by any session yet (val-/test- prefixes ignored), e.g. "day-02"."""
    used = {re.sub(r"^(test|val)-", "", n) for n in names}
    day = 1
    while f"day-{day:02}" in used:
        day += 1
    return f"day-{day:02}"
