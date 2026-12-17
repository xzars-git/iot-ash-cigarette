"""Unit test for robot_metrics.patches_found (no model needed)."""
import unittest

import numpy as np

from robot_metrics import patches_found


class PatchesFoundTest(unittest.TestCase):
    def test_touching_a_patch_counts_missing_it_does_not(self):
        predicted = np.zeros((100, 100), bool)
        predicted[10:30, 10:30] = True                              # model found the top-left corner
        left = [(0.0, 0.0), (0.4, 0.0), (0.4, 0.4), (0.0, 0.4)]     # 40x40 patch, 25 % covered
        right = [(0.6, 0.6), (0.9, 0.6), (0.9, 0.9), (0.6, 0.9)]    # nothing predicted there
        self.assertEqual(patches_found([left, right], predicted), 1)

    def test_a_sliver_is_not_enough(self):
        predicted = np.zeros((100, 100), bool)
        predicted[0:2, 0:40] = True                                 # ~5 % of the patch
        square = [(0.0, 0.0), (0.4, 0.0), (0.4, 0.4), (0.0, 0.4)]
        self.assertEqual(patches_found([square], predicted), 0)


if __name__ == "__main__":
    unittest.main()
