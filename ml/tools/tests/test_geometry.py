"""Unit tests for annotator/geometry.py (pure Bezier path math).

Run from ml/tools:  python -m unittest discover -s tests -t .
"""
import unittest

from annotator.geometry import (Anchor, Path, closest_on_segment, cubic_point, flatten, insert_anchor, scaled,
                                segment, simplify, split_cubic)


def square(size=100):
    """Closed 4-corner path: every segment is a straight line."""
    return Path(0, [Anchor.corner(0, 0), Anchor.corner(size, 0), Anchor.corner(size, size), Anchor.corner(0, size)])


class BezierTest(unittest.TestCase):
    def test_cubic_endpoints(self):
        p = ((0, 0), (10, 30), (40, 30), (50, 0))
        self.assertEqual(cubic_point(*p, 0), (0, 0))
        self.assertEqual(cubic_point(*p, 1), (50, 0))

    def test_split_keeps_the_curve(self):
        p = ((0, 0), (10, 30), (40, 30), (50, 0))
        left, right = split_cubic(*p, 0.3)
        for t in (0.1, 0.2):   # a point on the left half equals the original at t*0.3
            a, b = cubic_point(*left, t / 0.3), cubic_point(*p, t)
            self.assertAlmostEqual(a[0], b[0]); self.assertAlmostEqual(a[1], b[1])

    def test_insert_anchor_does_not_move_outline(self):
        path = square()
        path.anchors[0].set_out_mirrored(30, -20)       # make segment 0 curved
        before = cubic_point(*segment(path, 0), 0.75)
        new_index = insert_anchor(path, 0, 0.5)
        self.assertEqual((new_index, len(path.anchors)), (1, 5))
        after = cubic_point(*segment(path, 1), 0.5)      # t=0.75 of old == t=0.5 of right half
        self.assertAlmostEqual(before[0], after[0]); self.assertAlmostEqual(before[1], after[1])

    def test_closest_on_segment(self):
        # t is not linear along a straight cubic (x = 3t² - 2t³ when handles sit on the anchors),
        # so check the point it finds, not t itself.
        path = square()
        t, d = closest_on_segment(path, 0, (25, 5))
        x, y = cubic_point(*segment(path, 0), t)
        self.assertAlmostEqual(x, 25, delta=0.5)
        self.assertAlmostEqual(d, 5, delta=0.05)


class FlattenTest(unittest.TestCase):
    def test_straight_path_keeps_only_corners(self):
        self.assertEqual(flatten(square()), [(0, 0), (100, 0), (100, 100), (0, 100)])

    def test_curve_gets_more_points_than_anchors(self):
        path = square()
        path.anchors[1].set_out_mirrored(140, 30)
        pts = flatten(path)
        self.assertGreater(len(pts), 4)
        self.assertTrue(any(x > 100 for x, _ in pts))   # the bulge past the right edge survives

    def test_simplify_drops_collinear(self):
        line = [(x, 0.0) for x in range(11)]
        self.assertEqual(simplify(line, 0.01), [(0, 0.0), (10, 0.0)])

    def test_scaled_roundtrip(self):
        back = scaled(scaled(square(), 1 / 3072, 1 / 4096), 3072, 4096)
        self.assertAlmostEqual(back.anchors[2].x, 100); self.assertAlmostEqual(back.anchors[2].y, 100)


if __name__ == "__main__":
    unittest.main()
