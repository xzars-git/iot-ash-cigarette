"""What is in a model's dataset: the kept photos, the locked train/val/test split, and the YOLO folder.

Where it sits
-------------
    manifest.csv ─▶ kept_rows ─▶ load_split (data/split.csv, locked) ─▶ labeled_by_split
                                                                              │
    processed/<name>/images|labels/<split>/ (hardlinks) + data.yaml ◀── build_dataset

Shared by prelabel.py, train.py and synth.py, so all three see the same photos in the same split.
No Qt and no ultralytics here: the split logic is unit-tested without a GPU.

Why the split is written to a file: the test set must stay the same across runs, or a "better"
score could just mean easier test photos. Groups added later go to train/val, never to test,
except capture sessions named test-... or val-... (group "<view>-test-..."): they are shot on purpose
as the exam (test) or the yardstick (val) for a new camera, so they always go to that split.
Why split by group: photos from one burst group are near-identical; with one in train and one in
test the model is tested on what it has already seen, and the score lies.
"""
import csv
import os
import shutil
from collections import defaultdict

from annotator.store import ROOT, label_path

TARGETS = {"train": 0.7, "val": 0.2, "test": 0.1}   # share of photos, per docs/ash-sweeper-plan.md


def kept_rows(model):
    """Manifest rows with keep=1 (burst copies dropped), as dicts with file, view, group, ..."""
    with model.manifest.open(encoding="utf-8", newline="") as fh:
        return [row for row in csv.DictReader(fh) if row["keep"] == "1"]


FORCED_SPLITS = ("test", "val")   # session name prefixes that pick the split themselves


def forced_split(group):
    """"test" or "val" for a capture session named test-... or val-..., else None.
    Views have no hyphen, so the session name is everything after the first one."""
    session = group.partition("-")[2]
    return next((s for s in FORCED_SPLITS if session.startswith(f"{s}-")), None)


def assign_groups(rows):
    """→ {group: split}. Per view, groups (biggest first) go to the split furthest below its target,
    so phone and webcam both appear in every split and sizes land near 70/20/10."""
    by_view = defaultdict(lambda: defaultdict(int))
    for row in rows:
        by_view[row["view"]][row["group"]] += 1
    assigned = {}
    for groups in by_view.values():
        total, filled = sum(groups.values()), dict.fromkeys(TARGETS, 0)
        for group, size in sorted(groups.items(), key=lambda g: -g[1]):   # big groups first: fits better
            split = max(TARGETS, key=lambda s: TARGETS[s] - filled[s] / total)
            assigned[group] = split
            filled[split] += size
    return assigned


def load_split(model, rows):
    """→ {group: split} from data/split.csv. Groups not in the file yet are assigned and the file is
    rewritten, but a new group never goes to test once a split exists (the test set is locked).
    With no new groups the file is only read, so callers that just need the split change nothing."""
    path = model.dir / "data" / "split.csv"
    saved = {}
    if path.exists():
        with path.open(encoding="utf-8", newline="") as fh:
            saved = {r["group"]: r["split"] for r in csv.DictReader(fh)}
    new_rows = [r for r in rows if r["group"] not in saved]
    fresh = assign_groups([r for r in new_rows if not forced_split(r["group"])])
    if saved:
        fresh = {g: ("train" if s == "test" else s) for g, s in fresh.items()}
    fresh.update({r["group"]: forced_split(r["group"]) for r in new_rows if forced_split(r["group"])})
    if not fresh:
        return saved
    split = {**fresh, **saved}
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["group", "split"])
        writer.writerows(sorted(split.items()))
    return split


def labeled_by_split(model, rows, split):
    """→ {"train": rows, "val": rows, "test": rows, "test-phone": ..., "test-webcam": ...}, reviewed
    photos only. The per-view test folders are extra hardlinks, used only for per-camera scores."""
    out = defaultdict(list)
    for row in rows:
        if label_path(model, row["file"]).exists():
            name = split[row["group"]]
            out[name].append(row)
            if name == "test":
                out[f"test-{row['view']}"].append(row)
    return dict(out)


def link(src, dst):
    """Hardlink (no extra disk space); copy if the folders are on different drives."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def write_yaml(model, out, val="val"):
    """Write <out>/<val>.yaml (data.yaml for val="val") pointing train at images/train and val at
    images/<val>. Written from data, not by editing text, so a scored folder is always the one named."""
    names = "\n".join(f"  {i}: {name}" for i, name in enumerate(model.classes))
    yaml = out / ("data.yaml" if val == "val" else f"{val}.yaml")
    yaml.write_text(f"path: {out.as_posix()}\ntrain: images/train\nval: images/{val}\nnames:\n{names}\n",
                    encoding="utf-8")
    return yaml


def build_dataset(model, labeled, name):
    """Fresh YOLO layout under ml/<model>/processed/<name>/, one folder per key of `labeled`.
    Returns the data.yaml path (train + val)."""
    out = model.dir / "processed" / name
    shutil.rmtree(out, ignore_errors=True)   # rebuilt every run, so it always matches the current labels
    for split, rows in labeled.items():
        for row in rows:
            image = ROOT / row["file"]
            link(image, out / "images" / split / image.name)
            (out / "labels" / split).mkdir(parents=True, exist_ok=True)
            shutil.copy2(label_path(model, image), out / "labels" / split / f"{image.stem}.txt")
    return write_yaml(model, out)
