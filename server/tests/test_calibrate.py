"""tools/calibrate.py recovers a known lens from synthetic photos of the printed board."""
import sys
import unittest
from pathlib import Path

import numpy as np

from tests import synthetic

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import calibrate  # noqa: E402

# board positions a person would shoot: near / far, all corners of the picture, tilted every way
POSES = [synthetic.pose(tx, ty, spin, offset, dist) for tx, ty, spin, offset, dist in [
    (0, 0, 0, (0, 0), 600), (25, 0, 0, (0, 0), 650), (-25, 0, 5, (0, 0), 650), (0, 25, 0, (0, 0), 650),
    (0, -25, -5, (0, 0), 650), (15, 15, 10, (-170, -100), 700), (15, -15, -10, (170, -100), 700),
    (-15, 15, 0, (-170, 100), 700), (-15, -15, 0, (170, 100), 700), (20, 10, 0, (0, -110), 800),
    (-20, -10, 0, (0, 110), 800), (10, -20, 15, (-200, 0), 750), (-10, 20, -15, (200, 0), 750)]]


class CalibrateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        board, mm_per_px = synthetic.chessboard_texture()
        cls.corner_sets = []
        for rvec, tvec in POSES:
            corners = calibrate.find_corners(synthetic.render(board, mm_per_px, rvec, tvec))
            assert corners is not None, f"board not found at pose {tvec}"
            cls.corner_sets.append(corners)

    def test_recovers_the_lens(self):
        result = calibrate.calibrate(self.corner_sets, synthetic.SIZE)
        matrix = np.array(result["camera_matrix"])
        np.testing.assert_allclose(matrix[[0, 1], [0, 1]], synthetic.K[[0, 1], [0, 1]], rtol=0.01)   # fx, fy
        np.testing.assert_allclose(matrix[:2, 2], synthetic.K[:2, 2], atol=6)                        # centre px
        self.assertLess(result["rms_px"], 0.3)
        self.assertEqual(len(result["photo_errors_px"]), len(POSES))

    def test_coverage_reaches_every_zone(self):
        counts, canvas = calibrate.coverage(self.corner_sets, synthetic.SIZE)
        self.assertTrue((counts > 0).all(), counts)
        self.assertEqual(canvas.shape, (synthetic.SIZE[1], synthetic.SIZE[0], 3))

    def test_no_board_no_corners(self):
        self.assertIsNone(calibrate.find_corners(np.full((720, 1280), 150, np.uint8)))


if __name__ == "__main__":
    unittest.main()
