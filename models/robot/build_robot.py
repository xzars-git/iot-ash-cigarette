"""Builds the Ash Sweeper robot from its shopping-list parts (docs/shopping-list.md) at real size and exports
web/public/models/robot.glb for the web app (the AR view and the How it works x-ray). Run with Blender, no UI:

    blender --background --python models/robot/build_robot.py -- [--preview folder]

Where it sits:  build_robot.py ──▶ parts_frame.py + parts_top.py (+ details.py) ──shapes.py──▶ Blender
                ──merge.py (one mesh per material)──▶ glTF ──▶ robot.glb

Contract with the web app (web/src/scene/Robot.tsx; keep these names): `wheel_L`, `wheel_R` spin about their local
Y axis (the axle; three.js: local Z), `broom_arm` and `broom_flap` swing about their local Y axis (the servo shaft
across the robot; three.js: local Z; sweeper.py),
the material `led_green` pulses; the part group names are listed in web/src/scene/parts.ts, each with its box in
`extras.bbox`. Units: metres in the file.
"""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).parent))
import shapes as s  # noqa: E402  (Blender's Python only finds these after the path line)
from parts_frame import casters, chassis, colors, drive_side  # noqa: E402
from merge import merge_by_material  # noqa: E402
from parts_top import build_top  # noqa: E402
from sweeper import build_sweeper  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "web/public/models/robot.glb"


def build():
    """Empty scene → the whole robot under one root, scaled to metres."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s.MATERIALS.clear()
    m = colors()
    m["fpc"] = s.material("fpc_ribbon", s.hex_color("#d9822b"), roughness=0.5)
    root = s.part("robot")
    chassis(m, root)
    for side in ("left", "right"):
        drive_side(m, root, side)
    casters(m, root)
    build_top(m, root)
    build_sweeper(m, root)
    merge_by_material(root)
    s.apply_scale_to_metres(root)
    return root


def export(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", export_apply=True, export_extras=True,
                              export_yup=True, export_cameras=False, export_lights=False)
    print(f"{path.name}: {path.stat().st_size / 1024:.0f} kB")


ROBOT_SHOTS = {"front": ((0.38, -0.30, 0.26), (0.0, 0.0, 0.05)), "top": ((0.0, 0.0, 0.55), (0.0, 0.0, 0.0))}


def preview(folder, shots=ROBOT_SHOTS, prefix="robot"):
    """Stills for checking a model by eye; `shots` maps a name to (eye, target) in the scene's units."""
    scene = bpy.context.scene
    engines = {item.identifier for item in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items}
    scene.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in engines else "BLENDER_WORKBENCH"
    scene.render.resolution_x, scene.render.resolution_y = 1280, 860
    world = bpy.data.worlds.new("world")
    world.color = (0.05, 0.05, 0.05)
    scene.world = world
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy, sun.rotation_euler = 3.0, (math.radians(40), 0, math.radians(30))
    scene.collection.objects.link(sun)
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    for name, (eye, target) in shots.items():
        camera.location = eye
        direction = camera.location - Vector(target)
        camera.rotation_euler = direction.to_track_quat("Z", "Y").to_euler()
        scene.render.filepath = str(Path(folder) / f"{prefix}-{name}.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    build()
    export(OUT)
    if "--preview" in args:
        preview(args[args.index("--preview") + 1])
