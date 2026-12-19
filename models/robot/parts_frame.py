"""The robot's frame: the shared sizes, the materials, the two round acrylic plates on brass posts, the TT motors
with their wheels, and the two nylon casters. Used by build_robot.py; sizes in mm (shapes.py), frame: X forward,
Y left, Z up, origin = the turning centre (the middle of the round kit, between the wheels) on the desk.

Where it sits:  build_robot.py ──▶ parts_frame.py + parts_top.py + sweeper.py ──shapes.py──▶ Blender ──▶ robot.glb

The kit: "2WD smart car chassis, round, 2 layers" (docs/shopping-list.md, CNC Store KIT-0007). Its sizes below are
the seller's usual figures, not measured yet: measure the real plates and change them here, everything follows.
"""
import math

import shapes as s
from details import smd_row

PLATE_R = 67.5                                   # knob: plate diameter ~135 mm (seller figure, measure it)
PLATE_T = 3.0
LOWER_Z, UPPER_Z = 44.0, 77.0                    # plate bottoms: lower clears the motors, 30 mm brass posts
WHEEL_R, WHEEL_W, WHEEL_Y = 32.5, 26.0, 58.0     # 65 mm wheels; centre plane 58 mm out, in notches of the lower plate
SLOT_X, SLOT_Y = 36.0, 43.0                      # the notch: wheel radius + 3.5 mm play, from the wheel's inner face
MOTOR_Y = 33.0                                   # TT motor body centre, inboard of the wheel
POSTS = [(41.0 * sx, 41.0 * sy) for sx in (1, -1) for sy in (1, -1)]   # 4 posts at 45° on a 58 mm radius
CASTER_X = 50.0                                  # the kit's two nylon casters, front and back


def colors():
    c = s.hex_color
    return {
        "acrylic": s.material("acrylic", c("#cfe6ef"), roughness=0.08, alpha=0.35),
        "yellow": s.material("tt_yellow", c("#f2c21b"), roughness=0.45),
        "rubber": s.material("rubber", c("#1b1b1b"), roughness=0.9),
        # real metal (metallic 1): the web scene lights it with a small studio environment, so it reflects
        "brass": s.material("brass", c("#c9a24a"), metallic=1.0, roughness=0.35),
        "steel": s.material("steel", c("#c4c7cb"), metallic=1.0, roughness=0.3),
        "pcb_blue": s.material("pcb_blue", c("#1f4fa3"), roughness=0.55),
        "pcb_black": s.material("pcb_black", c("#141414"), roughness=0.5),
        "chip": s.material("chip", c("#0c0c0c"), roughness=0.4),
        "gold": s.material("gold", c("#d4a640"), metallic=1.0, roughness=0.3),
        "smd_cap": s.material("smd_cap", c("#b48a5c"), roughness=0.5),
        "plastic_black": s.material("plastic_black", c("#222222"), roughness=0.6),
        "cell": s.material("cell_wrap", c("#1d8a8a"), roughness=0.35),
        "white": s.material("white_plastic", c("#e8e6e1"), roughness=0.5),
        "servo": s.material("servo_body", c("#2b2b30"), roughness=0.5),
        "bristle": s.material("bristle", c("#4a3f35"), roughness=0.95),
        "led": s.material("led_green", c("#3ddc84"), emission=c("#3ddc84"), roughness=0.2),
        "wire_red": s.material("wire_red", c("#d33b2c"), roughness=0.6),
        "wire_black": s.material("wire_black", c("#1e1e1e"), roughness=0.6),
        "wire_yellow": s.material("wire_yellow", c("#e8c22a"), roughness=0.6),
        "wire_blue": s.material("wire_blue", c("#2d6fd6"), roughness=0.6),
        "wire_brown": s.material("wire_brown", c("#6b3f22"), roughness=0.6),
        "wire_orange": s.material("wire_orange", c("#e8822a"), roughness=0.6),
    }


def _arc(start, end, step=math.radians(5)):
    """Points on the plate's circle from angle start to end (radians, counter-clockwise), both ends included."""
    count = max(2, math.ceil((end - start) / step) + 1)
    return [(PLATE_R * math.cos(a), PLATE_R * math.sin(a))
            for a in (start + (end - start) * i / (count - 1) for i in range(count))]


def notched_disc():
    """The lower plate's outline: the circle with a rectangular notch each side where a wheel passes through it."""
    edge_y = math.sqrt(PLATE_R ** 2 - SLOT_X ** 2)   # where a notch's side meets the circle
    turn = math.atan2(edge_y, SLOT_X)
    return [*_arc(-turn, turn), (SLOT_X, edge_y), (SLOT_X, SLOT_Y), (-SLOT_X, SLOT_Y), (-SLOT_X, edge_y),
            *_arc(math.pi - turn, math.pi + turn), (-SLOT_X, -edge_y), (-SLOT_X, -SLOT_Y), (SLOT_X, -SLOT_Y),
            (SLOT_X, -edge_y)]


def chassis(m, root):
    group = s.part("chassis", parent=root)
    s.plate("plate_lower", notched_disc(), LOWER_Z, PLATE_T, m["acrylic"], group, bevel_mm=1)
    s.plate("plate_upper", _arc(0, 2 * math.pi)[:-1], UPPER_Z, PLATE_T, m["acrylic"], group, bevel_mm=1)
    for x, y in POSTS:
        s.cylinder(f"post_{x}_{y}", 2.8, UPPER_Z - LOWER_Z - PLATE_T, (x, y, (LOWER_Z + PLATE_T + UPPER_Z) / 2),
                   m["brass"], parent=group, segments=6)   # hex posts
        for z in (LOWER_Z - 1, UPPER_Z + PLATE_T + 1):
            s.cylinder(f"screw_{x}_{y}_{z}", 2.6, 2, (x, y, z), m["steel"], parent=group, segments=16)


def drive_side(m, root, side):
    """One TT motor under the lower plate and its wheel, which turns about its axle (node wheel_L / wheel_R)."""
    sign, tag = (1, "L") if side == "left" else (-1, "R")
    motor = s.part(f"motor_{tag}", parent=root)
    y_body = sign * MOTOR_Y
    s.box(f"gearbox_{tag}", (37, 22.5, 18.8), (6.5, y_body, WHEEL_R), m["yellow"], motor, bevel_mm=1.5)
    s.cylinder(f"can_{tag}", 10.0, 30, (-27, y_body, WHEEL_R), m["steel"], axis="X", parent=motor)
    shaft_y = (MOTOR_Y + 11.25 + WHEEL_Y) / 2   # from the gearbox side into the wheel hub
    s.cylinder(f"shaft_{tag}", 2.7, WHEEL_Y - MOTOR_Y, (0, sign * shaft_y, WHEEL_R), m["white"], axis="Y",
               parent=motor, segments=12)
    s.box(f"bracket_{tag}", (8, 22, 12), (6.5, y_body, LOWER_Z - 6), m["acrylic"], motor)
    for dy in (-3.0, 3.0):   # the two solder tabs on the can's back, where the leads go
        s.box(f"tab_{tag}_{dy}", (0.4, 2.2, 5), (-42.2, y_body + dy, WHEEL_R + 2), m["brass"], motor)

    wheel = s.part(f"wheel_{tag}", origin=(0, sign * WHEEL_Y, WHEEL_R), parent=root)
    s.cylinder(f"tire_{tag}", WHEEL_R, WHEEL_W, (0, 0, 0), m["rubber"], axis="Y", parent=wheel, segments=48, bevel_mm=3)
    s.cylinder(f"rim_{tag}", 22.0, WHEEL_W + 1, (0, 0, 0), m["yellow"], axis="Y", parent=wheel, segments=40)
    for index in range(24):   # tread blocks, so a turning wheel reads as turning
        angle = 2 * math.pi * index / 24
        s.box(f"tread_{tag}_{index}", (3, WHEEL_W - 4, 2.2),
              (math.sin(angle) * (WHEEL_R + 0.6), 0, math.cos(angle) * (WHEEL_R + 0.6)), m["rubber"], wheel,
              rotation=(0, math.degrees(angle), 0))
    for index in range(6):   # spokes
        s.box(f"spoke_{tag}_{index}", (3, WHEEL_W + 2, 34), (0, 0, 0), m["yellow"], wheel, rotation=(0, index * 30, 0))
    s.cylinder(f"hub_{tag}", 5, WHEEL_W + 3, (0, 0, 0), m["white"], axis="Y", parent=wheel, segments=16)


def casters(m, root):
    """The kit's two nylon swivel casters, front and back: mount plate, swivel, fork, wheel (44 mm tall)."""
    group = s.part("caster", parent=root)
    for x in (CASTER_X, -CASTER_X):
        s.box(f"caster_plate_{x}", (16, 16, 2), (x, 0, LOWER_Z - 1), m["steel"], group, bevel_mm=0.5)
        s.cylinder(f"caster_swivel_{x}", 7, 8, (x, 0, LOWER_Z - 6), m["steel"], parent=group, segments=20)
        for y in (-5.5, 5.5):
            s.box(f"caster_fork_{x}_{y}", (12, 1.5, 24), (x - 3, y, 22), m["steel"], group)
        s.cylinder(f"caster_wheel_{x}", 9, 8, (x - 3, 0, 9), m["white"], axis="Y", parent=group, segments=24)


def module(m, root, name, size, center, color="pcb_blue", chips=(), pins=0, smd=4):
    """A breakout module: board, chips on top, a header along its short edge, a column of SMD parts beside it."""
    group = s.part(name, parent=root)
    s.box(f"{name}_board", (size[0], size[1], 1.6), center, m[color], group, bevel_mm=0.4)
    top = center[2] + 0.8
    for index, (chip_size, offset) in enumerate(chips):
        s.box(f"{name}_chip{index}", (*chip_size, 1.2), (center[0] + offset[0], center[1] + offset[1], top + 0.6),
              m["chip"], group)
    if pins:
        start = (center[0] - size[0] / 2 + 1.5, center[1] - 1.27 * (pins - 1), top + 1.25)
        s.pin_row(f"{name}_pins", start, 2.54, pins, m["gold"], m["plastic_black"], group, axis="Y")
    if smd:
        smd_row(name, m, group, center[0] - size[0] / 2 + 5.5, center[1], top, smd, size[1] / (smd + 1))
    return group
