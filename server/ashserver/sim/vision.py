"""SimVision: the real webcam measurement, seen from the virtual robot. Simulation only (ASH_SIM=1).

Where it sits
-------------
    mission runner ──measure──▶ SimVision.measure_async ──▶ VisionService.measure_async (real webcam + YOLO + marker)
                                     │ the two sim-only rules (docs/backend-blueprint.md, "Simulation"):
                                     │  1. the paper marker is the robot's start, so real targets are desk points;
                                     │     the World pose turns them into targets from the virtual robot
                                     │  2. ash inside a swept spot is cleaned (virtually): your real ash stays put;
                                     │     a patch is cleaned when every one of its cover spots is swept
                                     ▼
                               Observation, same shape as the real one: the mission cannot tell the difference
"""
import dataclasses

from ..vision.coverage import plan_target


class SimVision:
    """base: anything with `async measure_async() → Observation` (the real VisionService); world: sim.world.World."""

    def __init__(self, base, world, hub):
        self.base, self.world, self.hub = base, world, hub
        self.ash = []   # the last real cover points [(x, y, conf)] of every patch, desk frame: the 3D view and the map

    async def measure_async(self):
        seen = await self.base.measure_async()
        if seen.reason:
            return seen   # moving scene or no marker: the mission pauses, exactly as on the real robot
        patches = [(t.cover, t.conf) for t in seen.targets]   # the real spots of each patch, in the desk frame
        self.ash = [(x, y, conf) for cover, conf in patches for x, y in cover]
        targets = (self._target(cover, conf) for cover, conf in patches)
        targets = sorted((t for t in targets if t), key=lambda t: t.dist_cm)   # a patch with no spot left is cleaned
        self.hub.publish("world", **self.snapshot())
        return dataclasses.replace(seen, targets=tuple(targets))

    def _target(self, cover, conf):
        """The patch as the virtual robot sees it: its unswept spots, from the robot → the next Target, or None."""
        todo = [self.world.from_robot(x, y) for x, y in cover if not self.world.is_swept(x, y)]
        return plan_target(todo, conf)

    def snapshot(self):
        """Robot pose, swept spots and every cover point with its cleaned flag (for /api/map and /ws "world")."""
        return {**self.world.snapshot(),
                "ash": [{"x": round(x, 1), "y": round(y, 1), "conf": round(conf, 2), "cleaned": self.world.is_swept(x, y)}
                        for x, y, conf in self.ash]}
