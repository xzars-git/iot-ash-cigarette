"""Webcam capture for real-camera training photos: live preview, and auto mode saves one photo
each time the desk scene settles into something new.

Where it sits
-------------
    webcam ─▶ frame ─▶ analysis_image (small, grey, blurred) ─▶ SettleDetector.update ─┐
                 └───────────────────────── full-size frame ◀─────── save? ◀─────────┘
                                                   │ (background thread, JPEG q95)
        normal:  <raw_dirs.live>/<session>/CAP_YYYYMMDD_HHMMSS.jpg   one session = one group (dedupe.py)
        clean:   <raw_dirs.clean>/LIVE_YYYYMMDD_HHMMSS.jpg           counted as clean desks by train.py
    Then the usual pipeline: dedupe.py ─▶ annotator ─▶ train.py.

Why "settled": you drop ash and pull your hand away; once the picture has been still for
--still-s, it is saved once. Each new desk setup gives exactly one sharp photo with no hand in it.
A session named test-... is held out as the exam for this camera (dataset.py); its clean photos
stay in the session folder so they stay in test too (mark them clean in the annotator with Enter).

Keys: A auto on/off · Space save now · C clean mode on/off · Q or Esc quit.
Usage (from ml/tools):  python capture.py ash-webcam --session day-01 [--camera 0]
                        [--still-s 1.0] [--min-change 0.001] [--motion 0.01]
The three thresholds are calibration knobs: the overlay shows the live values, tune them on your desk.
"""
import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[2]
REQUEST_SIZE = (3840, 2160)   # ask for 4K; the driver falls back to the largest size it supports
ANALYSIS_WIDTH = 480          # a speck (~5-20 px at 1080p+) is still 1-5 px here; 20x fewer pixels to compare
PIXEL_DELTA = 25              # grey levels; sensor noise after the blur stays below this, a speck does not
PREVIEW_WIDTH = 1280
JPEG_QUALITY = 95


def change_fraction(a, b):
    """Share of pixels (0..1) that differ by more than PIXEL_DELTA between two analysis images.
    A share, not a mean difference: a few dark specks barely move the mean but do flip pixels."""
    return float((cv2.absdiff(a, b) > PIXEL_DELTA).mean())


def analysis_image(frame):
    """Full-size BGR frame → small blurred grey image, so noise does not count as change."""
    small = cv2.resize(frame, (ANALYSIS_WIDTH, frame.shape[0] * ANALYSIS_WIDTH // frame.shape[1]),
                       interpolation=cv2.INTER_AREA)
    return cv2.GaussianBlur(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY), (5, 5), 0)


class SettleDetector:
    """Decides when auto mode saves: the scene was still for `still_s` seconds and differs from the
    last saved photo by at least `min_change`. Frame-to-frame change above `motion` means something
    is moving (a hand), which restarts the still timer. Pure: unit-tested with synthetic frames."""

    def __init__(self, still_s, min_change, motion):
        self.still_s, self.min_change, self.motion = still_s, min_change, motion
        self.previous = self.still_since = self.last_saved = None
        self.motion_now = self.change_now = 0.0   # last measured values, shown on the overlay

    def update(self, small, now):
        """Feed one analysis image taken at time `now` (s). → True if this frame should be saved."""
        self.motion_now = 1.0 if self.previous is None else change_fraction(small, self.previous)
        self.previous = small
        if self.motion_now > self.motion:
            self.still_since = now
            return False
        self.change_now = 1.0 if self.last_saved is None else change_fraction(small, self.last_saved)
        if now - self.still_since < self.still_s or self.change_now < self.min_change:
            return False
        self.last_saved = small
        return True

    def mark_saved(self, small):
        """A manual save counts too, so auto mode does not save the same scene again."""
        self.last_saved = small


def open_camera(index):
    """Open the webcam at the largest size it supports. Exits with a hint if no frame comes."""
    camera = cv2.VideoCapture(index)
    camera.set(cv2.CAP_PROP_FRAME_WIDTH, REQUEST_SIZE[0])
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, REQUEST_SIZE[1])
    ok, frame = camera.read()
    if not ok:
        raise SystemExit(f"No frame from camera {index}. Is another app using it? Try --camera 1.")
    print(f"camera {index}: {frame.shape[1]} x {frame.shape[0]}")
    return camera


def target(raw_dirs, session, clean):
    """→ (folder, file prefix) for the next photo. Clean photos of a test- session stay in it."""
    if clean and not session.startswith("test-"):
        return ROOT / raw_dirs["clean"], "LIVE"
    return ROOT / raw_dirs["live"] / session, "CAP"


class Saver:
    """Writes JPEGs on a background thread, so a 4K encode never freezes the preview."""

    def __init__(self):
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.count = 0
        self.last_path = None   # the file may not exist yet while it is still queued

    def save(self, frame, folder, prefix):
        """Queue one photo. → status text. Names have 1 s resolution and a _1 suffix would mark the
        photo as a burst copy (dedupe.py), so a second photo in the same second is skipped."""
        path = folder / f"{prefix}_{datetime.now():%Y%m%d_%H%M%S}.jpg"
        if path == self.last_path or path.exists():
            return "skipped: one photo per second"
        self.last_path = path
        folder.mkdir(parents=True, exist_ok=True)
        self.pool.submit(cv2.imwrite, str(path), frame.copy(), [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])
        self.count += 1
        return f"saved {path.name}"

    def close(self):
        """Wait for queued photos to finish writing."""
        self.pool.shutdown(wait=True)


def draw_overlay(frame, auto, clean, saver, detector, status):
    """Scaled-down preview with the mode, counts and live calibration values written on it."""
    preview = cv2.resize(frame, (PREVIEW_WIDTH, frame.shape[0] * PREVIEW_WIDTH // frame.shape[1]))
    lines = [f"AUTO {'on' if auto else 'off'} | CLEAN {'on' if clean else 'off'} | saved {saver.count}",
             f"motion {detector.motion_now:.4f} (> {detector.motion} = moving)   "
             f"change {detector.change_now:.4f} (>= {detector.min_change} = new)", status]
    for i, text in enumerate(lines):
        cv2.putText(preview, text, (12, 30 + 28 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 4)
        cv2.putText(preview, text, (12, 30 + 28 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
    return preview


def run(camera, raw_dirs, args):
    """Preview loop: read, analyse, save when settled or asked, handle keys, until Q or Esc."""
    detector = SettleDetector(args.still_s, args.min_change, args.motion)
    saver, auto, clean, status = Saver(), True, False, "A auto · Space save · C clean · Q quit"
    try:
        while True:
            ok, frame = camera.read()
            if not ok:
                print("Camera stopped sending frames (unplugged or taken by another app).")
                break
            small = analysis_image(frame)
            settled = detector.update(small, time.monotonic())
            key = cv2.waitKey(1) & 0xFF
            if (auto and settled) or key == ord(" "):
                status = saver.save(frame, *target(raw_dirs, args.session, clean))
                detector.mark_saved(small)
            elif key == ord("a"):
                auto = not auto
            elif key == ord("c"):
                clean = not clean
            elif key in (ord("q"), 27):
                break
            cv2.imshow("capture", draw_overlay(frame, auto, clean, saver, detector, status))
    finally:
        saver.close()
        camera.release()
        cv2.destroyAllWindows()
    print(f"{saver.count} photos saved. Next: python -I dedupe.py {args.model}")


def main():
    """Parse the flags, check the session name, open the camera and run the preview loop."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("model")
    parser.add_argument("--session", required=True, help="folder name, e.g. day-01; test-... = held-out exam")
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--still-s", type=float, default=1.0, help="seconds still before an auto save")
    parser.add_argument("--min-change", type=float, default=0.001, help="share of pixels new vs last save")
    parser.add_argument("--motion", type=float, default=0.01, help="share of pixels changing = moving")
    args = parser.parse_args()
    if not args.session.replace("-", "").replace("_", "").isalnum():
        raise SystemExit("--session: letters, digits, - and _ only (it becomes a folder name)")
    config = json.loads((ROOT / "ml" / args.model / "model.json").read_text(encoding="utf-8"))
    run(open_camera(args.camera), config["raw_dirs"], args)


if __name__ == "__main__":
    main()
