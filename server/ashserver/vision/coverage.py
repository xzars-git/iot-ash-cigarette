"""Coverage planning: which spots must the brush visit to clean a whole ash patch, not just its centre?

Where it sits
-------------
    VisionService._targets  ── outline in cm ──▶ cover_points ──▶ plan_target ──▶ Target (the next spot + all spots left)
    SimVision.measure_async ── unswept spots of a patch, seen from the robot ──▶ plan_target ──▶ Target

Why: ash spreads over 20-30 cm, the brush clears a 10 cm circle. Aiming at the centre cleans the middle and leaves
the rim. Instead the outline is covered with brush-sized spots, and the robot always takes the nearest one next, so it
works from the near edge inward and then out to the sides and the far edge. Pure functions: no camera, no clock.

The real service plans again from the remaining outline after every sweep (swept ash is gone from the picture), so a
spot the grid misses this time is planned again the next time: the plan needs to be right, not to be remembered.
"""
import math
from dataclasses import dataclass

import cv2
import numpy as np

from ..mission import rules
from .localize import steer

# A sweep lands up to LANDING_ERROR_CM off its spot, so a spot really covers a circle this much smaller.
SURE_REACH_CM = rules.BRUSH_RADIUS_CM - rules.LANDING_ERROR_CM


@dataclass(frozen=True)
class Target:
    """One ash patch as the robot needs it: the next spot to sweep on it, the turn-then-drive to reach it, and `cover`,
    every spot of the patch still to sweep (always includes the target). Positions are cm from the robot."""
    forward_cm: float
    left_cm: float
    turn_deg: float
    dist_cm: float
    conf: float
    cover: tuple[tuple[float, float], ...]


SAMPLE_CM = 1.0   # the patch is checked on a 1 cm lattice: finer than any spot spacing, cheap for a 30 cm patch


def cover_points(outline_cm, spacing_cm=rules.COVER_SPACING_CM):
    """Spots (cm, in the outline's frame) such that every sampled point of the outline is within SURE_REACH_CM of one.

    A grid reaches spacing/2 outside the rim, so thin parts still get a node. Then every sample of the patch (its
    inside on a 1 cm lattice, and its corners) that no spot reaches gets a spot of its own, so the guarantee holds for
    any shape (concave, rotated, thin), not just for the grid's good case. Points between two samples can be up to
    0.7 cm worse; with a sweep landing at its worst as well that is rare, and the next measurement plans it again.
    A one-spot patch gets its centre.
    """
    polygon = np.asarray(outline_cm, np.float32)
    low, high = polygon.min(axis=0), polygon.max(axis=0)

    def lattice(step, margin):
        points = [(float(x), float(y)) for x in np.arange(low[0], high[0] + step, step)
                  for y in np.arange(low[1], high[1] + step, step)]
        # signed distance: > 0 inside the outline, < 0 outside
        return [p for p in points if cv2.pointPolygonTest(polygon, p, True) >= -margin]

    spots = lattice(spacing_cm, spacing_cm / 2)
    samples = lattice(SAMPLE_CM, 0) + [tuple(float(v) for v in corner) for corner in polygon]
    for sample in samples:
        if not spots or min(math.dist(sample, spot) for spot in spots) > SURE_REACH_CM:
            spots.append(sample)
    return tuple(spots) or (tuple(float(v) for v in polygon.mean(axis=0)),)


def plan_target(cover_cm, conf):
    """The next step on one patch from the spots still to sweep, as (forward_cm, left_cm) from the robot.

    → a Target aimed at the nearest reachable spot, carrying every spot given; None when none is reachable. Spots
    closer than rules.MIN_REACH_CM only stop being chosen: the brush spot is SWEEP_AT_CM ahead and the robot cannot
    reverse, so ash under its own chassis cannot be swept now (the known limit in rules.py). They stay in `cover`: a
    robot that has moved on can reach them (the simulation plans again after every move).
    """
    reachable = [point for point in cover_cm if math.hypot(*point) >= rules.MIN_REACH_CM]
    if not reachable:
        return None
    forward, left = min(reachable, key=lambda point: math.hypot(*point))
    turn_deg, dist_cm = steer(forward * 10, left * 10)   # steer works in millimetres
    return Target(forward, left, turn_deg, dist_cm, conf, tuple(cover_cm))
