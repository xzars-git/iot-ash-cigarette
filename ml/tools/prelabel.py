"""Model-assisted labeling: train a small YOLO segmentation model on the photos you already labeled,
then write its predictions as *suggestions* for the photos still to do.

Where it sits
-------------
    labels/*.txt (yours) ─▶ dataset.py (locked split, train + val) ─▶ processed/prelabel/ ─▶ train ─▶ runs/prelabel/
                                                                                              │ best.pt
    to-do photos ─────────────────────────────────────────────────────────────────▶ predict ─┘
                                                     └─▶ shapes/<stem>.json  {"auto": true}, no .txt

A suggestion is not a label. No .txt is written, so the photo stays "to do" in the annotator; it becomes
a label only when you fix it and press Enter. If model output went straight into the labels, its mistakes
would be trained on next time and would get harder to spot (confirmation bias in the loop).
Photos you labeled are never touched. Re-run after every ~50 reviewed photos: more labels, better hints.

Usage (from ml/tools):  python prelabel.py ash-webcam [--epochs 80] [--conf 0.25] [--predict-only]
Needs: ultralytics + torch (GPU strongly recommended). Weights download once to ml/tools/weights/.
"""
import argparse
from pathlib import Path

from annotator.geometry import Anchor, Path as ShapePath, simplify
from annotator.store import ROOT, label_path, list_models, save_suggestion, shapes_path, is_suggestion
from dataset import build_dataset, kept_rows, labeled_by_split, load_split

WEIGHTS = Path(__file__).parent / "weights" / "yolo11n-seg.pt"   # *.pt is git-ignored
IMG_SIZE = 1024        # ash specks are small; 640 loses them on 3072 x 4096 photos
SIMPLIFY_PX = 6.0      # mask outlines come from a ~4x smaller grid; 6 px keeps the shape, drops stair steps
MIN_PATCH_PX = 2000    # ~45 x 45 px on a 3072 x 4096 photo; smaller mask crumbs are noise, not ash patches


def split_rows(model, rows):
    """→ (labeled rows {"train": [...], "val": [...]}, to-do rows). Uses the same locked split as
    train.py, so prelabel never trains on test photos and there is only one split policy."""
    data = labeled_by_split(model, rows, load_split(model, rows))
    labeled = {"train": data.get("train", []), "val": data.get("val", [])}
    todo = [row for row in rows if not label_path(model, row["file"]).exists()]
    return labeled, todo


def train(model, data_yaml, epochs):
    """Fine-tune the small COCO-pretrained segmentation model. Returns the path of the best weights."""
    from ultralytics import YOLO   # imported here: the rest of the tools must work without ultralytics
    WEIGHTS.parent.mkdir(exist_ok=True)
    yolo = YOLO(str(WEIGHTS))
    result = yolo.train(data=str(data_yaml), epochs=epochs, imgsz=IMG_SIZE, batch=8, patience=30,
                        project=str(model.dir / "runs"), name="prelabel", exist_ok=True,
                        plots=False, verbose=False)
    return Path(result.save_dir) / "weights" / "best.pt"


def to_paths(result):
    """Ultralytics result → annotator paths (corner anchors, image pixels), one shape per ash patch.

    Why not result.masks.xy: it merges every separate patch of one detection into a single polygon
    joined by straight 'bridge' lines (masks2segments strategy="all"). Tracing each outer contour of
    the mask ourselves gives clean separate shapes. Needs retina_masks=True so masks are image-sized.
    Masks of one class are merged first: the model often fires several overlapping detections on one
    big patch, each cut off at its box edge, which would show up as stacked boxy shapes to clean up."""
    import cv2   # installed with ultralytics
    if result.masks is None:
        return []
    masks, classes = result.masks.data.cpu().numpy() > 0.5, result.boxes.cls.int().tolist()
    paths = []
    for cls in sorted(set(classes)):
        union = masks[[c == cls for c in classes]].any(axis=0)
        contours, _ = cv2.findContours(union.astype("uint8"), cv2.RETR_EXTERNAL,
                                       cv2.CHAIN_APPROX_SIMPLE)
        for contour in contours:
            if cv2.contourArea(contour) < MIN_PATCH_PX:
                continue
            points = simplify([(float(x), float(y)) for x, y in contour.reshape(-1, 2)], SIMPLIFY_PX)
            if len(points) >= 3:
                paths.append(ShapePath(int(cls), [Anchor.corner(x, y) for x, y in points]))
    return paths


def predict(model, weights, todo, conf):
    """Write suggestions for to-do photos. Skips photos with your own JSON (e.g. a parked edit)."""
    from ultralytics import YOLO
    yolo = YOLO(str(weights))
    written = 0
    for row in todo:
        image = ROOT / row["file"]
        if shapes_path(model, image).exists() and not is_suggestion(model, image):
            continue
        result = yolo.predict(str(image), imgsz=IMG_SIZE, conf=conf, retina_masks=True, verbose=False)[0]
        paths = to_paths(result)
        if paths:
            height, width = result.orig_shape
            save_suggestion(model, image, paths, width, height)
            written += 1
        elif is_suggestion(model, image):
            shapes_path(model, image).unlink()   # an old suggestion the new model no longer backs up
    return written


def main():
    """Train on the labeled photos (or reuse the last weights) and write suggestions for to-do photos."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("model")
    parser.add_argument("--epochs", type=int, default=80)
    parser.add_argument("--conf", type=float, default=0.25)
    parser.add_argument("--predict-only", action="store_true", help="reuse the last trained weights")
    args = parser.parse_args()
    model = next(m for m in list_models() if m.name == args.model)
    labeled, todo = split_rows(model, kept_rows(model))
    print(f"labeled: {len(labeled['train'])} train / {len(labeled['val'])} val, to do: {len(todo)}")
    if args.predict_only:
        weights = model.dir / "runs" / "prelabel" / "weights" / "best.pt"
    else:
        weights = train(model, build_dataset(model, labeled, name="prelabel"), args.epochs)
    print(f"suggestions written for {predict(model, weights, todo, args.conf)} of {len(todo)} photos")


if __name__ == "__main__":
    main()
