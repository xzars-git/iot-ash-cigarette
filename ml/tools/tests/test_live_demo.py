"""Unit test for live_demo.model.draw (no camera or model needed)."""
import unittest

import numpy as np

from live_demo.model import ACCENT, draw


class DrawTest(unittest.TestCase):
    def test_fills_inside_the_outline_and_keeps_the_input(self):
        frame = np.zeros((100, 100, 3), np.uint8)
        square = np.array([[20, 20], [80, 20], [80, 80], [20, 80]], float)
        shown = draw(frame, [(square, 0.9)], [])
        self.assertTrue((frame == 0).all())                        # input frame untouched
        self.assertEqual(tuple(shown[50, 50]), tuple(round(c * 0.35) for c in ACCENT))   # 35 % fill
        self.assertTrue((shown[95, 95] == 0).all())                # outside stays as it was

    def test_skips_degenerate_outlines(self):
        frame = np.zeros((10, 10, 3), np.uint8)
        shown = draw(frame, [(np.array([[1, 1], [5, 5]], float), 0.5)], [])
        self.assertTrue((shown == 0).all())


if __name__ == "__main__":
    unittest.main()
