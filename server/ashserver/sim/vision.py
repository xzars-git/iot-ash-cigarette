"""SimVision: the real webcam measurement, seen from the virtual robot. Simulation only (ASH_SIM=1).

Where it sits
-------------
    mission runner ──measure──▶ SimVision.measure_async ──▶ VisionService.measure_async (real webcam + YOLO + marker)
                                     │ the two sim-only rules (docs/backend-blueprint.md, "Simulation"):
                                     │  1. the paper marker is the robot's start, so real targets are desk points;
                                     │     the World pose turns them into targets from the virtual robot
                                     │  2. ash inside a swept spot is cleaned (virtually): your real ash stays put
                                     ▼
                               Observation, same shape as the real one: the mission cannot tell the difference
"""
import dataclasses

from ..vision.localize import steer
from ..vision.service import Target


class SimVision:
    """base: anything with `async measure_async() → Observation` (the real VisionService); world: sim.world.World."""

    def __init__(self, base, world, hub):
        self.base, self.world, self.hub = base, world, hub
        self.ash = []   # the last real ash desk points [(x, y, conf)], for the 3D view and the map

    async def measure_async(self):
        seen = await self.base.measure_async()
        if seen.reason:
            return seen   # moving scene or no marker: the mission pauses, exactly as on the real robot
        self.ash = [(t.forward_cm, t.left_cm, t.conf) for t in seen.targets]
        targets = sorted((self._target(x, y, conf) for x, y, conf in self.ash if not self.world.is_swept(x, y)),
                         key=lambda t: t.dist_cm)
        self.hub.publish("world", **self.snapshot())
        return dataclasses.replace(seen, targets=tuple(targets))

    def _target(self, x, y, conf):
        forward, left = self.world.from_robot(x, y)
        turn_deg, dist_cm = steer(forward * 10, left * 10)   # steer works in millimetres
        return Target(forward, left, turn_deg, dist_cm, conf)

    def snapshot(self):
        """Robot pose, swept spots and every ash point with its cleaned flag (for /api/map and /ws "world")."""
        return {**self.world.snapshot(),
                "ash": [{"x": round(x, 1), "y": round(y, 1), "conf": round(conf, 2), "cleaned": self.world.is_swept(x, y)}
                        for x, y, conf in self.ash]}
