"""Copy-paste augmentation: cut labeled ash patches out of train photos and paste them onto clean-desk
train photos, writing new training photos whose labels are known exactly.

Where it sits
-------------
    train photos + labels/*.txt ─▶ cut_patches (crop + mask per polygon) ─┐
    clean-desk train photos ──────────────────────────────────────────────┴▶ compose ─▶
        processed/synth/images/*.jpg + labels/*.txt ─▶ train.py --synth adds them to the train split

Why only train photos: a patch cut from a val/test photo would show the model its own exam answers.
Why it helps: the labels follow your exact rules (one shape per cluster), unlike outside datasets, and
every pasted patch sits on a new background, so the model learns "ash" rather than "this desk spot".
Where a patch lands: of a few random spots, the one whose colour is closest to the desk around the
patch in its source photo. Keeps ash on wood instead of on the monitor or a mug.

Usage (from ml/tools):  python synth.py ash-webcam [--count 300] [--seed 0]
"""
import argparse
import random
import shutil

import cv2
import numpy as np

from annotator.store import ROOT, label_path, list_models
from annotator.yolo import parse_yolo_text, to_yolo_text
from dataset import kept_rows, load_split

OUT_SCALE = 0.5        # save at 1536 x 2048: still above the 1280 training size, 1/4 the disk space
PATCHES_PER_PHOTO = (2, 6)
SPOT_TRIES = 12        # candidate spots per patch; more = better colour match, slower
FEATHER_PX = 7         # soft patch edge, so the model cannot learn a hard "pasted" seam
DESK_BLUR_PX = 31      # median window wider than a speck (~5-20 px): removes specks, keeps the desk


def cut_patches(rows, model):
    """Every labeled polygon of the given photos → [(crop BGR, mask 0..1 float, polygon px, desk colour)].
    Photos are read once each; crops are small, so all patches fit in memory."""
    patches = []
    for row in rows:
        polygons = parse_yolo_text(label_path(model, row["file"]).read_text(encoding="utf-8"))
        if not polygons:
            continue
        image = cv2.imread(str(ROOT / row["file"]))
        h, w = image.shape[:2]
        for _, points in polygons:
            poly = np.array(points) * (w, h)
            x0, y0 = np.floor(poly.min(axis=0)).astype(int)
            x1, y1 = np.ceil(poly.max(axis=0)).astype(int)
            pad = FEATHER_PX * 2
            x0, y0, x1, y1 = max(x0 - pad, 0), max(y0 - pad, 0), min(x1 + pad, w), min(y1 + pad, h)
            crop = image[y0:y1, x0:x1].copy()
            mask = np.zeros(crop.shape[:2], np.uint8)
            cv2.fillPoly(mask, [np.round(poly - (x0, y0)).astype(np.int32)], 1)
            desk = crop[mask == 0].mean(axis=0) if (mask == 0).any() else crop.mean(axis=(0, 1))
            # Keep only the specks: crop minus a median-blurred crop (the desk without specks). Pasting
            # this difference adds the ash to the new desk instead of covering it with an old piece of
            # desk in other light, which showed up as a coloured block the model could learn instead.
            specks = crop.astype(np.float32) - cv2.medianBlur(crop, DESK_BLUR_PX)
            soft = cv2.GaussianBlur(mask.astype(np.float32), (0, 0), FEATHER_PX)
            patches.append((specks, soft, poly - (x0, y0), desk))
    return patches


def transform(poly, size, flip, scale):
    """Polygon in crop pixels → after a horizontal flip (crop width `size[0]`) and a scale.
    Pure, unit-tested: the label must move exactly like the pixels."""
    out = poly.copy()
    if flip:
        out[:, 0] = size[0] - out[:, 0]
    return out * scale


def best_spot(background, size, desk, rng, taken):
    """Top-left corner, among SPOT_TRIES random ones that do not overlap a box in `taken`, whose area
    colour is closest to `desk`. None if every try overlapped. Overlapping pastes would give two labels
    for one patch of pixels, which contradicts the 'one shape per cluster' rule."""
    h, w = background.shape[:2]
    pw, ph = size
    spots = [(rng.randrange(0, w - pw), rng.randrange(0, h - ph)) for _ in range(SPOT_TRIES)]
    free = [(x, y) for x, y in spots
            if all(x + pw <= tx or tx + tw <= x or y + ph <= ty or ty + th <= y for tx, ty, tw, th in taken)]
    if not free:
        return None
    return min(free, key=lambda s: np.abs(background[s[1]:s[1] + ph, s[0]:s[0] + pw].mean(axis=(0, 1)) - desk).sum())


def compose(background, patches, rng):
    """Paste a few random patches onto a copy of `background`. → (image, [polygon in 0..1])."""
    image = background.astype(np.float32)
    h, w = image.shape[:2]
    labels, taken = [], []
    for crop, soft, poly, desk in rng.sample(patches, rng.randint(*PATCHES_PER_PHOTO)):
        flip, scale = rng.random() < 0.5, rng.uniform(0.8, 1.2)
        size = (crop.shape[1], crop.shape[0])
        new_size = (max(int(size[0] * scale), 1), max(int(size[1] * scale), 1))
        if new_size[0] >= w or new_size[1] >= h:
            continue
        c, m = (cv2.flip(crop, 1), cv2.flip(soft, 1)) if flip else (crop, soft)
        c, m = cv2.resize(c, new_size), cv2.resize(m, new_size)[..., None]
        spot = best_spot(background, new_size, desk, rng, taken)
        if spot is None:
            continue
        x, y = spot
        taken.append((x, y, *new_size))
        region = image[y:y + new_size[1], x:x + new_size[0]]
        region[:] = np.clip(region + c * m, 0, 255)
        labels.append((transform(poly, size, flip, scale) + (x, y)) / (w, h))
    return image.astype(np.uint8), labels


def main():
    """Cut patches from train photos, paste them onto clean train desks, write --count photos + labels."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("model")
    parser.add_argument("--count", type=int, default=300)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    model = next(m for m in list_models() if m.name == args.model)
    rows = kept_rows(model)
    split = load_split(model, rows)
    train = [r for r in rows if split[r["group"]] == "train" and label_path(model, r["file"]).exists()]
    sources = [r for r in train if r["view"] != "clean"]
    backgrounds = [r for r in train if r["view"] == "clean"]
    patches = cut_patches(sources, model)
    print(f"{len(patches)} patches from {len(sources)} photos, {len(backgrounds)} clean backgrounds")

    out = model.dir / "processed" / "synth"
    shutil.rmtree(out, ignore_errors=True)
    (out / "images").mkdir(parents=True)
    (out / "labels").mkdir()
    rng = random.Random(args.seed)
    for n in range(args.count):
        background = cv2.imread(str(ROOT / rng.choice(backgrounds)["file"]))
        image, polygons = compose(background, patches, rng)
        small = cv2.resize(image, None, fx=OUT_SCALE, fy=OUT_SCALE, interpolation=cv2.INTER_AREA)
        cv2.imwrite(str(out / "images" / f"synth_{n:04d}.jpg"), small, [cv2.IMWRITE_JPEG_QUALITY, 92])
        text = to_yolo_text([(0, [tuple(p) for p in poly]) for poly in polygons])
        (out / "labels" / f"synth_{n:04d}.txt").write_text(text, encoding="utf-8")
    print(f"wrote {args.count} photos to {out}")


if __name__ == "__main__":
    main()
