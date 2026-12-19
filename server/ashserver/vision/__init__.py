"""Vision (build step 3): the webcam, the ash model and the marker, behind one measure() call.

Modules:
    camera.py    Camera: reader thread, newest frame only, start checks (size, fps, black)
    detect.py    Detector: YOLO run 5 → ash outlines (loads torch only when created)
    localize.py  lens calibration, MarkerFinder (robot pose), desk_point, steer
    service.py   VisionService: measure() (live) / observe() (two frames) → Observation, targets in cm
    __main__.py  CLI: --probe the camera indexes, measure once live or on a --photo

This file holds Vision, what the server keeps in app.state: the running parts, or the reason they are not running.
"""
import logging

import cv2
import numpy as np

from .camera import Camera, CameraError, camera_names, pick_index
from .localize import Calibration
from .service import VisionService

log = logging.getLogger(__name__)


class Vision:
    """The server's vision: start() opens the camera and loads the model; reason says what is wrong ("" = ok)."""

    def __init__(self):
        self.camera = self.service = None
        self.problem = "off (start the server with ASH_VISION=1)"

    def start(self, settings):
        """Blocking (camera check ~1 s, model load a few s): call it off the event loop. Never raises: a broken
        camera or a missing model file must not take the MQTT link and the API down, so it is kept as `problem`."""
        try:
            calibration = Calibration.load(settings.calibration)
            index = pick_index(settings.camera_name, camera_names()) if settings.camera_name else settings.camera_index
            self.camera = Camera(index, calibration.image_size)
            self.camera.start()
            self.service = VisionService.from_settings(settings, calibration, self.camera.newest)
            self.problem = ""
            log.info("vision on: camera %d at %.0f fps, model %s", index, self.camera.fps,
                     settings.weights.name)
        # bad camera, missing file, bad JSON, or requirements-vision.txt not installed
        except (CameraError, OSError, ValueError, KeyError, ImportError) as error:
            self.problem = str(error)
            log.error("vision off: %s", error)
            self.stop()

    @property
    def reason(self):
        """Why measure() cannot be used now, or "" when it can (a camera that died later shows up here too)."""
        return self.problem or (self.camera.error if self.camera else "")

    def frame_jpeg(self):
        """Blocking (copy + JPEG encode, a few ms): the newest camera picture with the last measurement's ash
        outlines, as JPEG bytes; None when there is no camera or no picture yet. For the web app's Live camera."""
        camera, service = self.camera, self.service   # stop() may clear them meanwhile: work on what we hold
        if camera is None or service is None:
            return None
        _, frame = camera.newest()
        if frame is None:
            return None
        frame = frame.copy()   # the reader thread owns the original: never draw on it
        for points, _conf in service.last_patches:
            cv2.polylines(frame, [np.int32(points)], True, (59, 162, 233), 2)   # BGR of the app's accent
        ok, jpeg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 75])
        return jpeg.tobytes() if ok else None

    def stop(self):
        """Release the camera and the worker (server shutdown, or a failed start)."""
        if self.service is not None:
            self.service.close()
        if self.camera is not None:
            self.camera.stop()
        self.camera = self.service = None
        self.problem = self.problem or "stopped"
