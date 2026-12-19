"""The sweeper, excavator style: a fixed dustpan at the front (one 3D-printed piece with a tower), an MG90S on the
tower with its shaft across the robot, and an arm that swings in the robot's forward-up plane. At its end a brush
hangs on a hinge (the flap): pulling back it is held upright and drags the ash over the lip into the pan; moving
forward it swings up and slides over the ash, so the return stroke never pushes ash back out. One servo, no
second joint.

Where it sits:  parts_top.py / build_robot.py ──▶ sweeper.py ──shapes.py──▶ Blender scene ──▶ robot.glb
Contract with web/src/scene/Robot.tsx: node `broom_arm` turns about its local Y axis (the servo shaft; three.js:
local Z), built hanging straight down; node `broom_flap` (inside it) turns about the same axis at the brush.

Geometry (mm, robot frame): the pivot is 72 mm up, 94 mm ahead; the bristle tips are 80 mm from it, 8 mm more than
its height, so the bristles bend on the desk where |angle| < 26°: from 129 mm ahead (touch down) back to 76 mm
(inside the pan). The dustpan lip is at 112 mm, so the mission brings the ash ~120 mm ahead
(server/ashserver/mission/rules.py SWEEP_AT_CM).
"""
import shapes as s

PIVOT = (94.0, -27.0, 72.0)            # the servo shaft: the arm's plane is 27 mm right of the middle
ARM = 61.5                             # pivot to the brush hinge; + 18.5 mm of brush = 80 mm to the bristle tips
PAN_BACK, PAN_LIP, PAN_HALF_W = 69.0, 112.0, 42.0
SERVO_SIDE = (79.0, -37.0, 60.0)       # where the servo's cable leaves its body (wires() routes it from here)


def dustpan(m, root):
    """Back wall bolted under the lower plate, floor flat on the desk, low sides, a tower for the servo."""
    pan = s.part("dustpan", parent=root)
    depth = PAN_LIP - PAN_BACK
    s.box("pan_tab", (12, 40, 2.5), (PAN_BACK - 5, 0, 42.75), m["white"], pan)   # screws to the lower plate
    s.box("pan_back", (2, 2 * PAN_HALF_W, 42), (PAN_BACK, 0, 23), m["white"], pan, bevel_mm=0.5)
    s.box("pan_floor", (depth, 2 * PAN_HALF_W, 1.5), (PAN_BACK + depth / 2, 0, 0.75), m["white"], pan, bevel_mm=0.4)
    for y in (-PAN_HALF_W - 0.75, PAN_HALF_W + 0.75):
        s.box(f"pan_side_{y}", (depth, 1.5, 16), (PAN_BACK + depth / 2, y, 8), m["white"], pan, bevel_mm=0.4)
    s.box("pan_tower", (24, 3, 50), (90, -44.5, 39), m["white"], pan, bevel_mm=0.6)


def servo(m, root):
    """MG90S on the tower, lying on its side so the shaft points across the robot (+Y), at PIVOT."""
    group = s.part("servo", parent=root)
    x, _, z = PIVOT
    s.box("servo_body", (22.8, 12.2, 22.7), (x - 4, -36.9, z - 6), m["servo"], group, bevel_mm=0.8)
    s.box("servo_ears", (32.5, 2.5, 10), (x - 4, -42, z - 6), m["servo"], group, bevel_mm=0.5)
    s.cylinder("servo_boss", 6, 3, (x, -29.5, z), m["servo"], axis="Y", parent=group, segments=24)


def arm(m, root):
    """The arm, hanging straight down from the shaft in the file; the web app swings it (rest: forward-up)."""
    group = s.part("broom_arm", origin=PIVOT, parent=root)
    s.cylinder("horn", 4, 2, (0, 0, 0), m["white"], axis="Y", parent=group, segments=20)
    s.box("arm_bar", (6, 3, ARM + 6), (0, 1.5, -ARM / 2), m["white"], group, bevel_mm=0.8)
    s.box("arm_cross", (5, 30, 4), (0, 15, -ARM), m["white"], group, bevel_mm=0.8)   # to the middle of the pan

    flap = s.part("broom_flap", origin=(0, -PIVOT[1], -ARM), parent=group)   # the hinge, centred on the robot
    s.cylinder("flap_hinge", 2, 60, (0, 0, 0), m["steel"], axis="Y", parent=flap, segments=12)
    s.box("brush_back", (4, 60, 10), (0, 0, -6), m["white"], flap, bevel_mm=0.8)
    for index in range(12):   # bristle tufts: 18.5 mm below the hinge in all
        s.box(f"bristle_{index}", (5, 3.6, 8.5), (0, -26 + index * 4.7, -14.25), m["bristle"], flap)


def build_sweeper(m, root):
    """The whole front sweeper: the pan (with the servo tower), the servo on it, and the arm with its flap."""
    dustpan(m, root)
    servo(m, root)
    arm(m, root)
