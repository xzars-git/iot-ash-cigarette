"""Train the real ash model on every reviewed photo, and score it on a locked test set.

Where it sits
-------------
    manifest.csv + labels/*.txt ─▶ split (by burst group, per view) ─▶ data/split.csv (locked)
                                                                         │
    processed/train/ (hardlinks) ◀── build_dataset ◀─────────────────────┘
          │
          └─▶ YOLO train (runs/train-<weights>/) ─▶ test: all, phone, webcam + robot_metrics.py

One model serves both cameras (see docs/ash-sweeper-plan.md): phone photos trigger, the webcam finds
the spot. Scoring each view on its own shows whether one camera is carried by the other.

Why the split is written to a file: the test set must stay the same across runs, or a "better"
score could just mean easier test photos. Photos added later go to train/val, never to test.
Why split by group: photos from one burst group are near-identical; with one in train and one in
test the model is tested on what it has already seen, and the score lies.

Usage (from ml/tools):  python train.py ash-webcam [--weights yolo11s-seg.pt] [--epochs 200]
                        [--imgsz 1280] [--batch 8] [--eval-only] [--synth]
"""
import argparse
import csv
from collections import defaultdict
from pathlib import Path

import robot_metrics

from annotator.store import label_path, list_models
from prelabel import WEIGHTS, _link, build_dataset, kept_rows

TARGETS = {"train": 0.7, "val": 0.2, "test": 0.1}   # share of photos, per docs/ash-sweeper-plan.md


def assign_groups(rows):
    """→ {group: split}. Per view, groups in time order go to the split furthest below its target,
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


def load_or_make_split(model, rows):
    """Read data/split.csv; groups not in it yet are assigned now, but never to test (it is locked)."""
    path = model.dir / "data" / "split.csv"
    saved = {}
    if path.exists():
        with path.open(encoding="utf-8", newline="") as fh:
            saved = {r["group"]: r["split"] for r in csv.DictReader(fh)}
    fresh = assign_groups([r for r in rows if r["group"] not in saved])
    if saved:
        fresh = {g: ("train" if s == "test" else s) for g, s in fresh.items()}
    split = {**fresh, **saved}
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["group", "split"])
        writer.writerows(sorted(split.items()))
    return split


def labeled_by_split(model, rows, split):
    """→ {"train": rows, "val": rows, "test": rows, "test-phone": ..., "test-webcam": ...}.
    The per-view test folders are extra hardlinks, used only for the per-camera scores."""
    out = defaultdict(list)
    for row in rows:
        if label_path(model, row["file"]).exists():
            name = split[row["group"]]
            out[name].append(row)
            if name == "test":
                out[f"test-{row['view']}"].append(row)
    return dict(out)


def evaluate(weights, data_yaml, folders, imgsz):
    """Score best.pt on each test folder. Returns {folder: (mask precision, recall, mAP50, mAP50-95)}."""
    from ultralytics import YOLO
    scores = {}
    for folder in folders:
        view_yaml = data_yaml.with_name(f"{folder}.yaml")
        view_yaml.write_text(data_yaml.read_text(encoding="utf-8").replace("val: images/val",
                                                                          f"val: images/{folder}"),
                             encoding="utf-8")
        seg = YOLO(str(weights)).val(data=str(view_yaml), imgsz=imgsz, plots=False, verbose=False).seg
        scores[folder] = (seg.mp, seg.mr, seg.map50, seg.map)
    return scores


def robot_scores(model, weights, rows, split, imgsz):
    """Robot-level scores on the locked test set and unseen clean desks (see robot_metrics.py)."""
    from ultralytics import YOLO
    from annotator.store import ROOT
    from annotator.yolo import parse_yolo_text
    yolo = YOLO(str(weights))
    test = [(ROOT / r["file"], [pts for _, pts in parse_yolo_text(label_path(model, r["file"]).read_text())])
            for r in rows if split[r["group"]] == "test" and label_path(model, r["file"]).exists()]
    clean = [ROOT / r["file"] for r in rows if r["view"] == "clean" and split[r["group"]] != "train"]
    return robot_metrics.score_test_photos(yolo, test, imgsz), robot_metrics.false_alarms(yolo, clean, imgsz)


def add_synth(model, dataset):
    """Link synth.py's photos and labels into the train split only. Never into val/test: those must
    stay real photos, or the score would measure how well the model spots pasted patches."""
    synth = model.dir / "processed" / "synth"
    images = sorted((synth / "images").glob("*.jpg"))
    if not images:
        raise SystemExit("No synthetic photos. Run: python synth.py " + model.name)
    for image in images:
        _link(image, dataset / "images" / "train" / image.name)
        _link(synth / "labels" / f"{image.stem}.txt", dataset / "labels" / "train" / f"{image.stem}.txt")
    print(f"added {len(images)} synthetic photos to train")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("model")
    parser.add_argument("--weights", default=WEIGHTS.name, help="start weights in ml/tools/weights/")
    parser.add_argument("--epochs", type=int, default=200)
    parser.add_argument("--imgsz", type=int, default=1280)   # 3072 x 4096 photos: specks vanish at 640
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--eval-only", action="store_true", help="score the last run, do not train")
    parser.add_argument("--synth", action="store_true", help="add processed/synth/ (from synth.py) to train")
    args = parser.parse_args()
    model = next(m for m in list_models() if m.name == args.model)
    rows = kept_rows(model)
    split = load_or_make_split(model, rows)
    data = labeled_by_split(model, rows, split)
    print({name: len(r) for name, r in sorted(data.items())})
    # one run folder per start model (and synth or not), so runs can be compared side by side
    run = f"train-{Path(args.weights).stem}" + ("-synth" if args.synth else "")
    data_yaml = model.dir / "processed" / "train" / "data.yaml"
    weights = model.dir / "runs" / run / "weights" / "best.pt"
    if not args.eval_only:
        data_yaml = build_dataset(model, data, name="train")
        if args.synth:
            add_synth(model, data_yaml.parent)
        from ultralytics import YOLO
        YOLO(str(WEIGHTS.parent / args.weights)).train(
            # No cache="ram": on Windows every data-loader worker gets its own copy of the cache
            # (24 workers x ~1 GB filled 36 of 39 GB RAM and stalled training). Keep the data on an SSD instead.
            data=str(data_yaml), epochs=args.epochs, imgsz=args.imgsz, batch=args.batch, patience=50,
            project=str(model.dir / "runs"), name=run, exist_ok=True, verbose=False)
    tests = [name for name in data if name.startswith("test") and name != "test-clean"]   # no ash to score
    for folder, (p, r, m50, m) in evaluate(weights, data_yaml, tests, args.imgsz).items():
        print(f"{folder:12} mask P {p:.2f}  R {r:.2f}  mAP50 {m50:.2f}  mAP50-95 {m:.2f}")
    (found, patches, photos_found, photos), (hits, clean) = robot_scores(model, weights, rows, split, args.imgsz)
    print(f"robot: patches found {found}/{patches}, photos with ash found {photos_found}/{photos}, "
          f"false alarms on unseen clean desks {hits}/{clean}")
    print(f"weights: {weights}")


if __name__ == "__main__":
    main()
