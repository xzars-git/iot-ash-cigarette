"""The parts on the robot's plates: battery shield with two 18650 cells, the ESP32-S3 CAM board with its OV5640
camera, the motor driver and sensor modules, the MG90S servo with the broom arm, the dustpan, the three edge
sensors, the status LED and the jumper wires. Sizes are the usual module sizes (mm); frame as in shapes.py.

Where it sits:  build_robot.py ──▶ parts_top.py ──shapes.py──▶ Blender scene ──▶ robot.glb
"""
import shapes as s
from details import header_pin, jumper, motor_leads, servo_cable, smd_row
from parts_frame import LOWER_Z, PLATE_T, UPPER_Z, WHEEL_R, module

LOWER_TOP, UPPER_TOP = LOWER_Z + PLATE_T, UPPER_Z + PLATE_T


def battery(m, root):
    group = s.part("battery", parent=root)
    board_z = LOWER_TOP + 3.8   # on 3 mm spacers
    s.box("shield_board", (98, 60, 1.6), (-55, 0, board_z), m["pcb_black"], group, bevel_mm=0.5)
    for y in (-11.0, 11.0):
        s.box(f"holder_{y}", (77, 20.5, 11), (-58, y, board_z + 6.3), m["plastic_black"], group, bevel_mm=1)
        s.cylinder(f"cell_{y}", 9.25, 65, (-58, y, board_z + 11.6), m["cell"], axis="X", parent=group, segments=32)
        s.cylinder(f"cap_{y}", 4.5, 1.2, (-25.6, y, board_z + 11.6), m["steel"], axis="X", parent=group, segments=16)
    s.box("shield_usb", (6, 8, 3), (-7.5, 20, board_z + 2.3), m["steel"], group)
    s.box("shield_switch", (8, 4, 4), (-7.5, -22, board_z + 2.8), m["white"], group)


def brain(m, root):
    """The ESP32-S3 board on female headers, module at the front, the camera on a small bracket ahead of it."""
    group = s.part("esp32", parent=root)
    board_z = UPPER_TOP + 9.3
    for y in (-11.4, 11.4):
        s.box(f"socket_{y}", (50.8, 2.5, 8.5), (24, y, UPPER_TOP + 4.25), m["plastic_black"], group)
    s.box("s3_board", (64, 28, 1.6), (22, 0, board_z), m["pcb_black"], group, bevel_mm=0.5)
    s.box("s3_module", (25.5, 18, 3.1), (40, 0, board_z + 2.35), m["steel"], group, bevel_mm=0.3)
    s.box("s3_antenna", (6, 18, 0.8), (56.5, 0, board_z + 0.4), m["pcb_black"], group)
    s.box("s3_fpc", (4, 20, 2), (16, 0, board_z + 1.8), m["white"], group)
    for y in (-6.5, 6.5):
        s.box(f"s3_usb_{y}", (7.4, 9, 3.2), (-8, y, board_z + 2.4), m["steel"], group, bevel_mm=0.8)
    for x, y in ((2, -10), (2, 10)):
        s.box(f"s3_button_{y}", (3.5, 3.5, 1.5), (x, y, board_z + 1.5), m["steel"], group)
    for x in (6.0, 9.0):   # the regulator's caps and resistors between the USB ports and the module
        smd_row(f"s3_{x}", m, group, x, 0, board_z + 0.8, 5, 3.2)

    camera = s.part("camera", parent=root)
    s.box("cam_bracket", (3, 14, 18), (63, 0, UPPER_TOP + 9), m["plastic_black"], camera)
    s.box("cam_board", (1.6, 8.5, 8.5), (66, 0, UPPER_TOP + 14), m["pcb_black"], camera)
    s.cylinder("cam_lens", 4, 6, (70, 0, UPPER_TOP + 14), m["chip"], axis="X", parent=camera, segments=24)
    s.cylinder("cam_glass", 2.2, 0.6, (73.2, 0, UPPER_TOP + 14), m["acrylic"], axis="X", parent=camera, segments=24)
    s.box("cam_ribbon", (48, 6, 0.3), (40, 0, board_z + 4.6), m["fpc"], camera)


def modules(m, root):
    module(m, root, "drv8833", (18.5, 16), (20, 32, LOWER_TOP + 0.8),
           chips=[((6.5, 4.4), (1, 0))], pins=6)
    ina = module(m, root, "ina219", (25.5, 22.3), (25, -36, LOWER_TOP + 0.8),
                 chips=[((3, 3), (2, 3)), ((6.3, 3.2), (2, -5))], pins=6)
    s.box("ina219_terminal", (7, 10, 8), (35, -36, LOWER_TOP + 5.6), m["wire_blue"], ina)
    mosfet = module(m, root, "mosfet", (34, 17), (58, -2, LOWER_TOP + 0.8),
                    chips=[((6.6, 6.1), (-6, 0)), ((6.6, 6.1), (6, 0))])
    s.box("mosfet_terminal", (6, 15, 9), (72, -2, LOWER_TOP + 6.1), m["wire_blue"], mosfet)
    module(m, root, "mpu6050", (16, 21), (-28, 30, UPPER_TOP + 0.8),
           chips=[((4, 4), (2, 0))], pins=8)
    module(m, root, "aht20", (12, 16), (74, 42, UPPER_TOP + 0.8),
           chips=[((3, 3), (1.5, 3)), ((2.5, 2), (1.5, -3))], pins=4)
    mq = module(m, root, "mq135", (32, 22), (-98, 30, UPPER_TOP + 0.8), chips=[((5, 4), (-9, 0))], pins=4, smd=0)
    s.cylinder("mq135_base", 10.5, 4, (-94, 30, UPPER_TOP + 3.6), m["plastic_black"], parent=mq)
    s.cylinder("mq135_can", 9.5, 13, (-94, 30, UPPER_TOP + 12), m["steel"], parent=mq, segments=40)

    board = s.part("breadboard", parent=root)
    s.box("breadboard_body", (47, 35, 8.5), (-80, -30, UPPER_TOP + 4.25), m["white"], board, bevel_mm=0.8)
    s.box("breadboard_groove", (47.2, 2, 1), (-80, -30, UPPER_TOP + 8.2), m["plastic_black"], board)


def sweeper(m, root):
    """MG90S servo at the front right; the broom arm swings about the servo shaft (node `broom_arm`, local Z)."""
    servo = s.part("servo", parent=root)
    s.box("servo_body", (22.8, 12.2, 22.7), (62, -45, UPPER_TOP + 11.35), m["servo"], servo, bevel_mm=0.8)
    s.box("servo_tabs", (32.5, 12.2, 2.5), (62, -45, UPPER_TOP + 18), m["servo"], servo, bevel_mm=0.5)
    s.cylinder("servo_top", 6, 5.5, (67, -45, UPPER_TOP + 25.4), m["servo"], parent=servo)

    shaft = (67.0, -45.0, UPPER_TOP + 29.5)
    # the brush must pass the sweep spot, 140 mm ahead of the turning centre (rules.py SWEEP_AT_CM, just past the
    # dustpan lip): from the shaft that is hypot(140 - 67, 45) = 86 mm away
    reach = 86.0
    arm = s.part("broom_arm", origin=shaft, parent=root)
    s.cylinder("horn", 3.5, 2.5, (0, 0, 0), m["white"], parent=arm, segments=20)
    s.box("arm_bar", (reach, 5, 3), (reach / 2, 0, 1.5), m["white"], arm, bevel_mm=0.8)
    s.cylinder("arm_rod", 2.2, shaft[2] - 9, (reach, 0, -(shaft[2] - 9) / 2 + 1.5), m["steel"], parent=arm, segments=12)
    s.box("brush_head", (10, 34, 6), (reach, 0, -shaft[2] + 11), m["white"], arm, bevel_mm=1)
    for index in range(9):   # bristle tufts down to the desk
        s.box(f"bristle_{index}", (7, 2.4, 7.5), (reach, -14 + index * 3.5, -shaft[2] + 4.2), m["bristle"], arm)

    pan = s.part("dustpan", parent=root)
    s.box("pan_floor", (38, 110, 1.5), (106, 0, 4.4), m["white"], pan, rotation=(0, 11, 0))
    for y in (-55.0, 55.0):
        s.box(f"pan_side_{y}", (38, 1.5, 9), (106, y, 8), m["white"], pan)
    s.box("pan_back", (1.5, 110, 20), (88, 0, 18), m["white"], pan)
    for y in (-40.0, 40.0):
        s.box(f"pan_bracket_{y}", (4, 8, 17), (86.5, y, 35.5), m["white"], pan)


def edge_sensors(m, root):
    for name, x, y in (("tcrt_FL", 80, 52), ("tcrt_FR", 80, -52), ("tcrt_R", -121, 0)):
        group = s.part(name, parent=root)
        s.box(f"{name}_board", (1.6, 14, 30), (x, y, LOWER_Z - 15), m["pcb_blue"], group)
        s.box(f"{name}_head", (6, 10, 6), (x, y, 10), m["plastic_black"], group)
        for dy, color in ((-2.5, "wire_blue"), (2.5, "chip")):
            s.cylinder(f"{name}_eye_{dy}", 2.4, 4, (x, y + dy, 6), m[color], parent=group, segments=16)


def status_led(m, root):
    group = s.part("led", parent=root)
    s.cylinder("led_status", 2.5, 5.5, (78, 0, UPPER_TOP + 2.75), m["led"], parent=group, segments=20)
    s.sphere("led_dome", 2.5, (78, 0, UPPER_TOP + 5.5), m["led"], group)


def wires(m, root):
    """Jumpers from the ESP32 board to each module's header, the servo cable, and both motors' leads.

    Pin positions come from the same sizes modules() uses (header_pin), so a wire always lands on its header.
    """
    group = s.part("wires", parent=root)
    board = UPPER_TOP + 10.1   # top of the S3 board
    upper, lower = UPPER_TOP + 0.8, LOWER_TOP + 0.8   # module board centres on each plate
    jumpers = [
        ("wire_mpu", "wire_yellow", (10, 12, board), [(2, 28, UPPER_TOP + 30), (-20, 32, UPPER_TOP + 26)],
         header_pin((-28, 30, upper), (16, 21), 8, 2)),
        ("wire_aht", "wire_blue", (46, 12, board), [(58, 28, UPPER_TOP + 28)],
         header_pin((74, 42, upper), (12, 16), 4, 1)),
        ("wire_mq", "wire_black", (-2, 12, board), [(-40, 30, UPPER_TOP + 34), (-90, 30, UPPER_TOP + 30)],
         header_pin((-98, 30, upper), (32, 22), 4, 1)),
        # down to the lower plate: out past the upper plate's edge, then in between the plates
        ("wire_power", "wire_red", (-62, -30, UPPER_TOP + 8.5),
         [(-75, -70, UPPER_TOP + 20), (-60, -84, UPPER_TOP - 8), (0, -80, LOWER_TOP + 22)],
         header_pin((25, -36, lower), (25.5, 22.3), 6, 0)),
        ("wire_drv", "wire_yellow", (30, 12, board), [(36, 60, UPPER_TOP + 24), (40, 82, UPPER_TOP - 4),
                                                       (24, 60, LOWER_TOP + 22)],
         header_pin((20, 32, lower), (18.5, 16), 6, 2)),
    ]
    for name, color, start, middle, end in jumpers:
        jumper(name, m, color, group, start, middle, end)
    servo_cable(m, group, servo_side=(50.6, -45, UPPER_TOP + 4), board_pin=(46, -12, board))
    for sign in (1, -1):
        motor_leads(m, group, sign, can_end_x=-42.5, can_y=sign * 62, can_z=WHEEL_R,
                    board_xy=(27, 32 + sign * 4), board_z=LOWER_TOP + 0.8)


def build_top(m, root):
    battery(m, root)
    brain(m, root)
    modules(m, root)
    sweeper(m, root)
    edge_sensors(m, root)
    status_led(m, root)
    wires(m, root)
