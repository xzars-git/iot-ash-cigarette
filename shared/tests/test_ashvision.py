"""ashvision: change_fraction counts changed pixels, small_gray keeps the aspect, is_almost_black, YOLO outlines."""
import unittest
from types import SimpleNamespace

import numpy as np

from ashvision.patches import is_almost_black, patches_from_result
from ashvision.scene import change_fraction, small_gray

W, H = 80, 60


class SceneTest(unittest.TestCase):
    def test_change_fraction_counts_changed_pixels(self):
        desk = np.full((H, W), 120, np.uint8)
        speck = desk.copy()
        speck[10:12, 10:12] = 30   # one dark 2x2 speck, like ash on the desk
        self.assertEqual(change_fraction(desk, desk), 0)
        self.assertEqual(change_fraction(desk, speck), 4 / (W * H))

    def test_small_gray_is_160_wide_and_keeps_the_aspect(self):
        self.assertEqual(small_gray(np.zeros((1080, 1920, 3), np.uint8)).shape, (90, 160))


class PatchesTest(unittest.TestCase):
    def test_black_picture(self):
        self.assertTrue(is_almost_black(np.zeros((64, 64, 3), np.uint8)))
        self.assertFalse(is_almost_black(np.full((64, 64, 3), 120, np.uint8)))

    def test_outlines_from_a_yolo_result(self):
        square = np.array([[0, 0], [10, 0], [10, 10]], float)
        result = SimpleNamespace(masks=SimpleNamespace(xy=[square]), boxes=SimpleNamespace(conf=np.array([0.8])))
        (points, conf), = patches_from_result(result)
        self.assertIs(points, square)
        self.assertAlmostEqual(conf, 0.8)
        self.assertEqual(patches_from_result(SimpleNamespace(masks=None)), [])


if __name__ == "__main__":
    unittest.main()
