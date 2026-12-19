"""Unit tests for live_demo.settle: auto save must save each new scene exactly once."""
import unittest

import numpy as np

from live_demo.settle import SettleDetector, change_fraction

W, H = 80, 60


def desk():
    return np.full((H, W), 120, np.uint8)


def with_specks(image, n):
    """Copy with n dark 2x2 specks, like ash dropped on the desk."""
    out = image.copy()
    for i in range(n):
        out[10 + 4 * i:12 + 4 * i, 10:12] = 30
    return out


def feed(detector, frame, start, end):
    """Feed one frame from start to end seconds in 0.25 s steps. → number of saves."""
    return sum(detector.update(frame, t) for t in np.arange(start, end - 1e-9, 0.25))


class SettleTest(unittest.TestCase):
    def test_change_fraction_counts_changed_pixels(self):
        self.assertEqual(change_fraction(desk(), desk()), 0)
        self.assertEqual(change_fraction(desk(), with_specks(desk(), 1)), 4 / (W * H))

    def test_saves_once_when_still(self):
        d = SettleDetector()
        self.assertEqual(feed(d, desk(), 0, 0.75), 0)
        self.assertEqual(feed(d, desk(), 0.75, 5), 1)

    def test_motion_restarts_the_timer(self):
        d, hand = SettleDetector(), desk()
        hand[:, :40] = 200
        feed(d, desk(), 0, 0.75)
        feed(d, hand, 0.75, 1.0)
        self.assertEqual(feed(d, desk(), 1.0, 1.75), 0)
        self.assertEqual(feed(d, desk(), 1.75, 2.5), 1)

    def test_new_scene_saves_but_noise_does_not(self):
        d = SettleDetector()
        feed(d, desk(), 0, 2)
        self.assertEqual(feed(d, with_specks(desk(), 1), 2, 4), 0)
        self.assertEqual(feed(d, with_specks(desk(), 5), 4, 6), 1)

    def test_manual_save_counts(self):
        d = SettleDetector()
        d.mark_saved(desk())
        self.assertEqual(feed(d, desk(), 0, 3), 0)


if __name__ == "__main__":
    unittest.main()
