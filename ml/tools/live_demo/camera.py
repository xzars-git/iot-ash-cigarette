"""Camera input through Qt Multimedia: list cameras by name, list their modes, hand out the newest frame.

Where it sits
-------------
    QCamera ─▶ QVideoSink ─▶ CameraSource._on_frame (to BGR numpy) ─▶ newest() ◀── model thread, window

Why Qt and not OpenCV: OpenCV on Windows only knows camera numbers, so index 0 can be an IR or virtual
camera (v1 showed a black picture that way), and it picks a slow raw mode on its own. Qt gives names and every
mode with its fps and pixel format, so the user picks the right camera and a fast mode.
"""
import threading
from typing import NamedTuple

import numpy as np
from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QImage
from PySide6.QtMultimedia import QCamera, QMediaCaptureSession, QMediaDevices, QVideoFrameFormat, QVideoSink

# Compressed modes first: USB 2 webcams send MJPEG at 30 fps where raw YUY2 at the same size drops to ~5 fps.
FORMAT_PREFERENCE = {"MJPEG": 0, "NV12": 1, "YUY2": 2}
PIXEL_NAMES = {QVideoFrameFormat.PixelFormat.Format_Jpeg: "MJPEG", QVideoFrameFormat.PixelFormat.Format_YUYV: "YUY2",
               QVideoFrameFormat.PixelFormat.Format_NV12: "NV12"}
MAX_PIXELS = 1920 * 1080   # bigger frames cost CPU to convert and the model sees 1280 px anyway


class Mode(NamedTuple):
    """One camera mode as shown in the picker; fmt is the QCameraFormat handed back to Qt."""
    width: int
    height: int
    fps: int
    pixel: str
    fmt: object

    @property
    def label(self):
        return f"{self.width}×{self.height} · {self.fps} fps · {self.pixel}"


def mode_options(formats):
    """QCameraFormat list → [Mode], one per size and fps, fastest pixel format kept, biggest first."""
    best = {}
    for fmt in formats:
        size = fmt.resolution()
        pixel = PIXEL_NAMES.get(fmt.pixelFormat(), fmt.pixelFormat().name.removeprefix("Format_"))
        mode = Mode(size.width(), size.height(), round(fmt.maxFrameRate()), pixel, fmt)
        key = mode[:3]
        if key not in best or FORMAT_PREFERENCE.get(pixel, 9) < FORMAT_PREFERENCE.get(best[key].pixel, 9):
            best[key] = mode
    return sorted(best.values(), key=lambda m: (m.width * m.height, m.fps), reverse=True)


def default_mode(modes):
    """Index of the largest mode at 25+ fps that is not bigger than 1080p; else the first ≤ 1080p; else 0.
    Why: smooth video matters more than pixels the model will shrink anyway."""
    small_enough = [i for i, m in enumerate(modes) if m.width * m.height <= MAX_PIXELS]
    smooth = [i for i in small_enough if modes[i].fps >= 25]
    return (smooth or small_enough or [0])[0]


def mode_index(modes, size):
    """Index of the fastest mode with exactly this (width, height), or None. modes are sorted fastest first
    within a size, so the first match wins. Why exact: a lens calibration fits one resolution only."""
    return next((i for i, m in enumerate(modes) if (m.width, m.height) == tuple(size)), None)


def pick_mode(modes, size=None):
    """Mode to open for a purpose → (index, missing). With a size (calibration): that exact mode; if the camera
    has none, the default mode for the preview and missing=True, so nothing gets saved at a wrong resolution."""
    if not modes:
        return -1, False
    exact = mode_index(modes, size) if size else None
    return (exact, False) if exact is not None else (default_mode(modes), size is not None)


def to_bgr(image):
    """QImage → HxWx3 uint8 BGR numpy array (a copy, so it outlives the Qt frame)."""
    image = image.convertToFormat(QImage.Format.Format_BGR888)
    w, h, line = image.width(), image.height(), image.bytesPerLine()
    rows = np.frombuffer(image.constBits(), np.uint8, count=line * h).reshape(h, line)
    return rows[:, :w * 3].reshape(h, w, 3).copy()   # rows can be padded past w*3 bytes


class CameraSource(QObject):
    """One open camera at a time. newest() is safe from any thread (the model thread reads it)."""
    error = Signal(str)

    def __init__(self):
        super().__init__()
        self.session, self.sink, self.camera = QMediaCaptureSession(), QVideoSink(), None
        self.session.setVideoSink(self.sink)
        # Direct: convert in the thread that delivers the frame, so the window's thread stays free
        self.sink.videoFrameChanged.connect(self._on_frame, Qt.ConnectionType.DirectConnection)
        self.lock = threading.Lock()
        self.frame, self.frame_id = None, 0

    @staticmethod
    def devices():
        """Cameras Qt can see, in the system's order."""
        return QMediaDevices.videoInputs()

    def open(self, device, mode=None):
        """Switch to this camera (and mode, a QCameraFormat). The old camera stops first."""
        self.close()
        camera = QCamera(device)
        if mode is not None:
            camera.setCameraFormat(mode)
        camera.errorOccurred.connect(lambda _code, message: self.error.emit(message))
        self.session.setCamera(camera)
        self.camera = camera
        camera.start()

    def close(self):
        """Stop the camera and forget its last frame, so no old picture is shown for the next one."""
        if self.camera is not None:
            self.camera.stop()
            self.session.setCamera(None)
            self.camera.deleteLater()
            self.camera = None
        with self.lock:
            self.frame = None

    def _on_frame(self, video_frame):
        image = video_frame.toImage()
        if image.isNull():
            return
        frame = to_bgr(image)
        with self.lock:
            self.frame, self.frame_id = frame, self.frame_id + 1

    def newest(self):
        """→ (frame id, BGR frame) or (id, None) when no picture has arrived yet."""
        with self.lock:
            return self.frame_id, self.frame
