"""The still things of the How it works world, at their places in the web scene: the wooden desk, the Logitech
C615 on a clamp arm over it, the PC tower with a glass side (the server's blocks are drawn inside it by the web
app), the monitor showing "this page", and the Wi-Fi router the robot's MQTT messages pass through.

Where it sits:  build_world.py ──▶ props.py ──shapes.py (models/robot)──▶ Blender scene ──▶ world.glb
Units: built in cm; positions are given in the web scene's units (1 unit = 10 cm, Y up) through at()/size(), so
the numbers here match web/src/scene/layout.ts PLACES. Material names the app lights up: c615_ring, router_led,
monitor_screen (their glow shows what just did something).
"""
import math

import shapes as s


def at(x, y, z):
    """Web scene units (Y up, Z toward the viewer) → Blender cm (Z up, Y = -web Z)."""
    return (x * 10, -z * 10, y * 10)


def size(sx, sy, sz):
    return (sx * 10, sz * 10, sy * 10)


def colors():
    c = s.hex_color
    return {
        "wood": s.material("oak", c("#6e4d34"), roughness=0.6),
        "metal_black": s.material("metal_black", c("#26272a"), metallic=1.0, roughness=0.45),
        "steel": s.material("steel", c("#c4c7cb"), metallic=1.0, roughness=0.3),
        "plastic_black": s.material("plastic_black", c("#1c1c1e"), roughness=0.5),
        "plastic_white": s.material("plastic_white", c("#e9e7e2"), roughness=0.45),
        "glass": s.material("glass", c("#9fb4c7"), roughness=0.05, alpha=0.14),
        "lens": s.material("lens_glass", c("#0a0d12"), roughness=0.05),
        "mesh": s.material("mesh_grille", c("#3a3b3f"), roughness=0.7),
        "pcb": s.material("pcb_green", c("#1d3b2a"), roughness=0.55),
        "fan": s.material("fan_grey", c("#4b4d52"), roughness=0.5),
        "ring": s.material("c615_ring", c("#2a2a2a"), roughness=0.3),
        "led": s.material("router_led", c("#1f4d2c"), roughness=0.3),
        "screen": s.material("monitor_screen", c("#10141a"), roughness=0.15),
    }


def desk(m, root):
    """A 230 x 93 cm oak top on black steel legs; its top is the web scene's y = 0."""
    group = s.part("desk", parent=root)
    s.box("desk_top", size(23, 0.3, 9.3), at(0, -0.15, 0.15), m["wood"], group, bevel_mm=0.4)
    for x in (-10.8, 10.8):
        for z in (-4.1, 4.4):
            s.box(f"leg_{x}_{z}", size(0.45, 7.2, 0.45), at(x, -3.9, z), m["metal_black"], group, bevel_mm=0.3)
        s.box(f"rail_{x}", size(0.3, 0.4, 8.5), at(x, -0.55, 0.15), m["metal_black"], group)
    for z in (-4.1, 4.4):
        s.box(f"apron_{z}", size(21.6, 0.4, 0.3), at(0, -0.55, z), m["metal_black"], group)


def webcam(m, root):
    """A clamp on the desk's back edge, a pole and an arm, and the C615 looking straight down at the marker."""
    group = s.part("webcam", parent=root)
    s.box("clamp", size(0.5, 0.6, 0.5), at(0, -0.15, -4.45), m["plastic_black"], group, bevel_mm=0.3)
    s.cylinder("clamp_screw", 1.2, 3, at(0, -0.6, -4.45), m["steel"], parent=group, segments=12)
    s.cylinder("pole", 1.0, 66, at(0, 3.3, -4.4), m["metal_black"], parent=group, segments=16)
    s.sphere("pole_joint", 1.8, at(0, 6.6, -4.4), m["plastic_black"], group)
    s.cylinder("arm", 0.8, 28, at(0, 6.6, -3.0), m["metal_black"], axis="Y", parent=group, segments=16)
    s.cylinder("knuckle", 0.9, 3, at(0, 6.48, -1.6), m["plastic_black"], parent=group, segments=16)
    # the C615 itself: a rounded puck 7.6 cm wide; lens, glow ring and glass on the face looking down
    s.box("c615_body", size(0.76, 0.3, 0.40), at(0, 6.2, -1.6), m["plastic_black"], group, bevel_mm=1.2)
    bottom = 6.2 - 0.15
    s.cylinder("c615_ring", 1.75, 0.2, at(0, bottom - 0.005, -1.6), m["ring"], parent=group, segments=32)
    s.cylinder("c615_bezel", 1.35, 0.4, at(0, bottom - 0.015, -1.6), m["plastic_black"], parent=group, segments=32)
    s.cylinder("c615_glass", 0.9, 0.2, at(0, bottom - 0.04, -1.6), m["lens"], parent=group, segments=32)


def fan(name, m, group, center):
    """A 12 cm case fan facing along X: square frame, hub, seven blades."""
    x, y, z = center
    for dy in (-0.56, 0.56):
        s.box(f"{name}_side_{dy}", size(0.25, 0.08, 1.2), at(x, y + dy, z), m["fan"], group)
    for dz in (-0.56, 0.56):
        s.box(f"{name}_end_{dz}", size(0.25, 1.2, 0.08), at(x, y, z + dz), m["fan"], group)
    s.cylinder(f"{name}_hub", 1.9, 2.2, at(x, y, z), m["fan"], axis="X", parent=group, segments=20)
    for index in range(7):
        angle = 2 * math.pi * index / 7
        offset = (0, -math.sin(angle) * 3.3, math.cos(angle) * 3.3)   # radial, in Blender's Y-Z plane
        center_b = tuple(a + b for a, b in zip(at(x, y, z), offset))
        s.box(f"{name}_blade_{index}", (0.3, 2.4, 3.2), center_b, m["fan"], group,
              rotation=(math.degrees(angle), 0, 15))


def pc(m, root):
    """The server's tower: 36 x 44 x 16 units-scale case, glass side toward the viewer, fans, board, PSU."""
    group = s.part("pc", parent=root)
    for y in (0.125, 4.475):
        s.box(f"pc_panel_{y}", size(3.6, 0.05, 1.6), at(8, y, -1.0), m["metal_black"], group, bevel_mm=0.3)
    s.box("pc_back", size(3.6, 4.4, 0.05), at(8, 2.3, -1.775), m["metal_black"], group)
    s.box("pc_rear", size(0.05, 4.4, 1.6), at(6.225, 2.3, -1.0), m["metal_black"], group)
    s.box("pc_front", size(0.08, 4.4, 1.6), at(9.76, 2.3, -1.0), m["mesh"], group, bevel_mm=0.3)
    s.box("pc_glass", size(3.5, 4.3, 0.04), at(8, 2.3, -0.22), m["glass"], group)
    for x in (6.4, 9.6):
        for z in (-1.6, -0.4):
            s.cylinder(f"pc_foot_{x}_{z}", 1.5, 1.0, at(x, 0.05, z), m["plastic_black"], parent=group, segments=12)
    s.cylinder("pc_power", 0.8, 0.3, at(9.4, 4.51, -0.5), m["steel"], parent=group, segments=16)
    for index, y in enumerate((1.1, 2.3, 3.5)):
        fan(f"pc_fan_front{index}", m, group, (9.55, y, -1.0))
    fan("pc_fan_rear", m, group, (6.4, 3.6, -1.0))
    # inside, against the back: the motherboard, a CPU cooler, RAM, and the PSU at the bottom (clear of the blocks)
    s.box("pc_board", size(2.6, 3.0, 0.02), at(7.9, 2.9, -1.74), m["pcb"], group)
    s.box("pc_cooler", size(0.9, 0.9, 0.2), at(7.6, 3.6, -1.62), m["steel"], group, bevel_mm=0.2)
    for index in range(2):
        s.box(f"pc_ram_{index}", size(0.04, 0.7, 0.25), at(8.35 + index * 0.1, 3.55, -1.6), m["plastic_black"], group)
    s.box("pc_psu", size(0.9, 0.7, 1.4), at(6.75, 0.5, -1.05), m["metal_black"], group, bevel_mm=0.3)


def monitor(m, root):
    """The screen showing this page, turned toward the desk."""
    group = s.part("monitor", origin=at(-8, 0, -1), parent=root)
    group.rotation_euler = (0, 0, 0.5)   # Blender Z = web Y: the same turn as the scene's 0.5 rad
    s.box("monitor_body", size(3.0, 1.9, 0.1), at(0, 1.8, -0.05), m["plastic_black"], group, bevel_mm=0.4)
    s.box("monitor_screen", size(2.9, 1.74, 0.01), at(0, 1.83, 0.005), m["screen"], group)
    s.box("monitor_hinge", size(0.5, 0.4, 0.15), at(0, 1.4, -0.18), m["plastic_black"], group, bevel_mm=0.3)
    s.box("monitor_neck", size(0.25, 1.0, 0.06), at(0, 0.6, -0.25), m["steel"], group, bevel_mm=0.2)
    s.box("monitor_base", size(1.4, 0.04, 0.9), at(0, 0.02, -0.15), m["steel"], group, bevel_mm=0.3)


def router(m, root):
    """The Wi-Fi router between the PC (where Mosquitto runs) and the robot: every MQTT message crosses it."""
    group = s.part("router", origin=at(8, 0, 3.6), parent=root)
    s.box("router_body", size(1.8, 0.3, 1.0), at(0, 0.15, 0), m["plastic_white"], group, bevel_mm=0.6)
    for index in range(6):
        s.box(f"router_vent_{index}", size(1.2, 0.005, 0.04), at(0, 0.301, -0.25 + index * 0.1), m["mesh"], group)
    for index in range(5):
        s.box(f"router_led_{index}", size(0.06, 0.03, 0.01), at(-0.4 + index * 0.2, 0.15, 0.501), m["led"], group)
    for x in (-0.6, 0.6):
        s.cylinder(f"router_antenna_{x}", 0.6, 15, at(x, 0.95, -0.45), m["plastic_black"], parent=group,
                   segments=12, radius2=0.45)
        s.box(f"router_hinge_{x}", size(0.12, 0.12, 0.1), at(x, 0.25, -0.45), m["plastic_black"], group)


def build_props(root):
    m = colors()
    desk(m, root)
    webcam(m, root)
    pc(m, root)
    monitor(m, root)
    router(m, root)
