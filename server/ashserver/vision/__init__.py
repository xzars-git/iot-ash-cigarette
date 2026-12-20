"""Vision (build step 3): the webcam, the ash model and the marker, behind one measure() call.

Modules:
    camera.py    Camera: reader thread, newest frame only, start checks (size, fps, black)
    detect.py    Detector: YOLO run 5 → ash outlines (loads torch only when created)
    localize.py  lens calibration, MarkerFinder (robot pose), desk_point, steer
    coverage.py  Target, cover_points, plan_target: the brush spots that clean a whole patch
    service.py   VisionService: measure() (live) / observe() (two frames) → Observation, targets in cm
    __main__.py  CLI: --probe the camera indexes, measure once live or on a --photo

This file holds Vision, what the server keeps in app.state: the running parts, or the reason they are not running.
"""
import asyncio
import logging

import cv2
import numpy as np

from .camera import Camera, CameraError, camera_names, pick_index
from .localize import Calibration
from .photo import annotated_jpeg
from .service import VisionService

log = logging.getLogger(__name__)
TEND_EVERY_S = 30   # how often the camera is checked for idleness or a fault (Camera.tend)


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

    def frame_jpeg(self, width=None):
        """Blocking (copy + JPEG encode, a few ms): the newest camera picture with the last measurement's ash
        outlines, as JPEG bytes, scaled down to `width` pixels when given (the browser polls it several times a
        second: a 960 px picture is a quarter of a 1080p one). None when there is no camera or no picture yet."""
        camera, service = self.camera, self.service   # stop() may clear them meanwhile: work on what we hold
        if camera is None or service is None:
            return None
        _, frame = camera.newest()
        if frame is None:
            return None
        return annotated_jpeg(frame, service.last_patches, width)

    async def camera_view(self):
        """What the browser needs to draw 3D onto the webcam picture: the lens (pixels) and the marker's pose
        (marker frame → camera frame: p_cam = rotation @ p + tvec, mm). None without vision or a seen marker.
        The lens distortion is left out: the C615's is small, a few pixels at the corners."""
        service = self.service
        if service is None:
            return None
        pose = await service.marker_pose_async()
        if pose is None:
            return None
        k = service.finder.calibration.camera_matrix
        rotation, _ = cv2.Rodrigues(np.asarray(pose.rvec, np.float64))
        return {"size": list(service.finder.calibration.image_size),
                "k": [float(k[0, 0]), float(k[1, 1]), float(k[0, 2]), float(k[1, 2])],
                "rotation": [float(v) for v in rotation.ravel()], "tvec": [float(v) for v in pose.tvec]}

    async def keep_camera(self, idle_s):
        """Forever (a task from main.py, only when Settings.camera_idle_s > 0): let an idle camera sleep and heal a faulty
        one (Camera.tend). Off the event loop, because waking opens the webcam and takes about a second."""
        while True:
            await asyncio.sleep(TEND_EVERY_S)
            camera = self.camera   # stop() may clear it meanwhile: work on what we hold
            if camera is not None:
                await asyncio.to_thread(camera.tend, idle_s)

    def stop(self):
        """Release the camera and the worker (server shutdown, or a failed start)."""
        if self.service is not None:
            self.service.close()
        if self.camera is not None:
            self.camera.stop()
        self.camera = self.service = None
        self.problem = self.problem or "stopped"
