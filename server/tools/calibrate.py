"""Lens calibration (Phase 5, once per webcam and resolution): chessboard photos → camera matrix + distortion.

Where it sits
-------------
    ~20 photos of the printed board ──▶ calibrate.py ──▶ server/calibration/<name>.json ──▶ vision/localize.py
                                                    └──▶ <name>_coverage.png (where the board was in the pictures)

Why it matters: solvePnP turns the marker's pixels into millimetres through this matrix. A lens model fitted
only from the centre of the picture is wrong at the edges, so the coverage map shows which zones still need
photos. The result holds only for the resolution it was shot at, so it is stored with the picture size.

Usage (from server/):  python tools/calibrate.py <folder with photos> --name c615-1080p
Board: localization/print/chessboard_A4.pdf (10 x 7 squares of 25 mm → 9 x 6 inner corners).
"""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

import cv2
import numpy as np

PATTERN = (9, 6)        # inner corners of the printed 10 x 7 board
SQUARE_MM = 25.0
MIN_PHOTOS = 10         # fewer and the 9 lens numbers are fitted from too little geometry
ZONES = 3               # coverage grid: 3 x 3 zones of the picture
GOOD_RMS_PX = 1.0       # typical webcam result is 0.2-0.6 px; above 1 px something is off (blur, bent paper)
OUT = Path(__file__).resolve().parents[1] / "calibration"


def find_corners(gray):
    """The 54 inner corners of the board (float32, shape 54 x 1 x 2), or None when the whole board is not seen.
    The SB detector is used because it is more accurate than the classic one and needs no subpixel step."""
    found, corners = cv2.findChessboardCornersSB(gray, PATTERN, flags=cv2.CALIB_CB_NORMALIZE_IMAGE
                                                 | cv2.CALIB_CB_EXHAUSTIVE | cv2.CALIB_CB_ACCURACY)
    return corners if found else None


def board_points():
    """The inner corners on the paper in millimetres (z = 0), in the detector's row-by-row order."""
    grid = np.zeros((PATTERN[0] * PATTERN[1], 3), np.float32)
    grid[:, :2] = np.mgrid[0:PATTERN[0], 0:PATTERN[1]].T.reshape(-1, 2) * SQUARE_MM
    return grid


def calibrate(corner_sets, image_size):
    """Fit the lens from several photos' corners. image_size = (width, height).
    → dict ready for JSON: camera_matrix, dist_coeffs, rms_px and each photo's own error in pixels."""
    objects = [board_points()] * len(corner_sets)
    rms, matrix, dist, rvecs, tvecs = cv2.calibrateCamera(objects, corner_sets, image_size, None, None)
    errors = []
    for obj, corners, rvec, tvec in zip(objects, corner_sets, rvecs, tvecs):
        projected, _ = cv2.projectPoints(obj, rvec, tvec, matrix, dist)
        errors.append(float(np.sqrt(np.mean(np.sum((projected - corners) ** 2, axis=2)))))
    return {"image_size": list(image_size), "camera_matrix": matrix.tolist(), "dist_coeffs": dist.ravel().tolist(),
            "rms_px": float(rms), "photo_errors_px": errors}


def coverage(corner_sets, image_size):
    """Which of the ZONES x ZONES picture zones contain board corners → (zone counts, picture of all corners)."""
    w, h = image_size
    counts = np.zeros((ZONES, ZONES), int)
    canvas = np.full((h, w, 3), 255, np.uint8)
    for corners in corner_sets:
        for x, y in corners.reshape(-1, 2):
            counts[min(int(y * ZONES / h), ZONES - 1), min(int(x * ZONES / w), ZONES - 1)] += 1
            cv2.circle(canvas, (int(x), int(y)), 3, (200, 90, 20), -1)
    for i in range(1, ZONES):
        cv2.line(canvas, (w * i // ZONES, 0), (w * i // ZONES, h), (0, 0, 0), 2)
        cv2.line(canvas, (0, h * i // ZONES), (w, h * i // ZONES), (0, 0, 0), 2)
    return counts, canvas


def load_photos(folder):
    """Every photo in folder with its corners → (names, corner_sets, image_size, rejected names).
    Photos of another size are rejected: one calibration fits one resolution."""
    names, corner_sets, rejected, size = [], [], [], None
    for path in sorted(p for p in Path(folder).iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png")):
        gray = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
        if gray is None:
            rejected.append(f"{path.name} (unreadable)")
            continue
        this_size = (gray.shape[1], gray.shape[0])
        size = size or this_size
        corners = find_corners(gray) if this_size == size else None
        if corners is None:
            rejected.append(path.name + ("" if this_size == size else f" (size {this_size}, expected {size})"))
            continue
        names.append(path.name)
        corner_sets.append(corners)
    return names, corner_sets, size, rejected


def main():
    """Load the photos, calibrate, save the JSON and the coverage picture, print what to improve."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path, help="folder with the chessboard photos")
    parser.add_argument("--name", required=True, help="camera + resolution, e.g. c615-1080p")
    args = parser.parse_args()
    names, corner_sets, size, rejected = load_photos(args.folder)
    print(f"board found in {len(names)} photos" + (f"; not used: {', '.join(rejected)}" if rejected else ""))
    if len(names) < MIN_PHOTOS:
        sys.exit(f"need at least {MIN_PHOTOS} photos with the whole board visible, have {len(names)}")
    result = {"camera": args.name, "date": date.today().isoformat(), "photos": names,
              **calibrate(corner_sets, size)}
    counts, canvas = coverage(corner_sets, size)
    OUT.mkdir(exist_ok=True)
    (OUT / f"{args.name}.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    cv2.imwrite(str(OUT / f"{args.name}_coverage.png"), canvas)
    report(result, counts)


def report(result, counts):
    """Print the result and what to fix: error too high, worst photos, picture zones with no corners."""
    m = result["camera_matrix"]
    print(f"saved {OUT / result['camera']}.json  |  fx {m[0][0]:.0f}  fy {m[1][1]:.0f}  "
          f"centre ({m[0][2]:.0f}, {m[1][2]:.0f})  |  error {result['rms_px']:.2f} px")
    if result["rms_px"] > GOOD_RMS_PX:
        print(f"error above {GOOD_RMS_PX} px: check the worst photos for blur or bent paper, delete them, run again")
    worst = sorted(zip(result["photo_errors_px"], result["photos"]), reverse=True)[:3]
    print("worst photos: " + ", ".join(f"{name} {err:.2f} px" for err, name in worst))
    empty = [f"row {r + 1} col {c + 1}" for r in range(ZONES) for c in range(ZONES) if counts[r, c] == 0]
    if empty:
        print("no board corners in picture zone(s): " + ", ".join(empty) + ". Add photos with the board there.")


if __name__ == "__main__":
    main()
