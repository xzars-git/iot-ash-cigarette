"""The parts on the robot's two round decks: the battery shield with two 18650 cells (lower deck, the heavy part low
and central), the ESP32-S3 CAM board with its OV5640 camera, the sensor and driver modules, the three edge sensors,
the status LED and the jumper wires. Sizes are the usual module sizes (mm); frame as in parts_frame.py.

Where it sits:  build_robot.py ──▶ parts_top.py ──shapes.py──▶ Blender scene ──▶ robot.glb
Layout rule: every module's place is in MODULES, read by modules() and wires(), so a wire always lands on its
module's header. Everything stays inside the 67.5 mm plate radius and clear of the four posts.
"""
import shapes as s
from details import header_pin, jumper, motor_leads, servo_cable, smd_row
from parts_frame import LOWER_Z, MOTOR_Y, PLATE_T, UPPER_Z, WHEEL_R, module
from sweeper import SERVO_SIDE

LOWER_TOP, UPPER_TOP = LOWER_Z + PLATE_T, UPPER_Z + PLATE_T
UPPER, LOWER = UPPER_TOP + 0.8, LOWER_TOP + 0.8   # a module board's centre height on each deck
S3_TOP = UPPER_TOP + 10.1                         # the top of the ESP32-S3 board (on its sockets)

# name: (size x/y, centre x/y, deck height, extras for module())
MODULES = {
    "drv8833": ((18.5, 16), (-22, -32), UPPER, dict(chips=[((6.5, 4.4), (1, 0))], pins=6)),
    "ina219": ((25.5, 22.3), (8, -38), UPPER, dict(chips=[((3, 3), (2, 3)), ((6.3, 3.2), (2, -5))], pins=6)),
    "mpu6050": ((16, 21), (-22, 32), UPPER, dict(chips=[((4, 4), (2, 0))], pins=8)),
    "aht20": ((12, 16), (34, 30), UPPER, dict(chips=[((3, 3), (1.5, 3)), ((2.5, 2), (1.5, -3))], pins=4)),
    "mq135": ((32, 22), (5, 44), UPPER, dict(chips=[((5, 4), (-9, 0))], pins=4, smd=0)),
    "mosfet": ((17, 34), (55, 0), LOWER, dict(chips=[((6.1, 6.6), (0, 8))], smd=0)),
}


def pin(name, index):
    """Header pin `index` of a module in MODULES: where a jumper's housing stands."""
    size, (x, y), deck, extras = MODULES[name]
    return header_pin((x, y, deck), size, extras["pins"], index)


def battery(m, root):
    group = s.part("battery", parent=root)
    board_z, x = LOWER_TOP + 3.8, -8.0   # on 3 mm spacers, centred on the lower deck
    s.box("shield_board", (98, 60, 1.6), (x, 0, board_z), m["pcb_black"], group, bevel_mm=0.5)
    for y in (-11.0, 11.0):
        s.box(f"holder_{y}", (77, 20.5, 11), (x - 3, y, board_z + 6.3), m["plastic_black"], group, bevel_mm=1)
        s.cylinder(f"cell_{y}", 9.25, 65, (x - 3, y, board_z + 11.6), m["cell"], axis="X", parent=group, segments=32)
        s.cylinder(f"cap_{y}", 4.5, 1.2, (x + 29.4, y, board_z + 11.6), m["steel"], axis="X", parent=group, segments=16)
    s.box("shield_usb", (6, 8, 3), (x + 47.5, 20, board_z + 2.3), m["steel"], group)
    s.box("shield_switch", (8, 4, 4), (x + 47.5, -22, board_z + 2.8), m["white"], group)


def brain(m, root):
    """The ESP32-S3 board on female headers in the middle of the upper deck, the camera on a bracket at its front."""
    group = s.part("esp32", parent=root)
    x, board_z = 16.0, UPPER_TOP + 9.3
    for y in (-11.4, 11.4):
        s.box(f"socket_{y}", (50.8, 2.5, 8.5), (x + 2, y, UPPER_TOP + 4.25), m["plastic_black"], group)
    s.box("s3_board", (64, 28, 1.6), (x, 0, board_z), m["pcb_black"], group, bevel_mm=0.5)
    s.box("s3_module", (25.5, 18, 3.1), (x + 18, 0, board_z + 2.35), m["steel"], group, bevel_mm=0.3)
    s.box("s3_antenna", (6, 18, 0.8), (x + 34.5, 0, board_z + 0.4), m["pcb_black"], group)
    s.box("s3_fpc", (4, 20, 2), (x - 6, 0, board_z + 1.8), m["white"], group)
    for y in (-6.5, 6.5):
        s.box(f"s3_usb_{y}", (7.4, 9, 3.2), (x - 30, y, board_z + 2.4), m["steel"], group, bevel_mm=0.8)
    for y in (-10, 10):
        s.box(f"s3_button_{y}", (3.5, 3.5, 1.5), (x - 20, y, board_z + 1.5), m["steel"], group)
    for dx in (-16.0, -13.0):   # the regulator's caps and resistors between the USB ports and the module
        smd_row(f"s3_{dx}", m, group, x + dx, 0, board_z + 0.8, 5, 3.2)

    camera = s.part("camera", parent=root)   # looks ahead at the dustpan: checks the ash before a sweep
    s.box("cam_bracket", (3, 14, 18), (x + 35, 0, UPPER_TOP + 9), m["plastic_black"], camera)
    s.box("cam_board", (1.6, 8.5, 8.5), (x + 38, 0, UPPER_TOP + 14), m["pcb_black"], camera)
    s.cylinder("cam_lens", 4, 6, (x + 42, 0, UPPER_TOP + 14), m["chip"], axis="X", parent=camera, segments=24)
    s.cylinder("cam_glass", 2.2, 0.6, (x + 45.2, 0, UPPER_TOP + 14), m["acrylic"], axis="X", parent=camera,
               segments=24)
    s.box("cam_ribbon", (40, 6, 0.3), (x + 14, 0, board_z + 4.6), m["fpc"], camera)


def modules(m, root):
    groups = {name: module(m, root, name, size, (x, y, deck), **extras)
              for name, (size, (x, y), deck, extras) in MODULES.items()}
    s.box("ina219_terminal", (7, 10, 8), (18, -38, UPPER_TOP + 5.6), m["wire_blue"], groups["ina219"])
    s.box("mosfet_terminal", (15, 6, 9), (55, -9, LOWER_TOP + 6.1), m["wire_blue"], groups["mosfet"])
    s.cylinder("mq135_base", 10.5, 4, (9, 44, UPPER_TOP + 3.6), m["plastic_black"], parent=groups["mq135"])
    s.cylinder("mq135_can", 9.5, 13, (9, 44, UPPER_TOP + 12), m["steel"], parent=groups["mq135"], segments=40)

    board = s.part("breadboard", parent=root)
    s.box("breadboard_body", (47, 35, 8.5), (-41, 0, UPPER_TOP + 4.25), m["white"], board, bevel_mm=0.8)
    s.box("breadboard_groove", (47.2, 2, 1), (-41, 0, UPPER_TOP + 8.2), m["plastic_black"], board)


def edge_sensors(m, root):
    """Two at the front corners (clear of the wheel notches), one at the back: each looks down at the table."""
    for name, x, y in (("tcrt_FL", 45, 48), ("tcrt_FR", 45, -48), ("tcrt_R", -62, 0)):
        group = s.part(name, parent=root)
        s.box(f"{name}_board", (1.6, 14, 30), (x, y, LOWER_Z - 15), m["pcb_blue"], group)
        s.box(f"{name}_head", (6, 10, 6), (x, y, 10), m["plastic_black"], group)
        for dy, color in ((-2.5, "wire_blue"), (2.5, "chip")):
            s.cylinder(f"{name}_eye_{dy}", 2.4, 4, (x, y + dy, 6), m[color], parent=group, segments=16)


def status_led(m, root):
    group = s.part("led", parent=root)
    s.cylinder("led_status", 2.5, 5.5, (40, -24, UPPER_TOP + 2.75), m["led"], parent=group, segments=20)
    s.sphere("led_dome", 2.5, (40, -24, UPPER_TOP + 5.5), m["led"], group)


def wires(m, root):
    """Jumpers from the ESP32 board to each module's header, the servo cable, and both motors' leads."""
    group = s.part("wires", parent=root)
    jumpers = [
        ("wire_mpu", "wire_yellow", (-6, 12, S3_TOP), [(-12, 24, UPPER_TOP + 26)], pin("mpu6050", 2)),
        ("wire_aht", "wire_blue", (30, 12, S3_TOP), [(32, 22, UPPER_TOP + 24)], pin("aht20", 1)),
        ("wire_mq", "wire_black", (6, 12, S3_TOP), [(-2, 30, UPPER_TOP + 28)], pin("mq135", 1)),
        ("wire_power", "wire_red", (-50, -10, UPPER_TOP + 8.5), [(-30, -28, UPPER_TOP + 24)], pin("ina219", 0)),
        ("wire_drv", "wire_yellow", (-10, -12, S3_TOP), [(-18, -24, UPPER_TOP + 24)], pin("drv8833", 2)),
    ]
    for name, color, start, middle, end in jumpers:
        jumper(name, m, color, group, start, middle, end)
    servo_cable(m, group, servo_side=SERVO_SIDE, board_pin=(40, -12, S3_TOP))
    # motor leads: out past the plates' edge at the back corner (r > 67.5 mm), up, then across to the driver
    _, (dx, dy), _, _ = MODULES["drv8833"]
    for sign, tag in ((1, "L"), (-1, "R")):
        path = [(-42.5, sign * MOTOR_Y, WHEEL_R + 3), (-50, sign * 50, 40), (-47, sign * 52, 62),
                (-40, sign * 57, UPPER_TOP + 8), (-30, dy + 12 * sign, UPPER_TOP + 14), (dx + 6, dy + 4 * sign, UPPER + 1)]
        motor_leads(m, group, tag, path)


def build_top(m, root):
    battery(m, root)
    brain(m, root)
    modules(m, root)
    edge_sensors(m, root)
    status_led(m, root)
    wires(m, root)
