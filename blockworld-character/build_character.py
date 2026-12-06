"""
Blockworld character builder for Blender (4.2+ / 5.x).

Builds a blocky character from a *spec* (see cast.py for the 24 cast members):
  * one skinned mesh made of boxes (body, hair, hats, uniform details, props,
    printed text) with soft toy-like bevels,
  * an armature (root > hips > torso > head, arms and legs with elbows and
    knees). Every vertex is weighted 1.0 to exactly one bone (rigid skinning),
  * a face texture atlas with 5 expressions, switched by the keyframable
    custom property  pose.bones["head"]["expression"]  (0..4),
  * shared animation actions: idle, walk, run, sit, lie, wave (in place,
    cyclic). Children use the "child_" versions, sized for shorter legs.

Usage
-----
Inside Blender: Scripting tab > open this file > Run Script (builds the
everyday person). To build the whole cast, run build_cast.py instead.

Headless:
  blender --background --python build_character.py -- \
      --variant police --save out/police.blend --export out/police.glb \
      --render out/renders
"""

import argparse
import math
import os
import sys

import bpy  # noqa: I001  (bpy must be imported before bmesh)
import bmesh
from mathutils import Matrix, Vector

# One "pixel" (P) = 1/16 of a block = 6.25 cm. Adults are 32 px = 2 m tall,
# stand on their own origin and face -Y.
P = 1.0 / 16.0

EXPRESSIONS = ["neutral", "happy", "surprised", "wink", "blink"]
FACE_RES = 16

BODY_TYPES = {
    "adult": dict(leg=12, torso=12, head=8, hand=2.5, shoulder_drop=2.0),
    "child": dict(leg=8, torso=9, head=8, hand=2.0, shoulder_drop=1.5),
}

DEFAULT_SPEC = dict(
    id="everyday", label="Everyday Person", body="adult",
    skin="#E2B98F", hair="#7B5231", hair_style="short",
    shirt="#18A596", sleeves=None, sleeve="long",       # sleeve: long | short
    pants="#263A68", legwear="long",                    # long | shorts | dress
    socks=None, shoes="#1C2233",
    hat=None, hat_color=None, hat_accent=None,
    glasses=None,                                       # None | glasses | sunglasses
    lashes=False, extras=(), text=(),
)


class Layout:
    """Vertical landmarks of a body type, in pixels."""

    def __init__(self, body):
        b = BODY_TYPES[body]
        self.L = b["leg"]                 # hip height
        self.T = b["torso"]
        self.H = b["head"]
        self.hand = b["hand"]
        self.knee = self.L / 2
        self.neck = self.L + self.T
        self.top = self.neck + self.H
        self.elbow = self.L + self.T / 2
        self.shoulder = self.neck - b["shoulder_drop"]


def spec_with_defaults(spec):
    s = dict(DEFAULT_SPEC)
    s.update(spec)
    return s


# ---------------------------------------------------------------------------
# Part helpers (used by cast.py). A part is a box in pixel coordinates:
#   (bone, material, (x0, x1), (y0, y1), (z0, z1), bevel)
# material is "#rrggbb", "face" or "camo". bevel scales the edge rounding.
# Front of the body is -Y. Torso spans x -4..4, y -2..2. Left arm x 4..8.
# ---------------------------------------------------------------------------
def box(bone, mat, xs, ys, zs, bevel=1.0):
    return (bone, mat, tuple(sorted(xs)), tuple(sorted(ys)), tuple(sorted(zs)), bevel)


def mirror(part):
    bone, mat, xs, ys, zs, bevel = part
    if bone.endswith(".L"):
        bone = bone[:-2] + ".R"
    elif bone.endswith(".R"):
        bone = bone[:-2] + ".L"
    return box(bone, mat, (-xs[1], -xs[0]), ys, zs, bevel)


def sym(*parts):
    """The given (left-side) parts plus their mirror images."""
    return list(parts) + [mirror(p) for p in parts]


def front(bone, mat, xs, zs, depth=2.0, t=0.22, bevel=0.4):
    """A thin plate on the front face of something `depth` px deep."""
    return box(bone, mat, xs, (-depth - t, -depth + 0.05), zs, bevel)


def back(bone, mat, xs, zs, depth=2.0, t=0.22, bevel=0.4):
    return box(bone, mat, xs, (depth - 0.05, depth + t), zs, bevel)


def ring(bone, mat, xs, zs, depth=2.0, t=0.18, bevel=0.4):
    """A band wrapped around a box (belt, stripe, cuff)."""
    return box(bone, mat, (xs[0] - t, xs[1] + t), (-depth - t, depth + t), zs, bevel)


# ---------------------------------------------------------------------------
# Colour / material helpers
# ---------------------------------------------------------------------------
def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_rgba(h, linear=True):
    h = h.lstrip("#")
    rgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    if linear:
        rgb = [srgb_to_linear(c) for c in rgb]
    return (*rgb, 1.0)


def plastic_material(name, color_hex, roughness=0.42):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = hex_rgba(color_hex)
    bsdf.inputs["Roughness"].default_value = roughness
    if "Coat Weight" in bsdf.inputs:  # soft vinyl-toy sheen
        bsdf.inputs["Coat Weight"].default_value = 0.15
    mat.diffuse_color = hex_rgba(color_hex)
    return mat


def color_material(hex_):
    name = "col_" + hex_.lstrip("#").upper()
    return bpy.data.materials.get(name) or plastic_material(name, hex_)


def camo_material():
    mat = bpy.data.materials.get("camo")
    if mat:
        return mat
    mat = plastic_material("camo", "#5B6B3A", 0.6)
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    coord = nt.nodes.new("ShaderNodeTexCoord")      # Generated = rest pose,
    noise = nt.nodes.new("ShaderNodeTexNoise")      # so the pattern doesn't
    noise.inputs["Scale"].default_value = 9.0       # swim when he moves
    noise.inputs["Detail"].default_value = 1.0
    noise.inputs["Roughness"].default_value = 0.4
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "CONSTANT"
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.0, hex_rgba("#3E4A26")
    els[1].position, els[1].color = 0.42, hex_rgba("#6B7B43")
    for pos, col in ((0.52, "#8E8A5A"), (0.6, "#4D5E2E")):
        e = els.new(pos)
        e.color = hex_rgba(col)
    nt.links.new(coord.outputs["Generated"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def face_material(name, atlas, rig):
    mat = plastic_material(name, "#E2B98F")
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    uv = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.name = "ExpressionMapping"
    mapping.inputs["Scale"].default_value[0] = 1.0 / len(EXPRESSIONS)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = atlas
    tex.interpolation = "Closest"
    tex.extension = "EXTEND"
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
# Face texture atlas
# ---------------------------------------------------------------------------
def face_pixels(expr, lashes=False):
    """Black pixels (col, row) of a 16x16 face, row 0 = bottom."""
    px = set()

    def rect(c0, c1, r0, r1):
        for c in range(c0, c1 + 1):
            for r in range(r0, r1 + 1):
                px.add((c, r))

    le, re = (3, 5), (10, 12)
    rows = (6, 8)
    open_l = open_r = True
    if expr == "neutral":
        rect(*le, *rows)
        rect(*re, *rows)
    elif expr == "happy":  # ^ ^
        open_l = open_r = False
        for c0 in (le[0], re[0]):
            px.update({(c0, 6), (c0, 7), (c0 + 1, 7), (c0 + 1, 8), (c0 + 2, 7), (c0 + 2, 6)})
    elif expr == "surprised":
        rect(*le, *rows)
        rect(*re, *rows)
        rect(7, 8, 2, 4)
    elif expr == "wink":  # square eye + "<"
        open_r = False
        rect(*le, *rows)
        c0 = re[0]
        px.update({(c0 + 2, 9), (c0 + 1, 8), (c0, 7), (c0 + 1, 6), (c0 + 2, 5)})
    elif expr == "blink":
        open_l = open_r = False
        rect(le[0], le[1], 6, 6)
        rect(re[0], re[1], 6, 6)
    if lashes:
        if open_l:
            px.add((le[0] - 1, 9))
        if open_r:
            px.add((re[1] + 1, 9))
    return px


def build_face_atlas(name, skin_hex, lashes=False):
    w, h = FACE_RES * len(EXPRESSIONS), FACE_RES
    img = bpy.data.images.new(name, w, h, alpha=False)
    skin = hex_rgba(skin_hex, linear=False)  # byte image stores sRGB
    ink = (0.03, 0.03, 0.03, 1.0)
    pixels = [0.0] * (w * h * 4)
    for i, expr in enumerate(EXPRESSIONS):
        black = face_pixels(expr, lashes)
        for r in range(h):
            for c in range(FACE_RES):
                idx = (r * w + i * FACE_RES + c) * 4
                pixels[idx:idx + 4] = ink if (c, r) in black else skin
    img.pixels = pixels
    img.pack()
    return img


# ---------------------------------------------------------------------------
# Body, hair, hats, glasses
# ---------------------------------------------------------------------------
def body_parts(s, lay):
    L, neck, top = lay.L, lay.neck, lay.top
    parts = [
        box("head", "face", (-4, 4), (-4, 4), (neck, top)),
        box("torso", s["shirt"], (-4, 4), (-2, 2), (L, neck)),
    ]
    sleeve = s["sleeves"] or s["shirt"]
    left = [box("upper_arm.L", sleeve, (4, 8), (-2, 2), (lay.elbow, neck))]
    if s["sleeve"] == "long":
        left += [box("forearm.L", sleeve, (4, 8), (-2, 2), (L + lay.hand, lay.elbow)),
                 box("forearm.L", s["skin"], (4.1, 7.9), (-1.9, 1.9), (L, L + lay.hand))]
    else:
        left += [box("forearm.L", s["skin"], (4.1, 7.9), (-1.9, 1.9), (L, lay.elbow))]

    lw = s["legwear"]
    if lw == "dress":
        left.append(box("thigh.L", s["shirt"], (-0.1, 4.35), (-2.35, 2.35), (lay.knee + 0.6, L)))
    else:
        left.append(box("thigh.L", s["pants"], (0, 4), (-2, 2), (lay.knee, L)))
    if lw == "long":
        left.append(box("shin.L", s["pants"], (0, 4), (-2, 2), (1.1, lay.knee)))
    else:
        left.append(box("shin.L", s["skin"], (0.1, 3.9), (-1.9, 1.9), (1.1, lay.knee)))
    if s["socks"]:
        left.append(ring("shin.L", s["socks"], (0.1, 3.9), (1.1, 2.4), depth=1.9, t=0.15))
    left.append(box("shin.L", s["shoes"], (-0.05, 4.05), (-2.3, 2.05), (0, 1.1)))
    return parts + sym(*left)


def hair_parts(s, lay):
    c, st = s["hair"], s["hair_style"]
    if st is None:
        return []
    n, t = lay.neck, lay.top
    cap = box("head", c, (-4.3, 4.3), (-4.3, 4.3), (t - 2.4, t + 0.4))
    if st == "short":
        return [cap, box("head", c, (-4.3, 4.3), (2.6, 4.3), (n + 2.2, t - 2.4))] + sym(
            box("head", c, (3.0, 4.3), (-0.5, 2.6), (n + 4.2, t - 2.4)))
    if st in ("bob", "long", "ponytail"):
        low = {"bob": n + 1.0, "long": n - 3.0, "ponytail": n + 2.2}[st]
        side_low = {"bob": n + 1.5, "long": n + 0.2, "ponytail": n + 4.2}[st]
        side_front = -4.45 if st != "ponytail" else -0.5
        parts = [cap, box("head", c, (-4.45, 4.45), (2.0, 4.45), (low, t - 2.4))]
        parts += sym(box("head", c, (3.3, 4.45), (side_front, 2.0), (side_low, t - 2.4)))
        if st == "ponytail":
            parts += [box("head", c, (-0.9, 0.9), (4.3, 5.6), (n + 0.5, n + 5.5)),
                      box("head", "#2B1E16", (-1.0, 1.0), (4.2, 5.8), (n + 5.0, n + 5.8), 0.3)]
        return parts
    raise ValueError(f"unknown hair style {st}")


def hat_parts(s, lay):
    h, col, acc = s["hat"], s["hat_color"], s["hat_accent"]
    if not h:
        return []
    t = lay.top
    if h == "police_cap":
        parts = [box("head", col, (-4.6, 4.6), (-4.6, 4.6), (t - 1.4, t + 0.2)),
                 box("head", col, (-5.0, 5.0), (-5.2, 4.8), (t + 0.2, t + 2.2)),
                 box("head", "#111111", (-4.4, 4.4), (-6.2, -4.4), (t - 1.3, t - 0.8), 0.5)]
        cell = 9.2 / 9
        for i in range(0, 9, 2):  # checkered band
            x0 = -4.6 + i * cell
            parts.append(front("head", acc or "#FFFFFF", (x0, x0 + cell), (t - 1.3, t + 0.1),
                               depth=4.6, t=0.12, bevel=0.1))
        parts.append(front("head", "#E8B931", (-0.8, 0.8), (t + 0.6, t + 1.9), depth=5.2, bevel=0.3))
        return parts
    if h == "peaked_cap":
        parts = [box("head", col, (-4.6, 4.6), (-4.6, 4.6), (t - 1.4, t + 1.4)),
                 box("head", col, (-4.4, 4.4), (-6.4, -4.4), (t - 1.3, t - 0.7), 0.5)]
        if acc:
            parts.append(front("head", acc, (-0.7, 0.7), (t - 0.6, t + 0.8), depth=4.6, bevel=0.3))
        return parts
    if h == "fire_helmet":
        return [box("head", col, (-4.9, 4.9), (-4.9, 4.9), (t - 1.6, t + 1.6), 1.6),
                box("head", col, (-1.0, 1.0), (-5.1, 5.1), (t + 1.4, t + 2.4)),
                box("head", col, (-5.4, 5.4), (-5.6, 7.0), (t - 1.9, t - 1.2)),
                front("head", "#E8B931", (-1.2, 1.2), (t - 1.0, t + 1.2), depth=5.6, bevel=0.3)]
    if h == "beret":
        return [box("head", col, (-4.6, 5.2), (-4.6, 4.6), (t - 1.0, t + 1.3), 1.6),
                front("head", "#D9B23B", (-3.2, -2.0), (t - 0.6, t + 0.7), depth=4.6, bevel=0.3)]
    if h == "chef_hat":
        return [box("head", col, (-4.5, 4.5), (-4.5, 4.5), (t - 1.2, t + 1.4)),
                box("head", col, (-5.3, 5.3), (-5.3, 5.3), (t + 1.4, t + 5.6), 2.0)]
    if h == "safari":
        return [box("head", col, (-4.4, 4.4), (-4.4, 4.4), (t - 0.8, t + 2.4)),
                ring("head", acc or "#6B4A2B", (-4.4, 4.4), (t - 0.2, t + 0.6), depth=4.4, t=0.15),
                box("head", col, (-6.8, 6.8), (-6.8, 6.8), (t - 0.8, t - 0.3), 0.6)]
    if h == "nurse_cap":
        return [box("head", col, (-4.5, 4.5), (-4.5, 1.5), (t - 1.0, t + 1.5)),
                front("head", "#D62B2B", (-0.3, 0.3), (t - 0.6, t + 1.2), depth=4.5, bevel=0.1),
                front("head", "#D62B2B", (-0.9, 0.9), (t + 0.0, t + 0.6), depth=4.5, bevel=0.1)]
    if h == "hard_hat":
        return [box("head", col, (-4.7, 4.7), (-4.7, 4.7), (t - 0.9, t + 2.0), 1.6),
                box("head", col, (-1.0, 1.0), (-4.9, 4.9), (t + 1.8, t + 2.7)),
                box("head", col, (-4.6, 4.6), (-6.4, -4.6), (t - 0.9, t - 0.4), 0.5)]
    if h == "hair_clip":
        return [box("head", col, (2.6, 4.6), (-3.0, -1.6), (t - 2.6, t - 1.2), 0.5)]
    raise ValueError(f"unknown hat {h}")


def glasses_parts(s, lay):
    g = s["glasses"]
    if not g:
        return []
    z0, z1 = lay.neck + 2.7, lay.neck + 4.8
    if g == "sunglasses":
        return sym(front("head", "#111111", (0.6, 3.1), (z0, z1), depth=4, t=0.25, bevel=0.3)) + [
            front("head", "#111111", (-0.6, 0.6), (z1 - 0.6, z1 - 0.2), depth=4, t=0.25, bevel=0.1)]
    fr, w = "#1A1A1A", 0.3
    rim = [front("head", fr, (0.7, 2.8), (z1 - w, z1), depth=4, bevel=0.1),
           front("head", fr, (0.7, 2.8), (z0, z0 + w), depth=4, bevel=0.1),
           front("head", fr, (0.7, 0.7 + w), (z0, z1), depth=4, bevel=0.1),
           front("head", fr, (2.8 - w, 2.8), (z0, z1), depth=4, bevel=0.1),
           box("head", fr, (2.8 - w, 4.15), (-4.2, -3.6), (z1 - w, z1), 0.1)]
    return sym(*rim) + [front("head", fr, (-0.7, 0.7), (z1 - 0.7, z1 - 0.4), depth=4, bevel=0.1)]


def all_parts(s, lay):
    parts = body_parts(s, lay) + hair_parts(s, lay) + hat_parts(s, lay) + glasses_parts(s, lay)
    for extra in s["extras"]:
        parts += extra(lay)
    return parts


# ---------------------------------------------------------------------------
# Armature
# ---------------------------------------------------------------------------
def bone_table(lay):
    L, neck, top = lay.L, lay.neck, lay.top
    t = {
        "root": ((0, 0, 0), (0, 8, 0), None, False, False),
        "hips": ((0, 0, L), (0, 0, L + 4), "root", False, False),
        "torso": ((0, 0, L), (0, 0, neck), "hips", False, True),
        "head": ((0, 0, neck), (0, 0, top), "torso", True, True),
    }
    left = {
        "upper_arm": ((6, 0, lay.shoulder), (6, 0, lay.elbow), "torso", False),
        "forearm": ((6, 0, lay.elbow), (6, 0, L), "upper_arm", True),
        "thigh": ((2, 0, L), (2, 0, lay.knee), "hips", False),
        "shin": ((2, 0, lay.knee), (2, 0, 0), "thigh", True),
    }
    for name, (h, tl, parent, conn) in left.items():
        for side, sg in (("L", 1), ("R", -1)):
            p = f"{parent}.{side}" if parent in left else parent
            t[f"{name}.{side}"] = ((h[0] * sg, h[1], h[2]), (tl[0] * sg, tl[1], tl[2]), p, conn, True)
    return t


def build_armature(name, lay, collection):
    arm = bpy.data.armatures.new(name)
    rig = bpy.data.objects.new(name, arm)
    collection.objects.link(rig)
    rig.show_in_front = True
    set_active(rig)
    bpy.ops.object.mode_set(mode="EDIT")
    bones = bone_table(lay)
    for bname, (h, t, parent, conn, deform) in bones.items():
        eb = arm.edit_bones.new(bname)
        eb.head = Vector(h) * P
        eb.tail = Vector(t) * P
        eb.use_deform = deform
        # Every bone's local Z points forward (-Y). With that, for all bones:
        #   +X rotation = swing / bend forward, Y = twist,
        #   Z rotation  = sideways (+ moves .L outward, .R inward).
        eb.align_roll(Vector((0, -1, 0)) if bname != "root" else Vector((0, 0, 1)))
    for bname, (h, t, parent, conn, deform) in bones.items():
        if parent:
            arm.edit_bones[bname].parent = arm.edit_bones[parent]
            arm.edit_bones[bname].use_connect = conn
    bpy.ops.object.mode_set(mode="POSE")
    for pb in rig.pose.bones:
        pb.rotation_mode = "XYZ"
        if pb.name.split(".")[0] in ("forearm", "shin"):
            pb.lock_rotation = (False, True, True)  # elbows / knees are hinges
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
FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def add_text(bm, deform, groups, mats, item):
    """Bake a text label into the bmesh as flat-shaded geometry.
    item: dict(text, color, bone, x, z, size, depth=2.0) in pixels, printed on
    the front face of something `depth` px deep."""
    curve = bpy.data.curves.new("tmp_text", "FONT")
    curve.body = item["text"]
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.size = item["size"] * P
    curve.extrude = 0.04 * P
    if os.path.exists(FONT_PATH):
        curve.font = bpy.data.fonts.load(FONT_PATH, check_existing=True)
    tmp = bpy.data.objects.new("tmp_text", curve)
    bpy.context.scene.collection.objects.link(tmp)
    dg = bpy.context.evaluated_depsgraph_get()
    ev = tmp.evaluated_get(dg)
    mesh = ev.to_mesh()
    loc = Vector((item["x"], -(item.get("depth", 2.0) + 0.1), item["z"])) * P
    mtx = Matrix.Translation(loc) @ Matrix.Rotation(math.radians(90), 4, "X")
    mi = mats.index(item["color"])
    gi = groups.index(item["bone"])
    vmap = []
    for v in mesh.vertices:
        nv = bm.verts.new(mtx @ v.co)
        nv[deform][gi] = 1.0
        vmap.append(nv)
    for poly in mesh.polygons:
        try:
            f = bm.faces.new([vmap[i] for i in poly.vertices])
        except ValueError:
            continue
        f.material_index = mi
        f.smooth = False
    ev.to_mesh_clear()
    bpy.data.objects.remove(tmp)
    bpy.data.curves.remove(curve)


def build_mesh(name, s, lay, rig, collection):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)

    parts = all_parts(s, lay)
    keys = ["skin_head"]
    for k in [p[1] for p in parts] + [t["color"] for t in s["text"]]:
        if k not in keys:
            keys.append(k)

    atlas = build_face_atlas(f"face_{s['id']}", s["skin"], s["lashes"])
    for k in keys:
        if k == "face":
            mesh.materials.append(face_material(f"face_{s['id']}", atlas, rig))
        elif k == "camo":
            mesh.materials.append(camo_material())
        elif k == "skin_head":
            mesh.materials.append(color_material(s["skin"]))
        else:
            mesh.materials.append(color_material(k))

    groups = [n for n, b in bone_table(lay).items() if b[4]]
    for g in groups:
        obj.vertex_groups.new(name=g)

    bm = bmesh.new()
    deform = bm.verts.layers.deform.verify()
    uv_layer = bm.loops.layers.uv.verify()
    bw = bm.edges.layers.float.new("bevel_weight_edge")
    for bone, mat, xs, ys, zs, bevel in parts:
        size = Vector((xs[1] - xs[0], ys[1] - ys[0], zs[1] - zs[0])) * P
        center = Vector((sum(xs) / 2, sum(ys) / 2, sum(zs) / 2)) * P
        geom = bmesh.ops.create_cube(bm, size=1.0,
                                     matrix=Matrix.Translation(center) @ Matrix.Diagonal((*size, 1.0)))
        verts = geom["verts"]
        gi = groups.index(bone)
        for v in verts:
            v[deform][gi] = 1.0
        for e in {e for v in verts for e in v.link_edges}:
            e[bw] = min(1.0, bevel)
        for f in {f for v in verts for f in v.link_faces}:
            f.smooth = True
            n = f.normal
            for loop in f.loops:  # planar UVs, 0..1 across each face
                co = loop.vert.co / P
                if abs(n.y) > 0.5:
                    u, v_ = (co.x - xs[0]) / (xs[1] - xs[0]), (co.z - zs[0]) / (zs[1] - zs[0])
                elif abs(n.x) > 0.5:
                    u, v_ = (co.y - ys[0]) / (ys[1] - ys[0]), (co.z - zs[0]) / (zs[1] - zs[0])
                else:
                    u, v_ = (co.x - xs[0]) / (xs[1] - xs[0]), (co.y - ys[0]) / (ys[1] - ys[0])
                loop[uv_layer].uv = (u, v_)
            if mat == "face":
                f.material_index = keys.index("face" if n.y < -0.5 else "skin_head")
            else:
                f.material_index = keys.index(mat)
    for item in s["text"]:
        add_text(bm, deform, groups, keys, item)
    bm.to_mesh(mesh)
    bm.free()

    # Rounded toy edges on the boxes only (text keeps sharp edges).
    bevel = obj.modifiers.new("ToyBevel", "BEVEL")
    bevel.width = 0.35 * P
    bevel.segments = 3
    bevel.limit_method = "WEIGHT"
    bevel.harden_normals = True
    obj.parent = rig
    armod = obj.modifiers.new("Armature", "ARMATURE")
    armod.object = rig
    return obj


# ---------------------------------------------------------------------------
# Animation
# ---------------------------------------------------------------------------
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
        for pb in rig.pose.bones:
            pb.location = (0, 0, 0)
            pb.rotation_euler = (0, 0, 0)
        # Key every bone at rest on frame 1 so each action is self-contained:
        # switching actions never leaves a bone in a previous action's pose.
        for pb in rig.pose.bones:
            pb.keyframe_insert("location", frame=1, group=pb.name)
            pb.keyframe_insert("rotation_euler", frame=1, group=pb.name)
        rig.pose.bones["head"]["expression"] = 0

    def rot(self, bone, frame, x=0.0, y=0.0, z=0.0):
        pb = self.rig.pose.bones[bone]
        pb.rotation_euler = (math.radians(x), math.radians(y), math.radians(z))
        pb.keyframe_insert("rotation_euler", frame=frame, group=bone)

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
        for fc in channelbag(self.action, self.rig).fcurves:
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
    """Key fn(frame, phase) at evenly spaced frames; phase 0..1."""
    for i in range(frames + 1):
        fn(1 + anim.length * i / frames, (i % frames) / frames)


SIDE_OUT = {"L": 1, "R": -1}


def make_walk(rig, lay, name):
    a = Animator(rig, name, 24)

    def pose(f, t):
        s, c = math.sin(2 * math.pi * t), math.cos(2 * math.pi * t)
        for side, sg in (("L", 1), ("R", -1)):
            a.rot(f"thigh.{side}", f, x=32 * s * sg)
            ph = 2 * math.pi * t + (0 if sg > 0 else math.pi)
            a.rot(f"shin.{side}", f, x=-max(0.0, math.cos(ph)) * 35)
            a.rot(f"upper_arm.{side}", f, x=-28 * s * sg, z=3 * SIDE_OUT[side])
            a.rot(f"forearm.{side}", f, x=8 + 8 * max(0.0, -s * sg))
        a.loc("hips", f, up=0.6 * abs(c) - 0.6)
        a.rot("torso", f, y=4 * s)
        a.rot("head", f, x=2 * abs(c), y=-3 * s)

    cycle(a, 8, pose)
    a.face(1, "neutral")
    return a.finish()


def make_run(rig, lay, name):
    a = Animator(rig, name, 16)

    def pose(f, t):
        s, c = math.sin(2 * math.pi * t), math.cos(2 * math.pi * t)
        for side, sg in (("L", 1), ("R", -1)):
            a.rot(f"thigh.{side}", f, x=50 * s * sg + 8)
            ph = 2 * math.pi * t + (0 if sg > 0 else math.pi)
            a.rot(f"shin.{side}", f, x=-20 - 55 * max(0.0, math.cos(ph)))
            a.rot(f"upper_arm.{side}", f, x=-55 * s * sg + 10, z=6 * SIDE_OUT[side])
            a.rot(f"forearm.{side}", f, x=75)
        a.loc("hips", f, up=1.5 * abs(c) - 2.0 * lay.L / 12)
        a.rot("torso", f, x=12, y=7 * s)
        a.rot("head", f, x=-8, y=-5 * s)

    cycle(a, 8, pose)
    a.face(1, "happy")
    return a.finish()


def make_idle(rig, lay, name):
    a = Animator(rig, name, 96)

    def pose(f, t):
        s = math.sin(2 * math.pi * t)
        a.loc("hips", f, up=-0.15 + 0.15 * s)
        a.rot("torso", f, x=1.0 * s)
        a.rot("head", f, x=-1.5 * s, y=2 * math.sin(4 * math.pi * t))
        for side in ("L", "R"):
            a.rot(f"upper_arm.{side}", f, x=-1.5 * s, z=(3 + 1.5 * s) * SIDE_OUT[side])
            a.rot(f"forearm.{side}", f, x=6 + 2 * s)

    cycle(a, 8, pose)
    for f, e in ((1, "neutral"), (40, "blink"), (43, "neutral"), (80, "blink"), (83, "neutral")):
        a.face(f, e)
    return a.finish()


def make_wave(rig, lay, name):
    a = Animator(rig, name, 32)

    def pose(f, t):
        s = math.sin(4 * math.pi * t)
        a.rot("upper_arm.R", f, z=-150, x=10)
        a.rot("forearm.R", f, x=20 + 25 * s)
        a.rot("upper_arm.L", f, z=4)
        a.rot("forearm.L", f, x=8)
        a.rot("torso", f, z=3)
        a.rot("head", f, z=-4, y=6, x=-4)

    cycle(a, 8, pose)
    a.face(1, "happy")
    a.face(16, "wink")
    return a.finish()


def make_sit(rig, lay, name):
    """Sitting on the floor, legs straight out."""
    a = Animator(rig, name, 48)

    def pose(f, t):
        s = math.sin(2 * math.pi * t)
        a.loc("hips", f, up=-lay.L)
        for side in ("L", "R"):
            a.rot(f"thigh.{side}", f, x=90, z=-2 * SIDE_OUT[side])
            a.rot(f"upper_arm.{side}", f, x=35, z=4 * SIDE_OUT[side])
            a.rot(f"forearm.{side}", f, x=25)
        a.rot("torso", f, x=-4 + s)
        a.rot("head", f, x=-s)

    cycle(a, 4, pose)
    a.face(1, "neutral")
    return a.finish()


def make_lie(rig, lay, name):
    """Lying on the left side, head resting near the left hand."""
    a = Animator(rig, name, 64)

    def pose(f, t):
        s = math.sin(2 * math.pi * t)
        a.loc("hips", f, up=4 - lay.L)
        a.rot("hips", f, z=-90)
        a.rot("upper_arm.L", f, z=145)
        a.rot("upper_arm.R", f, z=-10, x=15)
        a.rot("forearm.R", f, x=20)
        a.rot("thigh.L", f, x=10)
        a.rot("thigh.R", f, x=-5, z=-4)
        a.rot("head", f, z=25 + 2 * s)
        a.rot("torso", f, z=4)

    cycle(a, 4, pose)
    for fr, e in ((1, "neutral"), (30, "blink"), (33, "neutral")):
        a.face(fr, e)
    return a.finish()


ACTION_MAKERS = [("idle", make_idle), ("walk", make_walk), ("run", make_run),
                 ("sit", make_sit), ("lie", make_lie), ("wave", make_wave)]


def action_prefix(body):
    return "" if body == "adult" else f"{body}_"


def ensure_actions(rig, body):
    """Create the action set for a body type once; every rig of that type
    reuses it (all rigs share bone names)."""
    lay = Layout(body)
    pre = action_prefix(body)
    for base, maker in ACTION_MAKERS:
        if pre + base not in bpy.data.actions:
            maker(rig, lay, pre + base)


def assign_action(rig, name):
    act = bpy.data.actions[name]
    rig.animation_data_create()
    rig.animation_data.action = act
    if rig.animation_data.action_slot is None and len(act.slots):
        rig.animation_data.action_slot = act.slots[0]


def rest_pose(rig):
    if rig.animation_data:
        rig.animation_data.action = None
    for pb in rig.pose.bones:
        pb.location = (0, 0, 0)
        pb.rotation_euler = (0, 0, 0)
    rig.pose.bones["head"]["expression"] = 0


# ---------------------------------------------------------------------------
# Building a character
# ---------------------------------------------------------------------------
def set_active(obj):
    for o in bpy.context.scene.objects:
        if o is not None:
            o.select_set(False)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)


def clear_scene():
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.armatures,
                 bpy.data.materials, bpy.data.images, bpy.data.actions,
                 bpy.data.cameras, bpy.data.lights, bpy.data.worlds,
                 bpy.data.curves, bpy.data.collections):
        for block in list(coll):
            coll.remove(block)


def build_character(spec, location=(0, 0, 0), parent_collection=None):
    """Build one character. Returns (rig, body). Its objects live in their
    own collection named after the character's label."""
    s = spec_with_defaults(spec)
    lay = Layout(s["body"])
    coll = bpy.data.collections.new(s["label"])
    (parent_collection or bpy.context.scene.collection).children.link(coll)
    rig = build_armature(f"rig_{s['id']}", lay, coll)
    body = build_mesh(f"body_{s['id']}", s, lay, rig, coll)
    rig["character"] = s["label"]
    rig["body_type"] = s["body"]
    ensure_actions(rig, s["body"])
    rest_pose(rig)
    assign_action(rig, action_prefix(s["body"]) + "idle")
    rig.location = location
    return rig, body


# ---------------------------------------------------------------------------
# Studio scene
# ---------------------------------------------------------------------------
def build_scene(engine="EEVEE"):
    sc = bpy.context.scene
    sc.render.fps = 24
    world = bpy.data.worlds.new("studio")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = hex_rgba("#B7BBC2")
    bg.inputs["Strength"].default_value = 0.6
    sc.world = world

    mesh = bpy.data.meshes.new("ground")
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=40)
    bm.to_mesh(mesh)
    bm.free()
    ground = bpy.data.objects.new("ground", mesh)
    sc.collection.objects.link(ground)
    mesh.materials.append(plastic_material("ground", "#8A8D93", 0.8))

    def light(name, energy, loc, rot, size):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy, ld.size = energy, size
        ob = bpy.data.objects.new(name, ld)
        ob.location = loc
        ob.rotation_euler = [math.radians(r) for r in rot]
        sc.collection.objects.link(ob)
        return ob

    light("key", 600, (-3.5, -4.5, 5), (50, 0, -38), 3)
    light("fill", 220, (4.5, -3, 3), (65, 0, 55), 4)
    light("rim", 350, (0, 5, 4), (-55, 0, 180), 3)

    cam = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    cam.data.lens = 70
    sc.collection.objects.link(cam)
    sc.camera = cam
    aim_camera(cam, -25, 10, 8.5, Vector((0, 0, 1.0)))
    set_engine(engine)
    sc.view_settings.view_transform = "AgX"
    return cam


def set_engine(engine, samples=48):
    sc = bpy.context.scene
    if engine.upper() == "CYCLES":
        sc.render.engine = "CYCLES"
        sc.cycles.device = "CPU"
        sc.cycles.samples = samples
        sc.cycles.use_denoising = True
    else:
        sc.render.engine = "BLENDER_EEVEE_NEXT" if (4, 2, 0) <= bpy.app.version < (5, 0, 0) else "BLENDER_EEVEE"


def aim_camera(cam, azimuth, elevation, distance, target):
    """azimuth 0 = straight in front (camera on -Y). Degrees."""
    az, el = math.radians(azimuth), math.radians(elevation)
    offset = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    cam.location = Vector(target) + offset * distance
    cam.rotation_euler = (Vector(target) - cam.location).to_track_quat("-Z", "Y").to_euler()


def render_sheet(rig, cam, out_dir, size=640):
    """Turnaround, expressions and poses of one character."""
    os.makedirs(out_dir, exist_ok=True)
    sc = bpy.context.scene
    sc.render.resolution_x = sc.render.resolution_y = size
    head = rig.pose.bones["head"]
    pre = action_prefix(rig.get("body_type", "adult"))
    base = rig.matrix_world.translation.copy()
    k = 1.0 if not pre else 0.8
    shots = []

    def shoot(fname):
        sc.render.filepath = os.path.join(out_dir, fname)
        bpy.ops.render.render(write_still=True)
        shots.append(sc.render.filepath)

    rest_pose(rig)
    for i, az in enumerate((0, 90, 180, 270)):
        aim_camera(cam, az, 5, 8.5 * k, base + Vector((0, 0, 1.0 * k)))
        shoot(f"turn_{i}_{az:03d}.png")
    head_z = rig.data.bones["head"].head_local.z + 0.25
    for i, expr in enumerate(EXPRESSIONS):
        head["expression"] = i
        bpy.context.view_layer.update()
        aim_camera(cam, -12, 8, 3.2, base + Vector((0, 0, head_z)))
        shoot(f"face_{i}_{expr}.png")
    for act, frame, az in (("run", 5, -35), ("walk", 7, -30), ("sit", 1, -30),
                           ("lie", 1, -15), ("wave", 5, -20), ("idle", 1, -25)):
        assign_action(rig, pre + act)
        sc.frame_set(frame)
        tz = (0.6 if act in ("sit", "lie") else 1.0) * k
        aim_camera(cam, az, 12, 8.5 * k, base + Vector((0, 0, tz)))
        shoot(f"pose_{act}.png")
    rest_pose(rig)
    assign_action(rig, pre + "idle")
    return shots


def contact_sheet(paths, out_path, cols=4):
    try:
        from PIL import Image
    except ImportError:
        return None
    ims = [Image.open(p) for p in paths]
    w, h = ims[0].size
    sheet = Image.new("RGB", (cols * w, math.ceil(len(ims) / cols) * h), (183, 187, 194))
    for i, im in enumerate(ims):
        sheet.paste(im.convert("RGB"), ((i % cols) * w, (i // cols) * h))
    sheet.save(out_path)
    return out_path


def export_glb(rig, body, path):
    """Export one character: its skinned mesh plus its body type's actions,
    one glTF animation clip per action."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    pre = action_prefix(rig.get("body_type", "adult"))
    ad = rig.animation_data
    ad.action = None
    tracks = []
    for base, _ in ACTION_MAKERS:
        act = bpy.data.actions[pre + base]
        tr = ad.nla_tracks.new()
        tr.name = base
        st = tr.strips.new(base, int(act.frame_start), act)
        if getattr(st, "action_slot", 1) is None and len(act.slots):
            st.action_slot = act.slots[0]
        tr.mute = True
        tracks.append(tr)
    for o in bpy.context.view_layer.objects:
        o.select_set(o in (rig, body))
    loc = rig.location.copy()
    rig.location = (0, 0, 0)
    bpy.ops.export_scene.gltf(filepath=os.path.abspath(path), export_format="GLB",
                              use_selection=True, export_apply=True,
                              export_animation_mode="NLA_TRACKS")
    rig.location = loc
    for tr in tracks:
        ad.nla_tracks.remove(tr)
    assign_action(rig, pre + "idle")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--variant", default="everyday", help="a cast id from cast.py")
    p.add_argument("--save", help="write a .blend file")
    p.add_argument("--export", help="write a .glb (skinned mesh + actions)")
    p.add_argument("--render", help="render a turnaround/expression/pose sheet here")
    p.add_argument("--engine", default="EEVEE", choices=["EEVEE", "CYCLES"])
    return p.parse_args(argv)


def here():
    try:
        return os.path.dirname(os.path.abspath(__file__))
    except NameError:  # run from Blender's text editor
        return os.path.dirname(bpy.path.abspath(bpy.context.space_data.text.filepath))


def main():
    args = parse_args()
    sys.path.insert(0, here())
    import cast  # noqa: E402

    clear_scene()
    rig, body = build_character(cast.get(args.variant))
    cam = build_scene(args.engine)
    if args.render:
        shots = render_sheet(rig, cam, args.render)
        contact_sheet(shots, os.path.join(args.render, "sheet.png"))
    if args.export:
        export_glb(rig, body, args.export)
    if args.save:
        os.makedirs(os.path.dirname(os.path.abspath(args.save)), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.save))


if __name__ == "__main__":
    main()
