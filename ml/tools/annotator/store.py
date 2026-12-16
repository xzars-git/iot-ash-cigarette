"""Everything that touches the disk: model configs, the manifest, and annotation files. No Qt.

Files per photo (stem = photo file name without extension)
----------------------------------------------------------
    ml/<model>/data/shapes/<stem>.json   editable source: Bezier anchors + handles, normalized 0..1
    ml/<model>/data/labels/<stem>.txt    YOLO export, generated from the JSON on every save

Why two files: YOLO stores straight polygons only. Saving just the .txt would turn every curve into
dozens of points the moment you save, and you could never edit the curve again. The JSON keeps the
curve; the .txt is what training reads. The .txt also marks review state:

    no .txt      → photo not reviewed yet
    empty .txt   → reviewed, no ash on it (a "background" image for training)

Both files are written atomically (temp file + os.replace) so a crash or power cut mid-save leaves
the previous version intact instead of a half-written label.
"""
import csv
import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

from .geometry import Anchor, Path as ShapePath, flatten, scaled
from .yolo import parse_yolo_text, to_yolo_text

ROOT = Path(__file__).resolve().parents[3]   # repo root: ml/tools/annotator/store.py → 3 levels up
ML_DIR = ROOT / "ml"
FORMAT_VERSION = 1
FLATTEN_TOL_PX = 0.75   # curve → polygon tolerance; under 1 px is invisible at full resolution


@dataclass
class ModelConfig:
    """One entry from ml/<model>/model.json, plus the folders derived from it."""
    name: str
    purpose: str
    classes: list
    dir: Path

    @property
    def labels_dir(self):
        return self.dir / "data" / "labels"

    @property
    def shapes_dir(self):
        return self.dir / "data" / "shapes"

    @property
    def manifest(self):
        return self.dir / "data" / "manifest.csv"


def list_models(ml_dir=ML_DIR):
    """Every ml/*/model.json, sorted by folder name. A new model appears in the app by adding one."""
    models = []
    for cfg_path in sorted(ml_dir.glob("*/model.json")):
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        models.append(ModelConfig(cfg["name"], cfg.get("purpose", ""), cfg["classes"], cfg_path.parent))
    return models


def kept_images(model, root=ROOT):
    """Absolute paths of manifest rows with keep=1 (burst copies are skipped). [] without a manifest."""
    if not model.manifest.exists():
        return []
    with model.manifest.open(encoding="utf-8", newline="") as fh:
        return [root / row["file"] for row in csv.DictReader(fh) if row["keep"] == "1"]


def label_path(model, image):
    return model.labels_dir / f"{Path(image).stem}.txt"


def shapes_path(model, image):
    return model.shapes_dir / f"{Path(image).stem}.json"


def label_count(model, image):
    """None if not reviewed, else the number of objects. Cheap: counts lines, used for the film strip."""
    path = label_path(model, image)
    if not path.exists():
        return None
    return sum(1 for line in path.read_text(encoding="utf-8").splitlines() if line.strip())


def load_annotation(model, image, width, height):
    """→ (paths in image pixels, reviewed: bool).

    Prefers the JSON (keeps curves). Falls back to the .txt for labels that have no JSON yet,
    e.g. ones made with the first Tkinter tool; their points become corner anchors."""
    json_file, txt_file = shapes_path(model, image), label_path(model, image)
    reviewed = txt_file.exists()
    if json_file.exists():
        data = json.loads(json_file.read_text(encoding="utf-8"))
        paths = [_path_from_dict(d) for d in data["shapes"]]
    elif reviewed:
        polygons = parse_yolo_text(txt_file.read_text(encoding="utf-8"))
        paths = [ShapePath(cls, [Anchor.corner(x, y) for x, y in pts]) for cls, pts in polygons]
    else:
        paths = []
    return [scaled(p, width, height) for p in paths], reviewed


def save_annotation(model, image, paths_px, width, height):
    """Write the JSON source and the YOLO export for one photo. Writing also marks it reviewed."""
    normalized = [scaled(p, 1 / width, 1 / height) for p in paths_px]
    doc = {"version": FORMAT_VERSION, "image": {"width": width, "height": height},
           "shapes": [_path_to_dict(p) for p in normalized]}
    polygons = [(p.cls, [(x / width, y / height) for x, y in flatten(p, FLATTEN_TOL_PX)]) for p in paths_px]
    _atomic_write(shapes_path(model, image), json.dumps(doc, indent=1))
    _atomic_write(label_path(model, image), to_yolo_text(polygons))   # last: it is the "reviewed" flag


def _path_to_dict(path):
    return {"cls": path.cls, "anchors": [
        {"p": [a.x, a.y], "in": [a.in_x, a.in_y], "out": [a.out_x, a.out_y], "smooth": a.smooth}
        for a in path.anchors]}


def _path_from_dict(d):
    anchors = [Anchor(a["p"][0], a["p"][1], a["in"][0], a["in"][1], a["out"][0], a["out"][1], a["smooth"])
               for a in d["anchors"]]
    return ShapePath(d["cls"], anchors)


def _atomic_write(path, text):
    """Write to a temp file in the same folder, then os.replace it over the target. os.replace is
    atomic on the same filesystem, so readers see either the old file or the new one, never half."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise
