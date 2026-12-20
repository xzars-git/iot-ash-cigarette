"""Builds the pictures and numbers the interview deck shows (web/src/deck/slides.ts) from the real project files.

The sources are git-ignored (the dataset, the YOLO runs), so the deck gets small, committed copies instead:

    ml/ash-webcam/processed/train/{images,labels}  ──▶ web/public/deck/dataset.jpg      (photos + hand-drawn outlines)
                                                   ──▶ web/public/deck/desk.jpg         (one desk, the problem slide)
    ml/ash-webcam/runs/<run 5>/val_batch0_pred.jpg ──▶ web/public/deck/predictions.jpg  (the model on val photos)
    server/calibration/c615-1080p_coverage.png     ──▶ web/public/deck/chessboard.jpg   (every corner it found)
    ml/ash-webcam/runs/<run 5>/results.csv         ──▶ web/src/deck/training.json       (val scores per epoch)

Run from the repo root after a new training run or calibration: `python ml/tools/deck_figures.py`.
"""
import csv
import json
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "ml/ash-webcam/processed/train"
RUN = ROOT / "ml/ash-webcam/runs/train-yolo11n-seg-live"  # run 5, the model the server uses
OUT = ROOT / "web/public/deck"
ACCENT_BGR = (14, 83, 217)  # the web app's --accent #d9530e, so the outlines match the page
TILE = (480, 270)  # 16:9, the webcam's shape
WIDTH = 1280  # wide enough for a half-screen figure on a 2x display, small enough to stay < 300 kB


def outlined(image_path: Path, label_path: Path, size: tuple[int, int] = TILE) -> np.ndarray:
    """One photo shrunk to a tile, with its labeled ash outlines drawn on it.

    YOLO seg labels are `class x1 y1 x2 y2 ...` in 0..1 of the photo, so scaling by the tile size places them
    directly; an empty label file is a clean desk and stays unmarked.
    """
    tile = cv2.resize(cv2.imread(str(image_path)), size, interpolation=cv2.INTER_AREA)
    scale = np.array(size, dtype=np.float32)
    for line in label_path.read_text().split("\n"):
        values = line.split()[1:]
        if values:
            points = (np.array(values, dtype=np.float32).reshape(-1, 2) * scale).astype(np.int32)
            cv2.polylines(tile, [points], True, ACCENT_BGR, 2, cv2.LINE_AA)
    return tile


def pick(split: str, prefix: str, count: int, clean: bool) -> list[Path]:
    """`count` photos of one camera, evenly spread over the session (not the first few, which are near copies)."""
    labels = sorted(p for p in (DATA / "labels" / split).glob(f"{prefix}*.txt") if (p.stat().st_size == 0) == clean)
    step = max(len(labels) // count, 1)
    return labels[::step][:count]


def dataset_sheet() -> None:
    """A 4 x 3 contact sheet: phone (MVIMG) and webcam (CAP) photos with their outlines, plus two clean desks (LIVE).

    The clean desks are in on purpose: they are how the model learns what is *not* ash (0 / 32 false alarms).
    """
    labels = pick("train", "MVIMG", 4, False) + pick("train", "CAP", 6, False) + pick("train", "LIVE", 2, True)
    tiles = [outlined(DATA / "images/train" / f"{p.stem}.jpg", p) for p in labels]
    rows = [np.hstack(tiles[i:i + 4]) for i in range(0, 12, 4)]
    save(np.vstack(rows), "dataset.jpg")


def desk_photo() -> None:
    """One webcam photo of the real desk with its ash outlined, big: the problem, before any code."""
    label = pick("train", "CAP", 3, False)[1]
    save(outlined(DATA / "images/train" / f"{label.stem}.jpg", label, (WIDTH, WIDTH * 9 // 16)), "desk.jpg")


def save(image: np.ndarray, name: str) -> None:
    """Writes a JPEG at most WIDTH wide (quality 78: no visible blocks, a third of the size of 95)."""
    if image.shape[1] > WIDTH:
        image = cv2.resize(image, (WIDTH, round(image.shape[0] * WIDTH / image.shape[1])), interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(OUT / name), image, [cv2.IMWRITE_JPEG_QUALITY, 78])


def training_curve() -> None:
    """The val mask scores of every epoch, rounded to 3 places: what the deck's chart draws."""
    with open(RUN / "results.csv", newline="") as file:
        rows = [{key.strip(): value for key, value in row.items()} for row in csv.DictReader(file)]
    columns = {"map50": "metrics/mAP50(M)", "precision": "metrics/precision(M)", "recall": "metrics/recall(M)"}
    curve = {"run": "run 5 (yolo11n-seg, live)"}
    curve.update({key: [round(float(row[name]), 3) for row in rows] for key, name in columns.items()})
    (ROOT / "web/src/deck/training.json").write_text(json.dumps(curve) + "\n")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    dataset_sheet()
    desk_photo()
    save(cv2.imread(str(RUN / "val_batch0_pred.jpg")), "predictions.jpg")
    save(cv2.imread(str(ROOT / "server/calibration/c615-1080p_coverage.png")), "chessboard.jpg")
    training_curve()
    print("wrote", ", ".join(p.name for p in sorted(OUT.iterdir())), "and training.json")
