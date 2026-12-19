"""Vision from the command line (from server/): the build step 3 "done" check, and picking the camera.

    python -m ashserver.vision --probe          list the cameras, pick one by number, test it (video mode, fps)
    python -m ashserver.vision                  open the webcam like the server does, measure once, print the targets
    python -m ashserver.vision --photo X.jpg    the same on a saved 1920x1080 photo (no still check: one frame)

Settings come from the same ASH_* variables as the server (config.py), so what works here works there.
"""
import argparse

import cv2

from ..config import Settings
from . import Vision
from .camera import CameraError, camera_names, check, mode_of, open_capture
from .localize import Calibration
from .service import VisionService


def probe(size, ask=input):
    """List the cameras by name, let the person pick one, test only that one (a test takes ~1 s)."""
    try:
        names = camera_names()
    except CameraError as error:   # pygrabber not installed: say what to do, no traceback
        raise SystemExit(str(error)) from error
    if not names:
        print("Windows has no camera (plugged in?)")
        return
    for index, name in enumerate(names):
        print(f"  {index}: {name}")
    index = pick_number(len(names), ask)
    print(f"{names[index]}: {try_camera(index, size)}")
    print(f"To use it, before starting the server:  $env:ASH_CAMERA_NAME = '{names[index]}'")


def pick_number(count, ask=input):
    """Ask until the answer is one of 0..count-1."""
    while True:
        answer = ask(f"Which camera? [0-{count - 1}] ").strip()
        if answer.isdigit() and int(answer) < count:
            return int(answer)


def try_camera(index, size):
    """The server's start check on one camera → "OK, ... fps [MJPG]" or why not, with its video mode."""
    tried = []
    capture = open_capture(index, size, tried)
    for recipe, mode in tried:
        print(f"  asked {recipe}: camera gives {mode}")
    try:
        fps, _ = check(capture, size)
        verdict = f"OK, {size[0]}x{size[1]} at {fps:.0f} fps"
    except CameraError as error:
        verdict = str(error)
    finally:
        mode = mode_of(capture)
        capture.release()
    return f"{verdict} [video mode {mode}]"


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
    parser.add_argument("--probe", action="store_true", help="list the cameras, pick one, test it")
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
