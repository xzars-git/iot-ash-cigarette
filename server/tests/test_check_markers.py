"""tools/check_markers.py: the desk fit finds a known tilt, and real detection on synthetic frames stays on the plane."""
import unittest

import cv2
import numpy as np

from ashserver.vision.localize import Calibration, MarkerFinder
from tests import synthetic
from tools.check_markers import desk_fit

DESK, _ = cv2.Rodrigues(synthetic.pose(tilt_x_deg=45)[0])   # the desk seen from a webcam ~45 degrees above it
DESK_CENTRE = np.array([0.0, 0.0, 900.0])
SPOTS = ((-150, -100, 0), (150, -80, 40), (0, 120, 90), (-120, 90, 200), (130, 100, 300))   # (x mm, y mm, spin deg)


def pose_on_desk(x, y, spin_deg, extra_tilt_deg=0.0):
    """(rvec, tvec) of a marker lying at (x, y) on the desk plane, spun about the desk normal, optionally tilted."""
    turn, _ = cv2.Rodrigues(np.radians([extra_tilt_deg, 0.0, spin_deg]))
    rvec, _ = cv2.Rodrigues(DESK @ turn)
    return rvec.ravel(), DESK_CENTRE + DESK @ np.array([x, y, 0.0])


class DeskFitTest(unittest.TestCase):
    def test_flat_markers_fit_exactly(self):
        fit = desk_fit([pose_on_desk(*spot) for spot in SPOTS])
        self.assertLess(fit["off_plane_mm"].max(), 1e-6)
        self.assertLess(fit["tilt_deg"].max(), 1e-6)

    def test_finds_a_tilted_marker(self):
        poses = [pose_on_desk(*spot) for spot in SPOTS] + [pose_on_desk(0, 0, 0, extra_tilt_deg=2.0)]
        self.assertAlmostEqual(desk_fit(poses)["tilt_deg"][-1], 2.0, places=6)

    def test_drops_a_photo_taken_after_the_webcam_moved(self):
        moved = synthetic.pose(tilt_x_deg=10, distance_mm=1500)   # same marker, camera now looking at the room
        fit = desk_fit([pose_on_desk(*spot) for spot in SPOTS] + [moved])
        self.assertEqual(list(fit["kept"]), list(range(len(SPOTS))))
        self.assertLess(fit["tilt_deg"].max(), 1e-6)

    def test_refuses_too_few_photos_left(self):
        with self.assertRaises(ValueError):
            desk_fit([pose_on_desk(*SPOTS[0]), pose_on_desk(*SPOTS[1])])

    def test_real_detection_on_rendered_frames(self):
        texture, mm_per_px = synthetic.marker_texture()
        finder = MarkerFinder(Calibration(synthetic.K, synthetic.NO_DISTORTION, synthetic.SIZE))
        poses = []
        for spot in SPOTS:
            found = finder.find(synthetic.render(texture, mm_per_px, *pose_on_desk(*spot)))
            self.assertIsNotNone(found)
            poses.append((found.rvec, found.tvec))
        fit = desk_fit(poses)
        self.assertLess(fit["off_plane_mm"].max(), 3.0)
        self.assertLess(np.median(fit["tilt_deg"]), 1.0)


if __name__ == "__main__":
    unittest.main()
