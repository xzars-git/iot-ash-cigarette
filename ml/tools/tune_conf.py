"""Pick the confidence threshold on the val set: more ash found vs more false alarms.

Where it sits
-------------
    train.py ─▶ runs/<run>/weights/best.pt ─▶ tune_conf.py (val only) ─▶ a conf value
                                                                           └─▶ train.py --eval-only --conf X (test)

Why val and not test: a threshold picked on test would make the test score look better than the robot will
see. Val is already used to pick best.pt, so tuning on it costs nothing new.

How: each val photo is predicted once at the lowest threshold, keeping every mask with its confidence.
Each threshold in the sweep then just drops the masks below it, so a 10-step sweep costs one pass, not ten.

Usage (from ml/tools):  python tune_conf.py ash-webcam --run train-yolo11n-seg-live [--imgsz 1280]
"""
import argparse

import cv2
import numpy as np

from annotator.store import ROOT, label_path, list_models
from annotator.yolo import parse_yolo_text
from dataset import kept_rows, labeled_by_split, load_split
from robot_metrics import SCALE, patches_found

THRESHOLDS = (0.05, 0.08, 0.10, 0.12, 0.15, 0.20, 0.25, 0.30)


def predict_once(yolo, path, imgsz):
    """Photo → [(confidence, small bool mask)], every instance at or above the lowest threshold."""
    result = yolo.predict(str(path), imgsz=imgsz, conf=THRESHOLDS[0], retina_masks=True, verbose=False)[0]
    if result.masks is None:
        return []
    h, w = result.orig_shape
    small = (w // SCALE, h // SCALE)   # same scale as robot_metrics, so the numbers compare
    masks = result.masks.data.cpu().numpy().astype(np.uint8)
    return [(float(c), cv2.resize(m, small, interpolation=cv2.INTER_NEAREST).astype(bool))
            for c, m in zip(result.boxes.conf.tolist(), masks)]


def score_at(conf, ash_photos, clean_photos):
    """→ (patches found, patches, photos found, photos with ash, false alarms, clean photos) at this conf."""
    found = patches = photos_found = photos = 0
    for polygons, instances in ash_photos:
        kept = [m for c, m in instances if c >= conf]
        shape = instances[0][1].shape if instances else (1, 1)
        union = np.any(kept, axis=0) if kept else np.zeros(shape, bool)
        hits = patches_found(polygons, union) if kept else 0
        found, patches = found + hits, patches + len(polygons)
        photos_found, photos = photos_found + (hits > 0), photos + bool(polygons)
    alarms = sum(any(c >= conf for c, _ in instances) for instances in clean_photos)
    return found, patches, photos_found, photos, alarms, len(clean_photos)


def main():
    """Predict every val photo once, then print the robot scores for each threshold."""
    from ultralytics import YOLO
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("model")
    parser.add_argument("--run", required=True, help="run folder in ml/<model>/runs/")
    parser.add_argument("--imgsz", type=int, default=1280)
    args = parser.parse_args()
    model = next(m for m in list_models() if m.name == args.model)
    rows = kept_rows(model)
    val = labeled_by_split(model, rows, load_split(model, rows))["val"]
    yolo = YOLO(str(model.dir / "runs" / args.run / "weights" / "best.pt"))
    polygons = lambda r: [pts for _, pts in parse_yolo_text(label_path(model, r["file"]).read_text(encoding="utf-8"))]
    ash = [(polygons(r), predict_once(yolo, ROOT / r["file"], args.imgsz)) for r in val if r["view"] != "clean"]
    clean = [predict_once(yolo, ROOT / r["file"], args.imgsz) for r in val if r["view"] == "clean"]
    print(f"val: {len(ash)} photos, {len(clean)} clean desks")
    print("conf   patches found   photos found   false alarms")
    for conf in THRESHOLDS:
        f, p, pf, ph, a, c = score_at(conf, ash, clean)
        print(f"{conf:4.2f}   {f:4}/{p:<4} {f / max(p, 1):4.0%}   {pf:3}/{ph:<3}        {a:2}/{c}")


if __name__ == "__main__":
    main()
