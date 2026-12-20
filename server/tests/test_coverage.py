"""Coverage planning: a patch is cleaned by visiting its whole outline with the brush, nearest spot first."""
import math
import unittest

import cv2
import numpy as np

from ashserver.mission import rules
from ashserver.vision.coverage import SURE_REACH_CM, cover_points, plan_target

SQUARE = [(20.0, -12.0), (44.0, -12.0), (44.0, 12.0), (20.0, 12.0)]   # 24 x 24 cm of ash, 20 cm ahead of the robot
RING = [(32 + 14 * math.cos(a / 8 * math.tau) * (1 + 0.45 * math.sin(a * 1.7)),
         10 * math.sin(a / 8 * math.tau) * (1 + 0.45 * math.sin(a * 1.7))) for a in range(8)]   # a lumpy, rotated blob
L_SHAPE = [(20.0, 0.0), (50.0, 0.0), (50.0, 4.0), (24.0, 4.0), (24.0, 30.0), (20.0, 30.0)]   # a thin, concave patch


def uncovered(outline, spots):
    """The sampled points of a patch (inside, on a 1 cm lattice, and its corners) no spot reaches surely."""
    polygon = np.asarray(outline, np.float32)
    low, high = polygon.min(axis=0), polygon.max(axis=0)
    points = [(x, y) for x in np.arange(low[0], high[0] + 1, 1.0) for y in np.arange(low[1], high[1] + 1, 1.0)
              if cv2.pointPolygonTest(polygon, (float(x), float(y)), False) >= 0] + [tuple(c) for c in polygon]
    return [p for p in points if min(math.dist(p, s) for s in spots) > SURE_REACH_CM + 1e-6]


class CoverPointsTest(unittest.TestCase):
    def test_every_point_of_any_shaped_patch_is_surely_within_reach_of_a_spot(self):
        for name, outline in (("square", SQUARE), ("lumpy", RING), ("thin L", L_SHAPE)):
            self.assertEqual(uncovered(outline, cover_points(outline)), [], name)

    def test_the_guarantee_leaves_room_for_the_sweep_to_land_off_its_spot(self):
        self.assertLess(SURE_REACH_CM, rules.BRUSH_RADIUS_CM)
        self.assertGreater(SURE_REACH_CM, 3.0)   # else the grid would be so fine that a patch takes forever

    def test_a_wide_patch_needs_several_sweeps_a_tiny_one_just_one(self):
        self.assertGreater(len(cover_points(SQUARE)), 8)
        self.assertEqual(len(cover_points([(10.0, 0.0), (10.5, 0.0), (10.5, 0.5), (10.0, 0.5)])), 1)


class PlanTargetTest(unittest.TestCase):
    def test_aims_at_the_nearest_spot_and_keeps_the_rest(self):
        target = plan_target([(30.0, 0.0), (20.0, 5.0), (25.0, -9.0)], 0.8)
        self.assertEqual((target.forward_cm, target.left_cm), (20.0, 5.0))
        self.assertEqual(len(target.cover), 3)
        self.assertAlmostEqual(target.dist_cm, math.hypot(20.0, 5.0))

    def test_ash_under_the_chassis_is_never_chosen_but_stays_in_the_list(self):
        self.assertIsNone(plan_target([(3.0, 2.0)], 0.8))
        target = plan_target([(3.0, 2.0), (25.0, 0.0)], 0.8)
        self.assertEqual(target.forward_cm, 25.0)
        self.assertEqual(target.cover, ((3.0, 2.0), (25.0, 0.0)))   # a robot that has moved on can reach it


if __name__ == "__main__":
    unittest.main()
