"""vision/service.py: one measurement turns a frame pair into ash targets in cm from the robot.

The frame is the synthetic camera's picture of the marker; a fake detector puts one ash patch at a known desk
point, so the target must come back at that point. No webcam, no model.
"""
import unittest
from unittest import mock

import cv2
import numpy as np

from ashserver.vision import service as service_module
from ashserver.vision.localize import Calibration, MarkerFinder
from ashserver.vision.service import VisionService
from tests import synthetic

CALIBRATION = Calibration(synthetic.K, synthetic.NO_DISTORTION, synthetic.SIZE)
TRUE_POSE = synthetic.pose(tilt_x_deg=45, spin_deg=30, offset_mm=(-150, 60), distance_mm=900)
ASH_FORWARD_MM, ASH_LEFT_MM = 200.0, 100.0   # where the fake ash lies, from the marker (roof height 0: on the desk)


def marker_frame():
    texture, mm_per_px = synthetic.marker_texture()
    grey = synthetic.render(texture, mm_per_px, *TRUE_POSE)
    return cv2.cvtColor(grey, cv2.COLOR_GRAY2BGR)


def ash_outline():
    """A small square around the pixel where the known desk point appears (marker frame: x = -left, y = forward)."""
    pixel, _ = cv2.projectPoints(np.array([[-ASH_LEFT_MM, ASH_FORWARD_MM, 0.0]]), *TRUE_POSE, synthetic.K,
                                 synthetic.NO_DISTORTION)
    x, y = pixel.ravel()
    return np.array([[x - 6, y - 6], [x + 6, y - 6], [x + 6, y + 6], [x - 6, y + 6]], np.float32)


class FakeDetector:
    def __init__(self, patches):
        self.patches = patches

    def predict(self, frame):
        return self.patches


def service_with(patches, newest=None):
    return VisionService(newest, FakeDetector(patches), MarkerFinder(CALIBRATION), roof_height_mm=0.0)


def measure(frame_a, frame_b, patches):
    return service_with(patches).observe(frame_a, frame_b)


class ObserveTest(unittest.TestCase):
    def test_target_comes_back_at_the_known_desk_point(self):
        frame = marker_frame()
        seen = measure(frame, frame, [(ash_outline(), 0.8)])
        self.assertEqual(seen.reason, "")
        self.assertTrue(seen.marker_seen and seen.still)
        (target,) = seen.targets
        self.assertAlmostEqual(target.forward_cm, ASH_FORWARD_MM / 10, delta=1.0)
        self.assertAlmostEqual(target.left_cm, ASH_LEFT_MM / 10, delta=1.0)
        self.assertAlmostEqual(target.conf, 0.8)

    def test_nearest_target_first(self):
        far = ash_outline() + np.float32([0, -80])   # higher in the picture = farther from the camera and robot
        seen = measure(marker_frame(), marker_frame(), [(far, 0.9), (ash_outline(), 0.5)])
        self.assertLess(seen.targets[0].dist_cm, seen.targets[1].dist_cm)

    def test_a_wide_patch_is_one_target_with_several_spots_to_sweep(self):
        wide = np.float32([[0, 0], [150, 0], [150, 150], [0, 150]]) + ash_outline().min(axis=0) - 70
        (target,) = measure(marker_frame(), marker_frame(), [(wide, 0.8)]).targets
        self.assertGreater(len(target.cover), 1)
        self.assertIn((target.forward_cm, target.left_cm), target.cover)   # the target is one of its own spots

    def test_no_marker_keeps_the_patches_but_gives_no_targets(self):
        blank = np.full_like(marker_frame(), 150)
        seen = measure(blank, blank, [(ash_outline(), 0.8)])
        self.assertFalse(seen.marker_seen)
        self.assertEqual(seen.targets, ())
        self.assertEqual(len(seen.patches_px), 1)
        self.assertEqual(seen.reason, "marker not seen")

    def test_moving_scene_is_not_still(self):
        frame = marker_frame()
        hand = frame.copy()
        hand[:, :400] = 230   # a bright hand over a third of the picture
        seen = measure(hand, frame, [])
        self.assertFalse(seen.still)
        self.assertEqual(seen.reason, "scene moving")


@mock.patch.object(service_module, "STILL_GAP_S", 0)
class MeasureTest(unittest.TestCase):
    def test_refuses_a_camera_that_gives_nothing_new(self):
        frame = marker_frame()
        for newest in (lambda: (0, None), lambda: (7, frame)):   # before the first frame; a stalled camera
            with self.subTest(newest=newest):
                self.assertEqual(service_with([], newest).measure().reason, "no new camera frame")

    def test_new_frames_are_measured(self):
        ids = iter(range(1, 3))
        frame = marker_frame()
        seen = service_with([(ash_outline(), 0.7)], lambda: (next(ids), frame)).measure()
        self.assertEqual(len(seen.targets), 1)


class MarkerPoseTest(unittest.TestCase):
    def test_newest_picture_first_then_the_last_measured_pose(self):
        frame, blank = marker_frame(), np.full_like(marker_frame(), 150)
        newest = [frame]
        service = service_with([], lambda: (1, newest[0]))
        self.assertIsNone(service_with([], lambda: (1, blank)).marker_pose())   # never seen: nothing to draw from
        found = service.marker_pose()
        self.assertTrue(np.allclose(found.tvec, TRUE_POSE[1].ravel(), atol=15))   # mm, from the newest picture
        service.observe(frame, frame)                                             # a measurement saw it
        newest[0] = blank                                                         # a hand now covers the marker
        self.assertIs(service.marker_pose(), service.last_pose)


if __name__ == "__main__":
    unittest.main()
