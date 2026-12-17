"""Unit test for synth.transform: a pasted label must move exactly like its pixels."""
import unittest

import numpy as np

from synth import transform


class TransformTest(unittest.TestCase):
    def test_flip_then_scale(self):
        poly = np.array([[10.0, 5.0], [30.0, 5.0], [10.0, 20.0]])
        out = transform(poly, size=(40, 25), flip=True, scale=2.0)
        np.testing.assert_allclose(out, [[60, 10], [20, 10], [60, 40]])   # x → (40 - x) * 2, y → y * 2

    def test_no_change(self):
        poly = np.array([[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]])
        np.testing.assert_allclose(transform(poly, (10, 10), flip=False, scale=1.0), poly)


if __name__ == "__main__":
    unittest.main()
