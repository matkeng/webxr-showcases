"""
Weather and seasons for the blockworld town.

    import weather
    weather.apply("stormy")          # or any name in PRESETS
    weather.set_camera(cam)          # after switching cameras: snow and rain follow the camera

Presets: sunny, spring, sunrise, hot_dusty, raining, stormy, winter,
winter_christmas, heavy_snow.

Each preset sets:
  * sky colours, sun height / colour / softness, and drifting voxel clouds,
  * surfaces, through one shared shader group ("weather_surface") inserted
    into every town material: snow on everything that faces up, wet and
    shiny roads with puddles, dust, dry or lush grass, spring blossom,
    frosted trees, frozen ponds,
  * haze / fog (the Mist pass, mixed in the compositor),
  * falling snow, rain or dust: one geometry-nodes object that fills a box in
    front of the active camera and loops forever, so any frame and any
    camera works,
  * lighting: street lamps that really light the street, lit windows,
    lightning flashes for storms,
  * extras: Christmas lights traced along the roof lines, a town Christmas
    tree, snowmen, spring flowers.

Everything weather adds lives in the "Weather" collection, and apply() first
undoes the previous preset, so presets can be switched back and forth.

Inside Blender: the town .blend contains this script as a text block. Run it
once (Scripting tab > weather.py > Run Script) and a "Weather" tab appears
in the 3D view's sidebar (N), with one button per preset.
"""

import math
import random

import bpy
import bmesh
from mathutils import Matrix, Vector

# ---------------------------------------------------------------------------
# Presets
# ---------------------------------------------------------------------------
# sky: (horizon, middle, zenith) colours, strength
# sun: elevation and azimuth (degrees, azimuth 0 = from the south), colour,
#      strength, softness (angle in degrees)
# fog: colour, density 0..1, start and depth (metres)
# surface: snow, wet, dust, dry, lush, blossom, frost, freeze (0..1)
# precip: None | ("snow" | "rain" | "dust", count, size)
# clouds: count, colour, height
BASE = dict(
    sky=("#B9CFE0", "#7FA6CB", "#4F7FAF"), sky_strength=1.0,
    sun_el=40, sun_az=35, sun_col="#FFF2E0", sun=3.2, sun_soft=2,
    fog="#C7D6E4", fog_density=0.35, fog_start=60, fog_depth=700,
    snow=0.0, wet=0.0, dust=0.0, dry=0.0, lush=0.0, blossom=0.0, frost=0.0, freeze=0.0,
    precip=None, wind=(0.0, 0.0), clouds=(14, "#FFFFFF", 105),
    lamps=0.0, windows=0.0, lightning=False, christmas=False, snowmen=0, flowers=0,
    exposure=0.0,
)
PRESETS = {
    "sunny": dict(sun=3.6, sky=("#C4DCEC", "#7DB0DE", "#3F79B8"), lush=0.3, clouds=(16, "#FFFFFF", 105)),
    "spring": dict(sun=3.0, sun_el=48, sky=("#D2E4EE", "#9CC2E2", "#5C92C6"), lush=1.0, blossom=0.55,
                   flowers=2600, fog="#DCE8EF", fog_density=0.45, clouds=(26, "#FFFFFF", 100)),
    "sunrise": dict(sun_el=5, sun_az=100, sun_col="#FFB070", sun=3.4, sun_soft=3,
                    sky=("#FFB27A", "#F08A8A", "#3B4F8C"), sky_strength=0.75,
                    fog="#F2B49A", fog_density=0.55, fog_start=30, fog_depth=420,
                    lamps=1.0, windows=0.35, clouds=(18, "#F4A68C", 110), exposure=0.15),
    "hot_dusty": dict(sun_el=62, sun_col="#FFE2B0", sun=4.4, sky=("#E8D7AE", "#D8C69C", "#9FB2C0"),
                      fog="#D8BE8A", fog_density=0.62, fog_start=15, fog_depth=320,
                      dust=0.55, dry=1.0, precip=("dust", 6000, 0.06), wind=(2.5, 0.6),
                      clouds=(0, "#FFFFFF", 110)),
    "raining": dict(sun_el=55, sun=0.9, sun_soft=35, sun_col="#DDE4EA",
                    sky=("#9EA7AF", "#8A939C", "#6D7781"), sky_strength=0.8,
                    fog="#9AA4AD", fog_density=0.6, fog_start=10, fog_depth=260,
                    wet=1.0, lush=0.6, precip=("rain", 45000, 0.6), wind=(0.6, 0.0),
                    clouds=(70, "#8E969E", 70), windows=0.25),
    "stormy": dict(sun_el=50, sun=0.45, sun_soft=40, sun_col="#C8D0E0",
                   sky=("#5D6670", "#454D57", "#2B323A"), sky_strength=0.6,
                   fog="#59626C", fog_density=0.7, fog_start=8, fog_depth=200,
                   wet=1.0, lush=0.6, precip=("rain", 80000, 0.8), wind=(4.5, 1.0),
                   clouds=(90, "#4A525B", 60), lightning=True, lamps=1.0, windows=0.5),
    "winter": dict(sun_el=16, sun_az=20, sun=2.4, sun_col="#E8EEFF", sun_soft=6,
                   sky=("#D8E2EA", "#AFC3D6", "#7D97B4"), fog="#D5DEE7", fog_density=0.55,
                   fog_start=30, fog_depth=380, snow=0.55, frost=0.7, freeze=1.0, dry=0.4,
                   precip=("snow", 14000, 0.07), wind=(0.4, 0.1), clouds=(30, "#E4E9EE", 95),
                   snowmen=2),
    "winter_christmas": dict(sun_el=2, sun_az=-60, sun=0.55, sun_col="#9DB2FF", sun_soft=10,
                             sky=("#6F7FA8", "#3A4A7A", "#141C3A"), sky_strength=0.55,
                             fog="#55658F", fog_density=0.45, fog_start=40, fog_depth=420,
                             snow=0.9, frost=1.0, freeze=1.0, precip=("snow", 16000, 0.07),
                             wind=(0.3, 0.0), clouds=(0, "#FFFFFF", 110), lamps=1.0, windows=0.75,
                             christmas=True, snowmen=3, exposure=0.6),
    "heavy_snow": dict(sun_el=45, sun=1.2, sun_soft=45, sun_col="#EEF2F8",
                       sky=("#E6EAEE", "#D3D9E0", "#B9C2CC"), sky_strength=1.1,
                       fog="#E2E7EC", fog_density=0.85, fog_start=4, fog_depth=150,
                       snow=1.0, frost=1.0, freeze=1.0, precip=("snow", 70000, 0.1), wind=(1.2, 0.4),
                       clouds=(0, "#FFFFFF", 110), snowmen=3, lamps=0.6, windows=0.3),
}
for _name, _p in PRESETS.items():
    PRESETS[_name] = {**BASE, **_p}

SURFACE_KEYS = ("snow", "wet", "dust", "dry", "lush", "blossom", "frost", "freeze")
TOWN_BOUNDS = (-220, 290, -220, 140)


def rgba(h):
    h = h.lstrip("#")

    def lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (*[lin(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4)], 1.0)


def weather_collection():
    sc = bpy.context.scene
    coll = bpy.data.collections.get("Weather")
    if coll is None:
        coll = bpy.data.collections.new("Weather")
        sc.collection.children.link(coll)
    return coll


def emit_mat(name, hex_, strength):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = rgba(hex_)
    b.inputs["Emission Color"].default_value = rgba(hex_)
    b.inputs["Emission Strength"].default_value = strength
    b.inputs["Roughness"].default_value = 0.6
    m.diffuse_color = rgba(hex_)
    return m


def plain_mat(name, hex_, rough=0.8):
    return emit_mat(name, hex_, 0.0) if name not in bpy.data.materials else bpy.data.materials[name]


# ---------------------------------------------------------------------------
# Surfaces: one shared node group inside every town material
# ---------------------------------------------------------------------------
def _surface_group():
    """Shader group: (Color, Roughness, Foliage, Grass, Water) ->
    (Color, Roughness). Its weather values are Value nodes named after
    SURFACE_KEYS, shared by every material."""
    ng = bpy.data.node_groups.get("weather_surface")
    if ng:
        return ng
    ng = bpy.data.node_groups.new("weather_surface", "ShaderNodeTree")
    iface = ng.interface
    iface.new_socket("Color", in_out="INPUT", socket_type="NodeSocketColor")
    iface.new_socket("Roughness", in_out="INPUT", socket_type="NodeSocketFloat")
    for n in ("Foliage", "Grass", "Water"):
        iface.new_socket(n, in_out="INPUT", socket_type="NodeSocketFloat")
    iface.new_socket("Color", in_out="OUTPUT", socket_type="NodeSocketColor")
    iface.new_socket("Roughness", in_out="OUTPUT", socket_type="NodeSocketFloat")
    N, L = ng.nodes, ng.links
    gin, gout = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    val = {}
    for k in SURFACE_KEYS:
        v = N.new("ShaderNodeValue")
        v.name = v.label = k
        v.outputs[0].default_value = 0.0
        val[k] = v.outputs[0]

    def math(op, a, b=None, clamp=False):
        m = N.new("ShaderNodeMath")
        m.operation = op
        m.use_clamp = clamp
        for i, x in enumerate((a, b)):
            if x is None:
                continue
            if isinstance(x, (int, float)):
                m.inputs[i].default_value = x
            else:
                L.new(x, m.inputs[i])
        return m.outputs[0]

    def mix(fac, a, b):
        m = N.new("ShaderNodeMix")
        m.data_type = "RGBA"
        for sock, x in ((m.inputs[0], fac), (m.inputs[6], a), (m.inputs[7], b)):
            if isinstance(x, tuple):
                sock.default_value = x
            elif isinstance(x, (int, float)):
                sock.default_value = x
            else:
                L.new(x, sock)
        return m.outputs[2]

    def noise(scale, texel):
        geo = N.new("ShaderNodeNewGeometry")
        snap = N.new("ShaderNodeVectorMath")
        snap.operation = "SNAP"
        snap.inputs[1].default_value = (texel, texel, texel)
        add = N.new("ShaderNodeVectorMath")
        add.operation = "ADD"
        add.inputs[1].default_value = (0.0013, 0.0017, 0.0011)
        L.new(geo.outputs["Position"], add.inputs[0])
        L.new(add.outputs[0], snap.inputs[0])
        tex = N.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = scale
        tex.inputs["Detail"].default_value = 1.0
        L.new(snap.outputs[0], tex.inputs["Vector"])
        return tex.outputs["Fac"]

    geo = N.new("ShaderNodeNewGeometry")
    nz = N.new("ShaderNodeSeparateXYZ")
    L.new(geo.outputs["Normal"], nz.inputs[0])
    up = math("MULTIPLY", math("SUBTRACT", nz.outputs["Z"], 0.55), 3.4, clamp=True)   # 1 on tops
    pz = N.new("ShaderNodeSeparateXYZ")
    L.new(geo.outputs["Position"], pz.inputs[0])
    tall = math("GREATER_THAN", pz.outputs["Z"], 2.2)                                 # trees, not hedges

    col, rough = gin.outputs[0], gin.outputs[1]
    fol, grass, water = gin.outputs[2], gin.outputs[3], gin.outputs[4]
    n_small, n_big = noise(0.9, 0.25), noise(0.08, 1.5)

    # grass: lush (fresh green) and dry (straw)
    col = mix(math("MULTIPLY", grass, val["lush"]), col, (0.11, 0.42, 0.06, 1))
    col = mix(math("MULTIPLY", math("MULTIPLY", grass, val["dry"]), 0.85), col, rgba("#B39B5C"))
    # foliage: lush, blossom (whole trees pink / white), frost (pale)
    col = mix(math("MULTIPLY", math("MULTIPLY", fol, val["lush"]), 0.5), col, (0.09, 0.35, 0.05, 1))
    bloom = math("MULTIPLY", math("GREATER_THAN", n_big, math("SUBTRACT", 1.0, math("MULTIPLY", val["blossom"], 0.9))),
                 math("MULTIPLY", fol, tall))
    petals = mix(math("GREATER_THAN", n_small, 0.5), rgba("#F2A7C6"), rgba("#FBE3EE"))
    col = mix(bloom, col, petals)
    col = mix(math("MULTIPLY", math("MULTIPLY", fol, val["frost"]), 0.25), col, rgba("#B9CCD4"))
    # dust settles on tops
    dust = math("MULTIPLY", math("MULTIPLY", up, val["dust"]),
                math("GREATER_THAN", math("MULTIPLY", n_small, 1.3), math("SUBTRACT", 1.0, val["dust"])))
    col = mix(math("MULTIPLY", dust, 0.8), col, rgba("#CDB688"))
    # wet: darker, shiny, puddles on flat ground
    wet = val["wet"]
    col = mix(math("MULTIPLY", wet, 0.42), col, (0.0, 0.0, 0.0, 1))
    puddle = math("MULTIPLY", math("MULTIPLY", up, wet), math("GREATER_THAN", n_big, 0.52))
    rough = math("ADD", math("MULTIPLY", rough, math("SUBTRACT", 1.0, math("MULTIPLY", wet, 0.6))), 0.0)
    rough = math("MULTIPLY", rough, math("SUBTRACT", 1.0, math("MULTIPLY", puddle, 0.95)))
    col = mix(math("MULTIPLY", puddle, 0.5), col, (0.02, 0.025, 0.03, 1))
    # frozen water
    ice = math("MULTIPLY", water, val["freeze"])
    col = mix(ice, col, rgba("#CFE3EE"))
    rough = math("ADD", math("MULTIPLY", rough, math("SUBTRACT", 1.0, ice)), math("MULTIPLY", ice, 0.25))
    # snow: covers tops (patchy when light), dusts the sides of trees
    snow = val["snow"]
    covered = math("GREATER_THAN", math("ADD", math("MULTIPLY", snow, 1.25), -0.25), n_small)
    side = math("MULTIPLY", math("MULTIPLY", fol, snow), math("GREATER_THAN", n_small, 0.62))
    mask = math("MAXIMUM", math("MULTIPLY", up, covered), side)
    flakes = mix(math("GREATER_THAN", n_small, 0.55), rgba("#F3F6FA"), rgba("#E3EAF2"))
    col = mix(mask, col, flakes)
    rough = math("ADD", math("MULTIPLY", rough, math("SUBTRACT", 1.0, mask)), math("MULTIPLY", mask, 0.75))
    L.new(col, gout.inputs[0])
    L.new(rough, gout.inputs[1])
    return ng


SKIP = ("town_lamp", "town_glass", "town_glass_dark", "town_line_y", "town_line_w")


def install_surfaces():
    """Put the weather group in every town material (once)."""
    ng = _surface_group()
    for m in bpy.data.materials:
        if not m.name.startswith("town_") or not m.use_nodes or m.name in SKIP:
            continue
        nt = m.node_tree
        if "weather" in nt.nodes:
            continue
        bsdf = nt.nodes.get("Principled BSDF")
        if bsdf is None:
            continue
        g = nt.nodes.new("ShaderNodeGroup")
        g.node_tree = ng
        g.name = g.label = "weather"
        ci, ri = bsdf.inputs["Base Color"], bsdf.inputs["Roughness"]
        if ci.is_linked:
            nt.links.new(ci.links[0].from_socket, g.inputs["Color"])
        else:
            g.inputs["Color"].default_value = ci.default_value
        g.inputs["Roughness"].default_value = ri.default_value
        name = m.name
        g.inputs["Foliage"].default_value = 1.0 if ("leaves" in name or "hedge" in name) else 0.0
        g.inputs["Grass"].default_value = 1.0 if name == "town_grass" else 0.0
        g.inputs["Water"].default_value = 1.0 if name == "town_water" else 0.0
        nt.links.new(g.outputs["Color"], ci)
        nt.links.new(g.outputs["Roughness"], ri)
    _install_windows()


def _install_windows():
    """Window glass gets a warm glow on a random ~share of windows."""
    for name in ("town_glass", "town_glass_dark"):
        m = bpy.data.materials.get(name)
        if not m or "window_glow" in m.node_tree.nodes:
            continue
        nt = m.node_tree
        bsdf = nt.nodes["Principled BSDF"]
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        snap = nt.nodes.new("ShaderNodeVectorMath")
        snap.operation = "SNAP"
        snap.inputs[1].default_value = (1.7, 1.7, 2.2)
        nt.links.new(geo.outputs["Position"], snap.inputs[0])
        white = nt.nodes.new("ShaderNodeTexWhiteNoise")
        white.noise_dimensions = "3D"
        nt.links.new(snap.outputs[0], white.inputs["Vector"])
        share = nt.nodes.new("ShaderNodeValue")
        share.name = share.label = "window_glow"
        share.outputs[0].default_value = 0.0
        lit = nt.nodes.new("ShaderNodeMath")
        lit.operation = "LESS_THAN"
        nt.links.new(white.outputs["Value"], lit.inputs[0])
        nt.links.new(share.outputs[0], lit.inputs[1])
        strength = nt.nodes.new("ShaderNodeMath")
        strength.operation = "MULTIPLY"
        strength.inputs[1].default_value = 4.0
        nt.links.new(lit.outputs[0], strength.inputs[0])
        bsdf.inputs["Emission Color"].default_value = rgba("#FFC46E")
        nt.links.new(strength.outputs[0], bsdf.inputs["Emission Strength"])


def set_surfaces(p):
    ng = _surface_group()
    for k in SURFACE_KEYS:
        ng.nodes[k].outputs[0].default_value = p[k]
    for name in ("town_glass", "town_glass_dark"):
        m = bpy.data.materials.get(name)
        if m and "window_glow" in m.node_tree.nodes:
            m.node_tree.nodes["window_glow"].outputs[0].default_value = p["windows"]


# ---------------------------------------------------------------------------
# Sky, sun, fog
# ---------------------------------------------------------------------------
def set_sky(p):
    sc = bpy.context.scene
    world = sc.world
    nt = world.node_tree
    ramp = next(n for n in nt.nodes if n.type == "VALTORGB")
    els = ramp.color_ramp.elements
    while len(els) > 2:
        els.remove(els[-1])
    els[0].position, els[0].color = 0.0, rgba(p["sky"][0])
    els[1].position, els[1].color = 0.45, rgba(p["sky"][2])
    mid = els.new(0.12)
    mid.color = rgba(p["sky"][1])
    nt.nodes["Background"].inputs["Strength"].default_value = p["sky_strength"]

    sun = bpy.data.objects.get("sun")
    if sun:
        el, az = math.radians(p["sun_el"]), math.radians(p["sun_az"])
        sun.rotation_euler = (math.pi / 2 - el, 0.0, az)
        sun.data.energy = p["sun"]
        sun.data.color = rgba(p["sun_col"])[:3]
        sun.data.angle = math.radians(p["sun_soft"])
    sc.view_settings.exposure = p["exposure"]


def set_fog(p):
    sc = bpy.context.scene
    ms = sc.world.mist_settings
    ms.start, ms.depth, ms.falloff = p["fog_start"], p["fog_depth"], "QUADRATIC"
    for vl in sc.view_layers:
        vl.use_pass_mist = True
    if hasattr(sc.render, "compositor_device"):
        sc.render.compositor_device = "CPU"
    ng = bpy.data.node_groups.get("weather_fog")
    if ng is None:
        ng = bpy.data.node_groups.new("weather_fog", "CompositorNodeTree")
        ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        rl = ng.nodes.new("CompositorNodeRLayers")
        out = ng.nodes.new("NodeGroupOutput")
        dens = ng.nodes.new("ShaderNodeMath")
        dens.name, dens.operation = "density", "MULTIPLY"
        mix = ng.nodes.new("ShaderNodeMix")
        mix.name, mix.data_type = "fog", "RGBA"
        ng.links.new(rl.outputs["Mist"], dens.inputs[0])
        ng.links.new(dens.outputs[0], mix.inputs[0])
        ng.links.new(rl.outputs["Image"], mix.inputs[6])
        ng.links.new(mix.outputs[2], out.inputs[0])
    if hasattr(sc, "compositing_node_group"):
        sc.compositing_node_group = ng
    else:                                   # Blender 4.x
        sc.use_nodes = True
        tree = sc.node_tree
        if "weather_fog" not in tree.nodes:
            tree.nodes.clear()
            rl = tree.nodes.new("CompositorNodeRLayers")
            grp = tree.nodes.new("CompositorNodeGroup")
            grp.name, grp.node_tree = "weather_fog", ng
            comp = tree.nodes.new("CompositorNodeComposite")
            tree.links.new(grp.outputs[0], comp.inputs[0])
    ng.nodes["density"].inputs[1].default_value = p["fog_density"]
    ng.nodes["fog"].inputs[7].default_value = rgba(p["fog"])


# ---------------------------------------------------------------------------
# Small mesh helper
# ---------------------------------------------------------------------------
class Boxes:
    """Collect boxes (with materials) into one mesh object.  Plain vertex /
    face lists: bmesh.ops.create_cube slows down as the mesh grows."""

    CORNERS = [Vector((x, y, z)) for x in (-0.5, 0.5) for y in (-0.5, 0.5) for z in (-0.5, 0.5)]
    QUADS = ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))

    def __init__(self):
        self.verts, self.faces, self.face_mat, self.mats = [], [], [], []

    def box_matrix(self, mat, m):
        if mat not in self.mats:
            self.mats.append(mat)
        idx, base = self.mats.index(mat), len(self.verts)
        self.verts.extend(m @ c for c in self.CORNERS)
        self.faces.extend(tuple(base + i for i in q) for q in self.QUADS)
        self.face_mat.extend([idx] * 6)

    def box(self, mat, center, size, rot_z=0.0):
        self.box_matrix(mat, Matrix.Translation(center) @ Matrix.Rotation(rot_z, 4, "Z")
                        @ Matrix.Diagonal((*size, 1.0)))

    def build(self, name, coll):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([tuple(v) for v in self.verts], [], self.faces)
        mesh.polygons.foreach_set("material_index", self.face_mat)
        mesh.update()
        for m in self.mats:
            mesh.materials.append(m)
        ob = bpy.data.objects.new(name, mesh)
        coll.objects.link(ob)
        return ob


# ---------------------------------------------------------------------------
# Clouds
# ---------------------------------------------------------------------------
def build_clouds(p, coll, rng):
    count, colour, height = p["clouds"]
    if not count:
        return
    m = plain_mat(f"weather_cloud_{colour.lstrip('#')}", colour)
    m.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = rgba(colour)
    m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 0.25
    b = Boxes()
    x0, x1, y0, y1 = TOWN_BOUNDS
    for _ in range(count):
        cx, cy = rng.uniform(x0 - 80, x1 + 80), rng.uniform(y0 - 80, y1 + 80)
        cz = height + rng.uniform(-6, 6)
        w, d = rng.uniform(18, 40), rng.uniform(12, 28)
        b.box(m, (cx, cy, cz), (w, d, 5))
        for _ in range(rng.randint(2, 4)):
            b.box(m, (cx + rng.uniform(-w / 3, w / 3), cy + rng.uniform(-d / 3, d / 3), cz + 4),
                  (w * rng.uniform(0.3, 0.6), d * rng.uniform(0.3, 0.6), 4))
    ob = b.build("clouds", coll)
    ob["cloud_height"] = height
    # drift slowly with the wind (2 m/s), looping by linear extrapolation
    ob.location = (0, 0, 0)
    ob.keyframe_insert("location", index=0, frame=1)
    ob.location.x = 2.0 / 24 * 720
    ob.keyframe_insert("location", index=0, frame=721)
    for fc in _fcurves(ob):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
    ob.visible_shadow = True


def _fcurves(ob):
    ad = ob.animation_data
    if not ad or not ad.action:
        return []
    try:
        from bpy_extras import anim_utils
        slot = ad.action_slot or ad.action.slots[0]
        return anim_utils.action_get_channelbag_for_slot(ad.action, slot).fcurves
    except (ImportError, AttributeError):
        return ad.action.fcurves


# ---------------------------------------------------------------------------
# Falling snow / rain / dust: geometry nodes, wrapped in a box that follows
# the camera, so it loops forever and works from any camera.
# ---------------------------------------------------------------------------
def _precip_tree(kind, count, size, wind, cam):
    ng = bpy.data.node_groups.new(f"weather_{kind}", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links
    out = N.new("NodeGroupOutput")
    box = Vector((90, 90, 44)) if kind != "dust" else Vector((90, 90, 18))
    ahead = 36.0
    fall = {"snow": 1.1, "rain": 10.0, "dust": 0.15}[kind] / 24.0     # metres per frame
    wx, wy = wind[0] / 24.0, wind[1] / 24.0

    def vmath(op, a, b=None, scalar=None):
        m = N.new("ShaderNodeVectorMath")
        m.operation = op
        for i, x in enumerate((a, b)):
            if x is None:
                continue
            if isinstance(x, (tuple, Vector)):
                m.inputs[i].default_value = tuple(x)
            else:
                L.new(x, m.inputs[i])
        if scalar is not None:
            m.inputs[3].default_value = scalar
        return m.outputs[0]

    pts = N.new("GeometryNodePoints")
    pts.inputs["Count"].default_value = count
    rnd = N.new("FunctionNodeRandomValue")
    rnd.data_type = "FLOAT_VECTOR"
    rnd.inputs["Min"].default_value = (0, 0, 0)
    rnd.inputs["Max"].default_value = (1, 1, 1)
    rnd.inputs["Seed"].default_value = 7
    t = N.new("GeometryNodeInputSceneTime")
    drift = N.new("ShaderNodeCombineXYZ")
    for i, k in enumerate((wx, wy, -fall)):
        m = N.new("ShaderNodeMath")
        m.operation = "MULTIPLY"
        m.inputs[1].default_value = k
        L.new(t.outputs["Frame"], m.inputs[0])
        L.new(m.outputs[0], drift.inputs[i])
    # flakes sway a little
    if kind == "snow":
        sway = N.new("ShaderNodeMath")
        sway.operation = "SINE"
        mul = N.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = 0.06
        L.new(t.outputs["Frame"], mul.inputs[0])
        L.new(mul.outputs[0], sway.inputs[0])
    obj = N.new("GeometryNodeObjectInfo")
    obj.name = "camera"
    obj.inputs["Object"].default_value = cam
    rot = N.new("FunctionNodeRotateVector")
    rot.inputs["Vector"].default_value = (0, 0, -ahead)
    L.new(obj.outputs["Rotation"], rot.inputs["Rotation"])
    center = vmath("ADD", obj.outputs["Location"], rot.outputs[0])
    world = vmath("ADD", vmath("MULTIPLY", rnd.outputs["Value"], box), drift.outputs[0])
    rel = vmath("SUBTRACT", world, center)
    wrapped = vmath("SUBTRACT", vmath("FRACTION", vmath("DIVIDE", rel, box)), (0.5, 0.5, 0.5))
    pos = vmath("ADD", center, vmath("MULTIPLY", wrapped, box))
    L.new(pos, pts.inputs["Position"])
    # nothing right in front of the lens (a drop there fills the frame)
    dist = N.new("ShaderNodeVectorMath")
    dist.operation = "DISTANCE"
    L.new(pos, dist.inputs[0])
    L.new(obj.outputs["Location"], dist.inputs[1])
    near = N.new("ShaderNodeMath")
    near.operation = "GREATER_THAN"
    near.inputs[1].default_value = {"rain": 6.0, "snow": 2.5, "dust": 3.0}[kind]
    L.new(dist.outputs["Value"], near.inputs[0])

    inst = N.new("GeometryNodeInstanceOnPoints")
    cube = N.new("GeometryNodeMeshCube")
    if kind == "rain":
        cube.inputs["Size"].default_value = (0.014, 0.014, size)
        L.new(near.outputs[0], inst.inputs["Scale"])
        tilt = math.atan2(math.hypot(*wind), 10.0)
        inst.inputs["Rotation"].default_value = (tilt * (-wind[1] / max(1e-6, math.hypot(*wind))),
                                                 tilt * (wind[0] / max(1e-6, math.hypot(*wind))), 0)
    else:
        cube.inputs["Size"].default_value = (size, size, size)
        rr = N.new("FunctionNodeRandomValue")
        rr.data_type = "FLOAT_VECTOR"
        rr.inputs["Max"].default_value = (3.14, 3.14, 3.14)
        L.new(rr.outputs["Value"], inst.inputs["Rotation"])
        rs = N.new("FunctionNodeRandomValue")
        rs.data_type = "FLOAT"
        fmin, fmax = [i for i in rs.inputs if i.type == "VALUE" and i.name in ("Min", "Max")][:2]
        fmin.default_value, fmax.default_value = 0.5, 1.3
        sc_ = N.new("ShaderNodeMath")
        sc_.operation = "MULTIPLY"
        L.new(next(o for o in rs.outputs if o.type == "VALUE"), sc_.inputs[0])
        L.new(near.outputs[0], sc_.inputs[1])
        L.new(sc_.outputs[0], inst.inputs["Scale"])
    L.new(pts.outputs["Points"], inst.inputs["Points"])
    L.new(cube.outputs["Mesh"], inst.inputs["Instance"])
    setm = N.new("GeometryNodeSetMaterial")
    colour, glow = {"snow": ("#F7FAFF", 0.6), "rain": ("#C9D6E2", 0.35), "dust": ("#D9C08E", 0.1)}[kind]
    setm.inputs["Material"].default_value = emit_mat(f"weather_{kind}", colour, glow)
    L.new(inst.outputs["Instances"], setm.inputs["Geometry"])
    L.new(setm.outputs["Geometry"], out.inputs[0])
    return ng


def build_precip(p, coll, cam):
    if not p["precip"] or cam is None:
        return None
    kind, count, size = p["precip"]
    mesh = bpy.data.meshes.new(f"precip_{kind}")
    ob = bpy.data.objects.new(f"precip_{kind}", mesh)
    coll.objects.link(ob)
    mod = ob.modifiers.new("precip", "NODES")
    mod.node_group = _precip_tree(kind, count, size, p["wind"], cam)
    if kind == "rain":
        mat = bpy.data.materials[f"weather_{kind}"]
        mat.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.45
    ob.visible_shadow = False
    return ob


def set_camera(cam):
    """Point the falling snow / rain at `cam`, and hide clouds from a camera
    flying above them."""
    for ob in weather_collection().objects:
        mod = ob.modifiers.get("precip")
        if mod:
            mod.node_group.nodes["camera"].inputs["Object"].default_value = cam
        if ob.name == "clouds":
            ob.visible_camera = cam.matrix_world.translation.z < ob["cloud_height"] - 10


# ---------------------------------------------------------------------------
# Lights: street lamps, lightning
# ---------------------------------------------------------------------------
def lamp_positions():
    """Centres of every face using the town lamp material."""
    pts = {}
    lamp = bpy.data.materials.get("town_lamp")
    if not lamp:
        return []
    for ob in bpy.data.objects:
        if ob.type != "MESH" or lamp.name not in [m.name for m in ob.data.materials if m]:
            continue
        idx = [i for i, m in enumerate(ob.data.materials) if m and m.name == lamp.name]
        mw = ob.matrix_world
        for poly in ob.data.polygons:
            if poly.material_index in idx and poly.normal.z < -0.5:
                c = mw @ poly.center
                pts[(round(c.x, 0), round(c.y, 0))] = c
    return list(pts.values())


def build_lamps(p, coll):
    m = bpy.data.materials.get("town_lamp")
    if m:
        m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 3.0 + 9.0 * p["lamps"]
    if p["lamps"] <= 0:
        return
    ld = bpy.data.lights.new("weather_streetlamp", "POINT")
    ld.energy = 450 * p["lamps"]
    ld.color = (1.0, 0.78, 0.48)
    ld.shadow_soft_size = 0.25
    for i, c in enumerate(lamp_positions()):
        ob = bpy.data.objects.new(f"streetlamp_{i}", ld)
        ob.location = c - Vector((0, 0, 0.25))
        coll.objects.link(ob)


LIGHTNING_FRAMES = (52, 55, 190, 193, 196, 400, 403, 610)


def build_lightning(coll, rng, cam=None):
    """Flashes (a bright sun + a glowing bolt in the sky) on LIGHTNING_FRAMES."""
    ld = bpy.data.lights.new("weather_lightning", "SUN")
    ld.color = (0.82, 0.88, 1.0)
    ld.angle = math.radians(20)
    flash = bpy.data.objects.new("lightning_flash", ld)
    flash.rotation_euler = (math.radians(20), 0, math.radians(-30))
    coll.objects.link(flash)
    b = Boxes()
    m = emit_mat("weather_bolt", "#EAF0FF", 40.0)
    # the bolt strikes far off, a little to one side of where the camera looks
    if cam is not None:
        fwd = cam.matrix_world.to_3x3() @ Vector((0, 0, -1))
        fwd.z = 0
        fwd = fwd.normalized() if fwd.length > 1e-3 else Vector((1, 0, 0))
        side = Vector((-fwd.y, fwd.x, 0))
        at = cam.matrix_world.translation + fwd * 200 - side * 30
    else:
        at = Vector((40.0, 160.0, 0))
    x, y, z = at.x, at.y, 95.0
    face = math.atan2(-fwd.x, fwd.y) if cam is not None else 0.0
    while z > 0:
        nx, nz = x + rng.uniform(-9, 9), z - rng.uniform(8, 14)
        seg = Vector((nx - x, 0, nz - z))
        mid = Vector(((x + nx) / 2 - at.x, 0, (z + nz) / 2))
        ang = math.atan2(seg.x, seg.z)
        mesh_m = (Matrix.Translation((at.x, at.y, 0)) @ Matrix.Rotation(face, 4, "Z") @ Matrix.Translation(mid)
                  @ Matrix.Rotation(ang, 4, "Y") @ Matrix.Diagonal((1.1, 1.1, seg.length + 1.1, 1)))
        b.box_matrix(m, mesh_m)
        x, z = nx, nz
    bolt = b.build("lightning_bolt", coll)
    bolt.visible_shadow = False
    keys = {1} | {f + d for f in LIGHTNING_FRAMES for d in (0, 1)}
    for f in sorted(keys):
        on = f in LIGHTNING_FRAMES
        ld.energy = 12.0 if on else 0.0
        ld.keyframe_insert("energy", frame=f)
        bolt.hide_render = bolt.hide_viewport = not on
        bolt.keyframe_insert("hide_render", frame=f)
        bolt.keyframe_insert("hide_viewport", frame=f)
    for idb in (ld, bolt):
        for fc in _fcurves(idb):
            for kp in fc.keyframe_points:
                kp.interpolation = "CONSTANT"


# ---------------------------------------------------------------------------
# Finding open ground (for trees, snowmen, flowers)
# ---------------------------------------------------------------------------
_DG = []


def _depsgraph():
    """One evaluated depsgraph for a whole batch of ray casts (getting it
    again for every ray is very slow in a big scene)."""
    if not _DG:
        _DG.append(bpy.context.evaluated_depsgraph_get())
    return _DG[0]


def _ground_hit(x, y):
    sc = bpy.context.scene
    dg = _depsgraph()
    hit, loc, nrm, _, ob, _ = sc.ray_cast(dg, Vector((x, y, 60)), Vector((0, 0, -1)))
    return hit and ob is not None and ob.name == "ground" and loc.z > -0.05


def clear_spot(x, y, r):
    if not _ground_hit(x, y):
        return False
    for i in range(8):
        a = i * math.pi / 4
        if not _ground_hit(x + r * math.cos(a), y + r * math.sin(a)):
            return False
    return True


def find_spot(target, r, search=25, taken=()):
    """Nearest open patch of grass of radius r around target."""
    tx, ty = target
    for ring in range(0, int(search) + 1):
        for i in range(max(1, ring * 6)):
            a = 2 * math.pi * i / max(1, ring * 6)
            x, y = tx + ring * math.cos(a), ty + ring * math.sin(a)
            if all(math.hypot(x - a_, y - b_) > r + r_ for a_, b_, r_ in taken) and clear_spot(x, y, r):
                return (x, y)
    return None


# ---------------------------------------------------------------------------
# Extras: Christmas, snowmen, flowers
# ---------------------------------------------------------------------------
TREE_SPOT = (-12.0, -13.0)       # open lot on the main street (see cam_xmas)
BULB_COLOURS = ("#FF3B30", "#34C759", "#2F80FF", "#FFCC00", "#FFFFFF")


def build_christmas(coll, rng):
    sc = bpy.context.scene
    dg = _depsgraph()
    bulbs = Boxes()
    mats = [emit_mat(f"weather_bulb_{c.lstrip('#')}", c, 18.0) for c in BULB_COLOURS]
    buildings = [ob for name in ("Houses", "Shops & Civic") if name in bpy.data.collections
                 for ob in bpy.data.collections[name].objects if ob.type == "MESH" and "construction" not in ob.name]
    n = 0
    for ob in buildings:
        bb = [Vector(c) for c in ob.bound_box]
        x0, x1 = min(v.x for v in bb), max(v.x for v in bb)
        y0, y1, z1 = min(v.y for v in bb), max(v.y for v in bb), max(v.z for v in bb)
        eave = z1 * 0.4          # front yards, porches and fences are lower than this
        u = x0 + 0.25
        while u < x1 - 0.2:
            # walk back from the front edge to the first point high on the
            # building: that traces the front roof line
            v = y0 + 0.1
            while v < (y0 + y1) / 2:
                origin = ob.matrix_world @ Vector((u, v, z1 + 2))
                hit, loc, nrm, _, hob, _ = sc.ray_cast(dg, origin, Vector((0, 0, -1)))
                if hit and hob == ob and loc.z - ob.matrix_world.translation.z > eave:
                    bulbs.box(mats[n % len(mats)], loc + Vector((0, 0, 0.1)), (0.16, 0.16, 0.16))
                    n += 1
                    break
                v += 0.25
            u += 0.45
    bulbs.build("christmas_lights", coll)
    # the town Christmas tree, by the main road where the street camera sees it
    spot = find_spot(TREE_SPOT, 2.6, 5) or TREE_SPOT
    tree_ob = christmas_tree(coll, spot, rng)
    return tree_ob


def christmas_tree(coll, at, rng, h=8.5, rad=2.4):
    x, y = at
    b = Boxes()
    green = plain_mat("weather_fir", "#17482A")
    snow = plain_mat("weather_snowcap", "#F2F5F9")
    trunk = plain_mat("weather_trunk", "#5E4127")
    b.box(trunk, (x, y, 0.6), (0.7, 0.7, 1.2))
    tiers = 6
    for i in range(tiers):
        r = rad * (1 - i / tiers) + 0.35
        z = 1.2 + i * (h - 2.5) / tiers
        b.box(green, (x, y, z + 0.65), (2 * r, 2 * r, 1.3))
        b.box(snow, (x, y, z + 1.33), (2 * r - 0.5, 2 * r - 0.5, 0.08))
    bulbs = [emit_mat(f"weather_bulb_{c.lstrip('#')}", c, 18.0) for c in BULB_COLOURS]
    for i in range(tiers):
        r = rad * (1 - i / tiers) + 0.35
        z = 1.2 + i * (h - 2.5) / tiers + 0.35
        for k in range(int(6 + r * 4)):
            a = 2 * math.pi * k / int(6 + r * 4) + i
            b.box(bulbs[(k + i) % len(bulbs)], (x + (r + 0.05) * math.cos(a), y + (r + 0.05) * math.sin(a), z),
                  (0.22, 0.22, 0.22))
    star = emit_mat("weather_star", "#FFD84A", 25.0)
    top = 1.2 + h - 2.5 + 0.9
    b.box(star, (x, y, top + 0.5), (0.9, 0.25, 0.9), 0.0)
    b.box(star, (x, y, top + 0.5), (0.25, 0.9, 0.9), 0.0)
    b.box(star, (x, y, top + 0.5), (0.6, 0.6, 0.6), math.pi / 4)
    # presents
    for i, c in enumerate(("#C62828", "#1E6FD9", "#F2C230", "#2E7D32")):
        a = i * math.pi / 2 + 0.4
        s = rng.uniform(0.5, 0.8)
        px, py = x + (rad + 0.4) * math.cos(a), y + (rad + 0.4) * math.sin(a)
        b.box(plain_mat(f"weather_gift_{c.lstrip('#')}", c), (px, py, s / 2), (s, s, s), a)
        b.box(plain_mat("weather_ribbon", "#F4F4F4"), (px, py, s / 2 + 0.01), (s + 0.02, 0.12, s + 0.02), a)
    ob = b.build("christmas_tree", coll)
    ld = bpy.data.lights.new("weather_tree_glow", "POINT")
    ld.energy, ld.color, ld.shadow_soft_size = 600, (1.0, 0.75, 0.45), 2.0
    glow = bpy.data.objects.new("christmas_tree_glow", ld)
    glow.location = (x, y - math.copysign(4.5, y), 4.0)     # on the street side
    coll.objects.link(glow)
    return ob


def snowman(b, x, y, rot, rng):
    white = plain_mat("weather_snowman", "#F4F7FB")
    coal = plain_mat("weather_coal", "#1C1C1E")
    carrot = plain_mat("weather_carrot", "#F28C28")
    scarf = plain_mat(f"weather_scarf_{rng.randint(0, 2)}", rng.choice(("#C62828", "#1E6FD9", "#2E7D32")))
    hat = plain_mat("weather_hat", "#26262A")
    fx, fy = -math.sin(rot), -math.cos(rot)       # facing direction at rot (0 = -Y)

    def at(dx, dy, z):
        return (x + dx * math.cos(rot) - dy * math.sin(rot), y + dx * math.sin(rot) + dy * math.cos(rot), z)

    b.box(white, at(0, 0, 0.5), (1.0, 1.0, 1.0), rot)
    b.box(white, at(0, 0, 1.3), (0.75, 0.75, 0.65), rot)
    b.box(white, at(0, 0, 1.92), (0.55, 0.55, 0.55), rot)
    b.box(scarf, at(0, 0, 1.6), (0.8, 0.8, 0.14), rot)
    b.box(scarf, at(0.22, -0.42, 1.38), (0.16, 0.08, 0.4), rot)
    for dx in (-0.12, 0.12):
        b.box(coal, at(dx, -0.29, 2.02), (0.08, 0.04, 0.08), rot)
    b.box(carrot, at(0, -0.4, 1.92), (0.08, 0.26, 0.08), rot)
    for dz in (1.1, 1.3):
        b.box(coal, at(0, -0.38, dz), (0.08, 0.04, 0.08), rot)
    b.box(hat, at(0, 0, 2.24), (0.62, 0.62, 0.08), rot)
    b.box(hat, at(0, 0, 2.45), (0.42, 0.42, 0.38), rot)
    for s in (-1, 1):
        b.box(plain_mat("weather_twig", "#5E4127"), at(s * 0.62, 0, 1.4), (0.5, 0.06, 0.06), rot + s * 0.3)


SNOWMAN_SPOTS = [(-46, -16), (-27, -15), (-55, 16), (-18, 16), (-30, -36)]


def build_snowmen(n, coll, rng, taken):
    b = Boxes()
    placed = 0
    for target in SNOWMAN_SPOTS:
        if placed >= n:
            break
        spot = find_spot(target, 0.9, 6, taken)
        if spot:
            snowman(b, spot[0], spot[1], rng.uniform(-0.5, 0.5), rng)
            taken.append((*spot, 1.0))
            placed += 1
    if placed:
        b.build("snowmen", coll)


def build_flowers(n, coll, rng):
    b = Boxes()
    cols = ("#F2C230", "#E53935", "#F4F4F4", "#B266E0", "#FF8FB1", "#4F8DF7")
    mats = [plain_mat(f"weather_flower_{c.lstrip('#')}", c) for c in cols]
    stem = plain_mat("weather_stem", "#3E8E2E")
    placed, tries = 0, 0
    while placed < n and tries < n * 6:
        tries += 1
        # near the streets, where cameras look
        x, y = rng.uniform(-115, 80), rng.uniform(-60, 75)
        if not _ground_hit(x, y):
            continue
        c = mats[rng.randrange(len(mats))]
        for _ in range(rng.randint(3, 7)):              # small clumps of one colour
            fx, fy = x + rng.uniform(-0.6, 0.6), y + rng.uniform(-0.6, 0.6)
            h = rng.uniform(0.12, 0.3)
            b.box(stem, (fx, fy, h / 2), (0.04, 0.04, h))
            b.box(c, (fx, fy, h + 0.05), (0.14, 0.14, 0.1))
        placed += 1
    b.build("flowers", coll)


# ---------------------------------------------------------------------------
# Apply / clear
# ---------------------------------------------------------------------------
def clear():
    coll = bpy.data.collections.get("Weather")
    if coll:
        for ob in list(coll.objects):
            mod = ob.modifiers.get("precip") if ob.type == "MESH" else None
            if mod and mod.node_group:
                bpy.data.node_groups.remove(mod.node_group)
            data = ob.data
            bpy.data.objects.remove(ob)
            if data is not None and data.users == 0:
                if isinstance(data, bpy.types.Mesh):
                    bpy.data.meshes.remove(data)
                elif isinstance(data, bpy.types.Light):
                    bpy.data.lights.remove(data)


def apply(name, camera=None, seed=3):
    """Switch the town to a weather preset (see PRESETS)."""
    if name not in PRESETS:
        raise KeyError(f"unknown weather {name!r}; choose from {', '.join(PRESETS)}")
    p = PRESETS[name]
    sc = bpy.context.scene
    rng = random.Random(seed)
    clear()
    _DG.clear()
    bpy.context.view_layer.update()          # fresh matrix_world for the camera
    coll = weather_collection()
    install_surfaces()
    set_surfaces(p)
    set_sky(p)
    set_fog(p)
    build_clouds(p, coll, rng)
    build_lamps(p, coll)
    cam = camera or sc.camera
    build_precip(p, coll, cam)
    if p["lightning"]:
        build_lightning(coll, rng, cam)
    taken = []
    if p["christmas"]:
        build_christmas(coll, rng)
        taken.append((*TREE_SPOT, 3.6))
    if p["snowmen"]:
        build_snowmen(p["snowmen"], coll, rng, taken)
    if p["flowers"]:
        build_flowers(p["flowers"], coll, rng)
    if cam:
        set_camera(cam)
    sc["weather"] = name
    return coll


# ---------------------------------------------------------------------------
# Sidebar panel (when run from Blender's text editor)
# ---------------------------------------------------------------------------
class TOWN_OT_weather(bpy.types.Operator):
    bl_idname = "town.weather"
    bl_label = "Set weather"
    bl_options = {"REGISTER", "UNDO"}
    preset: bpy.props.StringProperty()

    def execute(self, context):
        apply(self.preset)
        return {"FINISHED"}


class TOWN_OT_weather_camera(bpy.types.Operator):
    bl_idname = "town.weather_camera"
    bl_label = "Weather follows active camera"

    def execute(self, context):
        if context.scene.camera:
            set_camera(context.scene.camera)
        return {"FINISHED"}


class TOWN_PT_weather(bpy.types.Panel):
    bl_label = "Weather"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Weather"

    def draw(self, context):
        col = self.layout.column(align=True)
        col.label(text=f"Now: {context.scene.get('weather', 'default')}")
        for name in PRESETS:
            col.operator("town.weather", text=name.replace("_", " ").title()).preset = name
        self.layout.operator("town.weather_camera")


CLASSES = (TOWN_OT_weather, TOWN_OT_weather_camera, TOWN_PT_weather)


def register():
    for c in CLASSES:
        try:
            bpy.utils.register_class(c)
        except ValueError:
            bpy.utils.unregister_class(c)
            bpy.utils.register_class(c)


if __name__ == "__main__":
    register()
