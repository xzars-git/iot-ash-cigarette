"""The small things that make the model read as a real build, not a set of boxes: SMD resistors and capacitors on
the boards, jumper wires with their black Dupont housings plugged onto header pins, the servo's three-wire cable,
and the red/black motor leads. Sizes in mm, frame as in shapes.py (X forward, Y left, Z up).

Where it sits:  build_robot.py ──▶ parts_top.py / parts_frame.py ──▶ details.py ──shapes.py──▶ Blender scene
Cost: these add triangles, not draw calls (merge.py joins everything that shares a material).
"""
import shapes as s

HOUSING = (2.5, 2.5, 12.0)   # one Dupont housing: 2.54 mm pitch, 12-14 mm long
LIFT = 8.0                   # the wire leaves the housing top and bends this far above it


def smd_row(prefix, m, group, x, y_middle, z_top, count, spacing):
    """`count` 0603 parts (1.6 x 0.8 mm) in a column along Y, alternating resistor (black) and capacitor (tan)."""
    for index in range(count):
        y = y_middle + (index - (count - 1) / 2) * spacing
        color = "chip" if index % 2 == 0 else "smd_cap"
        s.box(f"{prefix}_smd{index}", (0.8, 1.6, 0.5), (x, y, z_top + 0.25), m[color], group)


def header_pin(center, size, pins, index):
    """Where pin `index` of a module's header sits (x, y, top of the plastic strip), as module() lays it out."""
    x = center[0] - size[0] / 2 + 1.5
    y = center[1] - 1.27 * (pins - 1) + 2.54 * index
    return (x, y, center[2] + 0.8 + 2.5)


def jumper(name, m, color, group, start, middle, end, width_pins=1):
    """A jumper wire from the pin at `start` to the pin at `end` through `middle`, a housing on each pin.

    Housings stand straight up (that is how they sit on a header), so the wire leaves each one vertically.
    """
    for tag, (x, y, z) in (("a", start), ("b", end)):
        size = (HOUSING[0], HOUSING[1] * width_pins, HOUSING[2])
        s.box(f"{name}_housing_{tag}", size, (x, y, z + HOUSING[2] / 2), m["plastic_black"], group, bevel_mm=0.3)
    top = HOUSING[2]
    points = [(start[0], start[1], start[2] + top), (start[0], start[1], start[2] + top + LIFT), *middle,
              (end[0], end[1], end[2] + top + LIFT), (end[0], end[1], end[2] + top)]
    s.wire(name, points, m[color], group)


def servo_cable(m, group, servo_side, board_pin):
    """The MG90S's own flat cable: brown, red, orange side by side, a 3-pin housing at the board end."""
    x0, y0, z0 = servo_side
    x1, y1, z1 = board_pin
    for offset, color in ((-1.0, "wire_brown"), (0.0, "wire_red"), (1.0, "wire_orange")):
        points = [(x0, y0 + offset, z0), (x0 - 10, y0 + offset, z0 + 4), (x1 + 6, y1 - 10, z1 + HOUSING[2] + 14),
                  (x1, y1 + offset * 2.54, z1 + HOUSING[2] + LIFT), (x1, y1 + offset * 2.54, z1 + HOUSING[2])]
        s.wire(f"servo_cable_{color}", points, m[color], group, thickness_mm=0.5)
    s.box("servo_cable_housing", (HOUSING[0], HOUSING[1] * 3, HOUSING[2]), (x1, y1, z1 + HOUSING[2] / 2),
          m["plastic_black"], group, bevel_mm=0.3)


def motor_leads(m, group, sign, can_end_x, can_y, can_z, board_xy, board_z):
    """Red and black leads soldered to a TT motor's tabs, up through the plate slot, to the motor driver board."""
    bx, by = board_xy
    for offset, color in ((-1.6, "wire_black"), (1.6, "wire_red")):
        points = [(can_end_x, can_y + offset, can_z + 3), (can_end_x - 5, can_y + offset, can_z + 12),
                  (can_end_x - 4, sign * 55 + offset, 52), (-10, by + sign * 10 + offset, board_z + 10),
                  (bx, by + offset, board_z + 1)]
        s.wire(f"motor_lead_{color}_{sign}", points, m[color], group, thickness_mm=0.5)
