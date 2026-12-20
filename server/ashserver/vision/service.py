"""Vision service: one call, measure(), answers "is the desk dirty, where is the robot, where is the ash from it".

Where it sits
-------------
    camera.Camera.newest() ─▶ two frames 0.5 s apart ─▶ VisionService.observe ─▶ Observation ─▶ mission (step 4)
                                                         ├─ still?   ashvision.scene (same check as the live demo)
                                                         ├─ ash      detect.Detector (YOLO run 5)
                                                         └─ robot    localize.MarkerFinder ─▶ desk_point ─▶ steer

Threading (blueprint section 5): measure() blocks for ~0.5 s plus one model call, so async code awaits
measure_async(), which runs it on a single worker thread. One worker = one model call at a time, and the event
loop never waits on the camera or the model.
"""
import asyncio
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from ashvision.scene import change_fraction, small_gray

from .coverage import cover_points, plan_target
from .localize import MarkerFinder, desk_point
from .photo import SHOWN_WIDTH, PhotoCheck, annotated_jpeg, decode_photo

STILL_GAP_S = 0.5    # long enough for a moving hand to change the picture, short enough not to slow a job
MOTION = 0.01        # share of changed pixels that counts as moving: the live demo's tested default


@dataclass(frozen=True)
class Observation:
    """One measurement. reason == "" means usable; otherwise it says why the mission should wait."""
    ts: float
    still: bool
    marker_seen: bool
    targets: tuple       # Target, nearest first; empty without the marker
    patches_px: tuple    # (points, conf) for every patch, marker or not: "is it dirty?" needs no robot
    reason: str


class VisionService:
    """Owns the measuring: frames from `newest` (camera.Camera.newest), ash from `detector`, the robot from `finder`.
    roof_height_mm and marker_offset_mm place the marker on the robot (Settings, measured on the real robot)."""

    def __init__(self, newest, detector, finder, roof_height_mm, marker_offset_mm=(0.0, 0.0)):
        self.newest, self.detector, self.finder = newest, detector, finder
        self.roof_height_mm, self.marker_offset_mm = roof_height_mm, marker_offset_mm
        self.worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="vision")   # threads start on first use
        self.last_patches = ()   # the last measurement's ash outlines, drawn on the web app's camera picture
        self.last_pose = None    # the last marker pose a measurement saw: the AR view's fallback

    @classmethod
    def from_settings(cls, settings, calibration, newest=None):
        """The real service: YOLO run 5 (loads torch) and the marker finder for this lens. newest=None: photos only."""
        from .detect import Detector   # torch: only when a real service is built
        return cls(newest, Detector(settings.weights, settings.conf, settings.imgsz), MarkerFinder(calibration),
                   settings.roof_height_mm, settings.marker_offset_mm)

    def measure(self):
        """Blocking: two frames STILL_GAP_S apart → Observation. Says why when the camera gives nothing new."""
        first_id, frame_a = self.newest()
        time.sleep(STILL_GAP_S)
        second_id, frame_b = self.newest()
        if frame_a is None or frame_b is None or second_id == first_id:
            return Observation(time.time(), False, False, (), (), "no new camera frame")
        return self.observe(frame_a, frame_b)

    async def measure_async(self):
        """measure() on the vision worker thread, so the event loop stays free."""
        return await asyncio.get_running_loop().run_in_executor(self.worker, self.measure)

    def observe(self, frame_a, frame_b):
        """Two frames STILL_GAP_S apart → Observation, from frame_b. A saved photo passes itself twice (still)."""
        still = change_fraction(small_gray(frame_a), small_gray(frame_b)) <= MOTION
        patches = tuple(self.detector.predict(frame_b))
        self.last_patches = patches
        pose = self.finder.find(frame_b)
        self.last_pose = pose or self.last_pose
        reason = "scene moving" if not still else "marker not seen" if pose is None else ""
        return Observation(time.time(), still, pose is not None, self._targets(patches, pose), patches, reason)

    def check_photo(self, data):
        """Blocking: is there ash in this photo (a phone's, say)? Same model as the webcam, but no marker and no robot are
        needed, and `last_patches` (the live picture's outlines) is left alone. → PhotoCheck. Raises PhotoError."""
        frame = decode_photo(data)
        patches = list(self.detector.predict(frame))
        best = max((conf for _points, conf in patches), default=None)
        return PhotoCheck(len(patches), best, annotated_jpeg(frame, patches, SHOWN_WIDTH))

    async def check_photo_async(self, data):
        """check_photo() on the vision worker thread: one model call at a time, the event loop stays free."""
        return await asyncio.get_running_loop().run_in_executor(self.worker, self.check_photo, data)

    def marker_pose(self):
        """Blocking (one marker search): the marker in the newest picture, else the last one a measurement saw,
        else None. For the web app's AR view, which draws the desk from the marker."""
        _, frame = self.newest() if self.newest else (0, None)
        pose = self.finder.find(frame) if frame is not None else None
        return pose or self.last_pose

    async def marker_pose_async(self):
        """marker_pose() on the vision worker: one thread owns the marker detector, never two at once."""
        return await asyncio.get_running_loop().run_in_executor(self.worker, self.marker_pose)

    def _targets(self, patches, pose):
        """Every patch that lands on the desk, as a Target on its nearest spot to sweep, nearest first; none without
        the marker (no robot). An outline needs 3 desk points to have an area; fewer falls back to its centre."""
        if pose is None:
            return ()
        targets = []
        for points, conf in patches:
            outline = [self._desk_cm(point, pose) for point in _thinned(points)]
            outline = [point for point in outline if point is not None]   # None: that pixel's ray misses the desk
            if not outline:
                continue
            cover = cover_points(outline) if len(outline) >= 3 else tuple(outline[:1])
            target = plan_target(cover, conf)
            if target:
                targets.append(target)
        return tuple(sorted(targets, key=lambda t: t.dist_cm))

    def _desk_cm(self, pixel, pose):
        """One pixel on the desk → (forward_cm, left_cm) from the robot, or None above the horizon."""
        point = desk_point(pixel, pose, self.finder.calibration, self.roof_height_mm, self.marker_offset_mm)
        return None if point is None else (point[0] / 10, point[1] / 10)

    def close(self):
        self.worker.shutdown(wait=True)


OUTLINE_POINTS = 48   # a model outline has hundreds of points; 48 keep the shape of a 30 cm patch to ~1 cm


def _thinned(points, most=OUTLINE_POINTS):
    """At most `most` evenly spaced outline points (the last one may be left out: it sits next to the first)."""
    step = max(len(points) // most, 1)
    return [tuple(point) for point in points[::step]]
