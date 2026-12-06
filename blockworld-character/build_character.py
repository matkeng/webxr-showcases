"""
Blockworld character builder for Blender (4.2+ / 5.x).

Builds, from nothing:
  * a single skinned mesh (head, hair, torso, two-part arms and legs,
    hands, shoes) with soft toy-like bevels,
  * an armature (root > hips > torso > head, arms, legs with elbows and knees),
    every vertex weighted 1.0 to exactly one bone (rigid skinning, the right
    choice for a blocky character: no rubbery deformation),
  * a face texture atlas with 5 expressions, switched by the keyframable
    custom property  pose.bones["head"]["expression"]  (0..4),
  * animation actions: idle, walk, run, sit, lie, wave (in place, cyclic),
  * a studio scene (camera, lights, ground) ready to render.

Usage
-----
Inside Blender: open the Scripting tab, load this file, press Run Script.

Headless:
  blender --background --python build_character.py -- \
      --save out/blockworld_character.blend \
      --export out/blockworld_character.glb \
      --render out/renders

All flags are optional. --engine CYCLES|EEVEE picks the render engine.
"""

import argparse
import math
import os
import sys

import bpy  # noqa: I001  (bpy must be imported before bmesh)
import bmesh
from mathutils import Matrix, Vector

# ---------------------------------------------------------------------------
# Design constants. One "pixel" (P) = 1/16 of a block = 6.25 cm, so the
# character is 32 px = 2 m tall, standing on the origin, facing -Y.
# ---------------------------------------------------------------------------
P = 1.0 / 16.0

COLORS = {  # sRGB hex, taken from the reference sheet
    "skin": "#E2B98F",
    "hair": "#7B5231",
    "shirt": "#18A596",
    "pants": "#263A68",
    "shoes": "#1C2233",
    "ground": "#8A8D93",
}

# Face atlas: 5 expressions of 16x16 px side by side.
EXPRESSIONS = ["neutral", "happy", "surprised", "wink", "blink"]
FACE_RES = 16

# Boxes: (name, bone, material, (x0, x1), (y0, y1), (z0, z1))  in pixels.
# Mirrored parts are written for the left side (+X) and mirrored below.
BODY_PARTS = [
    ("head", "head", "face", (-4, 4), (-4, 4), (24, 32)),
    ("hair_top", "head", "hair", (-4.3, 4.3), (-4.3, 4.3), (29.6, 32.4)),
    ("hair_back", "head", "hair", (-4.3, 4.3), (2.6, 4.3), (26.2, 29.6)),
    ("torso", "torso", "shirt", (-4, 4), (-2, 2), (12, 24)),
]
LIMB_PARTS = [  # left side; mirrored automatically
    ("hair_side", "head", "hair", (3.0, 4.3), (-0.5, 2.6), (28.2, 29.6)),
    ("upper_arm", "upper_arm", "shirt", (4, 8), (-2, 2), (18, 24)),
    ("sleeve", "forearm", "shirt", (4, 8), (-2, 2), (14.5, 18)),
    ("hand", "forearm", "skin", (4.1, 7.9), (-1.9, 1.9), (12, 14.5)),
    ("thigh", "thigh", "pants", (0, 4), (-2, 2), (6, 12)),
    ("shin", "shin", "pants", (0, 4), (-2, 2), (1, 6)),
    ("shoe", "shin", "shoes", (-0.05, 4.05), (-2.25, 2.05), (0, 1.1)),
]

# Bones: name -> (head xyz px, tail xyz px, parent, connected, deform)
BONES = {
    "root": ((0, 0, 0), (0, 8, 0), None, False, False),
    "hips": ((0, 0, 12), (0, 0, 16), "root", False, False),
    "torso": ((0, 0, 12), (0, 0, 24), "hips", False, True),
    "head": ((0, 0, 24), (0, 0, 32), "torso", True, True),
}
LIMB_BONES = {  # left side; mirrored automatically
    "upper_arm": ((6, 0, 22), (6, 0, 18), "torso", False, True),
    "forearm": ((6, 0, 18), (6, 0, 12), "upper_arm", True, True),
    "thigh": ((2, 0, 12), (2, 0, 6), "hips", False, True),
    "shin": ((2, 0, 6), (2, 0, 0), "thigh", True, True),
}


def side_name(base, side):
    return f"{base}.{side}"


def mirrored_parts():
    parts = list(BODY_PARTS)
    for name, bone, mat, xs, ys, zs in LIMB_PARTS:
        for side, sign in (("L", 1), ("R", -1)):
            x0, x1 = sorted((xs[0] * sign, xs[1] * sign))
            b = side_name(bone, side) if bone in LIMB_BONES else bone
            parts.append((side_name(name, side), b, mat, (x0, x1), ys, zs))
    return parts


def mirrored_bones():
    bones = dict(BONES)
    for name, (h, t, parent, conn, deform) in LIMB_BONES.items():
        for side, sign in (("L", 1), ("R", -1)):
            p = side_name(parent, side) if parent in LIMB_BONES else parent
            bones[side_name(name, side)] = (
                (h[0] * sign, h[1], h[2]),
                (t[0] * sign, t[1], t[2]),
                p, conn, deform,
            )
    return bones


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_rgba(h, linear=True):
    h = h.lstrip("#")
    rgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    if linear:
        rgb = [srgb_to_linear(c) for c in rgb]
    return (*rgb, 1.0)


def clear_scene():
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.armatures,
                 bpy.data.materials, bpy.data.images, bpy.data.actions,
                 bpy.data.cameras, bpy.data.lights, bpy.data.worlds):
        for block in list(coll):
            coll.remove(block)


def set_active(obj):
    for o in bpy.context.scene.objects:
        if o is not None:
            o.select_set(False)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)


# ---------------------------------------------------------------------------
# Face texture atlas
# ---------------------------------------------------------------------------
def face_pixels(expr):
    """Return a set of (col, row) black pixels for a 16x16 face, row 0 = bottom.
    Rows >= 11 are covered by the hair fringe."""
    px = set()

    def rect(c0, c1, r0, r1):
        for c in range(c0, c1 + 1):
            for r in range(r0, r1 + 1):
                px.add((c, r))

    left_eye = (3, 5)    # columns of the character's right eye (viewer's left)
    right_eye = (10, 12)
    eye_rows = (6, 8)
    if expr == "neutral":
        rect(*left_eye, *eye_rows)
        rect(*right_eye, *eye_rows)
    elif expr == "happy":  # ^ ^
        for c0 in (left_eye[0], right_eye[0]):
            px.update({(c0, 6), (c0 + 1, 7), (c0 + 2, 6), (c0 - 1, 5), (c0 + 3, 5)})
            px.update({(c0, 7), (c0 + 2, 7)})
    elif expr == "surprised":
        rect(*left_eye, *eye_rows)
        rect(*right_eye, *eye_rows)
        rect(7, 8, 2, 4)
    elif expr == "wink":  # square eye + "<"
        rect(*left_eye, *eye_rows)
        c0 = right_eye[0]
        px.update({(c0 + 2, 9), (c0 + 1, 8), (c0, 7), (c0 + 1, 6), (c0 + 2, 5)})
    elif expr == "blink":
        rect(left_eye[0], left_eye[1], 6, 6)
        rect(right_eye[0], right_eye[1], 6, 6)
    return px


def build_face_atlas():
    w, h = FACE_RES * len(EXPRESSIONS), FACE_RES
    img = bpy.data.images.new("face_atlas", w, h, alpha=False)
    skin = hex_rgba(COLORS["skin"], linear=False)  # byte image stores sRGB
    ink = (0.03, 0.03, 0.03, 1.0)
    pixels = [0.0] * (w * h * 4)
    for i, expr in enumerate(EXPRESSIONS):
        black = face_pixels(expr)
        for r in range(h):
            for c in range(FACE_RES):
                col = ink if (c, r) in black else skin
                idx = (r * w + i * FACE_RES + c) * 4
                pixels[idx:idx + 4] = col
    img.pixels = pixels
    img.pack()
    return img


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------
def plastic_material(name, color_hex, roughness=0.42):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = hex_rgba(color_hex)
    bsdf.inputs["Roughness"].default_value = roughness
    if "Coat Weight" in bsdf.inputs:  # soft vinyl-toy sheen
        bsdf.inputs["Coat Weight"].default_value = 0.15
    mat.diffuse_color = hex_rgba(color_hex)  # viewport solid colour
    return mat


def face_material(atlas, rig):
    mat = plastic_material("face", COLORS["skin"])
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    uv = nt.nodes.new("ShaderNodeTexCoord")
    uv.location = (-900, 300)
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.name = "ExpressionMapping"
    mapping.location = (-700, 300)
    mapping.inputs["Scale"].default_value[0] = 1.0 / len(EXPRESSIONS)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = atlas
    tex.interpolation = "Closest"  # crisp pixels
    tex.extension = "EXTEND"
    tex.location = (-450, 300)
    nt.links.new(uv.outputs["UV"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])

    # Driver: mapping offset = expression / N  -> picks a cell of the atlas.
    fc = mapping.inputs["Location"].driver_add("default_value", 0)
    drv = fc.driver
    drv.type = "SCRIPTED"
    var = drv.variables.new()
    var.name = "e"
    var.type = "SINGLE_PROP"
    var.targets[0].id_type = "OBJECT"
    var.targets[0].id = rig
    var.targets[0].data_path = 'pose.bones["head"]["expression"]'
    drv.expression = f"e*{1.0 / len(EXPRESSIONS)}"
    return mat


# ---------------------------------------------------------------------------
# Armature
# ---------------------------------------------------------------------------
def build_armature():
    arm = bpy.data.armatures.new("blockworld_rig")
    arm.display_type = "OCTAHEDRAL"
    rig = bpy.data.objects.new("blockworld_rig", arm)
    bpy.context.scene.collection.objects.link(rig)
    rig.show_in_front = True
    set_active(rig)
    bpy.ops.object.mode_set(mode="EDIT")

    bones = mirrored_bones()
    for name, (h, t, parent, conn, deform) in bones.items():
        eb = arm.edit_bones.new(name)
        eb.head = Vector(h) * P
        eb.tail = Vector(t) * P
        eb.use_deform = deform
        # Every bone's local Z points forward (-Y). With that, for all bones:
        #   +X rotation = swing forward / bend forward,
        #   Y rotation  = twist around the bone,
        #   Z rotation  = sideways (sign depends on side, see side_out()).
        eb.align_roll(Vector((0, -1, 0)) if name != "root" else Vector((0, 0, 1)))
    for name, (h, t, parent, conn, deform) in bones.items():
        if parent:
            arm.edit_bones[name].parent = arm.edit_bones[parent]
            arm.edit_bones[name].use_connect = conn

    bpy.ops.object.mode_set(mode="POSE")
    for pb in rig.pose.bones:
        pb.rotation_mode = "XYZ"
        if pb.name in ("forearm.L", "forearm.R", "shin.L", "shin.R"):
            # elbows/knees are hinges: only allow X rotation
            pb.lock_rotation = (False, True, True)
    head = rig.pose.bones["head"]
    head["expression"] = 0
    head.id_properties_ui("expression").update(
        min=0, max=len(EXPRESSIONS) - 1,
        description="Face: " + ", ".join(f"{i}={n}" for i, n in enumerate(EXPRESSIONS)))
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig


# ---------------------------------------------------------------------------
# Mesh
# ---------------------------------------------------------------------------
def build_mesh(rig, materials):
    mesh = bpy.data.meshes.new("blockworld_body")
    obj = bpy.data.objects.new("blockworld_body", mesh)
    bpy.context.scene.collection.objects.link(obj)

    mat_names = list(materials)
    for m in mat_names:
        mesh.materials.append(materials[m])

    bm = bmesh.new()
    deform = bm.verts.layers.deform.verify()
    uv_layer = bm.loops.layers.uv.verify()
    group_names = [n for n, b in mirrored_bones().items() if b[4]]
    for g in group_names:
        obj.vertex_groups.new(name=g)

    for name, bone, mat, xs, ys, zs in mirrored_parts():
        size = Vector((xs[1] - xs[0], ys[1] - ys[0], zs[1] - zs[0])) * P
        center = Vector((sum(xs) / 2, sum(ys) / 2, sum(zs) / 2)) * P
        m = Matrix.Translation(center) @ Matrix.Diagonal((*size, 1.0))
        geom = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
        verts = geom["verts"]
        gi = group_names.index(bone)
        for v in verts:
            v[deform][gi] = 1.0
        faces = {f for v in verts for f in v.link_faces}
        for f in faces:
            f.material_index = mat_names.index(mat if mat != "face" else "skin")
            n = f.normal
            # planar UVs per face: map the face's two in-plane axes to 0..1
            for loop in f.loops:
                co = loop.vert.co
                if abs(n.y) > 0.5:
                    u = (co.x / P - xs[0]) / (xs[1] - xs[0])
                    v_ = (co.z / P - zs[0]) / (zs[1] - zs[0])
                elif abs(n.x) > 0.5:
                    u = (co.y / P - ys[0]) / (ys[1] - ys[0])
                    v_ = (co.z / P - zs[0]) / (zs[1] - zs[0])
                else:
                    u = (co.x / P - xs[0]) / (xs[1] - xs[0])
                    v_ = (co.y / P - ys[0]) / (ys[1] - ys[0])
                loop[uv_layer].uv = (u, v_)
            if mat == "face" and n.y < -0.5:
                f.material_index = mat_names.index("face")

    bm.to_mesh(mesh)
    bm.free()
    mesh.shade_smooth()

    # Rounded toy edges; harden_normals keeps the big faces perfectly flat.
    bevel = obj.modifiers.new("ToyBevel", "BEVEL")
    bevel.width = 0.35 * P
    bevel.segments = 3
    bevel.limit_method = "ANGLE"
    bevel.harden_normals = True

    obj.parent = rig
    armod = obj.modifiers.new("Armature", "ARMATURE")
    armod.object = rig
    return obj


# ---------------------------------------------------------------------------
# Animation
# ---------------------------------------------------------------------------
SIDE_OUT = {"L": 1, "R": -1}  # sign of Z rotation that moves a limb outward


class Animator:
    """Small keyframing helper. Angles in degrees, offsets in pixels."""

    def __init__(self, rig, name, length, cyclic=True):
        self.rig = rig
        self.length = length
        self.cyclic = cyclic
        self.action = bpy.data.actions.new(name)
        self.action.use_fake_user = True
        self.action.use_frame_range = True
        self.action.frame_start = 1
        self.action.frame_end = length + 1 if cyclic else length
        self.action.use_cyclic = cyclic
        rig.animation_data_create()
        rig.animation_data.action = self.action
        for pb in rig.pose.bones:  # start from rest pose
            pb.location = (0, 0, 0)
            pb.rotation_euler = (0, 0, 0)
        # Key every bone at rest on frame 1 so each action is self-contained:
        # switching actions (or exporting to a game engine) never leaves a
        # bone stuck in the pose of a previous action.
        for pb in rig.pose.bones:
            pb.keyframe_insert("location", frame=1, group=pb.name)
            pb.keyframe_insert("rotation_euler", frame=1, group=pb.name)
        rig.pose.bones["head"]["expression"] = 0
        self.touched = set()

    def rot(self, bone, frame, x=0.0, y=0.0, z=0.0):
        pb = self.rig.pose.bones[bone]
        pb.rotation_euler = (math.radians(x), math.radians(y), math.radians(z))
        pb.keyframe_insert("rotation_euler", frame=frame, group=bone)
        self.touched.add(bone)

    def loc(self, bone, frame, up=0.0, forward=0.0, side=0.0):
        """Location for vertical bones (hips): up / forward / sideways in px."""
        pb = self.rig.pose.bones[bone]
        pb.location = (side * P, up * P, forward * P)
        pb.keyframe_insert("location", frame=frame, group=bone)

    def face(self, frame, expr):
        pb = self.rig.pose.bones["head"]
        pb["expression"] = EXPRESSIONS.index(expr)
        pb.keyframe_insert('["expression"]', frame=frame, group="head")

    def finish(self):
        bag = channelbag(self.action, self.rig)
        for fc in bag.fcurves:
            if fc.data_path.endswith('["expression"]'):
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT"
            elif self.cyclic:
                fc.modifiers.new("CYCLES")
        return self.action


def channelbag(action, rig):
    from bpy_extras import anim_utils
    slot = rig.animation_data.action_slot or action.slots[0]
    return anim_utils.action_get_channelbag_for_slot(action, slot)


def cycle(anim, frames, fn):
    """Key fn(phase) at evenly spaced frames; phase 0..1. Last key = first."""
    for i in range(frames + 1):
        f = 1 + anim.length * i / frames
        fn(f, (i % frames) / frames)


def make_walk(rig, length=24, stride=32.0, arm_swing=28.0, name="walk"):
    a = Animator(rig, name, length)

    def pose(f, t):
        s = math.sin(2 * math.pi * t)
        c = math.cos(2 * math.pi * t)
        for side, sgn in (("L", 1), ("R", -1)):
            leg = stride * s * sgn
            # knee bends while the leg swings forward (lifting the foot)
            knee = -max(0.0, math.cos(2 * math.pi * t + (0 if sgn > 0 else math.pi))) * stride * 1.1
            a.rot(f"thigh.{side}", f, x=leg)
            a.rot(f"shin.{side}", f, x=knee)
            a.rot(f"upper_arm.{side}", f, x=-arm_swing * s * sgn, z=3 * SIDE_OUT[side])
            a.rot(f"forearm.{side}", f, x=8 + 8 * max(0.0, -s * sgn))
        a.loc("hips", f, up=0.6 * abs(c) - 0.6)
        a.rot("torso", f, y=4 * s)
        a.rot("head", f, x=2 * abs(c), y=-3 * s)

    cycle(a, 8, pose)
    a.face(1, "neutral")
    return a.finish()


def make_run(rig):
    a = Animator(rig, "run", 16)

    def pose(f, t):
        s = math.sin(2 * math.pi * t)
        c = math.cos(2 * math.pi * t)
        for side, sgn in (("L", 1), ("R", -1)):
            a.rot(f"thigh.{side}", f, x=50 * s * sgn + 8)
            ph = 2 * math.pi * t + (0 if sgn > 0 else math.pi)
            a.rot(f"shin.{side}", f, x=-20 - 55 * max(0.0, math.cos(ph)))
            a.rot(f"upper_arm.{side}", f, x=-55 * s * sgn + 10, z=6 * SIDE_OUT[side])
            a.rot(f"forearm.{side}", f, x=75)
        a.loc("hips", f, up=1.5 * abs(c) - 2.0)
        a.rot("torso", f, x=12, y=7 * s)
        a.rot("head", f, x=-8, y=-5 * s)

    cycle(a, 8, pose)
    a.face(1, "happy")
    return a.finish()


def make_idle(rig):
    a = Animator(rig, "idle", 96)

    def pose(f, t):
        s = math.sin(2 * math.pi * t)
        a.loc("hips", f, up=-0.15 + 0.15 * s)
        a.rot("torso", f, x=1.0 * s)
        a.rot("head", f, x=-1.5 * s, y=4 * math.sin(4 * math.pi * t) * 0.5)
        for side in ("L", "R"):
            a.rot(f"upper_arm.{side}", f, x=-1.5 * s, z=(3 + 1.5 * s) * SIDE_OUT[side])
            a.rot(f"forearm.{side}", f, x=6 + 2 * s)

    cycle(a, 8, pose)
    a.face(1, "neutral")
    a.face(40, "blink")
    a.face(43, "neutral")
    a.face(80, "blink")
    a.face(83, "neutral")
    return a.finish()


def make_wave(rig):
    a = Animator(rig, "wave", 32)

    def pose(f, t):
        s = math.sin(4 * math.pi * t)
        a.rot("upper_arm.R", f, z=-150 * SIDE_OUT["L"], x=10)
        a.rot("forearm.R", f, x=20 + 25 * s)
        a.rot("upper_arm.L", f, z=4 * SIDE_OUT["L"])
        a.rot("forearm.L", f, x=8)
        a.rot("torso", f, z=3)
        a.rot("head", f, z=-4, y=6, x=-4)

    cycle(a, 8, pose)
    a.face(1, "happy")
    a.face(16, "wink")
    return a.finish()


def make_sit(rig):
    """Sitting on the floor, legs straight out, hands on the knees."""
    a = Animator(rig, "sit", 48)

    def pose(f, t):
        s = math.sin(2 * math.pi * t)
        a.loc("hips", f, up=-12)
        for side in ("L", "R"):
            a.rot(f"thigh.{side}", f, x=90, z=-2 * SIDE_OUT[side])
            a.rot(f"shin.{side}", f, x=0)
            a.rot(f"upper_arm.{side}", f, x=35, z=4 * SIDE_OUT[side])
            a.rot(f"forearm.{side}", f, x=25)
        a.rot("torso", f, x=-4 + 1 * s)
        a.rot("head", f, x=-1 * s)

    cycle(a, 4, pose)
    a.face(1, "neutral")
    return a.finish()


def make_lie(rig):
    """Lying on the left side, head propped on the left hand."""
    a = Animator(rig, "lie", 64)

    def pose(f, t):
        s = math.sin(2 * math.pi * t)
        # Rotate the whole body about the forward axis so the head points +X.
        a.loc("hips", f, up=-8, side=0)
        a.rot("hips", f, z=-90)
        # left (lower) arm: elbow on the floor, forearm up under the head
        a.rot("upper_arm.L", f, z=180 - 35)
        a.rot("forearm.L", f, x=0)
        a.rot("forearm.L", f, x=0)
        a.rot("upper_arm.R", f, z=-10, x=15)
        a.rot("forearm.R", f, x=20)
        a.rot("thigh.L", f, x=10)
        a.rot("thigh.R", f, x=-5, z=-4)
        a.rot("head", f, z=25 + 2 * s)
        a.rot("torso", f, z=4)

    cycle(a, 4, pose)
    a.face(1, "neutral")
    a.face(30, "blink")
    a.face(33, "neutral")
    return a.finish()


def build_actions(rig):
    acts = [make_idle(rig), make_walk(rig), make_run(rig), make_sit(rig),
            make_lie(rig), make_wave(rig)]
    rig.animation_data.action = bpy.data.actions["walk"]
    return acts


def set_action(rig, name):
    rig.animation_data.action = bpy.data.actions[name]
    act = bpy.data.actions[name]
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = int(act.frame_start), int(act.frame_end) - (1 if act.use_cyclic else 0)


# ---------------------------------------------------------------------------
# Scene
# ---------------------------------------------------------------------------
def build_scene(engine="EEVEE"):
    sc = bpy.context.scene
    sc.render.fps = 24
    sc.unit_settings.system = "METRIC"

    world = bpy.data.worlds.new("studio")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = hex_rgba("#B7BBC2")
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.6
    sc.world = world

    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 0))
    ground = bpy.context.object
    ground.name = "ground"
    ground.data.materials.append(plastic_material("ground", COLORS["ground"], 0.8))
    ground.is_shadow_catcher = False

    def light(name, kind, energy, loc, rot, size=None):
        ld = bpy.data.lights.new(name, kind)
        ld.energy = energy
        if size is not None:
            ld.size = size
        ob = bpy.data.objects.new(name, ld)
        ob.location = loc
        ob.rotation_euler = [math.radians(r) for r in rot]
        sc.collection.objects.link(ob)
        return ob

    light("key", "AREA", 600, (-3.5, -4.5, 5), (50, 0, -38), size=3)
    light("fill", "AREA", 220, (4.5, -3, 3), (65, 0, 55), size=4)
    light("rim", "AREA", 350, (0, 5, 4), (-55, 0, 180), size=3)

    cam_data = bpy.data.cameras.new("camera")
    cam_data.lens = 70
    cam = bpy.data.objects.new("camera", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    aim_camera(cam, azimuth=-25, elevation=10, distance=8.5, target_z=1.0)

    set_engine(engine)
    sc.render.resolution_x = 1280
    sc.render.resolution_y = 1280
    sc.view_settings.view_transform = "AgX"
    return cam


def set_engine(engine):
    sc = bpy.context.scene
    if engine.upper() == "CYCLES":
        sc.render.engine = "CYCLES"
        sc.cycles.device = "CPU"
        sc.cycles.samples = 48
        sc.cycles.use_denoising = True
    else:
        sc.render.engine = "BLENDER_EEVEE" if bpy.app.version >= (5, 0, 0) or bpy.app.version < (4, 2, 0) \
            else "BLENDER_EEVEE_NEXT"


def aim_camera(cam, azimuth, elevation, distance, target_z):
    """azimuth 0 = straight in front (camera on -Y). Degrees."""
    az, el = math.radians(azimuth), math.radians(elevation)
    target = Vector((0, 0, target_z))
    offset = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    cam.location = target + offset * distance
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()


# ---------------------------------------------------------------------------
# Rendering a reference-style sheet
# ---------------------------------------------------------------------------
def render_sheet(rig, cam, out_dir, size=640):
    os.makedirs(out_dir, exist_ok=True)
    sc = bpy.context.scene
    sc.render.resolution_x = sc.render.resolution_y = size
    head = rig.pose.bones["head"]
    shots = []

    def shoot(fname):
        path = os.path.join(out_dir, fname)
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        shots.append(path)

    def rest():
        rig.animation_data.action = None
        for pb in rig.pose.bones:
            pb.location = (0, 0, 0)
            pb.rotation_euler = (0, 0, 0)
        head["expression"] = 0

    # turnaround
    rest()
    for i, az in enumerate((0, 90, 180, 270)):
        aim_camera(cam, az, 5, 8.5, 1.0)
        shoot(f"turn_{i}_{az:03d}.png")

    # expressions
    for i, expr in enumerate(EXPRESSIONS):
        head["expression"] = i
        bpy.context.view_layer.update()
        aim_camera(cam, -12, 8, 3.2, 1.72)
        shoot(f"face_{i}_{expr}.png")
    head["expression"] = 0

    # poses from the actions
    for act, frame, az in (("run", 5, -35), ("walk", 7, -30), ("sit", 1, -30),
                           ("lie", 1, -15), ("wave", 5, -20), ("idle", 1, -25)):
        set_action(rig, act)
        sc.frame_set(frame)
        target = 0.6 if act in ("sit", "lie") else 1.0
        aim_camera(cam, az, 12, 8.5, target)
        shoot(f"pose_{act}.png")

    rest()
    set_action(rig, "walk")
    return shots


def contact_sheet(paths, out_path, cols=4):
    try:
        from PIL import Image
    except ImportError:
        return None
    ims = [Image.open(p) for p in paths]
    w, h = ims[0].size
    rows = math.ceil(len(ims) / cols)
    sheet = Image.new("RGB", (cols * w, rows * h), (183, 187, 194))
    for i, im in enumerate(ims):
        sheet.paste(im.convert("RGB"), ((i % cols) * w, (i // cols) * h))
    sheet.save(out_path)
    return out_path


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def build(engine="EEVEE"):
    clear_scene()
    rig = build_armature()
    atlas = build_face_atlas()
    materials = {
        "skin": plastic_material("skin", COLORS["skin"]),
        "face": face_material(atlas, rig),
        "hair": plastic_material("hair", COLORS["hair"], 0.55),
        "shirt": plastic_material("shirt", COLORS["shirt"]),
        "pants": plastic_material("pants", COLORS["pants"]),
        "shoes": plastic_material("shoes", COLORS["shoes"], 0.35),
    }
    body = build_mesh(rig, materials)
    build_actions(rig)
    cam = build_scene(engine)
    set_action(rig, "walk")
    set_active(rig)
    return rig, body, cam


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--save", help="write a .blend file")
    p.add_argument("--export", help="write a .glb (skinned mesh + all actions)")
    p.add_argument("--render", help="render a turnaround/expression/pose sheet into this folder")
    p.add_argument("--engine", default="EEVEE", choices=["EEVEE", "CYCLES"])
    return p.parse_args(argv)


def main():
    args = parse_args()
    rig, body, cam = build(args.engine)
    if args.render:
        shots = render_sheet(rig, cam, args.render)
        contact_sheet(shots, os.path.join(args.render, "sheet.png"))
    if args.export:
        os.makedirs(os.path.dirname(os.path.abspath(args.export)), exist_ok=True)
        for o in bpy.context.view_layer.objects:
            o.select_set(o in (rig, body))
        bpy.ops.export_scene.gltf(filepath=os.path.abspath(args.export), export_format="GLB",
                                  use_selection=True, export_apply=True,
                                  export_animation_mode="ACTIONS")
    if args.save:
        os.makedirs(os.path.dirname(os.path.abspath(args.save)), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.save))


if __name__ == "__main__":
    main()
