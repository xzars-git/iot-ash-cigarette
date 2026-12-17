"""Scores that match the robot's job, next to the usual YOLO metrics. Used by train.py.

Why: mAP judges how exactly a mask traces the outline. Ash has no clear edge, so a model can find
every patch and still score low. The robot only needs "is there ash around here?", so these count:

    patches found   a labeled ash patch counts as found if predicted masks cover >= MIN_COVER of it
    photos found    a photo with ash counts if at least one of its patches was found
    false alarms    an unseen clean-desk photo that still gets any ash prediction

Data flow:  test photo ─▶ YOLO predict (masks at photo size) ─▶ union mask ─┐
            labels/<stem>.txt ─▶ one filled polygon per patch ───────────────┴▶ patches_found
"""
from typing import NamedTuple

import numpy as np

MIN_COVER = 0.10   # 10 %: the robot drives to the predicted spot; touching a patch is enough to sweep it
SCALE = 4          # compare masks at 1/4 size: 12 M px → 0.8 M px per photo, same answer for patch-sized areas


class TestScore(NamedTuple):
    """Totals over the test photos; named so the caller cannot mix up the four counts."""
    patches_found: int
    patches: int
    photos_found: int
    photos: int


def patches_found(polygons, predicted, min_cover=MIN_COVER):
    """polygons: [[(x, y), ...] in 0..1], predicted: HxW bool mask → number of polygons found.
    Pure numpy + cv2, so it is unit-tested without a model."""
    import cv2
    h, w = predicted.shape
    found = 0
    for points in polygons:
        patch = np.zeros((h, w), np.uint8)
        cv2.fillPoly(patch, [np.round(np.array(points) * (w, h)).astype(np.int32)], 1)
        area = patch.sum()
        if area and (patch.astype(bool) & predicted).sum() / area >= min_cover:
            found += 1
    return found


def score_test_photos(yolo, files_and_polygons, imgsz, conf=0.25):
    """[(photo path, polygons)] → TestScore (patches found, patches, photos found, photos with ash)."""
    import cv2
    totals = [0, 0, 0, 0]
    for path, polygons in files_and_polygons:
        result = yolo.predict(str(path), imgsz=imgsz, conf=conf, retina_masks=True, verbose=False)[0]
        h, w = result.orig_shape
        small = (w // SCALE, h // SCALE)
        predicted = np.zeros(small[::-1], bool)
        if result.masks is not None:
            union = result.masks.data.cpu().numpy().any(axis=0).astype(np.uint8)
            predicted = cv2.resize(union, small, interpolation=cv2.INTER_NEAREST).astype(bool)
        found = patches_found(polygons, predicted)
        totals[0] += found
        totals[1] += len(polygons)
        totals[2] += found > 0
        totals[3] += bool(polygons)
    return TestScore(*totals)


def false_alarms(yolo, clean_files, imgsz, conf=0.25):
    """Clean-desk photos → (photos where any ash was predicted, photos checked)."""
    hits = sum(len(yolo.predict(str(f), imgsz=imgsz, conf=conf, verbose=False)[0].boxes) > 0
               for f in clean_files)
    return hits, len(clean_files)
