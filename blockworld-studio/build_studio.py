"""
Blockworld Breakfast: a morning-TV studio for the blockworld cast.

Three sets in one studio, plus the crew and kit that film them:

  * News desk      curved desk on a riser for two anchors, a video wall
                   with the show logo, laptops, mugs and papers
  * Weather wall   a big weather-map screen with the weather presenter
  * Lounge         sofa, armchair, coffee table with breakfast, rug,
                   bookshelf, plants, lamps and a window onto the town,
                   for interviewing guests
  * Kitchen & lab  tiled kitchen with an island, hob, oven, sink, fridge
                   and cupboards for cooking segments, plus glassware,
                   a Bunsen burner and a fizzing volcano for science
                   experiments, with an overhead camera over the island
  * Crew           eight pedestal cameras with teleprompters and operators,
                   a jib crane, a boom-mic operator and a floor manager
                   with a headset. Each studio camera carries a real
                   Blender camera at its lens, and its red tally light
                   comes on while it is "live".
  * Studio         lighting grid with lamps, cables, floor monitors, an
                   ON AIR sign, and real key / fill / back lights per set.

A short rundown (RUNDOWN) is directed with lip sync and camera cuts
(timeline markers), as a template for whole shows.

  blender --background --python build_studio.py -- \\
      --save blockworld_studio.blend --render previews --engine CYCLES

--render writes previews/studio_sheet.jpg plus one still per camera in
previews/shots/; --show DIR renders the rundown as frames plus show.mp4.
"""

import argparse
import math
import os
import shutil
import subprocess
import sys

import bpy
from mathutils import Euler, Matrix, Vector


def _here():
    try:
        return os.path.dirname(os.path.abspath(__file__))
    except NameError:  # run from Blender's text editor
        return os.path.dirname(bpy.path.abspath(bpy.context.space_data.text.filepath))


HERE = _here()
CHAR_DIR = os.path.join(HERE, "..", "blockworld-character")
for _p in (HERE, CHAR_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import build_character as bc  # noqa: E402
import cast  # noqa: E402
import graphics  # noqa: E402
import lipsync  # noqa: E402
import motions as mo  # noqa: E402
from build_character import box, front, sym  # noqa: E402

P = bc.P
RISER = 0.2          # height of the news-desk riser


# ---------------------------------------------------------------------------
# Presenters, guests and crew (specs in the cast's format, see cast.py)
# ---------------------------------------------------------------------------
def headset(lay):
    """Over-the-head headset with a mic boom on the right."""
    dark = "#1E1E22"
    return [box("head", dark, (-4.3, 4.3), (-0.4, 0.4), (lay.top, lay.top + 0.4), 0.3),
            box("head", dark, (4.0, 4.6), (-1.3, 1.3), (lay.neck + 2.2, lay.neck + 4.8), 0.4),
            box("head", dark, (-4.6, -4.0), (-1.3, 1.3), (lay.neck + 2.2, lay.neck + 4.8), 0.4),
            box("head", dark, (-4.5, -4.2), (-4.2, -1.2), (lay.neck + 1.9, lay.neck + 2.3), 0.2),
            box("head", "#3A3A40", (-4.5, -2.6), (-4.6, -4.1), (lay.neck + 1.8, lay.neck + 2.4), 0.2)]


def clipboard(lay):
    return [box("forearm.L", "#B58A55", (3.6, 8.4), (-4.8, -2.2), (lay.L + 0.5, lay.L + 6.5), 0.3),
            box("forearm.L", "#F4F4F4", (4.0, 8.0), (-4.9, -4.7), (lay.L + 1.0, lay.L + 5.8), 0.2)]


def crew(id_, label, skin, hair, style="short", lashes=False, extras=(), text="CREW"):
    return dict(id=id_, label=label, skin=skin, hair=hair, hair_style=style, lashes=lashes,
                shirt="#1E1F24", pants="#2B2C33", shoes="#141414",
                extras=[headset, cast.collar("#2A2B31")] + list(extras),
                text=[cast.text(text, "#F2C230", 0.0, 19.6, 2.3)] if text else [])


PEOPLE = {
    # presenters
    "sam": dict(id="sam", label="Sam (News Anchor)", shirt="#22305A", pants="#1B2547", shoes="#111111",
                hair="#3B2A1E", extras=[cast.open_front("#F4F4F4", 1.5), cast.tie("#D7261E")]),
    "priya": dict(id="priya", label="Priya (News Anchor)", skin="#B8855A", shirt="#C2185B", pants="#2A2340",
                  hair="#1E140E", hair_style="long", lashes=True, shoes="#2A1A20",
                  extras=[cast.open_front("#F8EFE3", 1.6)]),
    "wes": dict(id="wes", label="Wes (Weather)", skin="#8D5A3B", shirt="#F2A93B", pants="#2F3A55",
                hair="#1A1410", glasses="glasses", extras=[cast.open_front("#FFFFFF", 1.4), cast.tie("#1E6FD9")]),
    "lou": dict(id="lou", label="Lou (Lounge Host)", skin="#F1C9A5", shirt="#2E7D6B", pants="#3B3346",
                hair="#C9822E", hair_style="bob", lashes=True, shoes="#5A3A2A",
                extras=[cast.collar("#256A5A")]),
    "kai": dict(id="kai", label="Kai (Cookery)", skin="#C68E5E", shirt="#E0472B", pants="#2B2C33",
                hair="#1E140E", extras=[cast.apron("#F4F4F4", "#E0472B")]),
    "ada": dict(id="ada", label="Dr Ada (Science)", skin="#6B4226", shirt="#F4F4F4", pants="#3B3346",
                hair="#1A1410", hair_style="bob", lashes=True, glasses="glasses", shoes="#2A2A2A",
                extras=[cast.open_front("#7E57C2", 1.5), cast.coat_tails("#F4F4F4"),
                        cast.badge("#7E57C2", 2.2, 2.6, 1.4, 0.7, t=0.25)]),
    # guests come from the movie cast
    "zookeeper": cast.get("zookeeper"),
    "chef": cast.get("chef"),
    # crew
    "cam1": crew("cam1", "Camera 1 Operator", "#C68E5E", "#2B1D14"),
    "cam2": crew("cam2", "Camera 2 Operator", "#E2B98F", "#7B5231", "ponytail", True),
    "cam3": crew("cam3", "Camera 3 Operator", "#5E3B26", "#120C08"),
    "cam4": crew("cam4", "Camera 4 Operator", "#F1C9A5", "#B5652B", "bob", True),
    "cam5": crew("cam5", "Camera 5 Operator", "#8D5A3B", "#1A1410"),
    "cam6": crew("cam6", "Camera 6 Operator", "#E2B98F", "#3B2A1E"),
    "cam8": crew("cam8", "Camera 8 Operator", "#5E3B26", "#2B1D14", "ponytail", True),
    "cam10": crew("cam10", "Camera 10 Operator", "#E2B98F", "#C9822E"),
    "jib": crew("jib", "Jib Operator", "#B8855A", "#2B1D14"),
    "boom": crew("boom", "Boom Operator", "#E8C4A0", "#6B4428", "ponytail", True),
    "floor": crew("floor", "Floor Manager", "#C68E5E", "#1E140E", "long", True, [clipboard], text="FLOOR"),
}


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------
_MATS = {}


def mat(name, hex_, rough=0.5, metal=0.0, emit=0.0, emit_hex=None):
    key = ("m", name)
    if key in _MATS:
        return _MATS[key]
    m = bpy.data.materials.new(f"studio_{name}")
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = bc.hex_rgba(hex_)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if emit:
        bsdf.inputs["Emission Color"].default_value = bc.hex_rgba(emit_hex or hex_)
        bsdf.inputs["Emission Strength"].default_value = emit
    m.diffuse_color = bc.hex_rgba(hex_)
    _MATS[key] = m
    return m


def image_mat(name, path, emit=1.0, rough=0.4):
    """A picture: glowing (a screen) when emit > 0, else printed."""
    key = ("i", name)
    if key in _MATS:
        return _MATS[key]
    m = bpy.data.materials.new(f"studio_{name}")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(path, check_existing=True)
    tex.interpolation = "Closest"
    if emit:
        bsdf.inputs["Base Color"].default_value = (0.01, 0.01, 0.01, 1)
        bsdf.inputs["Roughness"].default_value = 0.6
        bsdf.inputs["Specular IOR Level"].default_value = 0.0      # screens: no glare from the lights
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emit
    else:
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = rough
    _MATS[key] = m
    return m


# ---------------------------------------------------------------------------
# Geometry: boxes collected into one mesh per object
# ---------------------------------------------------------------------------
class Boxes:
    CORNERS = [Vector((x, y, z)) for x in (-0.5, 0.5) for y in (-0.5, 0.5) for z in (-0.5, 0.5)]
    QUADS = ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))

    def __init__(self):
        self.verts, self.faces, self.face_mat, self.mats = [], [], [], []

    def matrix(self, m, matrix):
        if m not in self.mats:
            self.mats.append(m)
        idx, base = self.mats.index(m), len(self.verts)
        self.verts.extend(matrix @ c for c in self.CORNERS)
        self.faces.extend(tuple(base + i for i in q) for q in self.QUADS)
        self.face_mat.extend([idx] * 6)

    def box(self, m, lo, hi, rot_z=0.0, pivot=None):
        """Axis-aligned box from corner lo to corner hi (optionally turned
        rot_z about `pivot`, default its own centre)."""
        lo, hi = Vector(lo), Vector(hi)
        c, size = (lo + hi) / 2, hi - lo
        mtx = Matrix.Translation(c) @ Matrix.Diagonal((*size, 1.0))
        if rot_z:
            pv = Vector(pivot) if pivot is not None else c
            mtx = Matrix.Translation(pv) @ Matrix.Rotation(rot_z, 4, "Z") @ Matrix.Translation(-pv) @ mtx
        self.matrix(m, mtx)

    def cbox(self, m, center, size, rot_z=0.0):
        c, s = Vector(center), Vector(size) / 2
        self.box(m, c - s, c + s, rot_z)

    def beam(self, m, a, b, t):
        """A square bar of thickness t from point a to point b."""
        a, b = Vector(a), Vector(b)
        d = b - a
        q = d.to_track_quat("Z", "Y")
        self.matrix(m, Matrix.Translation((a + b) / 2) @ q.to_matrix().to_4x4()
                    @ Matrix.Diagonal((t, t, d.length, 1.0)))

    def build(self, name, coll, loc=(0, 0, 0), rot_z=0.0, bevel=0.0):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([tuple(v) for v in self.verts], [], self.faces)
        mesh.polygons.foreach_set("material_index", self.face_mat)
        mesh.update()
        for m in self.mats:
            mesh.materials.append(m)
        ob = bpy.data.objects.new(name, mesh)
        coll.objects.link(ob)
        ob.location = loc
        ob.rotation_euler.z = rot_z
        if bevel:
            mod = ob.modifiers.new("bevel", "BEVEL")
            mod.width, mod.segments, mod.limit_method = bevel, 1, "ANGLE"
        return ob


def picture(name, m, w, h, coll, loc, rot=(0.0, 0.0, 0.0)):
    """A w x h picture plane facing -Y (before rotation), UV-mapped 0..1."""
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(-w / 2, 0, -h / 2), (w / 2, 0, -h / 2), (w / 2, 0, h / 2), (-w / 2, 0, h / 2)], [],
                     [(0, 1, 2, 3)])
    uv = mesh.uv_layers.new(name="UVMap")
    for i, co in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[i].uv = co
    mesh.materials.append(m)
    ob = bpy.data.objects.new(name, mesh)
    coll.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = rot
    return ob


def collection(name, parent=None):
    c = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(c)
    return c


def area_light(name, coll, loc, target, energy, size, colour=(1, 1, 1), size_y=None):
    ld = bpy.data.lights.new(name, "AREA")
    ld.energy, ld.color = energy, colour
    if size_y:
        ld.shape, ld.size, ld.size_y = "RECTANGLE", size, size_y
    else:
        ld.size = size
    ob = bpy.data.objects.new(name, ld)
    coll.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return ob


def point_light(name, coll, loc, energy, colour=(1, 0.85, 0.65), radius=0.1):
    ld = bpy.data.lights.new(name, "POINT")
    ld.energy, ld.color, ld.shadow_soft_size = energy, colour, radius
    ob = bpy.data.objects.new(name, ld)
    coll.objects.link(ob)
    ob.location = loc
    return ob


# ---------------------------------------------------------------------------
# The studio room
# ---------------------------------------------------------------------------
STUDIO = dict(x=(-19.0, 31.0), y=(-13.0, 11.0), h=9.0)
SET_CENTRES = (-12.0, 0.0, 12.0, 24.0)        # weather, news, lounge, kitchen


def build_room(coll):
    x0, x1 = STUDIO["x"]
    y0, y1 = STUDIO["y"]
    h = STUDIO["h"]
    b = Boxes()
    floor = mat("floor", "#2B2E36", rough=0.22)
    wall = mat("wall", "#1C2030", rough=0.9)
    b.box(floor, (x0, y0, -0.1), (x1, y1, 0.0))
    b.box(wall, (x0, y1, 0), (x1, y1 + 0.3, h))
    b.box(wall, (x0, y0 - 0.3, 0), (x1, y0, h))
    b.box(wall, (x0 - 0.3, y0, 0), (x0, y1, h))
    b.box(wall, (x1, y0, 0), (x1 + 0.3, y1, h))
    # acoustic panels on the walls
    panel = mat("acoustic", "#252A3C", rough=1.0)
    for x in range(int(x0) + 1, int(x1) - 1, 3):
        b.box(panel, (x + 0.1, y0 + 0.0, 2.5), (x + 2.6, y0 + 0.12, 7.5))
    for y in range(int(y0) + 1, int(y1) - 1, 3):
        for xx, d in ((x0, 0.12), (x1, -0.12)):
            b.box(panel, (xx, y + 0.1, 2.5), (xx + d, y + 2.6, 7.5))
    b.build("studio_room", coll)

    # lighting grid: a truss of bars with hanging lamps
    g = Boxes()
    steel = mat("truss", "#3C3F46", rough=0.5, metal=0.8)
    lamp = mat("lamp_body", "#16171B", rough=0.6)
    lens = mat("lamp_lens", "#FFF3DC", emit=6.0)
    z = 7.4
    for y in range(-9, 10, 3):
        g.box(steel, (x0 + 1, y - 0.08, z - 0.08), (x1 - 1, y + 0.08, z + 0.08))
    for x in range(int(x0) + 2, int(x1) - 1, 6):
        g.box(steel, (x - 0.08, -9.2, z + 0.08), (x + 0.08, 9.2, z + 0.24))
    lamps = [(-4, -3), (0, -3), (4, -3), (-3, 3), (3, 3), (-12, -3), (-10, 0), (10, -3), (13, 0), (12, 3),
             (-7, 6), (7, 6), (-14, 6), (15, 6), (0, 9), (21, -3), (24, -3), (27, -3), (22, 3), (26, 3)]
    for lx, ly in lamps:
        g.box(steel, (lx - 0.03, ly - 0.03, z - 0.6), (lx + 0.03, ly + 0.03, z))
        target = Vector((min(SET_CENTRES, key=lambda c: abs(c - lx)), 4.5, 1.2))   # the nearest set
        aim = (target - Vector((lx, ly, z - 0.9))).normalized()
        tilt = math.atan2(-aim.z, math.hypot(aim.x, aim.y))
        yaw = math.atan2(aim.x, -aim.y)
        m = (Matrix.Translation((lx, ly, z - 0.9)) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Rotation(tilt, 4, "X"))
        g.matrix(lamp, m @ Matrix.Translation((0, 0.15, 0)) @ Matrix.Diagonal((0.45, 0.6, 0.45, 1)))
        g.matrix(lens, m @ Matrix.Translation((0, -0.16, 0)) @ Matrix.Diagonal((0.36, 0.04, 0.36, 1)))
        for dx in (-0.25, 0.25):     # barn doors
            g.matrix(lamp, m @ Matrix.Translation((dx * 1.3, -0.25, 0)) @ Matrix.Diagonal((0.04, 0.22, 0.45, 1)))
    g.build("lighting_grid", coll)

    # ON AIR sign over the studio door, and the door
    s = Boxes()
    s.box(mat("door", "#2E3240", rough=0.7), (-17.6, y0, 0), (-15.6, y0 + 0.12, 2.6))
    s.box(mat("onair_box", "#1A1A1A"), (-17.4, y0, 2.9), (-15.8, y0 + 0.3, 3.5))
    s.build("studio_door", coll)
    path = os.path.join(TEX, "onair.png")
    _onair_png(path)
    picture("on_air_sign", image_mat("onair", path, emit=4.0), 1.5, 0.52, coll, (-16.6, y0 + 0.31, 3.2),
            (0, 0, math.pi))


def _onair_png(path):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (600, 208), (200, 20, 20))
    d = ImageDraw.Draw(im)
    graphics._text_c(d, (300, 40), "ON AIR", graphics.font(118), (255, 240, 240))
    im.save(path)


# ---------------------------------------------------------------------------
# Set 1: the news desk
# ---------------------------------------------------------------------------
DESK_SEATS = {"sam": (-0.85, 5.0, -0.12), "priya": (0.85, 5.0, 0.12)}   # x, y, yaw


def office_chair(b, x, y, yaw, z0=0.0, colour="#1F2230"):
    """Seat top at z0 + 0.3, the sitter's hips over (x, y)."""
    seat, steel = mat("chair_seat_" + colour, colour, rough=0.6), mat("chair_steel", "#8D939C", 0.3, 0.9)
    piv = (x, y, 0)
    b.box(seat, (x - 0.3, y - 0.2, z0 + 0.22), (x + 0.3, y + 0.38, z0 + 0.3), yaw, piv)
    b.box(seat, (x - 0.3, y + 0.32, z0 + 0.3), (x + 0.3, y + 0.42, z0 + 1.0), yaw, piv)
    b.box(steel, (x - 0.04, y + 0.05, z0 + 0.06), (x + 0.04, y + 0.13, z0 + 0.22), yaw, piv)
    for k in range(5):
        a = yaw + k * 2 * math.pi / 5
        b.box(steel, (x - 0.025, y + 0.09, z0 + 0.03), (x + 0.025, y + 0.4, z0 + 0.07), a, (x, y + 0.09, 0))


def build_news_set(coll):
    b = Boxes()
    riser = mat("riser", "#30364A", rough=0.4)
    glow = mat("riser_glow", "#FF8C28", emit=8.0)
    b.box(riser, (-5.5, 2.4, 0), (5.5, 9.2, RISER))
    b.box(glow, (-5.5, 2.36, 0.06), (5.5, 2.42, 0.12))
    # curved desk: a centre section and two angled wings
    top, body = mat("desk_top", "#F2F3F5", rough=0.15), mat("desk_body", "#1E2A52", rough=0.35)
    z = RISER + 0.72
    for x0, x1, rot, piv in ((-1.9, 1.9, 0.0, (0, 4.0)), (-1.4, 0.0, -0.45, (-1.9, 4.0)),
                             (0.0, 1.4, 0.45, (1.9, 4.0))):
        dx = {0.0: 0.0, -0.45: -1.9, 0.45: 1.9}[rot]
        lo, hi = (x0 + dx, 3.5, z), (x1 + dx, 4.55, z + 0.06)
        pv = (*piv, 0)
        b.box(top, lo, hi, rot, pv)
        b.box(body, (x0 + dx + 0.05, 3.55, RISER), (x1 + dx - 0.05, 3.72, z), rot, pv)
    b.box(mat("desk_glow", "#FFC23C", emit=5.0), (-1.9, 3.49, z - 0.03), (1.9, 3.53, z + 0.01))
    # props: laptops, mugs, papers
    lap, scr = mat("laptop", "#B8BEC6", 0.3, 0.7), mat("laptop_screen", "#9CC8FF", emit=1.5)
    for (x, y, yaw), rot in ((DESK_SEATS["sam"], 0.25), (DESK_SEATS["priya"], -0.25)):
        cx, cy = x + (-0.55 if x < 0 else 0.55), 4.15
        b.box(lap, (cx - 0.17, cy - 0.12, z + 0.06), (cx + 0.17, cy + 0.12, z + 0.08), rot)
        b.box(lap, (cx - 0.17, cy + 0.11, z + 0.08), (cx + 0.17, cy + 0.13, z + 0.3), rot, (cx, cy, 0))
        b.box(scr, (cx - 0.15, cy + 0.105, z + 0.1), (cx + 0.15, cy + 0.11, z + 0.28), rot, (cx, cy, 0))
        mx = x + (0.35 if x < 0 else -0.35)
        mug(b, mx, 3.9, z + 0.06, "#FF8C28")
        paper = mat("paper", "#F7F7F2", rough=0.8)
        b.box(paper, (x - 0.12, 3.62, z + 0.06), (x + 0.12, 3.95, z + 0.07), rot * 0.3)
    for seat in DESK_SEATS.values():
        office_chair(b, seat[0], seat[1], seat[2], RISER)
    # video wall frame and side pillars with light strips
    frame = mat("wall_frame", "#14161D", rough=0.4, metal=0.3)
    b.box(frame, (-5.3, 8.65, RISER), (5.3, 8.95, 5.9))
    strip = mat("pillar_strip", "#FFB040", emit=6.0)
    for sx in (-6.4, 6.4):
        b.box(mat("pillar", "#262B3D", rough=0.4), (sx - 0.5, 8.3, 0), (sx + 0.5, 8.9, 6.2))
        b.box(strip, (sx - 0.08, 8.28, 0.4), (sx + 0.08, 8.3, 5.8))
    b.build("news_desk", coll, bevel=0.012)
    picture("video_wall", image_mat("logo_wall", TEXTURES["logo_wall"], emit=1.6), 10.0, 5.0, coll,
            (0, 8.64, RISER + 3.0), (0, 0, 0))
    picture("desk_front", image_mat("desk_front", TEXTURES["desk_front"], emit=1.2), 3.7, 0.58, coll,
            (0, 3.54, RISER + 0.38), (0, 0, 0))


def mug(b, x, y, z, colour):
    m = mat("mug_" + colour, colour, rough=0.3)
    b.box(m, (x - 0.045, y - 0.045, z), (x + 0.045, y + 0.045, z + 0.11))
    b.box(m, (x + 0.045, y - 0.012, z + 0.03), (x + 0.075, y + 0.012, z + 0.08))
    b.box(mat("coffee", "#3B2416", 0.2), (x - 0.038, y - 0.038, z + 0.1), (x + 0.038, y + 0.038, z + 0.105))


# ---------------------------------------------------------------------------
# Set 2: the weather wall
# ---------------------------------------------------------------------------
WEATHER_SPOT = (-9.1, 5.2, -0.3)        # presenter x, y, yaw (map on their right)


def build_weather_set(coll):
    b = Boxes()
    frame = mat("wall_frame", "#14161D", rough=0.4, metal=0.3)
    b.box(frame, (-15.9, 6.55, 0.3), (-8.3, 6.85, 4.95))
    b.box(mat("weather_plinth", "#262B3D", 0.4), (-15.9, 6.4, 0), (-8.3, 7.0, 0.3))
    b.box(mat("weather_strip", "#5AB4FF", emit=6.0), (-15.9, 6.38, 0.12), (-8.3, 6.4, 0.18))
    # floor marker for the presenter
    x, y, _ = WEATHER_SPOT
    b.box(mat("floor_mark", "#5AB4FF", rough=0.5), (x - 0.4, y - 0.4, 0.0), (x + 0.4, y + 0.4, 0.005))
    b.build("weather_wall", coll, bevel=0.01)
    picture("weather_map", image_mat("weather_map", TEXTURES["weather_map"], emit=1.5), 7.4, 4.16, coll,
            (-12.1, 6.54, 2.62), (0, 0, 0))


# ---------------------------------------------------------------------------
# Set 3: the lounge
# ---------------------------------------------------------------------------
SOFA = dict(center=(13.25, 5.95), yaw=-0.42)


def sofa_seat(local_x, local_y=0.02):
    """World (x, y, yaw) of a place on the sofa, local_x along its seats."""
    (cx, cy), yaw = SOFA["center"], SOFA["yaw"]
    return (cx + local_x * math.cos(yaw) - local_y * math.sin(yaw),
            cy + local_x * math.sin(yaw) + local_y * math.cos(yaw), yaw)


LOUNGE_SEATS = {  # x, y, yaw (hips over the seat)
    "lou": (9.4, 4.75, 0.95),
    "zookeeper": sofa_seat(-0.45),
    "chef": sofa_seat(0.45),
}


def build_lounge(coll):
    b = Boxes()
    rug = mat("rug", "#C97B4A", rough=1.0)
    rug2 = mat("rug_border", "#E8C27A", rough=1.0)
    b.box(rug2, (8.0, 2.4, 0), (16.2, 8.0, 0.012))
    b.box(rug, (8.2, 2.6, 0), (16.0, 7.8, 0.016))
    # back wall flats and a side wall
    flat = mat("lounge_wall", "#EFE3CF", rough=0.9)
    trim = mat("lounge_trim", "#9C6B43", rough=0.6)
    b.box(flat, (7.2, 8.6, 0), (17.6, 8.9, 4.8))
    b.box(flat, (17.3, 2.0, 0), (17.6, 8.9, 4.8))
    b.box(trim, (7.2, 8.55, 0), (17.6, 8.6, 0.25))
    b.box(trim, (7.2, 8.55, 4.5), (17.6, 8.6, 4.8))
    # window frame (the view is a picture just behind it)
    wood = mat("window_wood", "#FFFFFF", rough=0.5)
    wx0, wx1, wz0, wz1 = 9.4, 14.6, 1.2, 4.0
    for lo, hi in (((wx0 - 0.12, 8.48, wz0 - 0.12), (wx1 + 0.12, 8.6, wz0)),
                   ((wx0 - 0.12, 8.48, wz1), (wx1 + 0.12, 8.6, wz1 + 0.12)),
                   ((wx0 - 0.12, 8.48, wz0), (wx0, 8.6, wz1)), ((wx1, 8.48, wz0), (wx1 + 0.12, 8.6, wz1)),
                   ((12.0 - 0.05, 8.5, wz0), (12.0 + 0.05, 8.6, wz1)),
                   ((wx0, 8.5, 2.55), (wx1, 8.6, 2.63))):
        b.box(wood, lo, hi)
    b.box(wood, (wx0 - 0.2, 8.3, wz0 - 0.18), (wx1 + 0.2, 8.6, wz0 - 0.1))      # sill
    # sofa (three seats), turned towards the host
    cx, cy = SOFA["center"]
    yaw = SOFA["yaw"]
    fabric, cushion = mat("sofa", "#3E6FA8", rough=0.9), mat("sofa_cushion", "#4C80BC", rough=0.9)
    piv = (cx, cy, 0)
    b.box(fabric, (cx - 1.4, cy - 0.45, 0.08), (cx + 1.4, cy + 0.5, 0.22), yaw, piv)
    for i in (-1, 0, 1):
        b.box(cushion, (cx + i * 0.8 - 0.39, cy - 0.45, 0.22), (cx + i * 0.8 + 0.39, cy + 0.32, 0.32), yaw, piv)
        b.box(cushion, (cx + i * 0.8 - 0.38, cy + 0.3, 0.32), (cx + i * 0.8 + 0.38, cy + 0.5, 0.95), yaw, piv)
    b.box(fabric, (cx - 1.4, cy + 0.5, 0.08), (cx + 1.4, cy + 0.68, 1.05), yaw, piv)
    for sx in (-1, 1):
        b.box(fabric, (cx + sx * 1.4 - 0.18, cy - 0.45, 0.08), (cx + sx * 1.4 + 0.18, cy + 0.68, 0.62), yaw, piv)
    for sx in (-1.25, 1.25):
        for sy in (-0.35, 0.55):
            b.box(trim, (cx + sx - 0.04, cy + sy - 0.04, 0), (cx + sx + 0.04, cy + sy + 0.04, 0.08), yaw, piv)
    # host armchair
    hx, hy, hyaw = LOUNGE_SEATS["lou"]
    chair = mat("armchair", "#D9A441", rough=0.9)
    piv = (hx, hy, 0)
    b.box(chair, (hx - 0.42, hy - 0.42, 0.08), (hx + 0.42, hy + 0.45, 0.32), hyaw, piv)
    b.box(chair, (hx - 0.42, hy + 0.32, 0.32), (hx + 0.42, hy + 0.55, 1.1), hyaw, piv)
    for sx in (-1, 1):
        b.box(chair, (hx + sx * 0.42 - 0.12, hy - 0.42, 0.08), (hx + sx * 0.42 + 0.12, hy + 0.55, 0.62),
              hyaw, piv)
    # coffee table with breakfast
    tx, ty = 11.4, 4.1
    tw = mat("table_wood", "#8A5A35", rough=0.5)
    b.box(tw, (tx - 0.85, ty - 0.45, 0.36), (tx + 0.85, ty + 0.45, 0.42))
    for sx in (-0.75, 0.75):
        for sy in (-0.37, 0.37):
            b.box(tw, (tx + sx - 0.04, ty + sy - 0.04, 0), (tx + sx + 0.04, ty + sy + 0.04, 0.36))
    mug(b, tx - 0.4, ty - 0.1, 0.42, "#FFFFFF")
    mug(b, tx + 0.45, ty + 0.15, 0.42, "#FF8C28")
    mug(b, tx + 0.1, ty - 0.25, 0.42, "#5AB4FF")
    plate = mat("plate", "#F7F7F7", rough=0.3)
    b.box(plate, (tx - 0.2, ty + 0.05, 0.42), (tx + 0.2, ty + 0.35, 0.44))
    pastry = mat("croissant", "#D9952E", rough=0.6)
    for i, (px, py) in enumerate(((-0.1, 0.15), (0.06, 0.25), (0.1, 0.12))):
        b.box(pastry, (tx + px - 0.07, ty + py - 0.04, 0.44), (tx + px + 0.07, ty + py + 0.04, 0.49), 0.4 * i)
    pot = mat("teapot", "#E8E2D4", rough=0.3)
    b.box(pot, (tx - 0.72, ty + 0.08, 0.42), (tx - 0.52, ty + 0.3, 0.6))
    b.box(pot, (tx - 0.52, ty + 0.17, 0.5), (tx - 0.44, ty + 0.21, 0.54))
    # the chef's carrot cake
    cake, icing = mat("cake", "#C9772E", rough=0.7), mat("icing", "#FBF4E6", rough=0.6)
    b.box(cake, (tx + 0.25, ty - 0.35, 0.44), (tx + 0.6, ty - 0.05, 0.6))
    b.box(icing, (tx + 0.24, ty - 0.36, 0.6), (tx + 0.61, ty - 0.04, 0.64))
    b.box(mat("carrot_top", "#F28C28"), (tx + 0.39, ty - 0.24, 0.64), (tx + 0.46, ty - 0.17, 0.68))
    # bookshelf, plants, lamp, side table
    shelf_x = 15.6
    for z in (0.0, 0.7, 1.4, 2.1, 2.8):
        b.box(trim, (shelf_x - 0.9, 8.2, z), (shelf_x + 0.9, 8.55, z + 0.05))
    for sx in (-0.9, 0.9):
        b.box(trim, (shelf_x + sx - 0.04, 8.2, 0), (shelf_x + sx + 0.04, 8.55, 2.85))
    book_cols = ("#C62828", "#1E6FD9", "#2E7D32", "#F2C230", "#6A1B9A", "#EF6C00", "#455A64")
    for zi, z in enumerate((0.05, 0.75, 1.45, 2.15)):
        x = shelf_x - 0.82
        k = zi * 3
        while x < shelf_x + 0.6:
            w, h = 0.06 + (k % 3) * 0.02, 0.36 + (k % 4) * 0.06
            b.box(mat("book_" + book_cols[k % 7], book_cols[k % 7], 0.6), (x, 8.24, z), (x + w, 8.5, z + h))
            x += w + 0.012
            k += 1
    plant(b, 8.1, 7.9, 1.0)
    plant(b, 16.8, 3.2, 0.8)
    plant(b, 14.9, 7.95, 0.6)
    st = mat("side_table", "#8A5A35", 0.5)
    b.box(st, (8.3, 5.9, 0), (8.9, 6.5, 0.55))
    lamp_m, shade = mat("lamp_stand", "#2A2A2A", 0.4, 0.6), mat("lamp_shade", "#FFE7B0", emit=3.0)
    b.box(lamp_m, (8.55, 6.15, 0.55), (8.65, 6.25, 1.05))
    b.box(shade, (8.38, 5.98, 1.05), (8.82, 6.42, 1.35))
    b.box(lamp_m, (16.55, 7.45, 0), (16.65, 7.55, 1.75))
    b.box(shade, (16.35, 7.25, 1.75), (16.85, 7.75, 2.1))
    # framed pictures
    for px, colour in ((8.0, "#5AB4FF"), (16.95, "#F2C230")):
        if px < 10:
            b.box(trim, (px - 0.45, 8.5, 2.2), (px + 0.45, 8.56, 3.0))
            b.box(mat("print_" + colour, colour, 0.8), (px - 0.38, 8.49, 2.27), (px + 0.38, 8.5, 2.93))
        else:
            b.box(trim, (17.24, 4.0, 2.2), (17.3, 5.2, 3.0))
            b.box(mat("print_" + colour, colour, 0.8), (17.23, 4.08, 2.27), (17.24, 5.12, 2.93))
    b.build("lounge", coll, bevel=0.012)
    picture("lounge_window_view", image_mat("window", TEXTURES["window"], emit=1.4), wx1 - wx0, wz1 - wz0, coll,
            ((wx0 + wx1) / 2, 8.57, (wz0 + wz1) / 2), (0, 0, 0))
    point_light("lounge_lamp_light", coll, (8.6, 6.2, 1.2), 60)
    point_light("lounge_lamp_light_2", coll, (16.6, 7.5, 1.9), 60)


def plant(b, x, y, s):
    pot, leaf, leaf2 = mat("pot", "#B5653A", 0.7), mat("leaf", "#3E8E3A", 0.8), mat("leaf_dark", "#2D6E2C", 0.8)
    b.box(pot, (x - 0.22 * s, y - 0.22 * s, 0), (x + 0.22 * s, y + 0.22 * s, 0.42 * s))
    for i, (dx, dy, dz, w) in enumerate(((0, 0, 0.55, 0.5), (-0.15, 0.1, 0.9, 0.4), (0.12, -0.08, 1.15, 0.36),
                                         (0.0, 0.05, 1.4, 0.28))):
        b.cbox(leaf if i % 2 else leaf2, (x + dx * s, y + dy * s, dz * s), (w * s, w * s, 0.3 * s), 0.3 * i)


# ---------------------------------------------------------------------------
# Set 4: the kitchen & science lab
# ---------------------------------------------------------------------------
TILE = 0.012                    # floor tiles sit this high
KX = 24.0                       # centre of the set
ISLAND = dict(x=(21.8, 26.2), y=(4.35, 5.65), top=0.94)
KITCHEN_SPOTS = {"kai": (22.75, 6.2, 0.0), "ada": (25.3, 6.2, -0.08)}   # behind the island, facing the cameras


def glass_mat():
    key = ("m", "glass")
    if key in _MATS:
        return _MATS[key]
    m = mat("glass_base", "#E8F4FF", rough=0.05)
    m = m.copy()
    m.name = "studio_glass"
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Transmission Weight"].default_value = 1.0
    b.inputs["IOR"].default_value = 1.45
    _MATS[key] = m
    return m


def liquid(hex_):
    return mat("liquid_" + hex_, hex_, rough=0.1, emit=2.5)


def flask(b, x, y, z, hex_, s=1.0):
    g = glass_mat()
    b.box(g, (x - 0.09 * s, y - 0.09 * s, z), (x + 0.09 * s, y + 0.09 * s, z + 0.1 * s))
    b.box(g, (x - 0.05 * s, y - 0.05 * s, z + 0.1 * s), (x + 0.05 * s, y + 0.05 * s, z + 0.16 * s))
    b.box(g, (x - 0.025 * s, y - 0.025 * s, z + 0.16 * s), (x + 0.025 * s, y + 0.025 * s, z + 0.27 * s))
    b.box(liquid(hex_), (x - 0.08 * s, y - 0.08 * s, z + 0.005), (x + 0.08 * s, y + 0.08 * s, z + 0.08 * s))


def build_kitchen(coll):
    b = Boxes()
    x0, x1 = KX - 5.6, KX + 5.6
    # chequered floor tiles
    t1, t2 = mat("tile_light", "#E9E4D8", 0.35), mat("tile_dark", "#3C4A5C", 0.35)
    s_ = 0.6
    for i in range(int((x1 - x0) / s_)):
        for j in range(int((8.6 - 2.4) / s_)):
            tx, ty = x0 + i * s_, 2.4 + j * s_
            b.box(t1 if (i + j) % 2 else t2, (tx, ty, 0), (tx + s_, ty + s_, TILE))
    # back wall with a tiled splashback, side wall
    wall, grout, white = mat("kitchen_wall", "#9ED2C6", 0.9), mat("grout", "#B8BDC4", 0.9), \
        mat("splash_tile", "#F7F7F4", 0.2)
    b.box(wall, (x0 - 0.2, 8.6, 0), (x1 + 0.2, 8.9, 4.8))
    b.box(wall, (x1 + 0.2, 3.0, 0), (x1 + 0.5, 8.9, 4.8))
    b.box(grout, (x0, 8.58, 0.94), (x1, 8.6, 2.0))
    tz = 0.94
    while tz < 1.95:
        tx = x0
        while tx < x1 - 0.05:
            b.box(white, (tx + 0.01, 8.565, tz + 0.01), (tx + 0.27, 8.58, tz + 0.13))
            tx += 0.28
        tz += 0.14
    # base cupboards along the back, with a worktop
    cab, top, handle = mat("cupboard", "#2E7D8C", 0.4), mat("worktop", "#2A2C33", 0.25), \
        mat("handle", "#C9CED3", 0.2, 0.9)
    b.box(cab, (x0, 7.95, 0.1), (x1 - 1.6, 8.58, 0.88))
    b.box(mat("plinth", "#1E1F24"), (x0, 8.0, 0), (x1 - 1.6, 8.58, 0.1))
    b.box(top, (x0, 7.9, 0.88), (x1 - 1.6, 8.6, 0.94))
    dx = x0 + 0.05
    while dx < x1 - 1.7:
        b.box(mat("cupboard_door", "#3494A6", 0.4), (dx, 7.93, 0.14), (dx + 0.56, 7.95, 0.84))
        b.box(handle, (dx + 0.24, 7.9, 0.74), (dx + 0.32, 7.93, 0.76))
        dx += 0.6
    # sink and tap
    sx = x0 + 2.0
    b.box(mat("sink", "#B9BEC5", 0.2, 0.9), (sx - 0.4, 8.0, 0.9), (sx + 0.4, 8.45, 0.945))
    b.box(mat("sink_hole", "#3A3D44", 0.3, 0.6), (sx - 0.35, 8.05, 0.93), (sx + 0.35, 8.4, 0.946))
    b.beam(handle, (sx, 8.5, 0.94), (sx, 8.5, 1.28), 0.04)
    b.beam(handle, (sx, 8.5, 1.28), (sx, 8.25, 1.22), 0.04)
    # oven, hob and extractor hood
    ox = KX
    b.box(mat("oven", "#1E1F24", 0.3), (ox - 0.45, 7.9, 0.1), (ox + 0.45, 7.95, 0.84))
    b.box(mat("oven_glass", "#FF8C28", emit=1.5), (ox - 0.32, 7.89, 0.24), (ox + 0.32, 7.9, 0.64))
    b.box(handle, (ox - 0.35, 7.84, 0.72), (ox + 0.35, 7.88, 0.75))
    b.box(mat("hob", "#101114", 0.1), (ox - 0.4, 8.0, 0.94), (ox + 0.4, 8.5, 0.95))
    ring = mat("hob_ring", "#FF3B1E", emit=4.0)
    b.box(ring, (ox - 0.28, 8.1, 0.95), (ox - 0.12, 8.26, 0.952))
    hood = mat("hood", "#C9CED3", 0.25, 0.9)
    b.box(hood, (ox - 0.55, 8.1, 2.0), (ox + 0.55, 8.6, 2.2))
    b.box(hood, (ox - 0.2, 8.35, 2.2), (ox + 0.2, 8.6, 3.2))
    # fridge
    fx0 = x1 - 1.55
    b.box(mat("fridge", "#D7DBE0", 0.25, 0.6), (fx0, 7.85, 0), (x1 - 0.1, 8.58, 2.2))
    b.box(mat("fridge_gap", "#8A9099"), (fx0, 7.84, 1.3), (x1 - 0.1, 7.85, 1.32))
    b.box(handle, (fx0 + 0.1, 7.8, 1.45), (fx0 + 0.14, 7.84, 1.95))
    b.box(handle, (fx0 + 0.1, 7.8, 0.7), (fx0 + 0.14, 7.84, 1.15))
    # wall cupboards and open shelves with jars
    for cx0, cx1 in ((x0, x0 + 3.2), (x1 - 4.6, x1 - 1.7)):
        b.box(cab, (cx0, 8.25, 2.3), (cx1, 8.58, 3.0))
        dx = cx0 + 0.04
        while dx < cx1 - 0.1:
            b.box(handle, (dx + 0.25, 8.22, 2.36), (dx + 0.31, 8.25, 2.44))
            dx += 0.6
    shelf = mat("shelf_wood", "#B07A48", 0.5)
    jar_cols = ("#F2C230", "#E53935", "#7CB342", "#8D6E63", "#FFFFFF", "#FB8C00")
    for z in (2.25, 2.75):
        b.box(shelf, (x0 + 3.4, 8.3, z), (x0 + 4.9, 8.58, z + 0.04))
        for k in range(5):
            jx = x0 + 3.55 + k * 0.28
            b.box(glass_mat(), (jx - 0.08, 8.36, z + 0.04), (jx + 0.08, 8.52, z + 0.3))
            b.box(mat("jar_" + jar_cols[k], jar_cols[k], 0.7), (jx - 0.07, 8.37, z + 0.05),
                  (jx + 0.07, 8.51, z + 0.2))
    # the island
    ix0, ix1 = ISLAND["x"]
    iy0, iy1 = ISLAND["y"]
    z = ISLAND["top"]
    b.box(mat("island", "#E0472B", 0.4), (ix0 + 0.05, iy0 + 0.05, 0), (ix1 - 0.05, iy1 - 0.05, z - 0.06))
    b.box(mat("butcher_block", "#9A6A42", 0.45), (ix0 - 0.05, iy0 - 0.05, z - 0.06), (ix1 + 0.05, iy1 + 0.05, z))
    # cooking side (Kai, on the left)
    kx = KITCHEN_SPOTS["kai"][0]
    b.box(mat("hob", "#101114", 0.1), (kx - 0.3, 5.05, z), (kx + 0.3, 5.55, z + 0.01))
    pan = mat("pot", "#B9BEC5", 0.25, 0.9)
    b.box(pan, (kx - 0.2, 5.12, z + 0.01), (kx + 0.2, 5.5, z + 0.22))
    b.box(mat("batter", "#F2DFA6", 0.4), (kx - 0.17, 5.15, z + 0.2), (kx + 0.17, 5.47, z + 0.215))
    b.beam(mat("spoon", "#B07A48", 0.6), (kx - 0.05, 5.3, z + 0.1), (kx - 0.15, 5.62, z + 0.5), 0.03)
    plate = mat("plate", "#F7F7F7", 0.3)
    px = ix0 + 0.5
    b.box(plate, (px - 0.2, 4.6, z), (px + 0.2, 5.0, z + 0.015))
    for k in range(5):
        b.box(mat("pancake", "#D9952E", 0.6), (px - 0.15, 4.65, z + 0.015 + k * 0.03),
              (px + 0.15, 4.95, z + 0.04 + k * 0.03))
    b.box(mat("syrup", "#7A3B10", 0.1), (px - 0.1, 4.7, z + 0.165), (px + 0.1, 4.9, z + 0.175))
    b.box(mat("berry", "#C62828", 0.4), (px - 0.03, 4.77, z + 0.175), (px + 0.03, 4.83, z + 0.21))
    bowl = mat("bowl", "#FFFFFF", 0.3)
    bx = kx + 0.6
    b.box(bowl, (bx - 0.18, 4.95, z), (bx + 0.18, 5.31, z + 0.16))
    b.box(mat("batter", "#F2DFA6", 0.4), (bx - 0.15, 4.98, z + 0.13), (bx + 0.15, 5.28, z + 0.155))
    b.box(mat("flour", "#F4F1E8", 0.9), (ix0 + 0.2, 5.15, z), (ix0 + 0.42, 5.32, z + 0.32))
    b.box(mat("flour_label", "#1E6FD9", 0.9), (ix0 + 0.2, 5.145, z + 0.12), (ix0 + 0.42, 5.15, z + 0.2))
    b.box(mat("egg_box", "#C9B48A", 0.9), (kx + 0.4, 4.5, z), (kx + 0.8, 4.72, z + 0.06))
    for k in range(4):
        ex = kx + 0.45 + k * 0.1
        b.box(mat("egg", "#F7EBD8", 0.5), (ex - 0.03, 4.57, z + 0.06), (ex + 0.03, 4.65, z + 0.13))
    b.box(mat("board", "#C8935A", 0.6), (kx - 0.75, 4.5, z), (kx - 0.25, 4.85, z + 0.03))
    for k, col in enumerate(("#C62828", "#C62828", "#F28C28", "#7CB342")):
        b.box(mat("veg_" + col, col, 0.4), (kx - 0.68 + k * 0.1, 4.6, z + 0.03),
              (kx - 0.62 + k * 0.1, 4.66, z + 0.09))
    # science side (Dr Ada, on the right)
    ax = KITCHEN_SPOTS["ada"][0]
    rack = mat("rack", "#B07A48", 0.5)
    b.box(rack, (ax - 0.45, 4.55, z), (ax + 0.05, 4.7, z + 0.03))
    b.box(rack, (ax - 0.45, 4.55, z + 0.15), (ax + 0.05, 4.7, z + 0.18))
    for k, col in enumerate(("#E53935", "#FB8C00", "#FDD835", "#43A047", "#1E88E5")):
        tx = ax - 0.4 + k * 0.1
        b.box(glass_mat(), (tx - 0.025, 4.6, z + 0.03), (tx + 0.025, 4.65, z + 0.3))
        b.box(liquid(col), (tx - 0.02, 4.605, z + 0.035), (tx + 0.02, 4.645, z + 0.16 + 0.02 * k))
    flask(b, ax + 0.25, 4.95, z, "#AB47BC")
    flask(b, ax - 0.2, 5.2, z, "#26C6DA", 0.8)
    # beaker with green foam spilling over
    bx = ax + 0.55
    b.box(glass_mat(), (bx - 0.1, 5.1, z), (bx + 0.1, 5.3, z + 0.24))
    foam = liquid("#76FF03")
    b.box(foam, (bx - 0.09, 5.11, z + 0.01), (bx + 0.09, 5.29, z + 0.26))
    b.box(foam, (bx - 0.06, 5.14, z + 0.26), (bx + 0.06, 5.26, z + 0.31))
    b.box(foam, (bx + 0.08, 5.15, z + 0.1), (bx + 0.13, 5.22, z + 0.25))
    # Bunsen burner
    bb = (ax - 0.55, 5.35)
    b.box(mat("bunsen", "#2A2C33", 0.4), (bb[0] - 0.07, bb[1] - 0.07, z), (bb[0] + 0.07, bb[1] + 0.07, z + 0.03))
    b.box(handle, (bb[0] - 0.02, bb[1] - 0.02, z + 0.03), (bb[0] + 0.02, bb[1] + 0.02, z + 0.2))
    b.box(mat("flame", "#3D7DFF", emit=12.0), (bb[0] - 0.015, bb[1] - 0.015, z + 0.2),
          (bb[0] + 0.015, bb[1] + 0.015, z + 0.29))
    # the volcano, erupting
    vx, vy = ix1 - 0.45, 4.85
    rock = mat("volcano", "#7A5233", 0.8)
    for k, (r, h) in enumerate(((0.3, 0.06), (0.24, 0.06), (0.17, 0.06), (0.11, 0.06))):
        b.box(rock, (vx - r, vy - r, z + k * 0.06), (vx + r, vy + r, z + k * 0.06 + h))
    lava = mat("lava", "#FF5A1F", emit=6.0)
    b.box(lava, (vx - 0.07, vy - 0.07, z + 0.24), (vx + 0.07, vy + 0.07, z + 0.34))
    b.box(lava, (vx - 0.04, vy - 0.04, z + 0.34), (vx + 0.04, vy + 0.04, z + 0.42))
    for ddx, ddy in ((0.1, -0.12), (-0.13, 0.05), (0.02, 0.16)):
        b.box(lava, (vx + ddx - 0.03, vy + ddy - 0.03, z + 0.05), (vx + ddx + 0.03, vy + ddy + 0.03, z + 0.22))
    # safety goggles and a lab notebook
    b.box(mat("goggles", "#FFD54F", 0.3), (ax - 0.05, 4.5, z), (ax + 0.2, 4.6, z + 0.05))
    b.box(mat("notebook", "#1E6FD9", 0.7), (ix1 - 1.15, 5.25, z), (ix1 - 0.85, 5.55, z + 0.03))
    # lab shelf on the side wall
    lx = x1 + 0.15
    for zz in (1.2, 1.8):
        b.box(shelf, (lx - 0.35, 4.0, zz), (lx, 6.2, zz + 0.04))
        for k in range(6):
            fy = 4.2 + k * 0.35
            flask(b, lx - 0.18, fy, zz + 0.04, ("#AB47BC", "#26C6DA", "#FDD835", "#E53935", "#43A047",
                                                 "#FB8C00")[(k + int(zz)) % 6], 0.7)
    # pendant lamps over the island
    shade = mat("pendant", "#2A2C33", 0.4, 0.4)
    bulb = mat("pendant_bulb", "#FFE7B0", emit=8.0)
    for px_ in (KX - 1.2, KX + 1.2):
        b.box(handle, (px_ - 0.01, 5.0, 2.9), (px_ + 0.01, 5.02, 7.3))
        b.box(shade, (px_ - 0.22, 4.79, 2.62), (px_ + 0.22, 5.23, 2.9))
        b.box(bulb, (px_ - 0.1, 4.91, 2.58), (px_ + 0.1, 5.11, 2.62))
        point_light(f"pendant_light_{int(px_ * 10)}", coll, (px_, 5.0, 2.45), 40, (1.0, 0.88, 0.7), 0.15)
    plant(b, x0 + 0.4, 7.4, 0.9)
    b.build("kitchen", coll, bevel=0.006)
    picture("kitchen_sign", image_mat("kitchen_sign", TEXTURES["kitchen_sign"], emit=2.0), 3.6, 0.8, coll,
            (KX, 8.57, 3.75), (0, 0, 0))
    picture("island_front", image_mat("kitchen_sign_print", TEXTURES["kitchen_sign"], emit=0.6), 2.7, 0.6,
            coll, (KX, ISLAND["y"][0] - 0.01, 0.5), (0, 0, 0))
    picture("periodic_poster", image_mat("periodic", TEXTURES["periodic"], emit=0.0), 1.8, 1.2, coll,
            (x1 + 0.18, 7.3, 2.0), (0, 0, math.pi / 2))


def build_overhead(coll, cam_coll, xy, height, lens):
    """A remote camera hung from the lighting grid, looking straight down at
    the island (the classic cookery top shot). The chef is at the bottom of
    the frame, as they see the counter."""
    x, y = xy
    b = Boxes()
    steel, dark = mat("truss", "#3C3F46", 0.5, 0.8), mat("ped_dark", "#1B1C21", 0.5)
    b.box(steel, (x - 0.04, y - 0.04, height + 0.25), (x + 0.04, y + 0.04, 7.32))
    b.box(dark, (x - 0.16, y - 0.22, height + 0.05), (x + 0.16, y + 0.22, height + 0.3))
    b.box(mat("cam_grey", "#5B6068", 0.4, 0.5), (x - 0.08, y - 0.08, height - 0.1), (x + 0.08, y + 0.08, height + 0.05))
    tally = bpy.data.materials.new("tally_CAM9_overhead")
    tally.use_nodes = True
    tb = tally.node_tree.nodes["Principled BSDF"]
    tb.inputs["Emission Color"].default_value = (1.0, 0.05, 0.03, 1)
    tb.inputs["Emission Strength"].default_value = 0.0
    b.box(tally, (x - 0.04, y + 0.22, height + 0.2), (x + 0.04, y + 0.25, height + 0.26))
    b.build("CAM9_overhead_rig", coll)
    cd = bpy.data.cameras.new("CAM9_overhead")
    cd.lens, cd.clip_start = lens, 0.05
    cam = bpy.data.objects.new("CAM9_overhead", cd)
    cam_coll.objects.link(cam)
    cam.location = (x, y, height - 0.12)
    cam.rotation_euler = (0, 0, math.pi)
    cam["tally"] = tally.name
    return cam, tally


# ---------------------------------------------------------------------------
# Crew kit: pedestal cameras, jib, boom, monitors, cables
# ---------------------------------------------------------------------------
PED_HEIGHT = 1.38
CAMERA_REL = Euler((math.radians(90), 0, math.pi)).to_matrix().to_4x4()   # Blender camera in head space


def studio_camera(name, coll, cam_coll, at, target, lens, prompter=False):
    """A pedestal studio camera at `at` (x, y) aimed at `target`. Returns
    (head object, Blender camera, tally material, operator spot)."""
    pivot = Vector((at[0], at[1], PED_HEIGHT))
    d = (Vector(target) - pivot).normalized()
    yaw = math.atan2(d.x, -d.y)
    pitch = -math.asin(max(-1.0, min(1.0, d.z)))

    base = Boxes()
    steel, dark = mat("ped_steel", "#9AA0A8", 0.35, 0.8), mat("ped_dark", "#1B1C21", 0.5)
    wheel = mat("ped_wheel", "#111111", 0.6)
    base.box(dark, (-0.45, -0.45, 0.1), (0.45, 0.45, 0.24), math.pi / 4)
    for k in range(3):
        a = k * 2 * math.pi / 3
        wx, wy = 0.48 * math.sin(a), -0.48 * math.cos(a)
        base.box(wheel, (wx - 0.06, wy - 0.06, 0), (wx + 0.06, wy + 0.06, 0.12))
    base.box(steel, (-0.11, -0.11, 0.24), (0.11, 0.11, PED_HEIGHT - 0.12))
    base.box(dark, (-0.3, -0.3, 0.7), (0.3, 0.3, 0.74))               # steering ring
    base.box(dark, (-0.14, -0.14, PED_HEIGHT - 0.12), (0.14, 0.14, PED_HEIGHT - 0.04))
    ped = base.build(f"{name}_pedestal", coll, (at[0], at[1], 0), yaw, bevel=0.01)

    h = Boxes()
    body, grey = mat("cam_body", "#2A2C33", 0.4), mat("cam_grey", "#5B6068", 0.4, 0.5)
    glass = mat("cam_glass", "#0A0C10", 0.05)
    h.box(body, (-0.17, -0.3, -0.02), (0.17, 0.35, 0.3))                  # body
    h.box(grey, (-0.12, -0.55, 0.02), (0.12, -0.3, 0.26))                 # lens barrel
    h.box(glass, (-0.1, -0.56, 0.04), (0.1, -0.55, 0.24))
    h.box(body, (-0.12, 0.15, 0.3), (0.12, 0.4, 0.46))                    # viewfinder
    h.box(mat("viewfinder", "#9CC8FF", emit=1.0), (-0.09, 0.4, 0.33), (0.09, 0.41, 0.44))
    tally = bpy.data.materials.new(f"tally_{name}")
    tally.use_nodes = True
    tb = tally.node_tree.nodes["Principled BSDF"]
    tb.inputs["Base Color"].default_value = (0.3, 0.0, 0.0, 1)
    tb.inputs["Emission Color"].default_value = (1.0, 0.05, 0.03, 1)
    tb.inputs["Emission Strength"].default_value = 0.0
    h.box(tally, (-0.05, -0.28, 0.3), (0.05, -0.16, 0.36))
    h.box(dark, (-0.14, -0.1, -0.12), (0.14, 0.15, -0.02))                # pan / tilt head
    for sx in (-1, 1):                                                     # pan bars
        h.beam(steel, (sx * 0.2, 0.1, -0.06), (sx * 0.34, 0.85, -0.36), 0.035)
        h.beam(dark, (sx * 0.34, 0.85, -0.36), (sx * 0.36, 0.97, -0.42), 0.05)
    lens_front = -0.56
    if prompter:                                                           # teleprompter hood
        hood = mat("prompter_hood", "#1A1B20", 0.6)
        h.box(hood, (-0.3, -1.05, -0.2), (-0.28, -0.56, 0.45))
        h.box(hood, (0.28, -1.05, -0.2), (0.3, -0.56, 0.45))
        h.box(hood, (-0.3, -1.05, 0.43), (0.3, -0.56, 0.45))
        h.box(hood, (-0.3, -0.62, -0.2), (0.3, -0.56, 0.02))
        h.box(hood, (-0.3, -1.05, -0.22), (0.3, -0.62, -0.2))
        lens_front = -1.06
    head = h.build(f"{name}_head", coll, bevel=0.008)
    head.matrix_world = Matrix.Translation(pivot) @ Euler((pitch, 0, yaw), "XYZ").to_matrix().to_4x4()
    if prompter:
        scr = picture(f"{name}_prompter_text", image_mat("prompter", TEXTURES["prompter"], emit=0.8), 0.5, 0.36,
                      coll, (0, -0.9, 0.12), (math.radians(45), 0, math.pi))
        scr.parent = head
    cd = bpy.data.cameras.new(name)
    cd.lens, cd.clip_start, cd.clip_end = lens, 0.05, 200
    cd.sensor_width = 36
    cam = bpy.data.objects.new(name, cd)
    cam_coll.objects.link(cam)
    cam.parent = head
    cam.matrix_parent_inverse = Matrix.Identity(4)
    cam.matrix_basis = Matrix.Translation((0, lens_front - 0.02, 0.12)) @ CAMERA_REL
    head["tally"] = tally.name
    cam["tally"] = tally.name
    back = Vector((-math.sin(yaw), math.cos(yaw), 0))
    op = (pivot.x + back.x * 1.0, pivot.y + back.y * 1.0, yaw)
    return head, cam, tally, op, ped


def build_jib(coll, cam_coll, base_xy, end, target, lens):
    """A jib crane: tripod at base_xy, arm reaching to `end` (x, y, z) with a
    remote head aimed at `target`."""
    b = Boxes()
    steel, dark = mat("ped_steel", "#9AA0A8", 0.35, 0.8), mat("ped_dark", "#1B1C21", 0.5)
    bx, by = base_xy
    pivot = Vector((bx, by, 1.9))
    for k in range(3):
        a = k * 2 * math.pi / 3 + 0.3
        b.beam(steel, (bx + 1.1 * math.cos(a), by + 1.1 * math.sin(a), 0.0), (bx, by, 1.2), 0.07)
    b.beam(dark, (bx, by, 1.15), pivot, 0.16)
    end = Vector(end)
    arm = end - pivot
    tail = pivot - arm.normalized() * 2.2
    b.beam(steel, tail, end, 0.14)
    b.beam(steel, tail + Vector((0, 0, 0.25)), end + Vector((0, 0, 0.12)), 0.05)
    for i in range(1, 8):
        p = tail + (end - tail) * i / 8
        b.beam(steel, p, p + Vector((0, 0, 0.25 - 0.13 * i / 8)), 0.04)
    b.cbox(mat("counterweight", "#2E3138", 0.4, 0.4), tail - Vector((0, 0, 0.15)), (0.4, 0.4, 0.5))
    b.box(dark, end - Vector((0.08, 0.08, 0.55)), end + Vector((0.08, 0.08, 0.0)))
    b.build("jib_crane", coll, bevel=0.005)
    # remote head + camera
    lens_at = end - Vector((0, 0, 0.7))
    d = (Vector(target) - lens_at).normalized()
    yaw, pitch = math.atan2(d.x, -d.y), -math.asin(d.z)
    h = Boxes()
    h.box(mat("cam_body", "#2A2C33", 0.4), (-0.14, -0.1, -0.12), (0.14, 0.4, 0.14))
    h.box(mat("cam_grey", "#5B6068", 0.4, 0.5), (-0.09, -0.3, -0.08), (0.09, -0.1, 0.1))
    h.box(dark, (-0.2, -0.05, 0.14), (0.2, 0.3, 0.2))
    tally = bpy.data.materials.new("tally_CAM7_jib")
    tally.use_nodes = True
    tb = tally.node_tree.nodes["Principled BSDF"]
    tb.inputs["Base Color"].default_value = (0.3, 0.0, 0.0, 1)
    tb.inputs["Emission Color"].default_value = (1.0, 0.05, 0.03, 1)
    tb.inputs["Emission Strength"].default_value = 0.0
    h.box(tally, (-0.04, 0.1, 0.2), (0.04, 0.18, 0.25))
    head = h.build("CAM7_jib_head", coll)
    head.matrix_world = Matrix.Translation(lens_at) @ Euler((pitch, 0, yaw), "XYZ").to_matrix().to_4x4()
    cd = bpy.data.cameras.new("CAM7_jib")
    cd.lens, cd.clip_start = lens, 0.05
    cam = bpy.data.objects.new("CAM7_jib", cd)
    cam_coll.objects.link(cam)
    cam.parent = head
    cam.matrix_parent_inverse = Matrix.Identity(4)
    cam.matrix_basis = Matrix.Translation((0, -0.32, 0)) @ CAMERA_REL
    cam["tally"] = tally.name
    back = Vector((bx, by, 0)) - Vector((end.x, end.y, 0))
    back = back.normalized()
    op_at = Vector((bx, by, 0)) + back * 2.9
    return cam, tally, (op_at.x, op_at.y, math.atan2(-back.x, back.y))


BOOM_UP = Vector((-0.15, 0.15, 1.0))     # where the boom points when it is not in use


def boom_rotation(direction):
    return Vector(direction).normalized().to_track_quat("Y", "Z").to_euler()


def build_boom(coll, hands, mic):
    """A boom pole pivoting at the operator's hands. Its object rotation
    aims it; direct() dips it over the guests only while CAM 6 is live, and
    holds it up out of the wide shots the rest of the time."""
    b = Boxes()
    pole, fuzz = mat("boom_pole", "#B9BEC5", 0.3, 0.9), mat("boom_fuzz", "#6E7178", 1.0)
    hands, mic = Vector(hands), Vector(mic)
    length = (mic - hands).length
    b.beam(pole, (0, -0.6, 0), (0, length, 0), 0.035)
    b.beam(fuzz, (0, length - 0.05, -0.02), (0, length + 0.4, -0.1), 0.16)
    ob = b.build("boom_mic", coll, hands)
    ob["mic_direction"] = mic - hands
    ob.rotation_euler = boom_rotation(BOOM_UP)
    return ob


def build_monitor(coll, name, at, yaw, img="program", size=1.0):
    b = Boxes()
    dark = mat("ped_dark", "#1B1C21", 0.5)
    w, h = 1.0 * size, 0.56 * size
    b.box(dark, (-0.3, -0.3, 0), (0.3, 0.3, 0.06))
    b.box(dark, (-0.03, -0.03, 0.06), (0.03, 0.03, 1.2))
    b.box(dark, (-w / 2 - 0.04, 0.0, 1.2), (w / 2 + 0.04, 0.08, 1.2 + h + 0.08))
    ob = b.build(name, coll, (at[0], at[1], 0), yaw)
    scr = picture(name + "_screen", image_mat(img, TEXTURES[img], emit=1.0), w, h, coll,
                  (0, -0.005, 1.24 + h / 2), (0, 0, 0))
    scr.parent = ob


def build_cables(coll, starts, wall_y):
    b = Boxes()
    cable = mat("cable", "#101012", 0.6)
    for (x, y) in starts:
        pts = [Vector((x, y, 0.02)), Vector((x + 0.4, (y + wall_y) / 2, 0.02)), Vector((x - 0.3, wall_y, 0.02))]
        for a, c in zip(pts, pts[1:]):
            b.beam(cable, a, c, 0.03)
    b.build("cables", coll)


# ---------------------------------------------------------------------------
# Studio lighting (the real lights)
# ---------------------------------------------------------------------------
def build_lighting(coll):
    sc = bpy.context.scene
    world = bpy.data.worlds.new("studio_dark")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.012, 0.014, 0.02, 1)
    sc.world = world
    warm, cool = (1.0, 0.92, 0.82), (0.82, 0.9, 1.0)
    for name, x in (("news", 0.0), ("weather", -12.0), ("lounge", 12.0), ("kitchen", 24.0)):
        ty = 5.0
        area_light(f"{name}_key", coll, (x - 3.5, -2.0, 5.5), (x, ty, 1.2), 1400, 3.0, warm)
        area_light(f"{name}_fill", coll, (x + 4.0, -1.5, 4.0), (x, ty, 1.2), 600, 4.0, cool)
        area_light(f"{name}_back", coll, (x, ty + 2.5, 6.5), (x, ty - 1, 1.0), 300 if name == "kitchen" else 700,
                   2.0, warm)
    area_light("crew_wash", coll, (0, -7, 7.0), (0, -5, 0), 2600, 10.0, (0.85, 0.88, 1.0), size_y=6)
    area_light("crew_wash_east", coll, (20, -7, 7.0), (20, -5, 0), 2000, 10.0, (0.85, 0.88, 1.0), size_y=6)
    area_light("house_fill", coll, (6, 0, 8.6), (6, 0, 0), 5000, 44.0, (0.9, 0.92, 1.0), size_y=18)
    sc.view_settings.view_transform = "AgX"


# ---------------------------------------------------------------------------
# Putting it together
# ---------------------------------------------------------------------------
TEX = os.path.join(HERE, "textures")
TEXTURES = {}

CAMERA_PLAN = {  # name: (pedestal x, y, aim target, lens, teleprompter, operator)
    "CAM1_priya": ((-2.4, -2.6), (0.85, 4.9, 1.3), 75, True, "cam1"),
    "CAM2_desk": ((0.0, -3.6), (0.0, 5.2, 1.9), 30, True, "cam2"),
    "CAM3_sam": ((2.4, -2.6), (-0.85, 4.9, 1.3), 75, True, "cam3"),
    "CAM4_weather": ((-8.6, -2.6), (-11.0, 5.0, 2.2), 26, False, "cam4"),
    "CAM5_lounge": ((10.4, -2.8), (12.0, 5.2, 1.0), 27, False, "cam5"),
    "CAM6_guests": ((9.0, 0.6), (13.25, 5.8, 1.15), 55, False, "cam6"),
    "CAM8_kitchen": ((24.0, -2.4), (24.0, 5.6, 1.45), 30, True, "cam8"),
    "CAM10_science": ((27.9, -0.4), (25.4, 5.4, 1.2), 50, False, "cam10"),
}
VIEW_CAMERAS = {  # behind-the-scenes views: (location, target, lens)
    "cam_overview": ((6.0, -12.6, 6.0), (6.0, 3.5, 0.9), 13),
    "cam_crew": ((-2.8, 7.9, 2.2), (0.5, -4.0, 1.0), 18),
}


def build(cast_on=True):
    bc.clear_scene()
    _MATS.clear()
    TEXTURES.clear()
    town = os.path.join(HERE, "..", "blockworld-town", "previews", "weather_sunrise.jpg")
    TEXTURES.update(graphics.make_all(TEX, town))
    sc = bpy.context.scene
    sc.render.fps = 24
    root = collection("Studio")
    room = collection("Room & Lighting Grid", root)
    sets = collection("Sets", root)
    news, weather, lounge, kitchen = (collection(n, sets) for n in ("News Desk", "Weather Wall", "Lounge",
                                                                    "Kitchen & Lab"))
    kit = collection("Crew Kit", root)
    cams_c = collection("Shot Cameras", root)
    lights = collection("Lights", root)
    people_c = collection("People", root)

    build_room(room)
    build_news_set(news)
    build_weather_set(weather)
    build_lounge(lounge)
    build_kitchen(kitchen)
    build_lighting(lights)

    cams, tallies, ops = {}, {}, {}
    for name, (at, target, lens, prompter, op) in CAMERA_PLAN.items():
        head, cam, tally, spot, _ = studio_camera(name, kit, cams_c, at, target, lens, prompter)
        cams[name], tallies[name], ops[op] = cam, tally, spot
    jib_cam, jib_tally, jib_op = build_jib(kit, cams_c, (5.6, -8.4), (2.2, -4.0, 4.4), (0.0, 4.8, 1.2), 22)
    cams["CAM7_jib"], tallies["CAM7_jib"], ops["jib"] = jib_cam, jib_tally, jib_op
    for name, (loc, target, lens) in VIEW_CAMERAS.items():
        cd = bpy.data.cameras.new(name)
        cd.lens = lens
        ob = bpy.data.objects.new(name, cd)
        cams_c.objects.link(ob)
        ob.location = loc
        ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        cams[name] = ob
    boom_spot = (16.9, 2.0, -2.37)          # off to the side, out of CAM 5 and CAM 6
    build_boom(kit, (16.55, 2.32, 2.25), (13.5, 5.3, 2.55))
    build_monitor(kit, "floor_monitor_desk", (-3.6, 1.4), 0.6)
    build_monitor(kit, "floor_monitor_lounge", (7.2, 1.2), -0.5)
    build_monitor(kit, "floor_monitor_weather", (-6.4, 3.0), 0.9, "weather_map", 0.8)
    build_monitor(kit, "floor_monitor_kitchen", (20.0, 1.0), 0.5)
    cams["CAM9_overhead"], tallies["CAM9_overhead"] = build_overhead(kit, cams_c, (23.1, 5.0), 2.45, 16)
    build_cables(kit, [c[0] for c in CAMERA_PLAN.values()] + [(5.6, -8.4)], STUDIO["y"][0])
    sc.camera = cams["CAM2_desk"]

    rigs = {}
    if cast_on:
        place = {}
        for who, (x, y, yaw) in DESK_SEATS.items():
            place[who] = ((x, y, RISER), yaw)
        place["wes"] = ((WEATHER_SPOT[0], WEATHER_SPOT[1], 0), WEATHER_SPOT[2])
        for who, (x, y, yaw) in LOUNGE_SEATS.items():
            place[who] = ((x, y, 0.0), yaw)
        for op, (x, y, yaw) in ops.items():
            place[op] = ((x, y, 0), yaw)
        place["boom"] = ((boom_spot[0], boom_spot[1], 0), boom_spot[2])
        place["floor"] = ((-4.4, 0.4, 0), 2.32)          # beside the desk cameras, facing the anchors
        for who, (x, y, yaw) in KITCHEN_SPOTS.items():
            place[who] = ((x, y, TILE), yaw)
        for who, (loc, yaw) in place.items():
            rig, _ = bc.build_character(PEOPLE[who], loc, people_c)
            rig.rotation_euler.z = yaw
            rigs[who] = rig
    return cams, tallies, rigs


# ---------------------------------------------------------------------------
# The rundown: lines, body language, camera cuts, tally lights
# ---------------------------------------------------------------------------
OPENING = 72        # frames on the jib before the first line
GAP = 10            # frames between lines
RUNDOWN = [  # (camera, speaker, line, expression)
    ("CAM2_desk", "sam", "Good morning, and welcome to Blockworld Breakfast!", "happy"),
    ("CAM1_priya", "priya", "Coming up, a very special guest from the zoo. But first, is snow on the way? "
                            "Over to Wes!", "happy"),
    ("CAM4_weather", "wes", "Morning both! Lots of sunshine in the west, but rain moves in from the coast "
                            "by lunchtime.", "happy"),
    ("CAM5_lounge", "lou", "Thanks Wes. Joining me on the sofa are our zoo keeper and our chef. Welcome!",
     "happy"),
    ("CAM6_guests", "zookeeper", "Thanks Lou! Our baby giraffe took her very first steps this week.", "love"),
    ("CAM6_guests", "chef", "And I have baked her a carrot cake!", "laugh"),
    ("CAM8_kitchen", "kai", "Over in the kitchen, I'm making fluffy pancakes for everyone!", "happy"),
    ("CAM10_science", "ada", "And after breakfast, some kitchen science. Watch this volcano fizz!", "surprised"),
]
CLOSING = ("cam_overview", 96)
TALK = {"wes": ("present", "idle"), "kai": ("stir", "stir"), "ada": ("pour", "idle")}          # (talking, listening); seated people default below
SEATED = ("sit_talk", "sit_listen")


def line_frames(text, fps=24):
    cues = lipsync.text_cues(text, fps)
    return max(2, round(cues[-1][0] * fps) + 2)


def direct(cams, tallies, rigs):
    """Time the rundown, pose everyone, add lip sync, camera-cut markers and
    tally lights. Returns [(start, end, camera, speaker, line)]."""
    sc = bpy.context.scene
    f = OPENING
    shots = []
    for cam, who, text, expr in RUNDOWN:
        n = line_frames(text)
        shots.append((f, f + n, cam, who, text, expr))
        f += n + GAP
    end = f + CLOSING[1]
    sc.frame_start, sc.frame_end = 1, end

    # body language: talk during own lines, listen otherwise
    if rigs:
        for who, rig in rigs.items():
            talking, listening = TALK.get(who, SEATED)
            mine = [(s, e) for s, e, _, w, _, _ in shots if w == who]
            if who in ("sam", "priya", "lou", "zookeeper", "chef", "wes", "kai", "ada"):
                steps, t = [], 1
                for s, e in mine:
                    if s > t:
                        steps.append((listening, s - t))
                    steps.append((talking, e - s + 6))
                    t = e + 6
                steps.append((listening, end - t + 24))
                mo.perform(rig, steps, start=1)
            elif who == "floor":
                mo.perform(rig, [("cue", 48), ("idle", end)], start=OPENING - 44)
            elif who == "boom":
                mo.perform(rig, [("hold_boom", end + 24)], start=1)
            else:
                mo.perform(rig, [("operate_camera", end + 24)], start=1)
        for s, e, cam, who, text, expr in shots:
            lipsync.say(rigs[who], text, s, expression=expr)

    # camera cuts (markers bound to cameras) and tally lights
    for m in list(sc.timeline_markers):
        sc.timeline_markers.remove(m)
    cuts = [(1, "CAM7_jib")]
    for s, e, cam, *_ in shots:
        cuts.append((s - 4 if s > OPENING else s, cam))
    cuts.append((shots[-1][1] + GAP, CLOSING[0]))
    merged = []
    for frame, cam in cuts:
        if merged and merged[-1][1] == cam:
            continue
        merged.append((frame, cam))
    for frame, cam in merged:
        mk = sc.timeline_markers.new(cam, frame=int(frame))
        mk.camera = cams[cam]
    boom = bpy.data.objects.get("boom_mic")
    if boom is not None:
        up, down = boom_rotation(BOOM_UP), boom_rotation(Vector(boom["mic_direction"]))
        boom.rotation_euler = up
        boom.keyframe_insert("rotation_euler", frame=1)
        for i, (fr, cam) in enumerate(merged):
            if cam != "CAM6_guests":
                continue
            out = merged[i + 1][0] if i + 1 < len(merged) else end
            for f, r in ((fr - 14, up), (fr, down), (out, down), (out + 14, up)):
                boom.rotation_euler = r
                boom.keyframe_insert("rotation_euler", frame=f)
    for name, tally in tallies.items():
        strength = tally.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
        on_ranges = [(fr, merged[i + 1][0] if i + 1 < len(merged) else end + 1)
                     for i, (fr, cam) in enumerate(merged) if cam == name]
        keys = {1: 0.0}
        for a, b in on_ranges:
            keys[a], keys[b] = 25.0, 0.0
        for fr, v in sorted(keys.items()):
            strength.default_value = v
            strength.keyframe_insert("default_value", frame=fr)
        if tally.node_tree.animation_data and tally.node_tree.animation_data.action:
            for fc in _fcurves(tally.node_tree):
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT"
    return [(s, e, cam, who, text) for s, e, cam, who, text, _ in shots], merged


def _fcurves(idb):
    ad = idb.animation_data
    act = ad.action
    if hasattr(act, "fcurves") and len(getattr(act, "fcurves", [])):
        return list(act.fcurves)
    from bpy_extras import anim_utils
    slot = ad.action_slot or act.slots[0]
    return list(anim_utils.action_get_channelbag_for_slot(act, slot).fcurves)


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------
SHEET = [  # (camera, label, frame: a line index or a frame number)
    ("cam_overview", "Studio overview", 30),
    ("cam_crew", "The crew, from the desk", 30),
    ("CAM7_jib", "CAM 7 jib", 40),
    ("CAM2_desk", "CAM 2 news desk", ("line", 0)),
    ("CAM1_priya", "CAM 1 Priya", ("line", 1)),
    ("CAM3_sam", "CAM 3 Sam", ("line", 0)),
    ("CAM4_weather", "CAM 4 weather wall", ("line", 2)),
    ("CAM5_lounge", "CAM 5 lounge", ("line", 3)),
    ("CAM6_guests", "CAM 6 guests", ("line", 4)),
    ("CAM8_kitchen", "CAM 8 kitchen", ("line", 6)),
    ("CAM10_science", "CAM 10 science", ("line", 7)),
    ("CAM9_overhead", "CAM 9 overhead", ("line", 6)),
]
SHEET_COLS = 4


def with_markers_off(fn):
    """Run fn() with the camera-cut markers unbound (they would switch the
    scene camera during a still render), then rebind them."""
    sc = bpy.context.scene
    saved = [(m, m.camera) for m in sc.timeline_markers]
    for m, _ in saved:
        m.camera = None
    try:
        return fn()
    finally:
        for m, c in saved:
            m.camera = c


def render_sheet(cams, lines, out_dir, size=(960, 540)):
    from PIL import Image, ImageDraw, ImageFont
    os.makedirs(os.path.join(out_dir, "shots"), exist_ok=True)
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.image_settings.file_format = "JPEG"
    paths = []

    def go():
        for cam, label, frame in SHEET:
            if isinstance(frame, tuple):
                s, e = lines[frame[1]][:2]
                frame = int(s + (e - s) * 0.45)
            sc.frame_set(frame)
            sc.camera = cams[cam]
            path = os.path.join(out_dir, "shots", f"{cam}.jpg")
            sc.render.filepath = path
            bpy.ops.render.render(write_still=True)
            paths.append((path, label))

    with_markers_off(go)
    ims = [(Image.open(p).convert("RGB"), label) for p, label in paths]
    w, h = ims[0][0].size
    cols = SHEET_COLS
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (w * cols, h * rows))
    d = ImageDraw.Draw(sheet)
    f = ImageFont.truetype(bc.FONT_PATH, 30)
    for i, (im, label) in enumerate(ims):
        x, y = (i % cols) * w, (i // cols) * h
        sheet.paste(im, (x, y))
        tw = d.textlength(label, font=f)
        d.rounded_rectangle((x + 14, y + 14, x + 42 + tw, y + 62), 20, fill=(30, 33, 40))
        d.text((x + 28, y + 19), label, fill=(255, 255, 255), font=f)
    out = os.path.join(out_dir, "studio_sheet.jpg")
    sheet.resize((w * cols // 2, h * rows // 2)).save(out, quality=88)
    return out


NAMES = {"sam": ("SAM", "NEWS"), "priya": ("PRIYA", "NEWS"), "wes": ("WES", "WEATHER"),
         "lou": ("LOU", "BLOCKWORLD BREAKFAST"), "zookeeper": ("ZARA", "ZOO KEEPER"),
         "chef": ("CHEF ANDRE", "BLOCKWORLD BAKERY"), "kai": ("KAI", "COOKERY"),
         "ada": ("DR ADA", "SCIENCE")}


def lower_third(path, who, frame, start):
    """Draw the show's name strap and clock over a rendered frame."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.open(path).convert("RGB")
    d = ImageDraw.Draw(im)
    W, H = im.size
    k = H / 540
    f_big, f_small = ImageFont.truetype(bc.FONT_PATH, int(30 * k)), ImageFont.truetype(bc.FONT_PATH, int(18 * k))
    d.rounded_rectangle((int(24 * k), int(20 * k), int(150 * k), int(56 * k)), int(10 * k), fill=(226, 50, 50))
    d.text((int(40 * k), int(26 * k)), "LIVE", font=f_small, fill=(255, 255, 255))
    d.text((int(92 * k), int(26 * k)), "06:3" + str(min(9, frame // 240)), font=f_small, fill=(255, 255, 255))
    if who and frame - start < 96:
        name, role = NAMES.get(who, (who.upper(), ""))
        y = H - int(118 * k)
        d.rectangle((0, y, int(420 * k), y + int(44 * k)), fill=(255, 255, 255))
        d.rectangle((0, y + int(44 * k), int(420 * k), y + int(74 * k)), fill=(22, 30, 64))
        d.text((int(24 * k), y + int(5 * k)), name, font=f_big, fill=(22, 30, 64))
        d.text((int(24 * k), y + int(49 * k)), role, font=f_small, fill=(255, 205, 60))
    im.save(path)


def render_show(lines, out_dir, size=(960, 540), step=1):
    os.makedirs(out_dir, exist_ok=True)
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.image_settings.file_format = "PNG"
    sc.render.use_persistent_data = True          # keep the scene loaded between frames
    for f in range(sc.frame_start, sc.frame_end + 1, step):
        sc.frame_set(f)
        path = os.path.join(out_dir, f"frame_{f:04d}.png")
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        now = [(s, who) for s, e, cam, who, text in lines if s - 4 <= f <= e + 6]
        lower_third(path, now[0][1] if now else None, f, now[0][0] if now else 0)
    if shutil.which("ffmpeg"):
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(24 // step), "-pattern_type",
                        "glob", "-i", os.path.join(out_dir, "frame_*.png"), "-pix_fmt", "yuv420p",
                        os.path.join(out_dir, "show.mp4")], check=True)


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--save", help="write the studio .blend here")
    p.add_argument("--render", help="render studio_sheet.jpg into this folder")
    p.add_argument("--show", help="render the rundown into this folder (frames + show.mp4)")
    p.add_argument("--step", type=int, default=1, help="with --show: render every Nth frame")
    p.add_argument("--size", default="960x540", help="with --show: frame size, e.g. 640x360")
    p.add_argument("--engine", default="EEVEE", choices=["EEVEE", "CYCLES"])
    p.add_argument("--samples", type=int, default=32)
    p.add_argument("--no-cast", action="store_true", help="leave the people out")
    return p.parse_args(argv)


def main():
    args = parse_args()
    cams, tallies, rigs = build(not args.no_cast)
    lines, cuts = direct(cams, tallies, rigs)
    bc.set_engine(args.engine, args.samples)
    if args.render:
        render_sheet(cams, lines, args.render)
    if args.show:
        size = tuple(int(v) for v in args.size.lower().split("x"))
        render_show(lines, args.show, size, step=args.step)
    if args.save:
        bpy.context.scene.frame_set(1)
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.save))


if __name__ == "__main__":
    main()
