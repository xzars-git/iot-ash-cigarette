"""Build ml/<model>/data/manifest.csv from the model's raw photo folders.

- Burst copies (MVIMG_..._HHMMSS_1.jpg next to MVIMG_..._HHMMSS.jpg) get keep=0.
- Photos taken less than GAP_S seconds apart share a group, so a later
  train/val split can keep near-identical shots on the same side.
- A subfolder of a raw folder is one capture session (live demo, Ash photos) and one group: auto save
  saves a frame per settled scene, often > GAP_S apart, yet the scenes of a session differ
  by a few specks, so splitting them by time would leak near-copies between train and val.

Usage: python -I ml/tools/dedupe.py ash-webcam
Raw photos are only read, never changed. Re-running overwrites the manifest.
"""
import csv
import json
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# ponytail: fixed time gap. The 2026-12-16 set is shot ~1 s apart with pauses of 6-30 s
# when the ash was moved, so 5 s splits it into ~20 groups. Tune per new session.
GAP_S = 5
NAME_RE = re.compile(r"^(?P<base>.+_(?P<ts>\d{8}_\d{6}))(?:_(?P<n>\d+))?$")
IMAGE_EXT = {".jpg", ".jpeg", ".png"}
FIELDS = ["file", "view", "group", "burst_of", "keep"]


def parse_name(stem):
    """Return (base_stem, timestamp or None, is_burst_copy)."""
    m = NAME_RE.match(stem)
    if not m:
        return stem, None, False
    ts = datetime.strptime(m["ts"], "%Y%m%d_%H%M%S")
    return m["base"], ts, m["n"] is not None


def build_rows(view, files):
    """files: repo-relative paths (str) of one view. Returns manifest rows."""
    stems = {Path(f).stem for f in files}
    parsed = sorted(
        ((f, *parse_name(Path(f).stem)) for f in files),
        key=lambda r: (r[2] is None, r[2] or datetime.min, r[0]),
    )
    rows, group, last_ts = [], 0, None
    for f, base, ts, is_copy in parsed:
        if ts is None or last_ts is None or (ts - last_ts).total_seconds() > GAP_S:
            group += 1
        last_ts = ts if ts is not None else last_ts
        burst_of = base if is_copy and base in stems else ""
        rows.append({
            "file": f,
            "view": view,
            "group": f"{view}-{group:02d}",
            "burst_of": burst_of,
            "keep": 0 if burst_of else 1,
        })
    return rows


def session_rows(view, session, files):
    """files: repo-relative paths of one session subfolder → manifest rows, all in group <view>-<session>."""
    return [{"file": f, "view": view, "group": f"{view}-{session}", "burst_of": "", "keep": 1}
            for f in sorted(files)]


def image_files(folder):
    """Repo-relative paths of the photos directly in `folder`, sorted."""
    return sorted(p.relative_to(ROOT).as_posix() for p in folder.iterdir()
                  if p.suffix.lower() in IMAGE_EXT and not p.name.startswith("."))   # .trashed-* = phone bin


def main(model):
    """Build ml/<model>/data/manifest.csv: mark burst copies keep=0 and group photos by time."""
    model_dir = ROOT / "ml" / model
    cfg = json.loads((model_dir / "model.json").read_text(encoding="utf-8"))
    rows = []
    for view, rel in cfg["raw_dirs"].items():
        folder = ROOT / rel
        if not folder.is_dir():
            continue   # e.g. the live folder before the first capture session
        rows += build_rows(view, image_files(folder))
        for session in sorted(p for p in folder.iterdir() if p.is_dir()):
            rows += session_rows(view, session.name, image_files(session))

    stems = [Path(r["file"]).stem for r in rows]
    dupes = {s for s in stems if stems.count(s) > 1}
    if dupes:  # labels are stored by stem, so stems must be unique across views
        sys.exit(f"Same file name in two folders: {sorted(dupes)[:5]}")

    out = model_dir / "data" / "manifest.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)

    kept = sum(r["keep"] for r in rows)
    groups = len({r["group"] for r in rows})
    print(f"{out.relative_to(ROOT)}: {len(rows)} files, {kept} kept, "
          f"{len(rows) - kept} burst copies, {groups} groups")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
