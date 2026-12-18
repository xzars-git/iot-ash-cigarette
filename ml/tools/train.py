"""Train the real ash model on every reviewed photo, and score it on a locked test set.

Where it sits
-------------
    dataset.py: kept rows ─▶ locked split ─▶ processed/train/ (hardlinks) + data.yaml
                                                   │
                                                   └─▶ YOLO train (runs/train-<weights>[-synth]/)
                                                         └─▶ test: all, phone, webcam + robot_metrics.py

One model serves both cameras (see docs/ash-sweeper-plan.md): phone photos trigger, the webcam finds
the spot. Scoring each view on its own shows whether one camera is carried by the other.
Why the split is locked: see dataset.py.

Usage (from ml/tools):  python train.py ash-webcam [--weights yolo11s-seg.pt] [--epochs 200]
                        [--imgsz 1280] [--batch 8] [--eval-only] [--synth] [--run NAME]
"""
import argparse
from pathlib import Path

import robot_metrics
from annotator.store import ROOT, label_path, list_models
from annotator.yolo import parse_yolo_text
from dataset import build_dataset, kept_rows, labeled_by_split, link, load_split, write_yaml

WEIGHTS_DIR = Path(__file__).parent / "weights"   # *.pt is git-ignored


def evaluate(model, weights, dataset, folders, imgsz):
    """Score best.pt on each test folder. Returns {folder: (mask precision, recall, mAP50, mAP50-95)}."""
    from ultralytics import YOLO
    scores = {}
    for folder in folders:
        yaml = write_yaml(model, dataset, val=folder)
        seg = YOLO(str(weights)).val(data=str(yaml), imgsz=imgsz, plots=False, verbose=False).seg
        scores[folder] = (seg.mp, seg.mr, seg.map50, seg.map)
    return scores


def robot_scores(model, weights, data, imgsz):
    """Robot-level scores on the locked test photos, all together and per camera view, plus false alarms
    on the val clean desks (see robot_metrics.py). → ({"all" | view: TestScore}, (hits, clean)).
    Per view, because a camera with few test photos (the live webcam) would vanish inside the total.
    Clean desks come from val, not train: the model never learned from them."""
    from ultralytics import YOLO
    yolo = YOLO(str(weights))
    polygons = lambda r: [pts for _, pts in parse_yolo_text(label_path(model, r["file"]).read_text(encoding="utf-8"))]
    groups = {"all": data["test"]}
    for row in data["test"]:
        groups.setdefault(row["view"], []).append(row)
    scores = {name: robot_metrics.score_test_photos(yolo, [(ROOT / r["file"], polygons(r)) for r in rows], imgsz)
              for name, rows in groups.items()}
    clean = [ROOT / r["file"] for r in data.get("val", []) if r["view"] == "clean"]
    return scores, robot_metrics.false_alarms(yolo, clean, imgsz)


def add_synth(model, dataset):
    """Link synth.py's photos and labels into the train split only. Never into val/test: those must
    stay real photos, or the score would measure how well the model spots pasted patches."""
    synth = model.dir / "processed" / "synth"
    images = sorted((synth / "images").glob("*.jpg"))
    if not images:
        raise SystemExit("No synthetic photos. Run: python synth.py " + model.name)
    for image in images:
        link(image, dataset / "images" / "train" / image.name)
        link(synth / "labels" / f"{image.stem}.txt", dataset / "labels" / "train" / f"{image.stem}.txt")
    print(f"added {len(images)} synthetic photos to train")


def main():
    """Parse options, build the dataset, train (unless --eval-only), then print every score."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("model")
    parser.add_argument("--weights", default="yolo11n-seg.pt", help="start weights in ml/tools/weights/")
    parser.add_argument("--epochs", type=int, default=200)
    parser.add_argument("--imgsz", type=int, default=1280)   # 3072 x 4096 photos: specks vanish at 640
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--eval-only", action="store_true", help="score the last run, do not train")
    parser.add_argument("--synth", action="store_true", help="add processed/synth/ (from synth.py) to train")
    parser.add_argument("--run", help="run folder name (default train-<weights>[-synth]); a new name keeps old runs")
    args = parser.parse_args()
    model = next(m for m in list_models() if m.name == args.model)
    rows = kept_rows(model)
    data = labeled_by_split(model, rows, load_split(model, rows))
    print({name: len(r) for name, r in sorted(data.items())})
    # one run folder per start model (and synth or not), so runs can be compared side by side
    run = args.run or f"train-{Path(args.weights).stem}" + ("-synth" if args.synth else "")
    dataset = model.dir / "processed" / "train"
    weights = model.dir / "runs" / run / "weights" / "best.pt"
    # rebuilt even for --eval-only: an old run must be scored on today's test set, not the one it trained with
    build_dataset(model, data, name="train")
    if not args.eval_only:
        if args.synth:
            add_synth(model, dataset)
        from ultralytics import YOLO
        YOLO(str(WEIGHTS_DIR / args.weights)).train(
            # No cache="ram": on Windows every data-loader worker gets its own copy of the cache
            # (24 workers x ~1 GB filled 36 of 39 GB RAM and stalled training). Keep the data on an SSD instead.
            data=str(dataset / "data.yaml"), epochs=args.epochs, imgsz=args.imgsz, batch=args.batch,
            patience=50, project=str(model.dir / "runs"), name=run, exist_ok=True, verbose=False)
    tests = [name for name in data if name.startswith("test") and name != "test-clean"]   # no ash to score
    for folder, (p, r, m50, m) in evaluate(model, weights, dataset, tests, args.imgsz).items():
        print(f"{folder:12} mask P {p:.2f}  R {r:.2f}  mAP50 {m50:.2f}  mAP50-95 {m:.2f}")
    per_view, (hits, clean) = robot_scores(model, weights, data, args.imgsz)
    for name, s in per_view.items():
        print(f"robot {name:7} patches found {s.patches_found}/{s.patches}, photos with ash found "
              f"{s.photos_found}/{s.photos}")
    print(f"false alarms on val clean desks {hits}/{clean}")
    print(f"weights: {weights}")


if __name__ == "__main__":
    main()
