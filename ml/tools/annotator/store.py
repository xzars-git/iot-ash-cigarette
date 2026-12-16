"""File I/O: model configs, manifest, label files. No tkinter."""
import csv
import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

from .core import parse_yolo_text, to_yolo_text

ROOT = Path(__file__).resolve().parents[3]
ML_DIR = ROOT / "ml"


@dataclass
class ModelConfig:
    name: str
    purpose: str
    classes: list
    dir: Path

    @property
    def labels_dir(self):
        return self.dir / "data" / "labels"

    @property
    def manifest(self):
        return self.dir / "data" / "manifest.csv"


def list_models(ml_dir=ML_DIR):
    models = []
    for cfg_path in sorted(ml_dir.glob("*/model.json")):
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        models.append(ModelConfig(cfg["name"], cfg.get("purpose", ""), cfg["classes"], cfg_path.parent))
    return models


def kept_images(model, root=ROOT):
    """Absolute paths of manifest rows with keep=1. Empty if there is no manifest yet."""
    if not model.manifest.exists():
        return []
    with model.manifest.open(encoding="utf-8", newline="") as fh:
        return [root / r["file"] for r in csv.DictReader(fh) if r["keep"] == "1"]


def label_path(model, image):
    return model.labels_dir / f"{Path(image).stem}.txt"


def load_labels(path):
    """None = not reviewed yet (no file). [] = reviewed, no objects (empty file). Else a list of Shape."""
    path = Path(path)
    if not path.exists():
        return None
    return parse_yolo_text(path.read_text(encoding="utf-8"))


def save_labels(path, shapes):
    """Write via a temp file + os.replace so a crash never leaves a half-written label."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(to_yolo_text(shapes))
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise
