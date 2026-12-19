"""Builds the still props of the How it works world (desk, webcam on its arm, PC tower, monitor, Wi-Fi router) and
exports web/public/models/world.glb. Run with Blender, no UI:

    blender --background --factory-startup --python models/world/build_world.py -- [--preview folder]

Where it sits:  build_world.py ──▶ props.py ──shapes.py + merge.py (from models/robot)──▶ glTF ──▶ world.glb
Contract with the web app (web/src/scene/Props.tsx): one node per prop (desk, webcam, pc, monitor, router), each
merged to one mesh per material and already at its place in the scene (units = the scene's 10 cm units).
"""
import sys
from pathlib import Path

import bpy

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "robot")]
import shapes as s  # noqa: E402  (found through the path lines above)
from build_robot import export, preview  # noqa: E402
from merge import merge_by_material  # noqa: E402
from props import build_props  # noqa: E402

OUT = HERE.parents[1] / "web/public/models/world.glb"
PROPS = ("desk", "webcam", "pc", "monitor", "router")
# (eye, target) in Blender's frame after the scale: scene units, Z up, Y = -web Z
SHOTS = {"front": ((5, -17, 10), (0, 0, 1.5)), "pc": ((14, -9, 5), (8, 1, 2.2))}


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s.MATERIALS.clear()
    root = s.part("world")
    build_props(root)
    merge_by_material(root, apart=PROPS, unit=0.1)   # every prop stays its own node: the app picks them by name
    root.scale = (0.1, 0.1, 0.1)   # cm → the scene's 10 cm units
    return root


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    build()
    export(OUT)
    if "--preview" in args:
        preview(args[args.index("--preview") + 1], SHOTS, prefix="world")
