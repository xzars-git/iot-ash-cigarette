"""The webcam: one thread reads it and keeps only the newest frame. The vision service is its only user.

Where it sits
-------------
    cv2.VideoCapture (DirectShow, MJPEG, 1920x1080) ─▶ Camera thread ─▶ newest() ─▶ service.measure()

Which camera: by name (Settings.camera_name, "C615" by default: the lens calibration is for that webcam), because
the index changes between PCs and when a USB camera is replugged. pygrabber reads the names in DirectShow's order,
the same order OpenCV's DirectShow indexes use.

Why the start checks: the live demo's first laptop run showed a black picture at 5 fps (wrong camera index, slow
raw mode), and nothing said so. start() refuses, with the reason, a frame size other than the calibration's, a
rate under MIN_FPS, or an almost black picture, so the same mistake cannot hide behind "no ash found".
"""
import threading
import time

import cv2
import numpy as np
from ashvision.patches import is_almost_black

MIN_FPS = 15        # below this the still check and the robot's 1 s steps get stale pictures
WARMUP_FRAMES = 5   # DirectShow delivers the first frames slowly while the exposure settles; not counted
TIMED_FRAMES = 30   # ~1 s at 30 fps: enough to tell 30 from 5


class CameraError(RuntimeError):
    """The camera cannot be used; the message says why (shown in /api/status)."""


def camera_names():
    """The video devices Windows has, in DirectShow index order (pygrabber, Windows only)."""
    try:
        from pygrabber.dshow_graph import FilterGraph
    except ImportError as error:
        raise CameraError("pip install pygrabber (server/requirements-vision.txt) to pick the camera by name, "
                          "or set ASH_CAMERA_NAME to empty and ASH_CAMERA_INDEX to its index") from error
    return FilterGraph().get_input_devices()


def pick_index(name, names):
    """Index of the first device whose name contains `name` (any case). Raises CameraError listing what exists."""
    for index, device in enumerate(names):
        if name.lower() in device.lower():
            return index
    raise CameraError(f"no camera named like {name!r}; Windows has: {', '.join(names) or 'none'} (plugged in?)")


# Ways to ask DirectShow for MJPEG at full size. Drivers and OpenCV versions disagree on the order that works:
# some keep the format only when it comes before the size, some only after. open_capture tries them in turn.
FOURCC, WIDTH, HEIGHT, FPS = cv2.CAP_PROP_FOURCC, cv2.CAP_PROP_FRAME_WIDTH, cv2.CAP_PROP_FRAME_HEIGHT, cv2.CAP_PROP_FPS
RECIPES = {"MJPG, then size": (FOURCC, WIDTH, HEIGHT),
           "size, then MJPG": (WIDTH, HEIGHT, FOURCC),
           "size, 30 fps, then MJPG": (WIDTH, HEIGHT, FPS, FOURCC)}


def open_capture(index, size, tried=None, video_capture=cv2.VideoCapture):
    """OpenCV capture of camera `index` at `size` (width, height), in MJPEG when the camera takes it.
    Why MJPEG: in its raw mode (YUY2) a C615 manages ~5 fps at 1080p on any USB port.
    Tries each recipe on a fresh open and keeps the first the camera reports as MJPG; if none does, the last one
    (the start check then says it is too slow). `tried` collects (recipe, mode) for --probe."""
    values = {FOURCC: cv2.VideoWriter_fourcc(*"MJPG"), WIDTH: size[0], HEIGHT: size[1], FPS: 30}
    for recipe, steps in RECIPES.items():
        capture = video_capture(index, cv2.CAP_DSHOW)
        for prop in steps:
            capture.set(prop, values[prop])
        mode = mode_of(capture)
        if tried is not None:
            tried.append((recipe, mode))
        if mode == "MJPG" or recipe == list(RECIPES)[-1]:
            return capture
        capture.release()


def mode_of(capture):
    """The format the camera really delivers, e.g. "MJPG" or "YUY2" (shown by --probe)."""
    code = int(capture.get(cv2.CAP_PROP_FOURCC))
    return "".join(chr((code >> 8 * i) & 0xFF) for i in range(4)).strip(chr(0)) or "unknown"


def check(capture, size):
    """Read warm-up and timed frames → (measured fps, last frame); raise CameraError when they are unusable.
    fps counts only frames that differ from the one before: a virtual camera (OBS) or a camera held by another
    app hands back the same picture at 60 reads/s, and counting reads let it pass as a fast webcam."""
    frame = previous = start = None
    new_frames = 0
    for count in range(WARMUP_FRAMES + TIMED_FRAMES):
        if count == WARMUP_FRAMES:
            start = time.perf_counter()
        ok, frame = capture.read()
        if not ok:
            raise CameraError("the camera gives no picture (unplugged, or in use by another app?)")
        if count >= WARMUP_FRAMES and (previous is None or not np.array_equal(frame, previous)):
            new_frames += 1   # real sensors add noise, so a real new frame never equals the last one
        previous = frame
    fps = new_frames / (time.perf_counter() - start)
    got = (frame.shape[1], frame.shape[0])
    if got != tuple(size):
        raise CameraError(f"camera gives {got[0]}x{got[1]}, the lens calibration is for {size[0]}x{size[1]}")
    if new_frames <= 1:
        raise CameraError("the picture never changes: a virtual camera (OBS?) or a webcam held by another app; "
                          "pick another index (python -m ashserver.vision --probe)")
    if fps < MIN_FPS:
        raise CameraError(f"camera runs at {fps:.0f} fps, needs {MIN_FPS}+ (another camera index, or a USB 3 port?)")
    if is_almost_black(frame):
        raise CameraError("the picture is almost black (lens cover, IR camera, dark room?)")
    return fps, frame


def try_camera(index, size):
    """The server's start check on one camera, for --probe and preflight → (ok, verdict with the video mode,
    [(recipe, mode)] for each MJPEG request tried). Opens and releases the camera."""
    tried = []
    capture = open_capture(index, size, tried)
    try:
        fps, _ = check(capture, size)
        ok, verdict = True, f"OK, {size[0]}x{size[1]} at {fps:.0f} fps"
    except CameraError as error:
        ok, verdict = False, str(error)
    finally:
        mode = mode_of(capture)
        capture.release()
    return ok, f"{verdict} [video mode {mode}]", tried


class Camera:
    """start() checks the camera and starts the reader thread; newest() is safe from any thread.

    Sleep: a webcam that nobody asks for need not run all day (heat, CPU, USB traffic, the light, privacy). tend() puts
    an idle camera to sleep (released), and newest() wakes it with the same start checks as the first start, so the
    consumers (measure, the Live picture) need no change. The wake costs about a second, so the first picture after
    a sleep is that much later."""

    def __init__(self, index, size, opener=open_capture):
        self.index, self.size, self.opener = index, tuple(size), opener
        self.lock = threading.Lock()
        self.frame, self.frame_id, self.fps, self.error = None, 0, 0.0, "not started"
        self.capture = self.thread = None
        self.running = False
        self.sleeping = False
        self.last_used = time.monotonic()   # when newest() was last called: what "idle" is measured from
        self.wake_lock = threading.Lock()   # two threads asking for a picture must not both reopen the camera

    def start(self):
        """Open, check (raises CameraError), then keep reading on a daemon thread."""
        self.capture = self.opener(self.index, self.size)
        try:
            self.fps, frame = check(self.capture, self.size)
        except CameraError as error:
            self.capture.release()
            self.error = str(error)
            raise
        self._keep(frame)
        self.error, self.running = "", True
        self.thread = threading.Thread(target=self._read_loop, name="camera", daemon=True)
        self.thread.start()

    def _read_loop(self):
        while self.running:
            ok, frame = self.capture.read()
            if not ok:
                self.error = "the camera stopped giving pictures (unplugged?)"
                break
            self._keep(frame)

    def _keep(self, frame):
        with self.lock:
            self.frame, self.frame_id = frame, self.frame_id + 1

    def newest(self):
        """→ (frame id, BGR frame), or (0, None) before the first picture. Wakes a sleeping camera first (about 1 s);
        when it cannot wake, there is no picture: the one from before the sleep is never handed out as new."""
        self.last_used = time.monotonic()
        if self.sleeping:
            self._wake()
        with self.lock:
            return self.frame_id, self.frame

    def stop(self):
        """Stop the reader and release the camera, so another app (the live demo) can open it."""
        self.running = False
        if self.thread is not None:
            self.thread.join(timeout=2)
        if self.capture is not None:
            self.capture.release()

    def tend(self, idle_s):
        """Housekeeping, called every ~30 s off the event loop (Vision.keep_camera): put a camera nobody asked for in
        `idle_s` seconds to sleep (0 = never), and heal a fault: a wake that failed, or a reader that died because
        the webcam was unplugged or another app took it, is tried again here, so closing that app is enough."""
        if self.sleeping and self.error:
            self._wake()
        elif self.running and self.error:
            self._sleep()
            self._wake()
        elif self.running and idle_s > 0 and time.monotonic() - self.last_used > idle_s:
            self._sleep()

    def _sleep(self):
        self.stop()
        with self.lock:
            self.frame = None   # an old picture must not look new after the wake
        self.sleeping = True

    def _wake(self):
        """Reopen with the start checks. On a refusal the reason stays in `error` (shown in /api/status) and the camera
        stays asleep, so the next newest() or tend() tries again."""
        with self.wake_lock:
            if not self.sleeping:
                return   # another thread woke it while this one waited
            try:
                self.start()
            except CameraError:
                return
            self.sleeping = False
