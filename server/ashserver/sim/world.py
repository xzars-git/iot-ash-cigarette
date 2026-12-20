"""The simulated desk: where the virtual robot is, and which spots it has swept. Shared by sim/robot.py (moves
the robot, adds swept spots) and sim/vision.py (sees the desk from the robot). Simulation only (ASH_SIM=1).

Desk frame: the paper marker's position, where the virtual robot starts. x = the marker's forward (arrow side),
y = its left, centimetres; heading in degrees, counter-clockwise from x. Why this frame: the paper never moves,
so every real measurement (targets "from the marker") is already in it, with no extra calibration.
"""
import math
from dataclasses import dataclass, field

from ..mission import rules


@dataclass
class World:
    """The robot pose and the swept spots. Changed only on the event loop (by the sim robot)."""
    x: float = 0.0
    y: float = 0.0
    heading: float = 0.0
    swept: list = field(default_factory=list)   # (x, y) brush centres, desk frame
    desk: list = field(default_factory=list)    # [(spots of one patch, conf)]: planned once; new patches join, a reset clears it

    def reset(self):
        """Robot back on the marker, nothing swept: after you pour new ash."""
        self.x = self.y = self.heading = 0.0
        self.swept.clear()
        self.desk.clear()   # the ash may have changed: the next measurement plans the spots again

    def ahead(self, cm):
        """The desk point cm straight ahead of the robot → (x, y)."""
        heading = math.radians(self.heading)
        return self.x + cm * math.cos(heading), self.y + cm * math.sin(heading)

    def sweep(self):
        """The brush clears the spot just past the dustpan lip, in front of the robot."""
        self.swept.append(self.ahead(rules.SWEEP_AT_CM))

    def is_swept(self, x, y):
        """True when a desk point lies inside a swept spot: that ash counts as cleaned (virtually)."""
        return any(math.hypot(x - sx, y - sy) <= rules.BRUSH_RADIUS_CM for sx, sy in self.swept)

    def from_robot(self, x, y):
        """A desk point as the robot sees it → (forward_cm, left_cm): shift to the robot, rotate by -heading."""
        heading = math.radians(self.heading)
        dx, dy = x - self.x, y - self.y
        return (dx * math.cos(heading) + dy * math.sin(heading),
                -dx * math.sin(heading) + dy * math.cos(heading))

    def snapshot(self):
        """JSON for the web app's 3D view and desk map."""
        return {"x": round(self.x, 2), "y": round(self.y, 2), "heading": round(self.heading, 1),
                "swept": [[round(sx, 1), round(sy, 1)] for sx, sy in self.swept]}
