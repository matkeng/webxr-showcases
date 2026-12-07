"""
Blockworld town builder for Blender (4.2+ / 5.x).

Builds, from nothing, a voxel-style town for the blockworld cast:
  * a road grid (asphalt, yellow dashes, raised sidewalks, crossings),
  * residential streets of brick and timber houses with stepped roofs,
  * a high street of shops, a supermarket with car park, and civic
    buildings: police station, fire station, hospital, school, bank, garage,
  * a park with a pond, street trees, lamps, hedges, benches and bus stops,
  * an airport: runway, taxiways, apron, terminal, control tower, hangar and
    airliners (one of them takes off),
  * a zoo: gate, paths and 12 fenced enclosures holding 20 rigged,
    animated species,
  * vehicles: cars, bus, police car, ambulance, fire engine. The bus and two
    cars drive loop routes with spinning wheels,
  * the 24-character cast (../blockworld-character) at their workplaces,
  * named cameras for the main shots.

Scale: 1 Blender unit = 1 m = 1 block. Characters are 2 m tall.

Headless:
  blender --background --python build_town.py -- \
      --save blockworld_town.blend --render previews --engine CYCLES
Inside Blender: open this file in the Scripting tab and press Run Script.
"""

import argparse
import math
import os
import random
import sys

import bpy  # noqa: I001  (bpy must be imported before bmesh)
import bmesh
from mathutils import Matrix, Vector


def _here():
    try:
        return os.path.dirname(os.path.abspath(__file__))
    except NameError:  # run from Blender's text editor
        return os.path.dirname(bpy.path.abspath(bpy.context.space_data.text.filepath))


HERE = _here()
CAST_DIR = os.path.join(HERE, "..", "blockworld-character")
ANIMAL_DIR = os.path.join(HERE, "..", "blockworld-animals")
FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

# Road grid: node positions and edges (axis aligned).
GRID = (-60, 0, 60)
ROAD_HALF = 4.0        # asphalt half width
WALK = 3.0             # sidewalk width
KERB = 0.15            # sidewalk height
RUNWAY_Y = -185        # runway centre line


# ---------------------------------------------------------------------------
# Colour helpers
# ---------------------------------------------------------------------------
def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def rgba(h):
    h = h.lstrip("#")
    return (*[srgb_to_linear(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4)], 1.0)


# ---------------------------------------------------------------------------
# Materials: voxel-looking procedural textures. Coordinates are snapped to a
# texel grid before the noise, so every surface looks made of little pixels
# like the concept art.
# ---------------------------------------------------------------------------
def _bsdf(mat, rough):
    mat.use_nodes = True
    b = mat.node_tree.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    return b


def flat_mat(name, hex_, rough=0.6, metal=0.0, emit=0.0):
    m = bpy.data.materials.new(name)
    b = _bsdf(m, rough)
    b.inputs["Base Color"].default_value = rgba(hex_)
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = rgba(hex_)
        b.inputs["Emission Strength"].default_value = emit
    m.diffuse_color = rgba(hex_)
    return m


def _snapped_coords(nt, texel):
    coord = nt.nodes.new("ShaderNodeTexCoord")
    snap = nt.nodes.new("ShaderNodeVectorMath")
    snap.operation = "SNAP"
    snap.inputs[1].default_value = (texel, texel, texel)
    add = nt.nodes.new("ShaderNodeVectorMath")
    add.operation = "ADD"
    add.inputs[1].default_value = (0.0013, 0.0017, 0.0011)  # avoid z-fighting on texel borders
    nt.links.new(coord.outputs["Object"], add.inputs[0])
    nt.links.new(add.outputs[0], snap.inputs[0])
    return snap.outputs[0]


def pixel_mat(name, colors, texel=0.125, scale=3.0, rough=0.85):
    """Noise in a few flat colours, sampled on a voxel grid."""
    m = bpy.data.materials.new(name)
    b = _bsdf(m, rough)
    nt = m.node_tree
    vec = _snapped_coords(nt, texel)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 2.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "CONSTANT"
    els = ramp.color_ramp.elements
    n = len(colors)
    els[0].color = rgba(colors[0])
    els[1].position, els[1].color = 1.0 / n + 0.18, rgba(colors[1 % n])
    for i in range(2, n):
        e = els.new(i / n + 0.18)
        e.color = rgba(colors[i])
    nt.links.new(vec, noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    m.diffuse_color = rgba(colors[0])
    return m


def brick_mat(name, c1, c2, mortar, brick_w=0.5, row_h=0.25, mortar_size=0.025, rough=0.9):
    """Brick / plank walls. Uses (x + y, z) so one material works on walls
    facing any direction."""
    m = bpy.data.materials.new(name)
    b = _bsdf(m, rough)
    nt = m.node_tree
    coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    addxy = nt.nodes.new("ShaderNodeMath")
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(coord.outputs["Object"], sep.inputs[0])
    nt.links.new(sep.outputs["X"], addxy.inputs[0])
    nt.links.new(sep.outputs["Y"], addxy.inputs[1])
    nt.links.new(addxy.outputs[0], comb.inputs["X"])
    nt.links.new(sep.outputs["Z"], comb.inputs["Y"])
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.inputs["Color1"].default_value = rgba(c1)
    brick.inputs["Color2"].default_value = rgba(c2)
    brick.inputs["Mortar"].default_value = rgba(mortar)
    brick.inputs["Scale"].default_value = 1.0
    brick.inputs["Mortar Size"].default_value = mortar_size
    brick.inputs["Brick Width"].default_value = brick_w
    brick.inputs["Row Height"].default_value = row_h
    nt.links.new(comb.outputs[0], brick.inputs["Vector"])
    nt.links.new(brick.outputs["Color"], b.inputs["Base Color"])
    m.diffuse_color = rgba(c1)
    return m


MATERIALS = {
    "grass": lambda n: pixel_mat(n, ["#4E8A2C", "#5C9A34", "#447C26", "#66A63C"], 0.25, 0.6),
    "dirt": lambda n: pixel_mat(n, ["#8B6B47", "#7D5F3E", "#977552"], 0.25, 1.5),
    "sand": lambda n: pixel_mat(n, ["#D8C188", "#CDB47A", "#E2CD98"], 0.25, 1.5),
    "asphalt": lambda n: pixel_mat(n, ["#2E3135", "#35383D", "#292B2F"], 0.25, 2.0, 0.9),
    "tarmac": lambda n: pixel_mat(n, ["#3A3D42", "#43464B", "#34373B"], 0.5, 0.8, 0.9),
    "sidewalk": lambda n: brick_mat(n, "#A9ABAE", "#B3B5B8", "#8E9093", 1.0, 1.0, 0.03),
    "concrete": lambda n: pixel_mat(n, ["#B5B4AE", "#ABAAA4", "#BEBDB7"], 0.25, 1.0),
    "kerb": lambda n: flat_mat(n, "#C3C5C8", 0.8),
    "line_y": lambda n: flat_mat(n, "#E3BD34", 0.7),
    "line_w": lambda n: flat_mat(n, "#EDEDED", 0.7),
    "brick_red": lambda n: brick_mat(n, "#8E3B2A", "#9E4634", "#6E5D52"),
    "brick_tan": lambda n: brick_mat(n, "#B0845A", "#BE936A", "#7E6E5E"),
    "brick_brown": lambda n: brick_mat(n, "#6E4A33", "#7C553B", "#584A40"),
    "brick_cream": lambda n: brick_mat(n, "#D6C7A6", "#DFD2B4", "#A99C84"),
    "brick_grey": lambda n: brick_mat(n, "#8C8F94", "#979A9F", "#6E7176", 1.0, 0.5),
    "wood": lambda n: brick_mat(n, "#8A6239", "#966C41", "#5C4128", 2.0, 0.25, 0.012),
    "wood_dark": lambda n: brick_mat(n, "#5A3D25", "#64442A", "#3E2A1A", 2.0, 0.25, 0.012),
    "roof_red": lambda n: pixel_mat(n, ["#7A2E25", "#86352B", "#6C2820"], 0.125, 4.0),
    "roof_dark": lambda n: pixel_mat(n, ["#4A3A35", "#54423C", "#40322E"], 0.125, 4.0),
    "roof_slate": lambda n: pixel_mat(n, ["#4D535B", "#565D66", "#454B52"], 0.125, 4.0),
    "roof_flat": lambda n: pixel_mat(n, ["#5B5E63", "#64676C"], 0.25, 2.0),
    "leaves": lambda n: pixel_mat(n, ["#2F6B2A", "#3C7F33", "#285C24", "#478C3A"], 0.25, 2.5),
    "leaves_dark": lambda n: pixel_mat(n, ["#245A26", "#2E6A2E", "#1E4E20"], 0.25, 2.5),
    "hedge": lambda n: pixel_mat(n, ["#2E6B30", "#3A7A38", "#275C28"], 0.25, 3.0),
    "trunk": lambda n: pixel_mat(n, ["#5E4127", "#6A4A2D", "#523822"], 0.125, 5.0),
    "trim": lambda n: flat_mat(n, "#E8E4DA", 0.6),
    "trim_dark": lambda n: flat_mat(n, "#2E3036", 0.6),
    "glass": lambda n: flat_mat(n, "#5F7F99", 0.08, 0.3),
    "glass_dark": lambda n: flat_mat(n, "#2E3E4C", 0.08, 0.3),
    "door": lambda n: flat_mat(n, "#5A3A22", 0.6),
    "metal": lambda n: flat_mat(n, "#3A3D42", 0.4, 0.6),
    "steel": lambda n: flat_mat(n, "#9DA2A8", 0.35, 0.8),
    "lamp": lambda n: flat_mat(n, "#FFE7A8", 0.3, 0.0, 6.0),
    "water": lambda n: flat_mat(n, "#3A7FB8", 0.05),
    "rubber": lambda n: flat_mat(n, "#1A1A1C", 0.8),
    "fence": lambda n: pixel_mat(n, ["#7A5A3A", "#6E5034", "#86643F"], 0.125, 5.0),
    "rock": lambda n: pixel_mat(n, ["#8A8A86", "#7A7A76", "#999994"], 0.25, 2.0),
}


def mat(key):
    """Material by key: a name from MATERIALS or a '#rrggbb' colour."""
    name = "town_" + key.lstrip("#")
    m = bpy.data.materials.get(name)
    if m:
        return m
    if key.startswith("#"):
        return flat_mat(name, key, 0.55)
    return MATERIALS[key](name)


# ---------------------------------------------------------------------------
# Kit: collects boxes and text into one mesh object
# ---------------------------------------------------------------------------
class Kit:
    def __init__(self):
        self.bm = bmesh.new()
        self.keys = []

    def _mi(self, key):
        if key not in self.keys:
            self.keys.append(key)
        return self.keys.index(key)

    def box(self, key, xs, ys, zs):
        xs, ys, zs = sorted(xs), sorted(ys), sorted(zs)
        size = (xs[1] - xs[0], ys[1] - ys[0], zs[1] - zs[0])
        if min(size) <= 0:
            return
        c = Vector((sum(xs) / 2, sum(ys) / 2, sum(zs) / 2))
        geom = bmesh.ops.create_cube(self.bm, size=1.0, matrix=Matrix.Translation(c) @ Matrix.Diagonal((*size, 1)))
        mi = self._mi(key)
        for f in {f for v in geom["verts"] for f in v.link_faces}:
            f.material_index = mi

    def fbox(self, key, face, plane, us, outs, zs):
        """A box placed against a wall. face: -Y, +Y, -X or +X (the side the
        wall faces); plane: the wall's coordinate; us: span along the wall;
        outs: (from, to) distance out of the wall (negative = into it)."""
        o0, o1 = outs
        if face == "-Y":
            self.box(key, us, (plane - o1, plane - o0), zs)
        elif face == "+Y":
            self.box(key, us, (plane + o0, plane + o1), zs)
        elif face == "-X":
            self.box(key, (plane - o1, plane - o0), us, zs)
        else:
            self.box(key, (plane + o0, plane + o1), us, zs)

    def text(self, s, key, face, plane, u, z, size, out=0.03):
        curve = bpy.data.curves.new("tmp_text", "FONT")
        curve.body = s
        curve.align_x = "CENTER"
        curve.align_y = "CENTER"
        curve.size = size
        curve.extrude = 0.02
        if os.path.exists(FONT_PATH):
            curve.font = bpy.data.fonts.load(FONT_PATH, check_existing=True)
        tmp = bpy.data.objects.new("tmp_text", curve)
        bpy.context.scene.collection.objects.link(tmp)
        ev = tmp.evaluated_get(bpy.context.evaluated_depsgraph_get())
        mesh = ev.to_mesh()
        rz = {"-Y": 0, "+Y": 180, "-X": -90, "+X": 90}[face]
        pos = {"-Y": (u, plane - out, z), "+Y": (u, plane + out, z),
               "-X": (plane - out, u, z), "+X": (plane + out, u, z)}[face]
        mtx = Matrix.Translation(pos) @ Matrix.Rotation(math.radians(rz), 4, "Z") @ Matrix.Rotation(
            math.radians(90), 4, "X")
        mi = self._mi(key)
        vm = [self.bm.verts.new(mtx @ v.co) for v in mesh.vertices]
        for p in mesh.polygons:
            try:
                self.bm.faces.new([vm[i] for i in p.vertices]).material_index = mi
            except ValueError:
                pass
        ev.to_mesh_clear()
        bpy.data.objects.remove(tmp)
        bpy.data.curves.remove(curve)

    def build(self, name, coll, loc=(0, 0, 0), rot=0.0, parent=None):
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        self.bm.free()
        for k in self.keys:
            me.materials.append(mat(k))
        ob = bpy.data.objects.new(name, me)
        coll.objects.link(ob)
        ob.location = loc
        ob.rotation_euler.z = math.radians(rot)
        if parent:
            ob.parent = parent
        return ob


def collection(name, parent=None):
    c = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(c)
    return c


# ---------------------------------------------------------------------------
# Building parts (local coordinates: front wall at y=0 facing -Y, ground z=0)
# ---------------------------------------------------------------------------
def window(k, face, plane, u, z, w=1.4, h=1.6, frame="trim", glass="glass"):
    k.fbox(frame, face, plane, (u - w / 2 - 0.15, u + w / 2 + 0.15), (-0.02, 0.1), (z - h / 2 - 0.15, z + h / 2 + 0.15))
    k.fbox(glass, face, plane, (u - w / 2, u + w / 2), (0.1, 0.13), (z - h / 2, z + h / 2))
    k.fbox(frame, face, plane, (u - 0.06, u + 0.06), (0.1, 0.17), (z - h / 2, z + h / 2))
    k.fbox(frame, face, plane, (u - w / 2, u + w / 2), (0.1, 0.17), (z - 0.05, z + 0.05))
    k.fbox(frame, face, plane, (u - w / 2 - 0.25, u + w / 2 + 0.25), (-0.02, 0.25), (z - h / 2 - 0.3, z - h / 2 - 0.15))


def door(k, face, plane, u, z0=0.3, w=1.2, h=2.3, col="door", frame="trim", step=True):
    k.fbox(frame, face, plane, (u - w / 2 - 0.2, u + w / 2 + 0.2), (-0.02, 0.1), (z0, z0 + h + 0.2))
    k.fbox(col, face, plane, (u - w / 2, u + w / 2), (0.1, 0.14), (z0, z0 + h))
    k.fbox("#C9A44A", face, plane, (u + w / 2 - 0.3, u + w / 2 - 0.15), (0.14, 0.22), (z0 + 1.0, z0 + 1.15))
    if step:
        k.fbox("concrete", face, plane, (u - w / 2 - 0.3, u + w / 2 + 0.3), (0, 0.9), (0, z0))


def stepped_roof(k, key, gable_key, x0, x1, y0, y1, z, along_x=True, step=0.5, over=0.4):
    """Voxel gable roof that climbs in steps. along_x: ridge runs along X."""
    if along_x:
        a0, a1 = y0 - over, y1 + over
        i = 0
        while a1 - a0 > 0.6:
            zz = (z + i * step, z + (i + 1) * step)
            if a1 - a0 > 4 * step:
                k.box(key, (x0 - over, x1 + over), (a0, a0 + 2 * step), zz)
                k.box(key, (x0 - over, x1 + over), (a1 - 2 * step, a1), zz)
                k.box(gable_key, (x0, x1), (a0 + 2 * step, a1 - 2 * step), zz)
            else:
                k.box(key, (x0 - over, x1 + over), (a0, a1), zz)
            a0, a1, i = a0 + step, a1 - step, i + 1
        return z + i * step
    a0, a1 = x0 - over, x1 + over
    i = 0
    while a1 - a0 > 0.6:
        zz = (z + i * step, z + (i + 1) * step)
        if a1 - a0 > 4 * step:
            k.box(key, (a0, a0 + 2 * step), (y0 - over, y1 + over), zz)
            k.box(key, (a1 - 2 * step, a1), (y0 - over, y1 + over), zz)
            k.box(gable_key, (a0 + 2 * step, a1 - 2 * step), (y0, y1), zz)
        else:
            k.box(key, (a0, a1), (y0 - over, y1 + over), zz)
        a0, a1, i = a0 + step, a1 - step, i + 1
    return z + i * step


def house(name, coll, loc, rot, rng, wall=None, roof=None):
    """A two-storey family house with a front path."""
    wall = wall or rng.choice(["brick_red", "brick_tan", "brick_brown", "wood", "brick_cream"])
    roof = roof or rng.choice(["roof_red", "roof_dark", "roof_slate"])
    w, d = rng.choice([8, 9, 10]), rng.choice([8, 9])
    floors = rng.choice([2, 2, 2, 1])
    along_x = rng.random() < 0.6
    H = 0.3 + floors * 3.0
    k = Kit()
    k.box("concrete", (-w / 2 - 0.15, w / 2 + 0.15), (0, d), (0, 0.3))
    k.box(wall, (-w / 2, w / 2), (0, d), (0.3, H))
    for f in range(1, floors):
        k.box("trim", (-w / 2 - 0.06, w / 2 + 0.06), (-0.06, d + 0.06), (0.3 + 3 * f - 0.12, 0.3 + 3 * f + 0.08))
    # corner posts for timber houses
    if wall.startswith("wood"):
        for sx in (-1, 1):
            for yy in (0, d):
                k.box("wood_dark", (sx * w / 2 - 0.2, sx * w / 2 + 0.2), (yy - 0.2, yy + 0.2), (0.3, H))
    door_u = rng.choice([0, -w / 4, w / 4])
    door(k, "-Y", 0, door_u)
    for f in range(floors):
        z = 0.3 + 3 * f + 1.7
        us = [-w / 4, w / 4] if f else [u for u in (-w / 3, w / 3, 0) if abs(u - door_u) > 1.6]
        for u in us:
            window(k, "-Y", 0, u, z)
        window(k, "+Y", d, -w / 4, z)
        window(k, "+Y", d, w / 4, z)
        window(k, "-X", -w / 2, d / 2, z)
        window(k, "+X", w / 2, d / 2, z)
    top = stepped_roof(k, roof, wall, -w / 2, w / 2, 0, d, H, along_x)
    cx, cy = w / 2 - 1.6, d * 0.65
    k.box(wall, (cx - 0.5, cx + 0.5), (cy - 0.5, cy + 0.5), (H, max(top, H + 1.5) + 0.4))
    k.box("trim_dark", (cx - 0.6, cx + 0.6), (cy - 0.6, cy + 0.6), (max(top, H + 1.5) + 0.4, max(top, H + 1.5) + 0.6))
    # front path and letterbox
    k.box("concrete", (door_u - 0.7, door_u + 0.7), (-3.0, -0.9), (0, 0.06))
    k.box("wood_dark", (w / 2 - 0.9, w / 2 - 0.75), (-2.9, -2.75), (0, 1.0))
    k.box("#B23A2E", (w / 2 - 1.05, w / 2 - 0.6), (-3.05, -2.6), (1.0, 1.35))
    return k.build(name, coll, loc, rot)


def shop(name, coll, loc, rot, w, sign, sign_col, awning, wall="brick_red", d=10, floors=2, sign_text_col="#FFFFFF"):
    H = 0.2 + floors * 3.5
    k = Kit()
    k.box("concrete", (-w / 2, w / 2), (0, d), (0, 0.2))
    k.box(wall, (-w / 2, w / 2), (0, d), (0.2, H))
    k.box("trim", (-w / 2 - 0.1, w / 2 + 0.1), (-0.1, d + 0.1), (H, H + 0.35))
    k.box("roof_flat", (-w / 2 + 0.3, w / 2 - 0.3), (0.3, d - 0.3), (H, H + 0.25))
    # shop front
    gx0, gx1, du = -w / 2 + 0.7, w / 2 - 2.6, w / 2 - 1.6
    k.fbox("trim_dark", "-Y", 0, (gx0 - 0.15, w / 2 - 0.55), (-0.02, 0.1), (0.2, 3.2))
    k.fbox("glass", "-Y", 0, (gx0, gx1), (0.1, 0.14), (0.75, 3.0))
    for u in [gx0 + i * (gx1 - gx0) / 3 for i in range(1, 3)]:
        k.fbox("trim_dark", "-Y", 0, (u - 0.07, u + 0.07), (0.1, 0.18), (0.75, 3.0))
    door(k, "-Y", 0, du, 0.2, 1.3, 2.6, col="glass_dark", frame="trim_dark", step=False)
    # awning (striped, two steps)
    n = max(4, int(w / 0.9))
    for i in range(n):
        u0 = -w / 2 + 0.3 + i * (w - 0.6) / n
        col = awning if i % 2 == 0 else "#F2F2F2"
        k.fbox(col, "-Y", 0, (u0, u0 + (w - 0.6) / n), (0, 0.8), (3.25, 3.45))
        k.fbox(col, "-Y", 0, (u0, u0 + (w - 0.6) / n), (0.8, 1.5), (3.05, 3.25))
    # sign
    k.fbox(sign_col, "-Y", 0, (-w / 2 + 0.3, w / 2 - 0.3), (0, 0.25), (3.6, 4.6))
    k.text(sign, sign_text_col, "-Y", -0.25, 0, 4.1, min(0.75, (w - 1.2) / (0.72 * len(sign))))
    for f in range(1, floors):
        z = 0.2 + 3.5 * f + 1.9
        cnt = max(2, int(w / 3))
        for i in range(cnt):
            window(k, "-Y", 0, -w / 2 + (i + 0.5) * w / cnt, z, 1.3, 1.7)
    return k.build(name, coll, loc, rot)


def civic(name, coll, loc, rot, w, d, floors, wall, sign, sign_col, kind=None, text_col="#FFFFFF"):
    """A larger public building. kind adds details: police, fire, hospital,
    school, bank, garage, supermarket, terminal."""
    fh = 3.6
    H = 0.3 + floors * fh
    k = Kit()
    k.box("concrete", (-w / 2 - 0.2, w / 2 + 0.2), (-0.2, d), (0, 0.3))
    k.box(wall, (-w / 2, w / 2), (0, d), (0.3, H))
    k.box("trim", (-w / 2 - 0.15, w / 2 + 0.15), (-0.15, d + 0.15), (H, H + 0.5))
    k.box("roof_flat", (-w / 2 + 0.3, w / 2 - 0.3), (0.3, d - 0.3), (H, H + 0.4))
    for f in range(floors - 1):
        k.box("trim", (-w / 2 - 0.05, w / 2 + 0.05), (-0.05, d + 0.05), (0.3 + fh * (f + 1) - 0.1, 0.3 + fh * (f + 1) + 0.1))
    cols = max(2, int(w / 3.2))
    for f in range(floors):
        z = 0.3 + f * fh + 1.9
        for i in range(cols):
            u = -w / 2 + (i + 0.5) * w / cols
            if f == 0 and (abs(u) < 2.4 or kind in ("fire", "garage", "supermarket", "terminal")):
                continue
            window(k, "-Y", 0, u, z, 1.5, 1.8)
            window(k, "+Y", d, u, z, 1.5, 1.8)
        for j in range(max(1, int(d / 4))):
            v = (j + 0.5) * d / max(1, int(d / 4))
            window(k, "-X", -w / 2, v, z, 1.5, 1.8)
            window(k, "+X", w / 2, v, z, 1.5, 1.8)
    sz = 4.3 if floors > 1 else 3.2
    sign_w = min(w - 1, 0.75 * len(sign) + 2)
    k.fbox(sign_col, "-Y", 0, (-sign_w / 2, sign_w / 2), (0, 0.3), (sz - 0.55, sz + 0.55))
    k.text(sign, text_col, "-Y", -0.3, 0, sz, min(0.8, (sign_w - 0.8) / (0.72 * len(sign))))

    if kind in (None, "police", "hospital", "school", "bank"):
        door(k, "-Y", 0, 0, 0.3, 2.2, 2.5, col="glass_dark", frame="trim_dark")
    if kind == "police":
        k.fbox("#2E6BE6", "-Y", 0, (-0.35, 0.35), (0, 0.6), (H + 0.5, H + 1.1))
        k.fbox("#1D3F8C", "-Y", 0, (-w / 2, w / 2), (0, 0.06), (0.3, 0.9))
    if kind == "fire":
        n = 3 if w >= 15 else 2
        for i in range(n):
            u = -w / 2 + (i + 0.5) * w / n
            k.fbox("#C62828", "-Y", 0, (u - 2.0, u + 2.0), (0, 0.12), (0.3, 3.4))
            for z in (1.0, 1.8, 2.6):
                k.fbox("#A11F1F", "-Y", 0, (u - 2.0, u + 2.0), (0.12, 0.16), (z, z + 0.1))
            k.fbox("glass", "-Y", 0, (u - 1.6, u + 1.6), (0.12, 0.16), (2.9, 3.3))
    if kind == "hospital":
        k.fbox("#FFFFFF", "-Y", 0, (w / 2 - 3.5, w / 2 - 0.5), (0, 0.3), (H - 3.2, H - 0.2))
        k.fbox("#D62B2B", "-Y", 0, (w / 2 - 2.35, w / 2 - 1.65), (0.3, 0.4), (H - 2.9, H - 0.5))
        k.fbox("#D62B2B", "-Y", 0, (w / 2 - 3.2, w / 2 - 0.8), (0.3, 0.4), (H - 2.05, H - 1.35))
        k.box("trim", (-4.5, 4.5), (-5, 0), (3.2, 3.5))       # entrance canopy
        for x in (-4.2, 4.2):
            k.box("steel", (x - 0.15, x + 0.15), (-4.8, -4.5), (0, 3.2))
    if kind == "school":
        k.fbox("trim", "-Y", 0, (-0.9, 0.9), (0, 0.15), (H - 0.6, H + 1.4))
        k.fbox("#FFFFFF", "-Y", 0, (-0.7, 0.7), (0.15, 0.2), (H - 0.4, H + 1.0))
        k.fbox("#222222", "-Y", 0, (-0.05, 0.05), (0.2, 0.25), (H + 0.3, H + 0.85))
        k.fbox("#222222", "-Y", 0, (-0.05, 0.45), (0.2, 0.25), (H + 0.25, H + 0.35))
    if kind == "bank":
        for u in (-w / 2 + 1, -w / 4, w / 4, w / 2 - 1):
            k.fbox("trim", "-Y", 0, (u - 0.4, u + 0.4), (0, 0.8), (0.3, H))
        k.fbox("trim", "-Y", 0, (-w / 2, w / 2), (0, 1.0), (H - 0.6, H))
    if kind == "garage":
        k.fbox("#9DA2A8", "-Y", 0, (-w / 2 + 1, w / 2 - 4), (0, 0.1), (0.3, 3.4))
        for z in (0.8, 1.4, 2.0, 2.6):
            k.fbox("#8A8F95", "-Y", 0, (-w / 2 + 1, w / 2 - 4), (0.1, 0.14), (z, z + 0.06))
        door(k, "-Y", 0, w / 2 - 2, 0.3, 1.2, 2.3, col="#2B4C8C", frame="trim_dark", step=False)
    if kind in ("supermarket", "terminal"):
        k.fbox("trim_dark", "-Y", 0, (-w / 2 + 1, w / 2 - 1), (-0.02, 0.1), (0.3, 3.6))
        k.fbox("glass", "-Y", 0, (-w / 2 + 1.2, w / 2 - 1.2), (0.1, 0.14), (0.4, 3.4))
        for u in range(int(-w / 2) + 3, int(w / 2) - 1, 3):
            k.fbox("trim_dark", "-Y", 0, (u - 0.08, u + 0.08), (0.1, 0.18), (0.4, 3.4))
        k.fbox("trim", "-Y", 0, (-w / 2, w / 2), (0, 2.2), (3.6, 3.9))
    return k.build(name, coll, loc, rot)


# ---------------------------------------------------------------------------
# Nature and street furniture (world coordinates, added to shared kits)
# ---------------------------------------------------------------------------
def tree(k, x, y, rng, s=1.0):
    h = (3.0 + rng.random() * 1.5) * s
    k.box("trunk", (x - 0.35 * s, x + 0.35 * s), (y - 0.35 * s, y + 0.35 * s), (0, h + 0.5))
    leaf = rng.choice(["leaves", "leaves", "leaves_dark"])
    c = 1.8 * s
    k.box(leaf, (x - c, x + c), (y - c, y + c), (h, h + 2.6 * s))
    for _ in range(3):
        dx, dy = rng.uniform(-1.2, 1.2) * s, rng.uniform(-1.2, 1.2) * s
        e = rng.uniform(0.9, 1.3) * s
        z0 = h + rng.uniform(0.6, 1.6) * s
        k.box(leaf, (x + dx - e, x + dx + e), (y + dy - e, y + dy + e), (z0, z0 + 1.6 * s))
    k.box(leaf, (x - c * 0.6, x + c * 0.6), (y - c * 0.6, y + c * 0.6), (h + 2.6 * s, h + 3.3 * s))


def pine(k, x, y, s=1.0):
    k.box("trunk", (x - 0.3, x + 0.3), (y - 0.3, y + 0.3), (0, 1.5 * s))
    for i, r in enumerate((2.0, 1.6, 1.2, 0.8, 0.4)):
        z = (1.2 + i * 1.1) * s
        k.box("leaves_dark", (x - r * s, x + r * s), (y - r * s, y + r * s), (z, z + 1.1 * s))


def streetlight(k, x, y, face_x=0, face_y=0):
    k.box("metal", (x - 0.12, x + 0.12), (y - 0.12, y + 0.12), (0, 5.2))
    k.box("metal", (x - 0.25, x + 0.25), (y - 0.25, y + 0.25), (0, 0.4))
    ax, ay = x + face_x * 1.0, y + face_y * 1.0
    k.box("metal", (min(x, ax) - 0.08, max(x, ax) + 0.08), (min(y, ay) - 0.08, max(y, ay) + 0.08), (5.0, 5.2))
    k.box("metal", (ax - 0.3, ax + 0.3), (ay - 0.3, ay + 0.3), (4.75, 5.05))
    k.box("lamp", (ax - 0.22, ax + 0.22), (ay - 0.22, ay + 0.22), (4.6, 4.75))


def hedge(k, x0, x1, y0, y1, h=0.9):
    k.box("hedge", (x0, x1), (y0, y1), (0, h))


def bench(k, x, y, along_x=True):
    if along_x:
        k.box("wood", (x - 1, x + 1), (y - 0.25, y + 0.25), (0.45, 0.55))
        k.box("wood", (x - 1, x + 1), (y + 0.2, y + 0.3), (0.55, 1.0))
        for dx in (-0.85, 0.85):
            k.box("metal", (x + dx - 0.06, x + dx + 0.06), (y - 0.25, y + 0.3), (0, 0.45))
    else:
        k.box("wood", (x - 0.25, x + 0.25), (y - 1, y + 1), (0.45, 0.55))
        k.box("wood", (x + 0.2, x + 0.3), (y - 1, y + 1), (0.55, 1.0))
        for dy in (-0.85, 0.85):
            k.box("metal", (x - 0.25, x + 0.3), (y + dy - 0.06, y + dy + 0.06), (0, 0.45))


def bus_stop(k, x, y, facing="-Y"):
    s = 1 if facing == "-Y" else -1
    k.box("metal", (x - 2, x + 2), (y + s * 0.6, y + s * 0.7), (0, 2.6))
    k.box("glass", (x - 1.9, x + 1.9), (y + s * 0.55, y + s * 0.6), (0.3, 2.4))
    k.box("metal", (x - 2.1, x + 2.1), (y - 0.8, y + 0.8), (2.6, 2.75))
    k.box("metal", (x + 2.4, x + 2.5), (y - 0.05, y + 0.05), (0, 3.0))
    k.box("#2E6BE6", (x + 2.15, x + 2.75), (y - 0.04, y + 0.04), (2.4, 3.0))
    k.text("BUS", "#FFFFFF", facing, y - s * 0.05, x + 2.45, 2.7, 0.25)


def cone(k, x, y):
    k.box("#F26A1B", (x - 0.25, x + 0.25), (y - 0.25, y + 0.25), (0, 0.08))
    k.box("#F26A1B", (x - 0.15, x + 0.15), (y - 0.15, y + 0.15), (0.08, 0.7))
    k.box("#F4F4F4", (x - 0.16, x + 0.16), (y - 0.16, y + 0.16), (0.35, 0.47))


# ---------------------------------------------------------------------------
# Roads
# ---------------------------------------------------------------------------
def road_network():
    nodes = {(x, y) for x in GRID for y in GRID}
    extra = {(-100, 0), (78, 0), (0, -96)}
    nodes |= extra
    edges = []
    for y in GRID:
        edges += [((GRID[i], y), (GRID[i + 1], y)) for i in range(len(GRID) - 1)]
    for x in GRID:
        edges += [((x, GRID[i]), (x, GRID[i + 1])) for i in range(len(GRID) - 1)]
    edges += [((-100, 0), (-60, 0)), ((60, 0), (78, 0)), ((0, -60), (0, -96))]
    return nodes, edges


def build_roads(coll):
    nodes, edges = road_network()
    k = Kit()
    r, sw = ROAD_HALF, WALK
    inner = r + sw
    deg = {n: 0 for n in nodes}
    for a, b in edges:
        deg[a] += 1
        deg[b] += 1
    for (ax, ay), (bx, by) in edges:
        horiz = ay == by
        if horiz:
            x0, x1 = sorted((ax, bx))
            k.box("asphalt", (x0 + r, x1 - r), (ay - r, ay + r), (0, 0.05))
            s0, s1 = x0 + inner, x1 - inner
            for side in (-1, 1):
                k.box("sidewalk", (s0, s1), sorted((ay + side * r, ay + side * inner)), (0, KERB))
                k.box("kerb", (s0, s1), sorted((ay + side * r, ay + side * (r + 0.25))), (0, KERB + 0.02))
            x = x0 + inner + 1
            while x + 1.6 < x1 - inner:
                k.box("line_y", (x, x + 1.6), (ay - 0.12, ay + 0.12), (0.05, 0.06))
                x += 3.2
        else:
            y0, y1 = sorted((ay, by))
            k.box("asphalt", (ax - r, ax + r), (y0 + r, y1 - r), (0, 0.05))
            s0, s1 = y0 + inner, y1 - inner
            for side in (-1, 1):
                k.box("sidewalk", sorted((ax + side * r, ax + side * inner)), (s0, s1), (0, KERB))
                k.box("kerb", sorted((ax + side * r, ax + side * (r + 0.25))), (s0, s1), (0, KERB + 0.02))
            y = y0 + inner + 1
            while y + 1.6 < y1 - inner:
                k.box("line_y", (ax - 0.12, ax + 0.12), (y, y + 1.6), (0.05, 0.06))
                y += 3.2
    for (nx, ny) in nodes:
        # one asphalt square per junction: no overlapping road faces, which
        # Cycles would render black
        k.box("asphalt", (nx - r, nx + r), (ny - r, ny + r), (0, 0.05))
        for sx in (-1, 1):
            for sy in (-1, 1):
                k.box("sidewalk", sorted((nx + sx * r, nx + sx * inner)), sorted((ny + sy * r, ny + sy * inner)),
                      (0, KERB))
        if deg[(nx, ny)] >= 2:  # zebra crossings on every arm of a junction
            for (ax, ay), (bx, by) in edges:
                if (ax, ay) != (nx, ny) and (bx, by) != (nx, ny):
                    continue
                ox, oy = (bx - ax, by - ay) if (ax, ay) == (nx, ny) else (ax - bx, ay - by)
                ox, oy = (ox > 0) - (ox < 0), (oy > 0) - (oy < 0)
                for i in range(6):
                    t = -r + 0.4 + i * 1.3
                    if ox:
                        cx = nx + ox * (r + 1.6)
                        k.box("line_w", (cx - 1.2, cx + 1.2), (ny + t, ny + t + 0.6), (0.05, 0.065))
                    else:
                        cy = ny + oy * (r + 1.6)
                        k.box("line_w", (nx + t, nx + t + 0.6), (cy - 1.2, cy + 1.2), (0.05, 0.065))
    return k.build("roads", coll)


# ---------------------------------------------------------------------------
# Vehicles (local: facing +X, origin on the ground at the centre)
# ---------------------------------------------------------------------------
def wheel(name, coll, parent, x, y, radius=0.38, width=0.3):
    k = Kit()
    k.box("rubber", (-radius, radius), (-width / 2, width / 2), (-radius, radius))
    k.box("rubber", (-radius * 0.7, radius * 0.7), (-width / 2, width / 2), (-radius * 1.12, radius * 1.12))
    k.box("rubber", (-radius * 1.12, radius * 1.12), (-width / 2, width / 2), (-radius * 0.7, radius * 0.7))
    sgn = 1 if y > 0 else -1
    k.box("steel", (-radius * 0.45, radius * 0.45), sorted((sgn * width / 2, sgn * (width / 2 + 0.03))),
          (-radius * 0.45, radius * 0.45))
    ob = k.build(name, coll, (x, y, radius), 0, parent)
    ob["wheel_radius"] = radius
    return ob


def vehicle(name, coll, kind, color="#C62828", loc=(0, 0, 0), rot=0.0):
    """kind: car, police, taxi, van, bus, ambulance, fire."""
    k = Kit()
    wheels = []
    if kind in ("car", "police", "taxi"):
        L, W = 2.1, 0.95
        k.box(color, (-L, L), (-W, W), (0.35, 1.0))
        k.box("rubber", (L - 0.05, L + 0.1), (-W, W), (0.35, 0.6))
        k.box("rubber", (-L - 0.1, -L + 0.05), (-W, W), (0.35, 0.6))
        k.box("glass_dark", (-1.25, 0.75), (-W + 0.1, W - 0.1), (1.0, 1.55))
        for x in (-1.3, 0.75):
            for yy in (-W + 0.1, W - 0.1):
                k.box(color, (x - 0.07, x + 0.07), (yy - 0.08, yy + 0.08), (1.0, 1.55))
        k.box(color, (-1.35, 0.85), (-W + 0.05, W - 0.05), (1.55, 1.68))
        for yy in (-0.65, 0.65):
            k.box("lamp", (L, L + 0.06), (yy - 0.2, yy + 0.2), (0.7, 0.85))
            k.box("#E53935", (-L - 0.06, -L), (yy - 0.2, yy + 0.2), (0.7, 0.85))
        wheels = [(1.35, 0.85), (1.35, -0.85), (-1.35, 0.85), (-1.35, -0.85)]
        if kind == "police":
            k.box("#1D3F8C", (-1.6, 1.6), (-W - 0.02, W + 0.02), (0.55, 0.8))
            k.box("#E53935", (-0.6, -0.2), (-0.4, 0.4), (1.68, 1.85))
            k.box("#2E6BE6", (-0.2, 0.2), (-0.4, 0.4), (1.68, 1.85))
            k.text("POLICE", "#FFFFFF", "-Y", -W - 0.02, -0.1, 0.67, 0.22)
            k.text("POLICE", "#FFFFFF", "+Y", W + 0.02, -0.1, 0.67, 0.22)
        if kind == "taxi":
            k.box("#222222", (-0.5, 0.2), (-0.25, 0.25), (1.68, 1.9))
    elif kind in ("van", "ambulance"):
        k.box(color, (-2.6, 1.6), (-1.05, 1.05), (0.4, 2.6))
        k.box(color, (1.6, 2.7), (-1.05, 1.05), (0.4, 1.4))
        k.box("glass_dark", (1.55, 2.3), (-0.95, 0.95), (1.4, 2.25))
        k.box(color, (1.5, 2.35), (-1.05, 1.05), (2.25, 2.4))
        for yy in (-0.7, 0.7):
            k.box("lamp", (2.7, 2.76), (yy - 0.2, yy + 0.2), (0.85, 1.05))
        wheels = [(1.8, 0.9), (1.8, -0.9), (-1.8, 0.9), (-1.8, -0.9)]
        if kind == "ambulance":
            for i in range(8):
                c = "#2E8B57" if i % 2 == 0 else "#F2C230"
                k.box(c, (-2.6 + i * 0.66, -2.6 + (i + 1) * 0.66), (-1.07, 1.07), (1.0, 1.4))
            k.text("AMBULANCE", "#2E8B57", "-Y", -1.07, -0.5, 1.95, 0.38)
            k.text("AMBULANCE", "#2E8B57", "+Y", 1.07, -0.5, 1.95, 0.38)
            k.box("#E53935", (0.6, 1.0), (-0.7, -0.1), (2.6, 2.8))
            k.box("#2E6BE6", (0.6, 1.0), (0.1, 0.7), (2.6, 2.8))
    elif kind == "bus":
        k.box(color, (-5, 5), (-1.25, 1.25), (0.45, 3.0))
        k.box("glass_dark", (-4.6, 4.2), (-1.3, 1.3), (1.6, 2.55))
        for x in range(-4, 5, 2):
            k.box(color, (x - 0.08, x + 0.08), (-1.32, 1.32), (1.6, 2.55))
        k.box("glass_dark", (4.98, 5.04), (-1.1, 1.1), (1.2, 2.6))
        k.box("glass_dark", (3.4, 4.4), (-1.3, -1.26), (0.5, 2.6))
        k.box("#222222", (5.0, 5.06), (-0.8, 0.8), (2.65, 2.95))
        k.text("TOWN BUS", "#F2C230", "+X", 5.07, 0, 2.8, 0.22)
        k.box("rubber", (4.95, 5.1), (-1.25, 1.25), (0.45, 0.8))
        for yy in (-0.9, 0.9):
            k.box("lamp", (5.0, 5.08), (yy - 0.2, yy + 0.2), (0.9, 1.1))
        wheels = [(3.4, 1.1), (3.4, -1.1), (-3.2, 1.1), (-3.2, -1.1)]
    elif kind == "fire":
        k.box(color, (-3.8, 2.0), (-1.2, 1.2), (0.5, 2.6))
        k.box(color, (2.0, 3.9), (-1.2, 1.2), (0.5, 2.7))
        k.box("glass_dark", (2.6, 3.95), (-1.1, 1.1), (1.7, 2.5))
        k.box("steel", (-3.8, 2.5), (-0.5, -0.35), (2.75, 2.9))
        k.box("steel", (-3.8, 2.5), (0.35, 0.5), (2.75, 2.9))
        for x in [-3.6 + i * 0.6 for i in range(11)]:
            k.box("steel", (x, x + 0.08), (-0.45, 0.45), (2.75, 2.85))
        k.box("steel", (-3.8, -2.8), (-1.0, 1.0), (2.6, 2.75))
        for x in (-2.5, -0.9, 0.7):
            k.box("steel", (x, x + 1.3), (-1.22, -1.18), (0.9, 2.3))
        k.text("FIRE", "#FFFFFF", "-Y", -1.22, -1.6, 1.0, 0.4)
        k.box("#E53935", (3.0, 3.6), (-0.8, 0.8), (2.7, 2.9))
        wheels = [(2.8, 1.05), (2.8, -1.05), (-1.0, 1.05), (-1.0, -1.05), (-2.8, 1.05), (-2.8, -1.05)]
    body = k.build(name, coll, loc, rot)
    r = 0.38 if kind in ("car", "police", "taxi") else 0.5
    for i, (x, y) in enumerate(wheels):
        wheel(f"{name}_wheel{i}", coll, body, x, y, r, 0.3 if r < 0.4 else 0.4)
    return body


def airliner(name, coll, loc, rot=0.0, livery="#1F5FA8"):
    """A blocky twin-engine airliner, about 36 m long, facing +X."""
    k = Kit()
    k.box("#F4F4F4", (-14, 14), (-2, 2), (2.6, 6.6))
    k.box("#F4F4F4", (14, 16.5), (-1.6, 1.6), (3.0, 6.0))
    k.box("#F4F4F4", (16.5, 18), (-1.1, 1.1), (3.4, 5.4))
    k.box("glass_dark", (15.0, 16.6), (-1.55, 1.55), (5.0, 5.7))
    k.box("#F4F4F4", (-18, -14), (-1.6, 1.6), (4.0, 6.6))
    k.box("#F4F4F4", (-21, -18), (-1.1, 1.1), (5.0, 6.6))
    k.box(livery, (-14, 16.5), (-2.02, 2.02), (3.6, 4.0))
    k.box(livery, (-20.5, -15.5), (-0.25, 0.25), (6.6, 12.5))
    k.box(livery, (-21, -18.5), (-0.25, 0.25), (11.5, 12.5))
    k.box("#F4F4F4", (-20.5, -17.5), (-6.5, 6.5), (6.3, 6.7))
    k.box("#E9E9E9", (-3.5, 3.5), (-18, 18), (3.0, 3.5))
    k.box("#E9E9E9", (-2.5, 2.0), (-18, -2), (3.5, 3.6))
    for s in (-1, 1):
        k.box(livery, (-2.0, -1.0), sorted((s * 17.5, s * 18.0)), (3.5, 5.0))
        k.box("#C9CDD2", (0.5, 5.5), sorted((s * 5.0, s * 7.6)), (1.4, 3.0))
        k.box("#2A2D33", (5.4, 5.6), sorted((s * 5.2, s * 7.4)), (1.6, 2.8))
        k.box("#C9CDD2", (1.5, 3.5), sorted((s * 5.9, s * 6.7)), (3.0, 3.1))
    for x in range(-12, 14, 1):
        if x % 1 == 0:
            for s in (-1, 1):
                k.box("glass_dark", (x + 0.2, x + 0.7), sorted((s * 2.0, s * 2.04)), (4.8, 5.4))
    for s in (-1, 1):
        k.box("glass_dark", (12.2, 13.2), sorted((s * 2.0, s * 2.05)), (2.9, 4.9))  # door
        k.text("BLOCKAIR", livery, "-Y" if s < 0 else "+Y", s * 2.03, -2, 6.0, 0.8)
    # landing gear
    k.box("steel", (12.5, 12.8), (-0.15, 0.15), (0.8, 2.6))
    k.box("rubber", (12.2, 13.1), (-0.5, 0.5), (0, 0.9))
    for s in (-1, 1):
        k.box("steel", (-1.2, -0.9), sorted((s * 2.6, s * 2.9)), (1.0, 3.0))
        k.box("rubber", (-1.8, -0.3), sorted((s * 2.2, s * 3.3)), (0, 1.1))
    return k.build(name, coll, loc, rot)


# ---------------------------------------------------------------------------
# Zoo (animals come rigged from ../blockworld-animals)
# ---------------------------------------------------------------------------
def fence(k, x0, y0, x1, y1, h=1.4, gap=None, key="fence"):
    """Post-and-rail fence along an axis-aligned line. gap=(a, b) leaves an
    opening between those coordinates along the line."""
    horiz = y0 == y1
    a0, a1 = sorted((x0, x1) if horiz else (y0, y1))
    c = y0 if horiz else x0
    segs = [(a0, a1)] if not gap else [(a0, gap[0]), (gap[1], a1)]
    for s0, s1 in segs:
        if s1 - s0 <= 0:
            continue
        n = max(1, int((s1 - s0) / 2.5))
        for i in range(n + 1):
            p = s0 + i * (s1 - s0) / n
            if horiz:
                k.box(key, (p - 0.12, p + 0.12), (c - 0.12, c + 0.12), (0, h))
            else:
                k.box(key, (c - 0.12, c + 0.12), (p - 0.12, p + 0.12), (0, h))
        for z in (h * 0.45, h * 0.85):
            if horiz:
                k.box(key, (s0, s1), (c - 0.06, c + 0.06), (z, z + 0.12))
            else:
                k.box(key, (c - 0.06, c + 0.06), (s0, s1), (z, z + 0.12))


# ---------------------------------------------------------------------------
# Districts
# ---------------------------------------------------------------------------
def build_residential(coll, nature, rng):
    houses = coll
    xs = [-55, -44, -33, -22]
    for i, x in enumerate(xs):
        house(f"house_N{i}", houses, (x, 10, 0), 0, rng)             # facing the main road
        house(f"house_S{i}", houses, (x, -10, 0), 180, rng)          # across the street
        house(f"house_NN{i}", houses, (x, 50, 0), 180, rng)          # facing the north road
    for i, x in enumerate((-53, -41, -29)):
        house(f"house_far{i}", houses, (x, 70, 0), 0, rng)
    for i, x in enumerate((-110, -98, -86)):
        house(f"house_west{i}", houses, (x, 10, 0), 0, rng)
        house(f"house_westS{i}", houses, (x, -10, 0), 180, rng)
    k = nature
    for x in xs + [-110, -98, -86]:
        for y, sgn in ((7.4, 1), (-7.4, -1)):
            hedge(k, x - 5.0, x - 1.0, sorted((y, y + sgn * 0.8))[0], sorted((y, y + sgn * 0.8))[1])
            hedge(k, x + 1.0, x + 5.0, sorted((y, y + sgn * 0.8))[0], sorted((y, y + sgn * 0.8))[1])
        if x != xs[-1]:
            tree(k, x + 5.5, 9.0, rng)
        tree(k, x + 5.5, -9.0, rng)
    for x in xs:
        hedge(k, x - 5.0, x - 1.0, 51.8, 52.6)
        hedge(k, x + 1.0, x + 5.0, 51.8, 52.6)
    for x in range(-56, -4, 12):
        tree(k, x, 30 + rng.uniform(-6, 6), rng)
        tree(k, x + 6, -30 + rng.uniform(-6, 6), rng)


def build_high_street(coll, props, rng):
    shops = [("BAKERY", "#F2C230", "#C0392B", 9, "brick_red", "#4A2A12"),
             ("CAFE", "#2E7D5B", "#2E7D5B", 8, "brick_cream", "#FFFFFF"),
             ("GROCER", "#3F8F3F", "#3F8F3F", 10, "brick_tan", "#FFFFFF"),
             ("TOYS", "#E53935", "#2E6BE6", 8, "brick_red", "#FFFFFF"),
             ("BOOKS", "#2B3F78", "#8E3B2A", 8, "brick_brown", "#F2C230")]
    x = 8.0
    for name, sign_col, aw, w, wall, tc in shops:
        shop(f"shop_{name.lower()}", coll, (x + w / 2, 8.0, 0), 0, w, name, sign_col, aw, wall, sign_text_col=tc)
        x += w + 0.4
    civic("supermarket", coll, (30, 52, 0), 180, 30, 16, 1, "brick_cream", "SUPERMARKET", "#E53935", "supermarket")
    # car park between the shops and the supermarket
    k = props
    k.box("asphalt", (8, 52), (20, 34), (0, 0.04))
    for i in range(12):
        x0 = 9 + i * 3.6
        k.box("line_w", (x0, x0 + 0.12), (20.5, 26.0), (0.04, 0.05))
        k.box("line_w", (x0, x0 + 0.12), (28.0, 33.5), (0.04, 0.05))
    streetlight(k, 20, 27, 0, 0)
    streetlight(k, 40, 27, 0, 0)


def build_civic(coll, props, rng):
    civic("police_station", coll, (14, -9, 0), 180, 16, 12, 2, "brick_grey", "POLICE", "#1D3F8C", "police")
    civic("bank", coll, (33, -9, 0), 180, 12, 12, 2, "brick_cream", "BANK", "#3A3D42", "bank")
    shop("shop_cafe2", coll, (48, -8, 0), 180, 9, "DINER", "#C0392B", "#C0392B", "brick_red")
    civic("fire_station", coll, (15, -52, 0), 0, 18, 14, 2, "brick_red", "FIRE STATION", "#C62828", "fire")
    civic("hospital", coll, (41, -52, 0), 0, 22, 18, 3, "#F2F2F2", "HOSPITAL", "#D62B2B", "hospital")
    civic("school", coll, (20, 70, 0), 0, 26, 14, 2, "brick_tan", "SCHOOL", "#2B3F78", "school")
    civic("garage", coll, (47, 69, 0), 0, 14, 12, 1, "brick_grey", "GARAGE", "#2B4C8C", "garage")
    k = props
    k.box("concrete", (8, 32), (84, 96), (0, 0.04))   # school yard
    for x in (12, 28):
        k.box("metal", (x - 0.1, x + 0.1), (88, 88.2), (0, 3.0))
        k.box("#F4F4F4", (x - 0.9, x + 0.9), (88, 88.2), (2.4, 3.4))


def build_construction(coll, props, nature, rng):
    """A house under construction on an empty plot (engineer + builder)."""
    k = Kit()
    k.box("dirt", (-5, 5), (0, 9), (0, 0.05))
    k.box("concrete", (-4.5, 4.5), (0.5, 8.5), (0, 0.35))
    k.box("brick_red", (-4.5, 4.5), (8.0, 8.5), (0.35, 2.6))
    k.box("brick_red", (-4.5, -4.0), (0.5, 8.5), (0.35, 1.8))
    k.box("brick_red", (4.0, 4.5), (0.5, 8.5), (0.35, 1.2))
    for x in (-4.9, -1.5, 1.5, 4.9):
        k.box("steel", (x - 0.06, x + 0.06), (-0.2, -0.08), (0, 4.5))
        k.box("steel", (x - 0.06, x + 0.06), (-1.4, -1.28), (0, 4.5))
    for z in (1.5, 3.0, 4.4):
        k.box("wood", (-5, 5), (-1.4, -0.1), (z, z + 0.08))
        k.box("steel", (-5, 5), (-1.42, -1.36), (z + 0.9, z + 0.98))
    k.box("#6E4A33", (2.5, 4.0), (-4, -2.6), (0, 0.9))     # brick pallet
    k.box("#F26A1B", (-4.6, -2.0), (-3.6, -3.4), (0.6, 0.9))
    k.box("#F4F4F4", (-4.6, -2.0), (-3.6, -3.4), (0.9, 1.0))
    ob = k.build("construction_site", coll, (-12, 10, 0), 0)
    for x in (-16, -14, -10, -8):
        cone(props, x, 6.3)
    return ob


def build_park(nature, coll, rng):
    k = nature
    k.box("water", (-48, -14), (-52, -34), (0, 0.08))
    k.box("sand", (-49, -13), (-53, -33), (0, 0.04))
    k.box("dirt", (-56, -4), (-30, -28.5), (0, 0.03))
    for x in (-50, -40, -30, -20, -10):
        tree(k, x, -24, rng)
    for x in (-54, -8):
        for y in (-54, -40):
            pine(k, x, y)
    bench(k, -31, -29.5, True)
    bench(k, -24, -29.5, True)
    k.box("#E53935", (-12.5, -11.5), (-44, -43), (0, 2.2))      # lifeguard chair
    k.box("#F4F4F4", (-13, -11), (-44.5, -42.5), (2.2, 2.4))
    k.box("#E53935", (-13, -11), (-42.6, -42.5), (2.4, 3.2))


def build_street_furniture(k, rng):
    for x in range(-96, 76, 16):
        if abs(x) < 6 or abs(x - 60) < 6 or abs(x + 60) < 6:
            continue
        streetlight(k, x, 6.6, 0, -1)
        streetlight(k, x + 8, -6.6, 0, 1)
    for y in range(-52, 60, 16):
        if abs(y) < 6:
            continue
        for x in (0, 60, -60):
            streetlight(k, x + 6.6, y, -1, 0)
    for y in range(-92, -64, 12):
        streetlight(k, 6.6, y, -1, 0)
    bus_stop(k, 30, 5.4, "-Y")
    bus_stop(k, -35, -5.4, "+Y")
    for x in (-50, -26):
        bench(k, x, 6.6, True)


def build_airport(coll, rng):
    ap = coll
    k = Kit()
    ry = RUNWAY_Y
    k.box("tarmac", (-180, 180), (ry - 10, ry + 10), (0, 0.06))                 # runway
    for x in range(-150, 150, 12):
        k.box("line_w", (x, x + 6), (ry - 0.3, ry + 0.3), (0.06, 0.07))
    for end, sgn in ((-180, 1), (180, -1)):
        for i in range(8):
            y = ry - 8 + i * 2.0 + (0.8 if i >= 4 else 0)
            k.box("line_w", sorted((end + sgn * 4, end + sgn * 16)), (y, y + 1.0), (0.06, 0.07))
    for x in (-110, 110):                                                       # taxiways
        k.box("tarmac", (x - 8, x + 8), (ry + 10, -165), (0, 0.06))
        k.box("line_y", (x - 0.2, x + 0.2), (ry + 10, -165), (0.06, 0.07))
    k.box("concrete", (-175, 120), (-165, -114), (0, 0.06))                      # apron
    for x in (-30, 30):                                                         # stand lines
        k.box("line_y", (x - 0.2, x + 0.2), (-162, -114), (0.06, 0.07))
    k.box("line_y", (-175, 120), (-162.2, -161.8), (0.06, 0.07))
    k.box("asphalt", (-30, 30), (-101.5, -96), (0, 0.05))                        # drop-off
    k.box("steel", (150, 150.15), (-150, -149.85), (0, 6))                       # windsock
    k.box("#F26A1B", (150.15, 152.5), (-150.4, -149.6), (5.2, 6.0))
    k.build("airfield", ap)
    civic("terminal", ap, (0, -102, 0), 180, 70, 12, 2, "brick_cream", "AIRPORT", "#1F5FA8", "terminal")
    # control tower
    k = Kit()
    k.box("concrete", (-2.5, 2.5), (-2.5, 2.5), (0, 22))
    k.box("trim_dark", (-4.2, 4.2), (-4.2, 4.2), (22, 22.6))
    k.box("glass", (-4, 4), (-4, 4), (22.6, 25.6))
    for u in (-4, 0, 4):
        k.box("trim_dark", (u - 0.15, u + 0.15), (-4.05, 4.05), (22.6, 25.6))
        k.box("trim_dark", (-4.05, 4.05), (u - 0.15, u + 0.15), (22.6, 25.6))
    k.box("trim_dark", (-4.5, 4.5), (-4.5, 4.5), (25.6, 26.2))
    k.box("steel", (-0.1, 0.1), (-0.1, 0.1), (26.2, 29))
    k.box("#E53935", (-0.25, 0.25), (-0.25, 0.25), (29, 29.4))
    k.build("control_tower", ap, (55, -106, 0))
    # hangar
    k = Kit()
    k.box("#7D8590", (-20, 20), (0, 30), (0, 10))
    for i in range(6):
        k.box("#6C737D", (-20.2 + i * 1.2, 20.2 - i * 1.2), (-0.2, 30.2), (10 + i * 0.7, 10.7 + i * 0.7))
    k.box("#A9B0B8", (-17, 17), (-0.1, 0.05), (0, 9))
    for u in range(-16, 17, 4):
        k.box("#8E959E", (u - 0.1, u + 0.1), (-0.2, 0), (0, 9))
    k.text("HANGAR 1", "#1F5FA8", "-Y", -0.2, 0, 9.5, 1.4)
    k.build("hangar", ap, (-150, -142, 0), 0)
    airliner("airliner_gate1", ap, (-30, -137, 0), 90)            # parked nose-in
    airliner("airliner_gate2", ap, (30, -137, 0), 90, "#C62828")
    plane = airliner("airliner_takeoff", ap, (-150, RUNWAY_Y, 0), 0, "#2E8B57")
    return plane


ZOO = (82, 262, -66, 66)        # x0, x1, y0, y1 of the zoo fence
# Pens: (column, row, ground, sign, [(species, count, actions)], features)
# columns are x 86-134, 146-194, 206-258; rows 0/1 are north (near / far),
# rows 2/3 south (near / far) of the main path.
ZOO_COLS = [(86, 134), (146, 194), (206, 258)]
ZOO_ROWS = [(6, 30), (38, 62), (-30, -6), (-62, -38)]
PENS = [
    (0, 0, "grass", "GIRAFFES & ZEBRAS", [("giraffe", 3, "idle eat walk"), ("zebra", 4, "idle eat")], ["trees"]),
    (1, 0, "dirt", "ELEPHANTS", [("elephant", 3, "idle eat call walk")], ["pool"]),
    (2, 0, "sand", "RHINOS & CAMELS", [("rhino", 2, "idle eat"), ("camel", 3, "idle eat rest")], ["rocks"]),
    (0, 1, "grass", "PENGUINS", [("penguin", 8, "idle walk flap peck")], ["ice"]),
    (1, 1, "grass", "FLAMINGOS & OSTRICHES", [("flamingo", 6, "idle peck"), ("ostrich", 3, "idle walk peck")],
     ["pond"]),
    (2, 1, "grass", "KANGAROOS & TORTOISES", [("kangaroo", 4, "idle eat hop"), ("tortoise", 4, "idle walk eat")],
     ["trees"]),
    (0, 2, "sand", "LIONS", [("lion", 4, "idle rest call")], ["rocks"]),
    (1, 2, "grass", "TIGERS", [("tiger", 2, "idle rest walk")], ["pond", "trees"]),
    (2, 2, "dirt", "HIPPOS & CROCODILES", [("hippo", 2, "idle call rest"), ("crocodile", 3, "idle rest call")],
     ["lake"]),
    (0, 3, "rock", "BEARS", [("brown_bear", 2, "idle eat walk"), ("polar_bear", 2, "idle rest walk")], ["pool"]),
    (1, 3, "grass", "PANDAS", [("panda", 2, "idle eat rest")], ["bamboo"]),
    (2, 3, "grass", "GORILLAS, MONKEYS & PARROTS", [("gorilla", 2, "idle eat walk"), ("monkey", 4, "idle eat call"),
                                                     ("parrot", 4, "idle flap peck")], ["frame", "trees"]),
]


def pen_features(k, kind, a0, a1, b0, b1, rng, blocked):
    """Scenery inside a pen. Adds the areas animals must keep out of to
    `blocked`, and avoids what's already there."""
    cx = (a0 + a1) / 2
    back = b1 - 7 if b0 > 0 else b0 + 1               # strip along the back fence
    if kind == "pool":
        k.box("water", (a1 - 16, a1 - 4), (back, back + 6), (0, 0.1))
        blocked.append((a1 - 16, a1 - 4, back, back + 6))
    elif kind == "pond":
        k.box("water", (a0 + 4, a0 + 14), (back, back + 6), (0, 0.1))
        blocked.append((a0 + 4, a0 + 14, back, back + 6))
    elif kind == "lake":                                 # hippos and crocs: big muddy pond
        k.box("water", (a0 + 14, a1 - 4), (b0 + 3, b1 - 3), (0, 0.1))
        blocked.append((a0 + 14, a1 - 4, b0 + 3, b1 - 3))
    elif kind == "ice":                                  # penguin pool with an ice shelf
        k.box("water", (a0 + 4, a0 + 26), (b0 + 4, b1 - 4), (0, 0.1))
        k.box("#E9EEF2", (a0 + 26, a0 + 34), (b0 + 4, b1 - 4), (0, 0.6))
        blocked.append((a0 + 4, a0 + 26, b0 + 4, b1 - 4))
    elif kind == "rocks":
        x = a1 - 12
        k.box("rock", (x, x + 6), (back, back + 5), (0, 2.0))
        k.box("rock", (x + 2, x + 8), (back + 1, back + 6), (2.0, 3.0))
        blocked.append((x, x + 8, back, back + 6))
    elif kind == "trees":
        placed = 0
        for x in (a0 + 8, a1 - 8, cx):
            if placed < 2 and not any(bx0 - 3 < x < bx1 + 3 and by0 - 3 < back + 3 < by1 + 3
                                      for bx0, bx1, by0, by1 in blocked):
                tree(k, x, back + 3, rng, 1.1)
                blocked.append((x - 2, x + 2, back + 1, back + 5))
                placed += 1
    elif kind == "bamboo":
        for i in range(14):
            x, y = a0 + 3 + rng.random() * 12, back + rng.random() * 5
            h = 3 + rng.random() * 3
            k.box("#6E9E3A", (x - 0.12, x + 0.12), (y - 0.12, y + 0.12), (0, h))
            k.box("leaves", (x - 0.6, x + 0.6), (y - 0.6, y + 0.6), (h - 0.6, h + 0.2))
        blocked.append((a0 + 2, a0 + 16, back - 1, back + 6))
    elif kind == "frame":                                # climbing frame for the apes
        x = cx + 4
        for dx in (0, 6):
            for dy in (0, 4):
                k.box("wood_dark", (x + dx - 0.2, x + dx + 0.2), (back + dy - 0.2, back + dy + 0.2), (0, 5))
        k.box("wood", (x - 0.4, x + 6.4), (back - 0.4, back + 4.4), (3.0, 3.3))
        k.box("wood_dark", (x - 0.2, x + 6.2), (back + 1.9, back + 2.1), (4.9, 5.1))
        blocked.append((x - 1, x + 7, back - 1, back + 5))


def build_zoo(coll, rng, with_animals=True):
    k = Kit()
    x0, x1, y0, y1 = ZOO
    # Paths: main E-W path, N-S paths between the columns, and E-W side
    # paths between the near and far pens. Nothing overlaps (coplanar boxes
    # shade black in Cycles), so the side paths stop at the N-S paths.
    k.box("dirt", (78, x1), (-2, 2), (0, 0.04))
    ns = [(ZOO_COLS[i][1] + 4, ZOO_COLS[i + 1][0] - 4) for i in range(2)]
    for p0, p1 in ns:
        k.box("dirt", (p0, p1), (y0, -2), (0, 0.04))
        k.box("dirt", (p0, p1), (2, y1), (0, 0.04))
    stops = [x0] + [v for p in ns for v in p] + [x1]
    for y in (34, -34):
        for i in range(0, len(stops), 2):
            k.box("dirt", (stops[i], stops[i + 1]), (y - 2, y + 2), (0, 0.04))
    fence(k, x0, y0, x1, y0)
    fence(k, x0, y1, x1, y1)
    fence(k, x1, y0, x1, y1)
    fence(k, x0, y0, x0, y1, gap=(-3, 3))
    # gate
    for y in (-3.4, 3.4):
        k.box("wood_dark", (x0 - 0.6, x0 + 0.6), (y - 0.6, y + 0.6), (0, 5.5))
    k.box("wood_dark", (x0 - 0.5, x0 + 0.5), (-4.0, 4.0), (5.0, 6.6))
    k.box("#2F5E33", (x0 - 0.65, x0 - 0.5), (-3.2, 3.2), (5.2, 6.4))
    k.text("ZOO", "#F2C230", "-X", x0 - 0.65, 0, 5.8, 1.2)
    k.box("#F2C230", (x0 - 1.0, x0 + 1.0), (-4.2, 4.2), (6.6, 6.9))
    animals = []
    for col, row, ground, sign, residents, features in PENS:
        (a0, a1), (b0, b1) = ZOO_COLS[col], ZOO_ROWS[row]
        k.box(ground, (a0, a1), (b0, b1), (0, 0.05))
        for fx0, fy0, fx1, fy1 in ((a0, b0, a1, b0), (a0, b1, a1, b1), (a0, b0, a0, b1), (a1, b0, a1, b1)):
            fence(k, fx0, fy0, fx1, fy1, 1.6, key="wood_dark")
        # sign on the fence that faces the path (north pens face south)
        north = b0 > 0
        sy = b0 - 0.2 if north else b1 + 0.2
        sy2 = sy - 0.1 if north else sy + 0.1
        cx = (a0 + a1) / 2
        half = 0.19 * len(sign) + 0.6
        k.box("wood", (cx - half, cx + half), sorted((sy, sy2)), (1.8, 2.8))
        k.text(sign, "#FFFFFF", "-Y" if north else "+Y", sy2, cx, 2.3, 0.55)
        blocked = []
        for f in features:
            pen_features(k, f, a0, a1, b0, b1, rng, blocked)
        if with_animals:
            animals.append((residents, (a0 + 2.5, a1 - 2.5, b0 + 2.5, b1 - 2.5), blocked,
                            "ice" in features and (a0 + 26, a0 + 34),
                            "lake" in features and (a0 + 14, a1 - 4, b0 + 3, b1 - 3)))
    for y in (-70, 70):
        for x in range(92, x1, 14):
            tree(k, x, y, rng)
    k.build("zoo_grounds", coll)
    for residents, area, blocked, ice, lake in animals:
        place_animals(coll, residents, area, blocked, ice, lake, rng)
    return coll


def place_animals(coll, residents, area, blocked, ice, lake, rng):
    """Scatter rigged animals over a pen, clear of scenery and each other,
    each looping one of its actions at its own phase."""
    sys.path.insert(0, os.path.abspath(ANIMAL_DIR))
    import build_animal as ba  # noqa: E402
    x0, x1, y0, y1 = area
    taken = []
    for sid, count, acts in residents:
        acts = acts.split()
        r = {"elephant": 3.5, "giraffe": 2.5, "hippo": 3, "rhino": 3, "crocodile": 3, "camel": 2.5}.get(sid, 1.8)
        for i in range(count):
            wallow = lake and i % 2 == 1
            for _ in range(200):
                x, y = rng.uniform(x0 + r, x1 - r), rng.uniform(y0 + r, y1 - r)
                if sid == "penguin" and i % 2 == 0 and ice:          # half the colony on the ice shelf
                    x = rng.uniform(ice[0] + 1, ice[1] - 1)
                if wallow:                                          # half the hippos and crocs in the water
                    x, y = rng.uniform(lake[0] + r, lake[1] - r), rng.uniform(lake[2] + r, lake[3] - r)
                    if all(math.hypot(x - tx, y - ty) > r + tr for tx, ty, tr in taken):
                        break
                    continue
                clear = all(not (bx0 - r < x < bx1 + r and by0 - r < y < by1 + r) for bx0, bx1, by0, by1 in blocked)
                if clear and all(math.hypot(x - tx, y - ty) > r + tr for tx, ty, tr in taken):
                    break
            taken.append((x, y, r))
            z = 0.6 if ice and ice[0] < x < ice[1] else 0.05
            if wallow:
                z = {"hippo": -1.0, "crocodile": -0.25}.get(sid, 0)
            rig, body = ba.build_animal(sid, (x, y, z), coll, rng.uniform(0, 360), f"{sid}_{i}")
            valid = [a for a in acts if f"{sid}_{a}" in bpy.data.actions] or ["idle"]
            ba.play(rig, f"{sid}_{valid[i % len(valid)]}", rng.randrange(0, 120))


# ---------------------------------------------------------------------------
# Traffic: vehicles that drive loop routes with spinning wheels
# ---------------------------------------------------------------------------
def rounded_loop(x0, y0, x1, y1, r=6.0, seg=6, clockwise=False):
    pts = []
    corners = [(x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)]
    for cx, cy, a0 in corners:
        for i in range(seg + 1):
            a = math.radians(a0 + 90 * i / seg)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a), 0))
    if clockwise:
        pts.reverse()
    return pts


def path_object(name, coll, pts):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for p, co in zip(sp.points, pts):
        p.co = (*co, 1)
    sp.use_cyclic_u = True
    ob = bpy.data.objects.new(name, cu)
    coll.objects.link(ob)
    length = sum((Vector(pts[i]) - Vector(pts[i - 1])).length for i in range(len(pts)))
    return ob, length


def drive(vehicle_ob, path_ob, length, frames, start=0.0):
    """Make a vehicle follow a closed route, looping every `frames` frames,
    with its wheels rolling at the right speed."""
    vehicle_ob.location = (0, 0, 0)
    vehicle_ob.rotation_euler = (0, 0, 0)
    con = vehicle_ob.constraints.new("FOLLOW_PATH")
    con.name = "Follow Path"
    con.target = path_ob
    con.use_curve_follow = True
    con.use_fixed_location = True
    con.forward_axis = "FORWARD_X"
    con.up_axis = "UP_Z"
    f0 = 1 - start * frames          # shift the loop so it starts `start` of the way round
    con.offset_factor = 0.0
    con.keyframe_insert("offset_factor", frame=f0)
    con.offset_factor = 1.0
    con.keyframe_insert("offset_factor", frame=f0 + frames)
    from bpy_extras import anim_utils
    ad = vehicle_ob.animation_data
    for fc in anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot).fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
        fc.modifiers.new("CYCLES")
    for w in vehicle_ob.children:
        r = w.get("wheel_radius", 0.4)
        d = w.driver_add("rotation_euler", 1).driver
        d.type = "SCRIPTED"
        v = d.variables.new()
        v.name = "f"
        v.type = "SINGLE_PROP"
        v.targets[0].id_type = "OBJECT"
        v.targets[0].id = vehicle_ob
        v.targets[0].data_path = 'constraints["Follow Path"].offset_factor'
        d.expression = f"f*{length / r:.4f}"


def takeoff(plane, frames=480):
    """Roll down the runway, rotate and climb away."""
    keys = [(1, -150, 0, 0), (120, -120, 0, 0), (240, -40, 0, 0), (330, 70, 0, 0),
            (380, 135, 4, -10), (480, 260, 30, -13)]
    for f, x, z, pitch in keys:
        plane.location = (x, RUNWAY_Y, z)
        plane.rotation_euler = (0, math.radians(pitch), 0)
        plane.keyframe_insert("location", frame=f)
        plane.keyframe_insert("rotation_euler", frame=f)


def build_traffic(coll, routes_coll):
    bus = vehicle("bus_route", coll, "bus", "#F2C230")
    pts = rounded_loop(-2, -2, 62, 62, 7)      # around the high street block
    p, L = path_object("route_bus", routes_coll, pts)
    drive(bus, p, L, 720)
    car = vehicle("car_route_red", coll, "car", "#C62828")
    pts = rounded_loop(-62, -62, 2, 2, 7)       # around the park block
    p, L = path_object("route_red_car", routes_coll, pts)
    drive(car, p, L, 420, 0.3)
    pcar = vehicle("police_patrol", coll, "police", "#F4F4F4")
    pts = rounded_loop(-2, -62, 62, 2, 7)
    p, L = path_object("route_police", routes_coll, pts)
    drive(pcar, p, L, 480, 0.55)


def build_parked(coll, rng):
    colors = ["#C62828", "#1F5FA8", "#F4F4F4", "#2E8B57", "#F2C230", "#3A3D42", "#8E44AD", "#E67E22"]
    for i in range(10):
        if rng.random() < 0.75:
            x = 10.8 + i * 3.6 + 0.9
            vehicle(f"car_lot_{i}", coll, "car", rng.choice(colors), (x, 23.2 if i % 2 else 30.8, 0),
                    90 if i % 2 else -90)
    # kerbside cars, police car, fire engine, ambulance, vans
    vehicle("car_kerb_0", coll, "car", "#1F5FA8", (-35, 2.4, 0), 180)
    vehicle("car_kerb_1", coll, "car", "#C62828", (-12, -2.4, 0), 0)
    vehicle("van_grocer", coll, "van", "#3F8F3F", (27, 2.5, 0), 180)
    vehicle("police_car", coll, "police", "#F4F4F4", (6, -2.4, 0), 0)
    vehicle("fire_engine", coll, "fire", "#C62828", (8, -58.2, 0), 0)
    vehicle("ambulance", coll, "ambulance", "#F4F4F4", (30, -58.0, 0), 0)
    vehicle("taxi", coll, "taxi", "#F2C230", (-14, -98.5, 0), 0)
    vehicle("bus_airport", coll, "bus", "#1F5FA8", (16, -98.8, 0), 180)
    vehicle("car_garage", coll, "car", "#8E44AD", (40, 62.2, 0), 180)


# ---------------------------------------------------------------------------
# The cast at their workplaces
# ---------------------------------------------------------------------------
PLACES = {  # id: (x, y, facing degrees (0 = facing -Y / south), action)
    "everyday": (-20, -6.0, -90, "walk"),
    "dad": (-38.5, 6.0, -60, "idle"), "mum": (-37.0, 6.4, -110, "wave"),
    "son": (-39.8, 5.2, -80, "idle"), "daughter": (-36.0, 5.4, -100, "wave"),
    "police": (11, -5.8, 180, "idle"), "security": (31, -5.6, 180, "idle"),
    "chef": (21.5, 6.0, 0, "wave"), "shop": (31.5, 6.0, 0, "idle"),
    "parking": (40, 18.0, 0, "idle"), "busdriver": (28.5, 5.2, 20, "idle"),
    "fireman": (14, -55.0, 0, "idle"), "doctor": (40, -55.0, 0, "idle"),
    "nurse": (42.2, -55.0, 0, "wave"), "paramedic": (23.5, -55.2, 0, "idle"),
    "ambulance": (25.8, -55.2, 0, "idle"), "teacher": (20, 65.5, 0, "wave"),
    "mechanic": (46, 65.5, 0, "idle"), "engineer": (-14, 5.6, -20, "idle"),
    "construction": (-10, 5.6, 10, "wave"), "zookeeper": (79.5, 4.0, -90, "wave"),
    "lifeguard": (-12, -46.5, 180, "idle"), "pilot": (-6, -100.8, 0, "wave"),
    "army": (6, -100.8, 0, "idle"),
}


def on_sidewalk(x, y):
    """True if (x, y) is on a raised sidewalk (so characters stand on it)."""
    nodes, edges = road_network()
    for (ax, ay), (bx, by) in edges:
        if ay == by and min(ax, bx) - ROAD_HALF - WALK <= x <= max(ax, bx) + ROAD_HALF + WALK:
            if ROAD_HALF <= abs(y - ay) <= ROAD_HALF + WALK:
                return True
        if ax == bx and min(ay, by) - ROAD_HALF - WALK <= y <= max(ay, by) + ROAD_HALF + WALK:
            if ROAD_HALF <= abs(x - ax) <= ROAD_HALF + WALK:
                return True
    return False


def place_cast(coll):
    sys.path.insert(0, os.path.abspath(CAST_DIR))
    import build_character as bc  # noqa: E402
    import cast  # noqa: E402
    rigs = {}
    for spec in cast.CAST:
        if spec["id"] not in PLACES:
            continue
        x, y, face, act = PLACES[spec["id"]]
        rig, body = bc.build_character(spec, (x, y, KERB if on_sidewalk(x, y) else 0.0), coll)
        rig.rotation_euler.z = math.radians(face)
        bc.assign_action(rig, bc.action_prefix(rig["body_type"]) + act)
        rigs[spec["id"]] = rig
    return rigs


# ---------------------------------------------------------------------------
# Scene: sky, sun, ground, cameras
# ---------------------------------------------------------------------------
def build_environment():
    sc = bpy.context.scene
    world = bpy.data.worlds.new("sky")
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes["Background"]
    coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = rgba("#B9CFE0")
    ramp.color_ramp.elements[1].position = 0.45
    ramp.color_ramp.elements[1].color = rgba("#4F7FAF")
    nt.links.new(coord.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 1.0
    sc.world = world

    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy = 3.2
    sun.angle = math.radians(2.0)
    sun.color = (1.0, 0.95, 0.88)
    so = bpy.data.objects.new("sun", sun)
    so.rotation_euler = (math.radians(50), math.radians(8), math.radians(35))
    sc.collection.objects.link(so)

    k = Kit()
    k.box("grass", (-220, 290), (-220, 140), (-0.2, 0.0))
    k.build("ground", sc.collection)


CAMERAS = {  # name: (location, target, lens)
    "cam_street": ((-63.0, 4.8, 1.75), (-10.0, 2.2, 3.2), 22),
    "cam_aerial": ((-150, -200, 150), (10, -40, 0), 35),
    "cam_high_street": ((14, -6, 2.2), (36, 10, 4), 24),
    "cam_civic": ((10, -71, 4.5), (30, -52, 4), 24),
    "cam_airport": ((-70, -90, 26), (-5, -140, 2), 28),
    "cam_zoo": ((97, -1, 6.5), (126, 21, 1.2), 22),
    "cam_zoo_wide": ((96, -40, 22), (160, 14, 0), 24),
    "cam_xmas": ((-18.5, 5.0, 2.3), (-11.5, -12, 4.2), 24),     # the Christmas-tree lot
}


def build_cameras(coll):
    cams = {}
    for name, (loc, tgt, lens) in CAMERAS.items():
        cd = bpy.data.cameras.new(name)
        cd.lens = lens
        cd.clip_end = 2000
        ob = bpy.data.objects.new(name, cd)
        coll.objects.link(ob)
        ob.location = loc
        ob.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        cams[name] = ob
    bpy.context.scene.camera = cams["cam_street"]
    return cams


def set_engine(engine, samples):
    sc = bpy.context.scene
    if engine == "CYCLES":
        sc.render.engine = "CYCLES"
        sc.cycles.device = "CPU"
        sc.cycles.samples = samples
        sc.cycles.use_denoising = True
    else:
        sc.render.engine = "BLENDER_EEVEE_NEXT" if (4, 2, 0) <= bpy.app.version < (5, 0, 0) else "BLENDER_EEVEE"
    sc.view_settings.view_transform = "AgX"
    sc.render.fps = 24
    sc.frame_start, sc.frame_end = 1, 720


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def clear_scene():
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.armatures, bpy.data.materials,
                 bpy.data.images, bpy.data.actions, bpy.data.cameras, bpy.data.lights,
                 bpy.data.worlds, bpy.data.curves, bpy.data.collections):
        for block in list(coll):
            coll.remove(block)


def build(with_cast=True, seed=7):
    clear_scene()
    rng = random.Random(seed)
    town = collection("Town")
    c_roads = collection("Roads", town)
    c_res = collection("Houses", town)
    c_shops = collection("Shops & Civic", town)
    c_nature = collection("Trees & Hedges", town)
    c_props = collection("Street Props", town)
    c_veh = collection("Vehicles", town)
    c_routes = collection("Routes", town)
    c_air = collection("Airport", town)
    c_zoo = collection("Zoo", town)
    c_cams = collection("Cameras", town)

    build_environment()
    build_roads(c_roads)
    nature = Kit()
    props = Kit()
    build_residential(c_res, nature, rng)
    build_high_street(c_shops, props, rng)
    build_civic(c_shops, props, rng)
    build_construction(c_res, props, nature, rng)
    build_park(nature, c_nature, rng)
    build_street_furniture(props, rng)
    for x, y in ((-80, 40), (-90, 60), (-120, 40), (-130, -40), (-100, -50), (100, 80), (130, 90),
                 (160, 80), (-40, 100), (0, 110), (60, 100), (110, -80), (150, -80), (-150, -80)):
        pine(nature, x, y, 1.2) if rng.random() < 0.5 else tree(nature, x, y, rng, 1.2)
    nature.build("trees_and_hedges", c_nature)
    props.build("street_props", c_props)
    plane = build_airport(c_air, rng)
    takeoff(plane)
    build_zoo(c_zoo, rng)
    build_parked(c_veh, rng)
    build_traffic(c_veh, c_routes)
    c_routes.hide_render = True
    cams = build_cameras(c_cams)
    if with_cast:
        place_cast(collection("Cast", town))
    return cams


def _weather():
    sys.path.insert(0, HERE)
    import weather  # noqa: E402
    return weather


def use_camera(cam):
    """Make `cam` the scene camera; snow and rain follow it."""
    bpy.context.scene.camera = cam
    if "Weather" in bpy.data.collections:
        _weather().set_camera(cam)


WEATHER_SHOTS = {  # preset: (camera, frame) for the weather sheet
    "sunny": ("cam_street", 200), "spring": ("cam_street", 200), "sunrise": ("cam_street", 200),
    "hot_dusty": ("cam_street", 200), "raining": ("cam_street", 200), "stormy": ("cam_street", 190),
    "winter": ("cam_street", 200), "winter_christmas": ("cam_xmas", 200), "heavy_snow": ("cam_street", 200),
}


def render_weather(cams, out_dir, size=(960, 540)):
    """One shot per weather preset, plus weather_sheet.jpg."""
    weather = _weather()
    os.makedirs(out_dir, exist_ok=True)
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = size
    fmt = sc.render.image_settings.file_format
    sc.render.image_settings.file_format, sc.render.image_settings.quality = "JPEG", 90
    paths = []
    for name, (cam, frame) in WEATHER_SHOTS.items():
        sc.camera = cams[cam]
        weather.apply(name, cams[cam])
        sc.frame_set(frame)
        sc.render.filepath = os.path.join(out_dir, f"weather_{name}.jpg")
        bpy.ops.render.render(write_still=True)
        paths.append((sc.render.filepath, name))
    sc.render.image_settings.file_format = fmt
    weather.apply("sunny", cams["cam_street"])       # leave the town on a clear day
    use_camera(cams["cam_street"])
    try:
        from PIL import Image, ImageDraw, ImageFont
        ims = [(Image.open(p).convert("RGB"), n) for p, n in paths]
        w, h = ims[0][0].size
        sheet = Image.new("RGB", (w * 3, h * 3))
        d = ImageDraw.Draw(sheet)
        font = ImageFont.truetype(FONT_PATH, 30)
        for i, (im, n) in enumerate(ims):
            x, y = (i % 3) * w, (i // 3) * h
            sheet.paste(im, (x, y))
            label = n.replace("_", " ").title()
            tw = d.textlength(label, font=font)
            d.rounded_rectangle((x + 14, y + 14, x + 42 + tw, y + 62), radius=20, fill=(30, 33, 40))
            d.text((x + 28, y + 19), label, fill=(255, 255, 255), font=font)
        sheet.resize((int(w * 1.5), int(h * 1.5))).save(os.path.join(out_dir, "weather_sheet.jpg"), quality=88)
    except ImportError:
        pass
    return paths


def embed_weather_script():
    """Keep weather.py inside the .blend, so the Weather panel can be
    started from the Scripting tab without this folder."""
    txt = bpy.data.texts.get("weather.py") or bpy.data.texts.new("weather.py")
    txt.from_string(open(os.path.join(HERE, "weather.py"), encoding="utf-8").read())


def render_shots(cams, out_dir, size=(1280, 720), frame=200):
    os.makedirs(out_dir, exist_ok=True)
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.frame_set(frame)
    paths = []
    for name in ("cam_street", "cam_aerial", "cam_high_street", "cam_civic", "cam_airport", "cam_zoo"):
        use_camera(cams[name])
        sc.render.filepath = os.path.join(out_dir, f"{name}.png")
        bpy.ops.render.render(write_still=True)
        paths.append(sc.render.filepath)
    use_camera(cams["cam_street"])
    try:
        from PIL import Image
        ims = [Image.open(p).convert("RGB") for p in paths]
        w, h = ims[0].size
        sheet = Image.new("RGB", (w * 2, h * 3))
        for i, im in enumerate(ims):
            sheet.paste(im, ((i % 2) * w, (i // 2) * h))
        sheet.resize((w, int(h * 1.5))).save(os.path.join(out_dir, "town_sheet.jpg"), quality=88)
    except ImportError:
        pass
    return paths


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--save", help="write the town .blend here")
    p.add_argument("--render", help="render the camera shots into this folder")
    p.add_argument("--engine", default="EEVEE", choices=["EEVEE", "CYCLES"])
    p.add_argument("--samples", type=int, default=32)
    p.add_argument("--no-cast", action="store_true", help="leave the characters out")
    p.add_argument("--seed", type=int, default=7, help="changes house styles and tree shapes")
    p.add_argument("--weather", help="weather preset: " + ", ".join(WEATHER_SHOTS))
    p.add_argument("--weather-sheet", help="render one shot per weather preset into this folder")
    return p.parse_args(argv)


def main():
    args = parse_args()
    cams = build(not args.no_cast, args.seed)
    set_engine(args.engine, args.samples)
    if args.weather_sheet:
        render_weather(cams, args.weather_sheet)
    if args.weather:
        _weather().apply(args.weather, cams["cam_street"])
    if args.render:
        render_shots(cams, args.render)
    if args.save:
        embed_weather_script()
        os.makedirs(os.path.dirname(os.path.abspath(args.save)), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.save))


if __name__ == "__main__":
    main()
