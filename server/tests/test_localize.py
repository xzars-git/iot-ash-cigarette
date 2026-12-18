"""vision/localize.py on synthetic frames: the marker's pose and a desk point come back within a few millimetres."""
import unittest

import cv2
import numpy as np

from ashserver.vision.localize import Calibration, MarkerFinder, desk_point, steer
from tests import synthetic

CALIBRATION = Calibration(synthetic.K, synthetic.NO_DISTORTION, synthetic.SIZE)
ROOF_MM = 90.0
# a webcam above and in front of the desk looks down at ~45 degrees; the robot is ~0.9 m away
TRUE_POSE = synthetic.pose(tilt_x_deg=45, spin_deg=30, offset_mm=(-150, 60), distance_mm=900)


def frame_with_marker(marker_id=7):
    texture, mm_per_px = synthetic.marker_texture(marker_id)
    return synthetic.render(texture, mm_per_px, *TRUE_POSE)


def pixel_of(point_mm):
    """Where a point given in the marker frame appears in the picture, using the true pose."""
    pixel, _ = cv2.projectPoints(np.array([point_mm], float), *TRUE_POSE, synthetic.K, synthetic.NO_DISTORTION)
    return tuple(pixel.ravel())


class LocalizeTest(unittest.TestCase):
    def setUp(self):
        self.pose = MarkerFinder(CALIBRATION).find(frame_with_marker())
        self.assertIsNotNone(self.pose)

    def test_marker_position(self):
        np.testing.assert_allclose(self.pose.tvec, TRUE_POSE[1], atol=5)   # mm, at 0.9 m

    def test_desk_point_ahead_left(self):
        # ash 30 cm ahead and 12 cm to the left of the marker, on the desk (roof height below the marker)
        forward, left = desk_point(pixel_of((-120, 300, -ROOF_MM)), self.pose, CALIBRATION, ROOF_MM)
        self.assertAlmostEqual(forward, 300, delta=10)   # target: under 3 cm error overall
        self.assertAlmostEqual(left, 120, delta=10)

    def test_marker_offset_is_subtracted(self):
        forward, left = desk_point(pixel_of((0, 200, -ROOF_MM)), self.pose, CALIBRATION, ROOF_MM, (30, -5))
        self.assertAlmostEqual(forward, 170, delta=10)
        self.assertAlmostEqual(left, 5, delta=10)

    def test_no_marker_or_other_id(self):
        finder = MarkerFinder(CALIBRATION)
        self.assertIsNone(finder.find(np.full((720, 1280), 150, np.uint8)))
        self.assertIsNone(finder.find(frame_with_marker(marker_id=3)))

    def test_wrong_resolution_is_refused(self):
        with self.assertRaises(ValueError):
            MarkerFinder(CALIBRATION).find(np.zeros((1080, 1920), np.uint8))

    def test_steer_signs(self):
        self.assertEqual(steer(100, 0), (0.0, 10.0))
        turn, dist = steer(250, 100)
        self.assertAlmostEqual(turn, 21.8, places=1)    # left of the robot → positive turn
        self.assertAlmostEqual(dist, 26.93, places=2)
        self.assertLess(steer(0, -100)[0], 0)            # right → negative


if __name__ == "__main__":
    unittest.main()
