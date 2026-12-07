"""
Build the whole cast (cast.py) into one Blender file.

Every character gets its own collection (named after the character) holding
its rig `rig_<id>` and mesh `body_<id>`. All rigs share the same animation
actions: idle, walk, run, sit, lie, wave and the motions in motions.py
(children: child_idle, ...).

Headless:
  blender --background --python build_cast.py -- \
      --save blockworld_cast.blend --render previews --glb glb --engine CYCLES
Inside Blender: open this file in the Scripting tab and press Run Script.
"""

import argparse
import math
import os
import sys

import bpy
from mathutils import Vector


def _here():
    try:
        return os.path.dirname(os.path.abspath(__file__))
    except NameError:  # run from Blender's text editor
        return os.path.dirname(bpy.path.abspath(bpy.context.space_data.text.filepath))


sys.path.insert(0, _here())
import build_character as bc  # noqa: E402
import cast  # noqa: E402

SPACING = 1.55   # metres between characters in a row
ROW_GAP = 3.0    # metres between rows


def build_lineup():
    bc.clear_scene()
    root = bpy.data.collections.new("Cast")
    bpy.context.scene.collection.children.link(root)
    rigs = []
    for r, row in enumerate(cast.ROWS):
        width = (len(row) - 1) * SPACING
        for i, spec in enumerate(row):
            loc = (-width / 2 + i * SPACING, r * ROW_GAP, 0)
            rig, body = bc.build_character(spec, loc, root)
            rigs.append((r, spec, rig, body))
    return rigs


def render_rows(rigs, cam, out_dir, ppm=150, turn=18):
    """Render each row with an orthographic camera, then stack the rows into
    one labelled sheet like the reference."""
    os.makedirs(out_dir, exist_ok=True)
    sc = bpy.context.scene
    cam.data.type = "ORTHO"
    from bpy_extras.object_utils import world_to_camera_view

    row_imgs = []
    for r in range(len(cast.ROWS)):
        members = [x for x in rigs if x[0] == r]
        for rr, spec, rig, body in rigs:
            hide = rr != r
            rig.hide_render = body.hide_render = hide
        for _, _, rig, _ in members:
            bc.rest_pose(rig)
            rig.rotation_euler.z = math.radians(turn)
        width_m = (max(len(r_) for r_ in cast.ROWS) - 1) * SPACING + 1.6
        height_m = 2.9
        sc.render.resolution_x = int(width_m * ppm)
        sc.render.resolution_y = int(height_m * ppm)
        cam.data.ortho_scale = width_m
        bc.aim_camera(cam, 0, 6, 20, Vector((0, r * ROW_GAP, 1.05)))
        path = os.path.join(out_dir, f"row_{r}.png")
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        labels = []
        for _, spec, rig, _ in members:
            p = world_to_camera_view(sc, cam, rig.matrix_world.translation)
            labels.append((spec["label"], p.x, 1 - p.y))
        row_imgs.append((path, labels))
    for _, _, rig, body in rigs:
        rig.hide_render = body.hide_render = False
        rig.rotation_euler.z = 0
        bc.assign_action(rig, bc.action_prefix(rig["body_type"]) + "idle")
    cam.data.type = "PERSP"
    return compose_sheet(row_imgs, os.path.join(out_dir, "cast_sheet.jpg"))


def compose_sheet(row_imgs, out_path):
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return None
    rows = [(Image.open(p).convert("RGB"), labels) for p, labels in row_imgs]
    W = max(im.width for im, _ in rows)
    H = sum(im.height for im, _ in rows)
    sheet = Image.new("RGB", (W, H), (176, 181, 190))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype(bc.FONT_PATH, 19)
    except OSError:
        font = ImageFont.load_default()
    y = 0
    for im, labels in rows:
        x0 = (W - im.width) // 2
        sheet.paste(im, (x0, y))
        for text, fx, fy in labels:
            tw = draw.textlength(text, font=font)
            cx, cy = x0 + fx * im.width, y + fy * im.height + 26
            draw.rounded_rectangle((cx - tw / 2 - 12, cy - 15, cx + tw / 2 + 12, cy + 15),
                                   radius=15, fill=(70, 74, 82))
            draw.text((cx - tw / 2, cy - 13), text, fill=(245, 245, 245), font=font)
        y += im.height
    sheet.save(out_path, quality=90)
    return out_path


MOTION_SHOTS = [  # (action, frame) for the motions sheet
    ("talk", 26), ("talk_excited", 12), ("point", 20), ("shrug", 12), ("nod", 6), ("shake_head", 5),
    ("think", 10), ("cheer", 6), ("clap", 1), ("dance", 13), ("cower", 3), ("look_around", 20),
    ("pick_up", 20), ("carry", 7), ("sit_chair", 1), ("type", 5), ("drive", 20), ("push", 9),
    ("throw", 9), ("salute", 15), ("kneel", 1), ("jump", 15), ("climb", 13), ("fall", 9),
    ("fall", 36), ("get_up", 12), ("get_up", 26), ("fall_back", 30)]


def _grid(shots, out_path, cols, font_size=16):
    from PIL import Image, ImageDraw, ImageFont
    ims = [(Image.open(p).convert("RGB"), label) for p, label in shots]
    w, h = ims[0][0].size
    sheet = Image.new("RGB", (cols * w, math.ceil(len(ims) / cols) * h), (183, 187, 194))
    d = ImageDraw.Draw(sheet)
    font = ImageFont.truetype(bc.FONT_PATH, font_size)
    for i, (im, label) in enumerate(ims):
        x, y = (i % cols) * w, (i // cols) * h
        sheet.paste(im, (x, y))
        tw = d.textlength(label, font=font)
        d.rounded_rectangle((x + 6, y + 6, x + 22 + tw, y + 12 + font_size + 4), radius=10, fill=(70, 74, 82))
        d.text((x + 14, y + 8), label, fill=(245, 245, 245), font=font)
    sheet.save(out_path, quality=88)
    return out_path


def render_extras(rigs, cam, out_dir, face_id="everyday", motion_id="police"):
    """faces_sheet.jpg: every expression and mouth shape.
    motions_sheet.jpg: a key pose of every motion from motions.py."""
    import shutil
    os.makedirs(out_dir, exist_ok=True)
    sc = bpy.context.scene
    by_id = {spec["id"]: (rig, body) for _, spec, rig, body in rigs}
    tmp = os.path.join(out_dir, "_tmp")
    os.makedirs(tmp, exist_ok=True)

    def solo(rig_id):
        for _, spec, rig, body in rigs:
            rig.hide_render = body.hide_render = spec["id"] != rig_id
        rig, _ = by_id[rig_id]
        saved = rig.location.copy()
        rig.location = (0, 0, 0)
        return rig, saved

    def shoot(name):
        sc.render.filepath = os.path.join(tmp, name + ".png")
        bpy.ops.render.render(write_still=True)
        return sc.render.filepath

    # Faces
    rig, saved = solo(face_id)
    bc.rest_pose(rig)
    head = rig.pose.bones["head"]
    sc.render.resolution_x = sc.render.resolution_y = 220
    lens = cam.data.lens
    cam.data.lens = 70
    bc.aim_camera(cam, -10, 5, 2.6, Vector((0, 0, rig.data.bones["head"].head_local.z + 0.25)))
    shots = []
    for i, e in enumerate(bc.EXPRESSIONS):
        head["expression"], head["mouth"] = i, bc.MOUTHS.index(bc.EXPRESSION_MOUTH[e] or "rest")
        bpy.context.view_layer.update()
        shots.append((shoot(f"e{i}"), f"{i} {e}"))
    head["expression"] = 0
    for i, m in enumerate(bc.MOUTHS):
        head["mouth"] = i
        bpy.context.view_layer.update()
        shots.append((shoot(f"m{i}"), f"mouth {i} {m}"))
    head["mouth"] = 0
    rig.location = saved
    _grid(shots, os.path.join(out_dir, "faces_sheet.jpg"), 10, 14)

    # Motions
    rig, saved = solo(motion_id)
    sc.render.resolution_x = sc.render.resolution_y = 300
    shots = []
    for act, frame in MOTION_SHOTS:
        bc.assign_action(rig, act)
        sc.frame_set(frame)
        bc.aim_camera(cam, -45, 10, 7.0, Vector((0, 0, 0.95)))
        shots.append((shoot(f"p_{act}_{frame}"), act.replace("_", " ")))
    bc.assign_action(rig, "idle")
    sc.frame_set(1)
    rig.location = saved
    cam.data.lens = lens
    for _, spec, rig, body in rigs:
        rig.hide_render = body.hide_render = False
    _grid(shots, os.path.join(out_dir, "motions_sheet.jpg"), 7)
    shutil.rmtree(tmp, ignore_errors=True)


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--save", help="write the cast .blend here")
    p.add_argument("--render", help="render the labelled line-up sheet into this folder")
    p.add_argument("--glb", help="export one .glb per character into this folder")
    p.add_argument("--extras", help="render the faces and motions sheets into this folder")
    p.add_argument("--engine", default="EEVEE", choices=["EEVEE", "CYCLES"])
    p.add_argument("--samples", type=int, default=48)
    return p.parse_args(argv)


def main():
    args = parse_args()
    rigs = build_lineup()
    cam = bc.build_scene(args.engine)
    bc.set_engine(args.engine, args.samples)
    if args.render:
        render_rows(rigs, cam, args.render)
    if args.extras:
        render_extras(rigs, cam, args.extras)
    if args.glb:
        for _, spec, rig, body in rigs:
            bc.export_glb(rig, body, os.path.join(args.glb, f"{spec['id']}.glb"))
    # Frame the whole line-up for the user.
    bc.aim_camera(cam, -12, 14, 26, Vector((0, ROW_GAP, 1.0)))
    if args.save:
        os.makedirs(os.path.dirname(os.path.abspath(args.save)), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.save))


if __name__ == "__main__":
    main()
