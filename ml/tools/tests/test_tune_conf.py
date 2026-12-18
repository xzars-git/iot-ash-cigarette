"""Unit test for tune_conf.score_at: dropping low-confidence masks (no model needed)."""
import unittest

import numpy as np

from tune_conf import score_at

LEFT = [[(0.0, 0.0), (0.5, 0.0), (0.5, 1.0), (0.0, 1.0)]]   # one patch: left half of the photo


def mask(left):
    m = np.zeros((10, 10), bool)
    m[:, :5] = left
    m[:, 5:] = not left
    return m


class ScoreAtTest(unittest.TestCase):
    def test_threshold_drops_weak_masks(self):
        ash = [(LEFT, [(0.4, mask(True)), (0.1, mask(False))])]
        clean = [[(0.1, mask(True))], []]
        self.assertEqual(score_at(0.05, ash, clean), (1, 1, 1, 1, 1, 2))
        self.assertEqual(score_at(0.30, ash, clean), (1, 1, 1, 1, 0, 2))
        self.assertEqual(score_at(0.50, ash, clean), (0, 1, 0, 1, 0, 2))


if __name__ == "__main__":
    unittest.main()
