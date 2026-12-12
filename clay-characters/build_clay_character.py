"""
Build one clay character (Ellis or Graham): sculpt, rig, face controls and
actions; save the .blend and a GLB, and render preview stills (no video).

    python build_clay_character.py --character graham       # everything
    python build_clay_character.py --character ellis --quick   # coarse meshes, fast renders
    python build_clay_character.py --no-renders             # just the .blend and GLB

Needs the `bpy` module (pip install bpy) or Blender 4.2+:
    blender -b -P build_clay_character.py -- --quick
"""

import argparse
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import animate as A  # noqa: E402
import model as M  # noqa: E402
import rig as R  # noqa: E402

SHOTS = None          # previews/<character>/shots, set in main()


# ---------------------------------------------------------------------------
# Scene
# ---------------------------------------------------------------------------
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = 24
    sc.unit_settings.system = "METRIC"
    return sc


def look(ob, target):
    ob.rotation_euler = (Vector(target) - ob.location).to_track_quat("-Z", "Y").to_euler()


def area(coll, name, loc, target, energy, size, color):
    light = bpy.data.lights.new(name, "AREA")
    k = M.SCALE                     # the lights move in with a smaller character
    light.energy, light.size, light.color = energy * k * k, size * k, color
    light.shape = "DISK"            # round softboxes: round catchlights in the eyes
    ob = bpy.data.objects.new(name, light)
    coll.objects.link(ob)
    ob.location = Vector(loc) * k
    look(ob, Vector(target) * k)
    return ob


def studio(sc):
    """A warm grey sweep with a soft three-light setup."""
    coll = bpy.data.collections.new("studio")
    sc.collection.children.link(coll)
    # floor that curves up into a back wall (a cyclorama)
    import bmesh
    bm = bmesh.new()
    rows = []
    for i in range(12):                                   # flat floor
        rows.append([bm.verts.new((x, -6 + 9 * i / 12, 0.0)) for x in (-20, 20)])
    for i in range(13):                                   # the curve up into the wall
        a = math.pi / 2 * i / 12
        rows.append([bm.verts.new((x, 3 + 1.5 * math.sin(a), 1.5 - 1.5 * math.cos(a))) for x in (-20, 20)])
    top = [bm.verts.new((x, 4.5, 8)) for x in (-20, 20)]
    rows.append(top)
    for a, b in zip(rows, rows[1:]):
        bm.faces.new((a[0], a[1], b[1], b[0]))
    mesh = bpy.data.meshes.new("cyclorama")
    bm.to_mesh(mesh)
    bm.free()
    mesh.shade_smooth()
    cyc = bpy.data.objects.new("cyclorama", mesh)
    coll.objects.link(cyc)
    mat = bpy.data.materials.new("backdrop")
    mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = M.hex_rgba("#B9AFA3")
    mat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
    mesh.materials.append(mat)
    area(coll, "key", (1.6, -2.3, 3.5), (0, 0, 1.3), 600, 1.6, (1.0, 0.9, 0.78))
    fill = area(coll, "fill", (-2.6, -1.8, 1.2), (0, 0, 1.2), 160, 2.5, (0.82, 0.88, 1.0))
    fill.visible_glossy = False           # soft light only: no second glint in the eyes
    area(coll, "rim", (-0.8, 2.2, 2.6), (0, 0, 1.5), 300, 1.2, (1.0, 0.92, 0.85))
    w = bpy.data.worlds.new("world")
    sc.world = w
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.32, 0.29, 0.27, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.6
    cam_data = bpy.data.cameras.new("camera")
    cam = bpy.data.objects.new("camera", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    return coll, cam


def portrait_set(sc):
    """A blurred warm room behind a head-and-shoulders shot, like a still
    from a stop-motion film: shelves, books, a lamp glow."""
    coll = bpy.data.collections.new("portrait_set")
    sc.collection.children.link(coll)
    import random
    rng = random.Random(3)

    def block(name, loc, size, hex_, emit=0.0):
        bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
        ob = bpy.context.active_object
        ob.name = name
        ob.scale = size
        for c in ob.users_collection:
            c.objects.unlink(ob)
        coll.objects.link(ob)
        m = bpy.data.materials.new(name)
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = M.hex_rgba(hex_)
        b.inputs["Roughness"].default_value = 0.7
        if emit:
            b.inputs["Emission Color"].default_value = M.hex_rgba(hex_)
            b.inputs["Emission Strength"].default_value = emit
        ob.data.materials.append(m)
        return ob

    block("wall", (0, 1.6, 1.5), (4, 0.05, 3), "#5B4A3C")
    for z in (1.15, 1.55, 1.95):
        block(f"shelf_{z}", (0, 1.45, z), (3.2, 0.3, 0.03), "#6B4A2E")
        x = -1.5
        while x < 1.5:
            w = rng.uniform(0.03, 0.07)
            h = rng.uniform(0.18, 0.3)
            col = rng.choice(["#8C3B2E", "#2F5A6B", "#C7A35A", "#4E6B3A", "#7A5A8A", "#D9CBB0", "#3C3C46"])
            block("book", (x + w / 2, 1.45, z + 0.015 + h / 2), (w, 0.22, h), col)
            x += w + rng.uniform(0.0, 0.03) + (0.25 if rng.random() < 0.12 else 0)
    block("lamp_glow", (-0.9, 1.3, 1.75), (0.18, 0.18, 0.22), "#FFC47A", emit=12)
    block("window_glow", (1.1, 1.55, 1.75), (0.5, 0.02, 0.7), "#FFE2B0", emit=3)
    return coll


def set_render(sc, samples, res):
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.image_settings.file_format = "JPEG"
    sc.render.image_settings.quality = 90
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = -0.55          # keeps skin and hair colours from washing out


RESUME = False


def shoot(sc, name):
    os.makedirs(SHOTS, exist_ok=True)
    sc.render.filepath = os.path.join(SHOTS, name + ".jpg")
    if RESUME and os.path.exists(sc.render.filepath):
        print("   (kept)", name)
        return
    bpy.ops.render.render(write_still=True)
    print("  ", name)


def orbit(cam, azimuth, elevation, distance, target, lens):
    # framing follows the character's size; head shots (close in) also follow the head's
    k = M.SCALE * (M.HEAD_SCALE / 1.24 if distance < 2.0 else 1.0)
    target, distance = Vector(target) * M.SCALE, distance * k
    az, el = math.radians(azimuth), math.radians(elevation)
    cam.location = Vector(target) + Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el),
                                            math.sin(el))) * distance
    look(cam, target)
    cam.data.lens = lens


def spin_studio(turns):
    """Turn the backdrop and its lights about the vertical axis, so a back view faces the wall."""
    rot = Matrix.Rotation(math.pi * turns, 4, "Z")
    for ob in bpy.data.collections["studio"].objects:
        ob.matrix_world = rot @ ob.matrix_world


def posed(sc, rig, p=None, action=None, frame=1):
    rig.animation_data.action = None
    A.rest(rig)
    if action:
        rig.animation_data.action = bpy.data.actions[action]
        sc.frame_set(frame)
    else:
        sc.frame_set(1)
        A.pose(rig, p or {})
    bpy.context.view_layer.update()


def face_of(p):
    """An expression or mouth pose, on the relaxed body."""
    return A.merge(A.RELAXED, p)


def render_stills(sc, rig, cam, quick):
    sm = 24 if quick else 96
    size = (520, 720) if quick else (900, 1250)
    set_render(sc, sm, size)
    head_t = M.headpt((0, -0.01, 1.70))
    # turnaround in the rest A-pose and in the relaxed pose
    for az in (0, 35, 90, 180):
        if az == 180:
            spin_studio(1)
        posed(sc, rig)
        orbit(cam, az, 4, 4.6, (0, 0, 0.94), 50)
        shoot(sc, f"turnaround_rest_{az:03d}")
        posed(sc, rig, A.RELAXED)
        shoot(sc, f"turnaround_relaxed_{az:03d}")
        if az == 180:
            spin_studio(-1)
    # faces
    set_render(sc, sm, (520, 620) if quick else (760, 900))
    for name in ("neutral", "happy", "laugh", "surprised", "sad", "angry", "worried", "scared", "sleepy",
                 "determined", "wink", "confused", "look_left", "look_up"):
        posed(sc, rig, face_of(A.EXPRESSIONS[name]))
        orbit(cam, 14, 4, 0.9, head_t, 70)
        shoot(sc, f"face_{name}")
    for name in ("rest", "mbp", "ee", "eh", "aa", "oh", "oo", "fv", "l", "smile", "grin", "frown"):
        posed(sc, rig, face_of(A.mouth(name)))
        orbit(cam, 8, 2, 0.66, M.headpt((0, -0.03, 1.665)), 70)
        shoot(sc, f"mouth_{name}")
    # poses from the actions
    set_render(sc, sm, size)
    stool = bpy.data.objects["stool"]
    for act, fr, az in (("idle", 49, 20), ("walk", 1, 55), ("walk", 25, 55), ("talk", 30, 25), ("wave", 26, 15),
                        ("point", 24, 35), ("shrug", 20, 10), ("think", 30, 25), ("nod", 6, 20),
                        ("look_around", 20, 20), ("sit", 25, 35)):
        stool.hide_render = act != "sit"
        posed(sc, rig, action=act, frame=fr)
        orbit(cam, az, 6, 4.4, (0, 0, 0.92), 50)
        shoot(sc, f"pose_{act}_{fr:02d}")
    stool.hide_render = True


def render_portrait(sc, rig, cam, quick, studio_coll):
    """The hero shot: head and shoulders, soft smile, a warm room behind."""
    set_render(sc, 32 if quick else 160, (720, 900) if quick else (1200, 1500))
    pset = portrait_set(sc)
    studio_coll.hide_render = True
    key = area(pset, "p_key", (1.0, -1.35, 2.75), (0, 0, 1.68), 135, 0.8, (1.0, 0.88, 0.74))
    fill = area(pset, "p_fill", (-1.4, -1.0, 1.3), (0, 0, 1.66), 30, 1.5, (0.8, 0.88, 1.0))
    rim = area(pset, "p_rim", (-0.7, 0.9, 2.1), (0, 0, 1.7), 70, 0.6, (1.0, 0.85, 0.7))
    for l in (key, fill, rim):
        l.hide_render = False
    fill.visible_glossy = False
    p = face_of(A.merge(A.EXPRESSIONS["happy"], {"face": {"smile": 0.35, "beam": 0.9}, "jaw": (3, 0, 0)},
                        A.sym(lid=(6, 0, 0)), {"head": (-2, -8, 3), "neck": (0, -4, 0), "chest": (0, -10, 0)},
                        A.sym(eye=(-2, 0, -6))))
    posed(sc, rig, p)
    t = M.headpt((0, -0.02, 1.66))
    orbit(cam, -14, 3, M.PORTRAIT_DIST, t, 85)
    cam.location.z -= 0.04 * M.SCALE * M.HEAD_SCALE / 1.24
    cam.data.dof.use_dof = True
    cam.data.dof.focus_object = bpy.data.objects["eye.R"]
    cam.data.dof.aperture_fstop = 2.0
    shoot(sc, "portrait")
    cam.data.dof.use_dof = False
    bpy.data.collections.remove(pset)
    studio_coll.hide_render = False


def build_stool(coll):
    bpy.ops.mesh.primitive_cylinder_add(radius=0.2, depth=0.06, location=(0, 0.02, 0.46))
    seat = bpy.context.active_object
    bpy.ops.mesh.primitive_cylinder_add(radius=0.03, depth=0.44, location=(0, 0.02, 0.22))
    leg = bpy.context.active_object
    bpy.ops.mesh.primitive_cylinder_add(radius=0.16, depth=0.02, location=(0, 0.02, 0.01))
    base = bpy.context.active_object
    m = M.clay("stool", "#8A5A36", rough=0.5)
    for o in (seat, leg, base):
        o.data.materials.append(m)
    bpy.ops.object.select_all(action="DESELECT")
    for o in (seat, leg, base):
        o.select_set(True)
    bpy.context.view_layer.objects.active = seat
    bpy.ops.object.join()
    seat.name = "stool"
    for c in seat.users_collection:
        c.objects.unlink(seat)
    coll.objects.link(seat)
    seat.hide_render = True
    return seat


# ---------------------------------------------------------------------------
def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--character", default="ellis", choices=sorted(M.CHARACTERS))
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--no-renders", action="store_true")
    ap.add_argument("--no-glb", action="store_true")
    ap.add_argument("--resume", action="store_true", help="keep stills that already exist")
    args = ap.parse_args(argv)

    global SHOTS, RESUME
    RESUME = args.resume
    M.configure(args.character)
    name = M.SPEC["name"]
    SHOTS = os.path.join(HERE, "previews", args.character, "shots")
    sc = reset()
    char = bpy.data.collections.new(name)
    sc.collection.children.link(char)
    print("sculpting ...")
    obs = M.build_model(char, fine=0.6 if args.quick else 1.0)
    print("rigging ...")
    rig = R.build_rig(char, obs)
    rig.name = f"{name}_rig"
    print("actions ...")
    A.build_actions(rig)
    rig.scale = (M.SCALE,) * 3
    studio_coll, cam = studio(sc)
    stool = build_stool(studio_coll)
    stool.location, stool.scale = stool.location * M.SCALE, (M.SCALE,) * 3
    sc.frame_start, sc.frame_end = 1, 120

    if not args.no_renders:
        print("rendering ...")
        render_portrait(sc, rig, cam, args.quick, studio_coll)
        render_stills(sc, rig, cam, args.quick)

    posed(sc, rig, {})
    rig.animation_data.action = bpy.data.actions["idle"]
    sc.frame_set(1)
    if not args.quick:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, f"clay_{args.character}.blend"), compress=True)
    if not args.no_glb:
        export_glb(sc, rig, char, os.path.join(HERE, "glb", f"{args.character}{'_quick' if args.quick else ''}.glb"))


def export_glb(sc, rig, char, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for ob in char.all_objects:
        if not ob.hide_render:            # the default hair only, not the hidden alternatives
            ob.select_set(True)
    rig.animation_data.action = None
    A.rest(rig)
    bpy.ops.export_scene.gltf(filepath=path, use_selection=True, export_format="GLB", export_apply=False,
                              export_animations=True, export_animation_mode="ACTIONS", export_morph=True,
                              export_morph_animation=True, export_skins=True, export_yup=True)
    print("wrote", path, os.path.getsize(path) // 1024, "KB")


if __name__ == "__main__":
    main()
