"""Building blocks for the robot model, used by build_robot.py inside Blender (bpy): materials, boxes,
cylinders, wires, and part groups. Everything is in millimetres here and scaled to metres once at export.

Where it sits:  build_robot.py ──calls──▶ shapes.py ──bpy──▶ Blender scene ──glTF export──▶ web/public/models/robot.glb

Robot frame (Blender): X forward, Y left, Z up; the origin is the turning centre (between the wheels) on the desk.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

MATERIALS = {}


def material(name, color, metallic=0.0, roughness=0.5, alpha=1.0, emission=None):
    """One shared material per name. alpha < 1 exports as a see-through (blended) glTF material."""
    if name in MATERIALS:
        return MATERIALS[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Alpha"].default_value = alpha
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = 2.0
    if alpha < 1.0:   # the glTF exporter reads the render method to pick alpha "BLEND"
        for attribute, value in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND")):
            if hasattr(mat, attribute):
                setattr(mat, attribute, value)
    MATERIALS[name] = mat
    return mat


def hex_color(text):
    """'#ffcc00' → linear RGB (Blender colours are linear; the hex values are sRGB as seen on screen)."""
    srgb = [int(text[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb)


def _object(name, mesh, mat, parent, bevel_mm=0.0, smooth=False):
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(mat)
    if smooth:
        for polygon in obj.data.polygons:
            polygon.use_smooth = True
    if bevel_mm:
        # rounded edges catch the light: the single biggest step from "boxes" to "parts"
        modifier = obj.modifiers.new("bevel", "BEVEL")
        modifier.width, modifier.segments, modifier.limit_method = bevel_mm, 2, "ANGLE"
    if parent is not None:
        obj.parent = parent
    return obj


def box(name, size, center, mat, parent=None, bevel_mm=0.0, rotation=(0, 0, 0)):
    """A box of size (x, y, z) mm centred at `center` (frame of `parent`), turned by `rotation` (degrees XYZ)."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    bm.to_mesh(mesh)
    bm.free()
    obj = _object(name, mesh, mat, parent, bevel_mm)
    obj.location = center
    obj.rotation_euler = [math.radians(a) for a in rotation]
    return obj


def cylinder(name, radius, length, center, mat, axis="Z", parent=None, segments=32, bevel_mm=0.0, radius2=None):
    """A cylinder (or cone with radius2) pointing along `axis` ("X", "Y" or "Z"), centred at `center`."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segments, radius1=radius,
                          radius2=radius if radius2 is None else radius2, depth=length)
    bm.to_mesh(mesh)
    bm.free()
    obj = _object(name, mesh, mat, parent, bevel_mm, smooth=True)
    obj.location = center
    # bmesh makes it along Z; turn it to point along the asked axis
    obj.rotation_euler = {"X": (0, math.radians(90), 0), "Y": (math.radians(90), 0, 0), "Z": (0, 0, 0)}[axis]
    if bevel_mm == 0:
        # smooth sides but crisp caps: split normals at sharp angles
        modifier = obj.modifiers.new("sharp", "EDGE_SPLIT")
        modifier.split_angle = math.radians(40)
    return obj


def plate(name, outline, z, thickness, mat, parent=None, bevel_mm=0.0):
    """A flat plate: the 2D `outline` [(x, y), ...] (counter-clockwise) extruded up from height z. For shapes a box
    or cylinder cannot make, like a round acrylic plate with notches for the wheels."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    face = bm.faces.new([bm.verts.new((x, y, z)) for x, y in outline])
    extruded = bmesh.ops.extrude_face_region(bm, geom=[face])
    top = [element for element in extruded["geom"] if isinstance(element, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=Vector((0, 0, thickness)), verts=top)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    return _object(name, mesh, mat, parent, bevel_mm)


def sphere(name, radius, center, mat, parent=None, squash=1.0):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=radius)
    bm.to_mesh(mesh)
    bm.free()
    obj = _object(name, mesh, mat, parent, smooth=True)
    obj.location, obj.scale = center, (1, 1, squash)
    return obj


def wire(name, points, mat, parent=None, thickness_mm=0.7):
    """A jumper wire through `points` (a smooth curve), turned into a mesh: glTF has no curves."""
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions, curve.bevel_depth, curve.bevel_resolution = "3D", thickness_mm, 2
    spline = curve.splines.new("NURBS")
    spline.points.add(len(points) - 1)
    for point, xyz in zip(spline.points, points):
        point.co = (*xyz, 1.0)
    spline.use_endpoint_u, spline.order_u = True, min(4, len(points))
    temporary = bpy.data.objects.new(name + "_curve", curve)
    bpy.context.scene.collection.objects.link(temporary)
    evaluated = temporary.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = bpy.data.meshes.new_from_object(evaluated)
    bpy.data.objects.remove(temporary)
    return _object(name, mesh, mat, parent, smooth=True)


def part(name, origin=(0, 0, 0), parent=None):
    """A named group for one part. The name is the contract with the web app (web/src/scene/parts.ts holds the
    shopping-list name and job for each), so rename both together."""
    empty = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(empty)
    empty.location = origin
    if parent is not None:
        empty.parent = parent
    return empty


def pin_row(prefix, start, step, count, mat_pin, mat_base, parent, axis="X"):
    """A row of header pins: black plastic strip with gold pins, `count` pins every `step` mm from `start`."""
    direction = Vector((1, 0, 0)) if axis == "X" else Vector((0, 1, 0))
    length = step * count
    middle = Vector(start) + direction * (length / 2 - step / 2)
    size = (length, 2.5, 2.5) if axis == "X" else (2.5, length, 2.5)
    box(prefix + "_strip", size, middle, mat_base, parent)
    for index in range(count):
        at = Vector(start) + direction * (step * index)
        box(f"{prefix}_{index}", (0.64, 0.64, 6.0), at + Vector((0, 0, 2.0)), mat_pin, parent)


def apply_scale_to_metres(root):
    """The scene is built in mm; glTF is in metres."""
    root.matrix_world = Matrix.Scale(0.001, 4) @ root.matrix_world
