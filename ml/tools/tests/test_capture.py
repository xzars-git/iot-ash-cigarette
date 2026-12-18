"""Unit tests for capture.SettleDetector: auto mode must save each new desk scene exactly once."""
import unittest

import numpy as np

from capture import SettleDetector, change_fraction

DESK = np.full((60, 80), 120, np.uint8)


def with_specks(image, n):
    """Copy of `image` with n dark 2x2 specks, like ash dropped on the desk."""
    out = image.copy()
    for i in range(n):
        out[10 + 4 * i:12 + 4 * i, 10:12] = 30
    return out


class SettleDetectorTest(unittest.TestCase):
    def setUp(self):
        self.detector = SettleDetector(still_s=1.0, min_change=0.001, motion=0.01)

    def feed(self, frame, start, end, step=0.25):
        """Feed one frame repeatedly from time start to end; → number of saves."""
        return sum(self.detector.update(frame, t) for t in np.arange(start, end, step))

    def test_change_fraction(self):
        self.assertEqual(change_fraction(DESK, DESK), 0.0)
        self.assertAlmostEqual(change_fraction(DESK, with_specks(DESK, 1)), 4 / DESK.size)

    def test_saves_once_after_the_scene_is_still(self):
        self.assertEqual(self.feed(DESK, 0, 0.75), 0)   # not still long enough yet
        self.assertEqual(self.feed(DESK, 0.75, 5), 1)   # saved once, not again while unchanged

    def test_motion_restarts_the_still_timer(self):
        hand = DESK.copy()
        hand[:, :40] = 200                              # a hand covering half the frame
        self.feed(DESK, 0, 0.75)
        self.feed(hand, 0.75, 1.0)
        self.assertEqual(self.feed(DESK, 1.0, 1.75), 0)  # timer restarted at 1.0
        self.assertEqual(self.feed(DESK, 1.75, 2.5), 1)

    def test_new_scene_is_saved_but_noise_is_not(self):
        self.feed(DESK, 0, 2)
        self.assertEqual(self.feed(with_specks(DESK, 1), 2, 4), 0)   # 4 px: below min_change
        self.assertEqual(self.feed(with_specks(DESK, 5), 4, 6), 1)   # 20 px: a new scene


if __name__ == "__main__":
    unittest.main()
