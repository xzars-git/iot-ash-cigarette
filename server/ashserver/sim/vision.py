"""SimVision: the real webcam measurement, seen from the virtual robot. Simulation only (ASH_SIM=1).

Where it sits
-------------
    mission runner ──measure──▶ SimVision.measure_async ──▶ VisionService.measure_async (real webcam + YOLO + marker)
                                     │ the two sim-only rules (docs/backend-blueprint.md, "Simulation"):
                                     │  1. the paper marker is the robot's start, so real targets are desk points;
                                     │     the World pose turns them into targets from the virtual robot
                                     │  2. ash inside a swept spot is cleaned (virtually): your real ash stays put;
                                     │     a patch is cleaned when every one of its planned spots is swept
                                     ▼
                               Observation, same shape as the real one: the mission cannot tell the difference
"""
import dataclasses
import math

from ..mission import rules
from ..vision.coverage import plan_target


class SimVision:
    """base: anything with `async measure_async() → Observation` (the real VisionService); world: sim.world.World.

    The spots to sweep are planned once and kept in `world.desk` until the next reset: the real model's outline moves a
    little at every measurement, and the real ash never goes, so re-planning each time would shuffle the spots (a counter
    that goes up and down, rings that flicker). A patch that the first picture missed, or new ash poured away from the
    old one, is added when a later picture shows it; ash poured onto an old patch is not seen until a reset."""

    def __init__(self, base, world, hub):
        self.base, self.world, self.hub = base, world, hub

    async def measure_async(self):
        seen = await self.base.measure_async()
        if seen.reason:
            return seen   # moving scene or no marker: the mission pauses, exactly as on the real robot
        for target in seen.targets:   # each cover is in the desk frame (= the marker's, where the virtual robot starts)
            if not self._known(target.cover):
                self.world.desk.append((target.cover, target.conf))
        targets = (self._target(cover, conf) for cover, conf in self.world.desk)
        targets = sorted((t for t in targets if t), key=lambda t: t.dist_cm)   # a patch with no spot left is cleaned
        self.hub.publish("world", **self.snapshot())
        return dataclasses.replace(seen, targets=tuple(targets))

    def _known(self, cover):
        """True when this patch is one already planned: one of its spots is within a grid step of a planned spot."""
        return any(math.dist(spot, planned) <= rules.COVER_SPACING_CM
                   for spot in cover for patch, _conf in self.world.desk for planned in patch)

    def _target(self, cover, conf):
        """The patch as the virtual robot sees it: its unswept spots, from the robot → the next Target, or None."""
        todo = [self.world.from_robot(x, y) for x, y in cover if not self.world.is_swept(x, y)]
        return plan_target(todo, conf)

    def snapshot(self):
        """Robot pose, swept spots and every planned spot with its cleaned flag (for /api/map and /ws "world")."""
        return {**self.world.snapshot(),
                "ash": [{"x": round(x, 1), "y": round(y, 1), "conf": round(conf, 2), "cleaned": self.world.is_swept(x, y)}
                        for cover, conf in self.world.desk for x, y in cover]}
