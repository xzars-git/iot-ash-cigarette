"""Vision from the command line (from server/): the build step 3 "done" check, and picking the camera index.

    python -m ashserver.vision --probe          the start check on camera indexes 0-4, to set ASH_CAMERA_INDEX
    python -m ashserver.vision                  open the webcam like the server does, measure once, print the targets
    python -m ashserver.vision --photo X.jpg    the same on a saved 1920x1080 photo (no still check: one frame)

Settings come from the same ASH_* variables as the server (config.py), so what works here works there.
"""
import argparse

import cv2

from ..config import Settings
from . import Vision
from .camera import CameraError, check, open_capture
from .localize import Calibration
from .service import VisionService


def probe(size, indexes=range(5)):
    """For each camera index, what the server's start check says: usable at N fps, or why not."""
    for index in indexes:
        capture = open_capture(index, size)
        try:
            fps, _ = check(capture, size)
            print(f"index {index}: OK, {size[0]}x{size[1]} at {fps:.0f} fps")
        except CameraError as error:
            print(f"index {index}: {error}")
        finally:
            capture.release()


def describe(observation):
    """An Observation as lines a person can check with a ruler."""
    lines = [f"still: {observation.still}  marker: {observation.marker_seen}  ash patches: "
             f"{len(observation.patches_px)}" + (f"  ({observation.reason})" if observation.reason else "")]
    lines += [f"ash {t.conf:.2f} → forward {t.forward_cm:.1f} cm, left {t.left_cm:.1f} cm "
              f"(turn {t.turn_deg:+.0f}°, drive {t.dist_cm:.1f} cm)" for t in observation.targets]
    return lines


def main():
    """--probe, --photo, or one live measurement."""
    parser = argparse.ArgumentParser(prog="python -m ashserver.vision")
    parser.add_argument("--probe", action="store_true", help="list camera indexes 0-4")
    parser.add_argument("--photo", help="measure a saved photo instead of the live webcam")
    args = parser.parse_args()
    settings = Settings.from_env()
    calibration = Calibration.load(settings.calibration)
    if args.probe:
        probe(calibration.image_size)
        return
    if args.photo:
        frame = cv2.imread(args.photo)
        service = VisionService.from_settings(settings, calibration)
        observation = service.observe(frame, frame)   # one photo: still by definition
        service.close()
    else:
        vision = Vision()
        vision.start(settings)
        if vision.reason:
            raise SystemExit(f"vision cannot start: {vision.reason}")
        observation = vision.service.measure()
        vision.stop()
    print("\n".join(describe(observation)))


if __name__ == "__main__":
    main()
