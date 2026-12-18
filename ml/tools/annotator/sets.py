"""Which set each photo belongs to (training, validation, test, or new), for the annotator's set picker.
No Qt, read-only.

Where it sits
-------------
    manifest.csv (file → group) ─┐
    split.csv    (group → split) ─┴▶ photo_sets ─▶ [(set, group)] per photo ─▶ MainWindow filter + footer
                                                       set_indices / set_counts ─▶ picker counts, strip

Why read-only: the split is decided once, by train.py (dataset.load_split), and then locked. If the
annotator wrote it, opening the app could freeze a split before you meant to. A group not in split.csv
yet (a brand-new session) shows as "new" instead.
"""
import csv
from pathlib import Path

from .store import ROOT

SETS = ("all", "train", "val", "test")   # picker order; "new" photos appear under "all" only
TITLES = {"all": "All", "train": "Training", "val": "Validation", "test": "Test", "new": "New"}


def _read_csv(path, key, value):
    """{row[key]: row[value]} from a CSV, or {} if the file does not exist yet."""
    if not path.exists():
        return {}
    with path.open(encoding="utf-8", newline="") as fh:
        return {row[key]: row[value] for row in csv.DictReader(fh)}


def photo_sets(model, images, root=ROOT):
    """images (absolute paths from store.kept_images) → [(set, group)] in the same order.
    set is "train", "val", "test", or "new" when the group has no split yet."""
    groups = _read_csv(model.manifest, "file", "group")
    splits = _read_csv(model.dir / "data" / "split.csv", "group", "split")
    out = []
    for image in images:
        group = groups.get(Path(image).relative_to(root).as_posix(), "")
        out.append((splits.get(group, "new"), group))
    return out


def set_indices(sets, which):
    """Positions of the photos shown for picker choice `which` ("all" shows every photo)."""
    return [k for k, (name, _) in enumerate(sets) if which == "all" or name == which]


def set_counts(sets, states, which):
    """(reviewed, total) for picker choice `which`; states[k] is None for a photo not reviewed yet."""
    shown = set_indices(sets, which)
    return sum(states[k] is not None for k in shown), len(shown)
