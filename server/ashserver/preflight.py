"""Preflight: one command that checks everything the simulation needs, in order, and says what to fix.

    python -m ashserver.preflight        (from server/; reads the same ASH_* settings as the server)

Where it sits: run it before `python -m ashserver`. It checks, in the order a fix depends on:
    1 Python packages ─▶ 2 model file ─▶ 3 lens calibration ─▶ 4 Mosquitto ─▶ 5 the webcam (name, MJPEG, fps)
Each line is OK or FIX with the exact thing to do. When all pass it prints the start steps, so nobody has to
guess what comes next. Why a separate command: the server itself starts even with parts missing (it reports
them in /api/status), which is right for a server but a poor first-run guide.
"""
import importlib.util
import socket
import sys
from dataclasses import dataclass

from .config import Settings

PACKAGES = {   # import name → how to install it (run from server/, where preflight runs)
    "ashvision": "python -m pip install -e ../shared",
    "fastapi": "python -m pip install -r requirements.txt",
    "websockets": "python -m pip install -r requirements.txt",
    "aiomqtt": "python -m pip install -r requirements.txt",
    "ultralytics": "python -m pip install -r requirements-vision.txt",
    **({"pygrabber": "python -m pip install -r requirements-vision.txt"} if sys.platform == "win32" else {}),
}

START_STEPS = """\
Everything is ready. Start the simulation:
  1. Terminal 1 (server/):  cmd:         set ASH_SIM=1 && python -m ashserver
                            PowerShell:  $env:ASH_SIM = '1'; python -m ashserver
     Wait for "vision on" and "connected to broker" in the log.
  2. Put the paper marker (ArUco ID 7) flat on the desk where the robot starts, and some ash in view.
     Keep your hands out of the picture.
  3. Terminal 2 (server/):  python -m tools.watch --clean
     Expect: SEEN ... ash patches, MISSION ... DRIVING, cmd/goto, ack, SWEEPING, then JOB 1 done: desk clean.
  4. Stop with Ctrl-C in terminal 1 (it should stop at once). Next try: POST /api/sim/reset (http://127.0.0.1:8000/docs).
"""


@dataclass(frozen=True)
class Check:
    """One line of the checklist: fix says what to do when ok is False."""
    name: str
    ok: bool
    detail: str
    fix: str = ""


def check_packages(find=importlib.util.find_spec):
    """All Python packages installed? The fix lists each missing install command once."""
    missing = [name for name in PACKAGES if find(name) is None]
    if not missing:
        return Check("Python packages", True, "all installed")
    commands = dict.fromkeys(PACKAGES[name] for name in missing)   # keeps order, drops repeats
    return Check("Python packages", False, f"missing: {', '.join(missing)}", "  then  ".join(commands))


def check_file(name, path, fix):
    """A file the server needs exists."""
    return Check(name, True, str(path)) if path.is_file() else Check(name, False, f"not found: {path}", fix)


def check_broker(host, port):
    """Something accepts connections on the MQTT port (Mosquitto)."""
    try:
        socket.create_connection((host, port), timeout=1).close()
        return Check("Mosquitto", True, f"{host}:{port} answers")
    except OSError:
        return Check("Mosquitto", False, f"nothing answers on {host}:{port}",
                     "install it (mosquitto.org/download), then in an admin terminal: net start mosquitto")


def check_camera(settings, size):
    """The webcam is there by name and passes the server's start check (MJPEG, 15+ fps, real picture)."""
    from .vision.camera import CameraError, camera_names, pick_index, try_camera   # needs cv2 + pygrabber
    try:
        index = pick_index(settings.camera_name, camera_names()) if settings.camera_name else settings.camera_index
    except CameraError as error:
        return Check("Webcam", False, str(error), "plug in the C615, or set ASH_CAMERA_NAME to the name listed")
    ok, verdict, tried = try_camera(index, size)
    if ok:
        return Check("Webcam", True, f"index {index}: {verdict}")
    attempts = "; ".join(f"{recipe} → {mode}" for recipe, mode in tried)
    return Check("Webcam", False, f"index {index}: {verdict} (MJPEG asked: {attempts})",
                 "close every app using the webcam (OBS, live demo, Zoom), replug it; if it stays YUY2, send this output")


def run(settings):
    """Every check, in order. The webcam check needs the packages and the calibration, so it waits for them."""
    packages = check_packages()
    calibration = check_file("Lens calibration", settings.calibration, "git pull (server/calibration/ is in git)")
    if packages.ok and calibration.ok:
        from .vision.localize import Calibration
        webcam = check_camera(settings, Calibration.load(settings.calibration).image_size)
    else:
        webcam = Check("Webcam", False, "not checked yet", "fix the packages / calibration above first")
    return [packages, check_file("Model file", settings.weights, "git pull (the model is in git)"), calibration,
            check_broker(settings.broker_host, settings.broker_port), webcam]


def report(checks):
    """The checklist as text, plus the start steps when everything passed."""
    lines = []
    for number, item in enumerate(checks, 1):
        lines.append(f" {number}. [{'OK ' if item.ok else 'FIX'}] {item.name:<17} {item.detail}")
        if not item.ok:
            lines.append(f"        -> {item.fix}")
    if all(item.ok for item in checks):
        lines.append("\n" + START_STEPS)
    else:
        lines.append(f"\n{sum(not item.ok for item in checks)} to fix. Do the -> steps, then run this again.")
    return "\n".join(lines)


if __name__ == "__main__":
    settings = Settings.from_env()
    print(f"Ash Sweeper preflight (camera: {settings.camera_name or f'index {settings.camera_index}'})\n")
    print(report(run(settings)))
