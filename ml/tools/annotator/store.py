"""Everything that touches the disk: model configs, the manifest, and annotation files. No Qt.

Files per photo (stem = photo file name without extension)
----------------------------------------------------------
    ml/<model>/data/shapes/<stem>.json   editable source: Bezier anchors + handles, normalized 0..1
    ml/<model>/data/labels/<stem>.txt    YOLO export, generated from the JSON on every save

Why two files: YOLO stores straight polygons only. Saving just the .txt would turn every curve into
dozens of points the moment you save, and you could never edit the curve again. The JSON keeps the
curve; the .txt is what training reads. The .txt also marks review state:

    no .txt      → photo not reviewed yet
    empty .txt   → reviewed, no ash on it (a "background" image for training), but only when the
                   JSON says "clean": true. That flag is written only by Enter on a photo with no shapes,
                   so an empty file left by an old tool or an accident can be told apart and removed
                   (see remove_empty_leftovers).

Both files are written atomically (temp file + os.replace) so a crash or power cut mid-save leaves
the previous version intact instead of a half-written label.
"""
import csv
import json
import os
import tempfile
import time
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
    polygons = [(p.cls, [(x / width, y / height) for x, y in flatten(p, FLATTEN_TOL_PX)]) for p in paths_px]
    _write_shapes(model, image, paths_px, width, height, clean=not paths_px)
    _atomic_write(label_path(model, image), to_yolo_text(polygons))   # last: it is the "reviewed" flag


def save_suggestion(model, image, paths_px, width, height):
    """Write model-predicted shapes as the JSON only, flagged "auto": true. No .txt, so the photo stays
    'to do': a suggestion becomes a label only after a person checks it (an edit or Enter saves it)."""
    _write_shapes(model, image, paths_px, width, height, auto=True)


def is_suggestion(model, image):
    """True if the photo's JSON was written by prelabel.py and nobody has saved over it yet."""
    path = shapes_path(model, image)
    return path.exists() and json.loads(path.read_text(encoding="utf-8")).get("auto", False)


def _write_shapes(model, image, paths_px, width, height, **flags):
    normalized = [scaled(p, 1 / width, 1 / height) for p in paths_px]
    doc = {"version": FORMAT_VERSION, "image": {"width": width, "height": height},
           "shapes": [_path_to_dict(p) for p in normalized], **flags}
    _atomic_write(shapes_path(model, image), json.dumps(doc, indent=1))


def clear_annotation(model, image):
    """Delete both files so the photo is 'not reviewed' again.

    Why: an empty .txt means 'reviewed, no ash'. If undo or Delete removes the last shape, writing an
    empty file would silently mark a photo with ash as clean, which teaches the model ash is background."""
    shapes_path(model, image).unlink(missing_ok=True)
    label_path(model, image).unlink(missing_ok=True)   # the "reviewed" flag goes last, like in save


def remove_empty_leftovers(model, images):
    """Delete annotation files that hold no shapes and were not marked clean on purpose, so those
    photos show up as 'to do' again. Returns how many photos were reset.

    Why: an empty .txt counts as 'reviewed, no ash'. Files written by the first Tkinter tool, or by an
    edit that removed the last shape before that was fixed, look the same but are wrong, and they hide
    photos that still need labels. Runs once per model load; reads only small text files."""
    reset = 0
    for image in images:
        txt, js = label_path(model, image), shapes_path(model, image)
        txt_empty = txt.exists() and not txt.read_text(encoding="utf-8").strip()
        doc = json.loads(js.read_text(encoding="utf-8")) if js.exists() else None
        json_empty = doc is not None and not doc["shapes"]
        if doc and doc.get("clean"):
            continue   # deliberately marked clean with Enter
        if (txt_empty and (doc is None or json_empty)) or (json_empty and not txt.exists()):
            clear_annotation(model, image)
            reset += 1
    return reset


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
        _replace_with_retry(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise


def _replace_with_retry(src, dst, attempts=10):
    """os.replace, retried briefly. Why: on Windows, antivirus or the search indexer can hold a
    just-written file for a few ms, and os.replace then fails with 'Access is denied' (WinError 5)."""
    for attempt in range(attempts):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(0.1 * (attempt + 1))   # backs off to ~4.5 s total before giving up
