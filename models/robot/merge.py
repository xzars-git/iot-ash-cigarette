"""Joins the built robot into a few meshes, one per material, so the web app draws it in ~30 draw calls instead of
~200. On a laptop GPU (Intel UHD) each draw call costs CPU time on the main thread, far more than a few thousand
extra triangles, so this is the step that keeps the detailed model light.

Where it sits:  build_robot.py ──build──▶ merge.py ──▶ export (robot.glb)
What stays: every part group (an empty, named as in web/src/scene/parts.ts) with its bounding box in `extras.bbox`
(three.js frame, metres: [minX, minY, minZ, maxX, maxY, maxZ]) so the x-ray callouts still know where each part is.
The moving groups (wheels, broom arm) are merged only within themselves, so they can still turn.
"""
from collections import defaultdict

import bmesh
import bpy
from mathutils import Vector

MOVING = ("wheel_L", "wheel_R", "broom_arm", "broom_flap")
MM_TO_M = 0.001


def merge_by_material(root, apart=MOVING, unit=MM_TO_M):
    """Call before the root is scaled (boxes are measured in build units, then times `unit`).

    Groups named in `apart` are merged only within themselves (they move, or the app picks them by name);
    every other group's meshes join the root's, one mesh per material.
    """
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    buckets = defaultdict(list)
    for group in root.children:
        meshes = [obj for obj in group.children_recursive if obj.type == "MESH"]
        group["bbox"] = _bbox_three(meshes, root, unit)
        for obj in meshes:
            buckets[(_owner(obj, apart, root), obj.active_material)].append(obj)

    for (owner, mat), objects in buckets.items():
        _join(owner, mat, objects, depsgraph)
    for objects in buckets.values():
        for obj in objects:
            bpy.data.objects.remove(obj)


def _owner(obj, apart, root):
    """The nearest group above obj that stays apart (the flap inside the arm moves on its own), else the root."""
    parent = obj.parent
    while parent is not None and parent is not root:
        if parent.name in apart:
            return parent
        parent = parent.parent
    return root


def _join(owner, mat, objects, depsgraph):
    """One new mesh in `owner`'s frame holding every object's evaluated geometry (bevels and splits applied)."""
    to_owner = owner.matrix_world.inverted()
    bm = bmesh.new()
    for obj in objects:
        mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(depsgraph))
        mesh.transform(to_owner @ obj.matrix_world)
        bm.from_mesh(mesh)   # appends: the bmesh grows with each object
        bpy.data.meshes.remove(mesh)
    merged = bpy.data.meshes.new(f"{owner.name}_{mat.name}")
    bm.to_mesh(merged)
    bm.free()
    merged.materials.append(mat)
    obj = bpy.data.objects.new(merged.name, merged)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = owner


def _bbox_three(meshes, root, unit):
    """The meshes' box in the root's frame, converted to three.js: Y up (Blender Z), Z = -Blender Y, times `unit`."""
    to_root = root.matrix_world.inverted()
    corners = [to_root @ obj.matrix_world @ Vector(corner) for obj in meshes for corner in obj.bound_box]
    low = [min(c[i] for c in corners) for i in range(3)]
    high = [max(c[i] for c in corners) for i in range(3)]
    three_low = (low[0], low[2], -high[1])
    three_high = (high[0], high[2], -low[1])
    return [round(v * unit, 5) for v in (*three_low, *three_high)]
