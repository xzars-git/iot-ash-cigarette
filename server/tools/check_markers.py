"""Marker check (Phase 5): how exact is the marker pose on the real webcam, measured from photos alone.

Where it sits
-------------
    ArUco photos (live demo, ArUco purpose) ──▶ MarkerFinder (vision/localize.py, with the lens calibration)
        ──▶ desk_fit(poses) ──▶ report: plane spread (mm), tilt error (deg), desk error it causes (mm)

Why this works without a tape measure: in every photo the marker lies flat on the same desk, and the webcam
does not move. So every measured marker centre should sit on one plane, and every marker's normal should be
that plane's normal. How far they miss is the pose error. The tilt error matters most: localize.py takes the
desk plane from the marker's tilt, so a tilt error of t degrees moves a desk point d mm from the robot by about
d * tan(t). Measured spots in the file names (ARUCO_<time>_x30-y20) would add an absolute check; not needed here.

Usage (from server/):  python -m tools.check_markers <folder with ARUCO_*.jpg> [--calibration c615-1080p]
"""
import argparse
import math
from pathlib import Path

import cv2
import numpy as np

from ashserver.vision.localize import Calibration, MarkerFinder

CALIBRATIONS = Path(__file__).resolve().parents[1] / "calibration"
REACH_MM = 500          # a typical ash patch distance from the robot, to turn tilt error into desk millimetres
GOAL_MM = 30            # the plan's localization goal: under 3 cm
MIN_POSES = 3           # a plane needs three points that are not on one line
OUTLIER_MM = 30         # farther off the desk plane than any pose error seen at 1 m: the webcam moved, or the
                        # paper was lifted. Such photos are dropped and named, not averaged in.


def desk_fit(poses):
    """Fit the desk plane to marker poses (rvec, tvec in mm, camera frame), leaving out the ones far off it.
    → dict: kept (indexes into poses), and for each kept pose off_plane_mm, tilt_deg (marker normal vs desk
    normal) and distance_mm (from the camera). Raises ValueError when fewer than MIN_POSES are left.
    Outliers are found against a rough plane made of medians (of the normals, then of the heights along it),
    which one bad photo cannot move; a least-squares plane could tilt towards a far outlier and hide it."""
    if len(poses) < MIN_POSES:
        raise ValueError(f"need at least {MIN_POSES} photos with the marker, have {len(poses)}")
    centres = np.array([tvec for _, tvec in poses], float)
    normals = np.array([cv2.Rodrigues(np.asarray(rvec, float))[0][:, 2] for rvec, _ in poses])
    rough = np.median(normals, axis=0)
    heights = centres @ (rough / np.linalg.norm(rough))
    kept = np.flatnonzero(np.abs(heights - np.median(heights)) <= OUTLIER_MM)
    if len(kept) < MIN_POSES:
        raise ValueError(f"need at least {MIN_POSES} photos with the marker on the desk, have {len(kept)}")
    return {"kept": kept, **_plane_fit(centres[kept], normals[kept])}


def _plane_fit(centres, normals):
    """Least-squares plane through the centres; each pose's distance from it and its normal's tilt against it."""
    middle = centres.mean(axis=0)
    plane_normal = np.linalg.svd(centres - middle)[2][2]   # direction of least spread = the desk's normal
    if plane_normal @ normals.mean(axis=0) < 0:
        plane_normal = -plane_normal                       # same side as the markers' normals
    # atan2(|cross|, dot), not arccos(dot): arccos loses precision near 0 degrees, the range measured here
    tilt = np.arctan2(np.linalg.norm(np.cross(normals, plane_normal), axis=1), normals @ plane_normal)
    return {"off_plane_mm": np.abs((centres - middle) @ plane_normal), "tilt_deg": np.degrees(tilt),
            "distance_mm": np.linalg.norm(centres, axis=1)}


def measure(folder, finder):
    """Every photo in folder → (names with a marker, their poses as (rvec, tvec), names without one)."""
    names, poses, missed = [], [], []
    for path in sorted(p for p in Path(folder).iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png")):
        pose = finder.find(cv2.imread(str(path)))
        if pose is None:
            missed.append(path.name)
        else:
            names.append(path.name)
            poses.append((pose.rvec, pose.tvec))
    return names, poses, missed


def report(names, missed, fit):
    """Every output line: photos found and left out, spread, tilt, the desk error it predicts, worst photos."""
    kept = [names[i] for i in fit["kept"]]
    dropped = sorted(set(names) - set(kept))
    tilt, off, distance_cm = fit["tilt_deg"], fit["off_plane_mm"], fit["distance_mm"] / 10
    tilt95 = float(np.percentile(tilt, 95))
    desk95 = REACH_MM * math.tan(math.radians(tilt95))
    lines = [f"marker found in {len(names)} of {len(names) + len(missed)} photos"
             + (f"; not found: {', '.join(missed)}" if missed else "")]
    if dropped:
        lines.append(f"more than {OUTLIER_MM} mm off the desk (webcam moved or paper lifted), left out: "
                     + ", ".join(dropped))
    return lines + [
        f"markers used: {len(kept)}, {distance_cm.min():.0f}-{distance_cm.max():.0f} cm from the camera",
        f"off the desk plane: rms {np.sqrt(np.mean(off ** 2)):.1f} mm, max {off.max():.1f} mm",
        f"tilt error: median {np.median(tilt):.2f} deg, 95% under {tilt95:.2f} deg",
        f"desk error it causes {REACH_MM / 10:.0f} cm from the robot: 95% under {desk95:.0f} mm "
        f"(goal {GOAL_MM} mm: {'OK' if desk95 < GOAL_MM else 'TOO BIG'})",
        "worst tilt: " + ", ".join(f"{kept[i]} {tilt[i]:.2f} deg" for i in np.argsort(tilt)[::-1][:3])]


def main():
    """Read the photos, fit the desk, print the report."""
    parser = argparse.ArgumentParser(description="Check marker pose accuracy from photos of a marker on a desk.")
    parser.add_argument("folder")
    parser.add_argument("--calibration", default="c615-1080p", help="name in server/calibration/")
    args = parser.parse_args()
    finder = MarkerFinder(Calibration.load(CALIBRATIONS / f"{args.calibration}.json"))
    try:   # wrong photo size (Calibration.check) or too few markers: a message, not a traceback
        names, poses, missed = measure(args.folder, finder)
        fit = desk_fit(poses)
    except ValueError as error:
        raise SystemExit(str(error))
    print("\n".join(report(names, missed, fit)))


if __name__ == "__main__":
    main()
