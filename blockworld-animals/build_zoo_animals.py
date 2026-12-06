"""
Build all the blockworld zoo animals into one Blender file, render a
labelled line-up and an action sheet, and export one .glb per species.

Headless:
  blender --background --python build_zoo_animals.py -- \
      --save blockworld_animals.blend --render previews --glb glb --engine CYCLES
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
    except NameError:
        return os.path.dirname(bpy.path.abspath(bpy.context.space_data.text.filepath))


sys.path.insert(0, _here())
import build_animal as ba  # noqa: E402

bc = ba.bc
ROWS = [["giraffe", "elephant", "camel", "ostrich", "rhino", "hippo"],
        ["lion", "tiger", "zebra", "gorilla", "polar_bear", "brown_bear", "panda"],
        ["crocodile", "kangaroo", "flamingo", "monkey", "penguin", "tortoise", "parrot"]]
TURN = -55      # degrees: show the animals in three-quarter view
ROW_GAP = 12.0


def footprint(body):
    """World-space bounding box of an animal mesh (rest pose)."""
    pts = [body.matrix_world @ Vector(c) for c in body.bound_box]
    return (min(p.x for p in pts), max(p.x for p in pts), min(p.z for p in pts), max(p.z for p in pts))


def build_lineup():
    bc.clear_scene()
    root = bpy.data.collections.new("Animals")
    bpy.context.scene.collection.children.link(root)
    rows = []
    for r, row in enumerate(ROWS):
        x = 0.0
        built = []
        for sid in row:
            rig, body = ba.build_animal(sid, (0, r * ROW_GAP, 0), root, TURN)
            bpy.context.view_layer.update()
            x0, x1, _, _ = footprint(body)
            rig.location.x = x - x0 + 0.6
            bpy.context.view_layer.update()
            x = footprint(body)[1] + 0.6
            built.append((sid, rig, body))
        shift = -x / 2
        for _, rig, _ in built:
            rig.location.x += shift
        rows.append(built)
    bpy.context.view_layer.update()
    return rows


def render_rows(rows, cam, out_dir, width_px=2200):
    from bpy_extras.object_utils import world_to_camera_view
    os.makedirs(out_dir, exist_ok=True)
    sc = bpy.context.scene
    cam.data.type = "ORTHO"
    imgs = []
    # one scale for every row, so the animals' sizes compare honestly
    widest = max(max(footprint(b)[1] for _, _, b in row) - min(footprint(b)[0] for _, _, b in row) + 1.6
                 for row in rows)
    ppm = width_px / widest
    for r, row in enumerate(rows):
        for rr, other in enumerate(rows):
            for _, rig, body in other:
                rig.hide_render = body.hide_render = rr != r
        boxes = [footprint(b) for _, _, b in row]
        x0, x1 = min(b[0] for b in boxes) - 0.8, max(b[1] for b in boxes) + 0.8
        top = max(b[3] for b in boxes) + 0.4
        width, height = x1 - x0, top + 0.9
        sc.render.resolution_x = int(width * ppm)
        sc.render.resolution_y = int(height * ppm)
        cam.data.ortho_scale = width
        bc.aim_camera(cam, 0, 4, 40, Vector(((x0 + x1) / 2, r * ROW_GAP, height / 2 - 0.55)))
        path = os.path.join(out_dir, f"animals_row_{r}.png")
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        labels = []
        for sid, rig, body in row:
            b = footprint(body)
            p = world_to_camera_view(sc, cam, Vector(((b[0] + b[1]) / 2, r * ROW_GAP, 0)))
            labels.append((rig["animal"], p.x, 1 - p.y))
        imgs.append((path, labels))
    for row in rows:
        for _, rig, body in row:
            rig.hide_render = body.hide_render = False
    cam.data.type = "PERSP"
    return compose(imgs, os.path.join(out_dir, "animals_sheet.jpg"))


def compose(row_imgs, out_path):
    from PIL import Image, ImageDraw, ImageFont
    rows = [(Image.open(p).convert("RGB"), l) for p, l in row_imgs]
    W = max(im.width for im, _ in rows)
    H = sum(im.height for im, _ in rows)
    sheet = Image.new("RGB", (W, H), (176, 181, 190))
    d = ImageDraw.Draw(sheet)
    font = ImageFont.truetype(bc.FONT_PATH, 22)
    y = 0
    for im, labels in rows:
        x0 = (W - im.width) // 2
        sheet.paste(im, (x0, y))
        for text, fx, fy in labels:
            tw = d.textlength(text, font=font)
            cx, cy = x0 + fx * im.width, min(y + im.height - 20, y + fy * im.height + 24)
            d.rounded_rectangle((cx - tw / 2 - 12, cy - 15, cx + tw / 2 + 12, cy + 15), radius=15, fill=(70, 74, 82))
            d.text((cx - tw / 2, cy - 13), text, fill=(245, 245, 245), font=font)
        y += im.height
    sheet.save(out_path, quality=90)
    return out_path


ACTION_SHOTS = [("elephant", "walk", 12), ("elephant", "call", 26), ("giraffe", "eat", 12), ("lion", "run", 4),
                ("lion", "call", 26), ("tiger", "rest", 1), ("crocodile", "call", 26), ("gorilla", "walk", 10),
                ("kangaroo", "hop", 7), ("flamingo", "idle", 1), ("penguin", "flap", 4), ("ostrich", "walk", 8)]


def render_actions(rows, cam, out_dir, size=480):
    os.makedirs(out_dir, exist_ok=True)
    sc = bpy.context.scene
    rigs = {sid: (rig, body) for row in rows for sid, rig, body in row}
    sc.render.resolution_x = sc.render.resolution_y = size
    shots = []
    for sid, act, frame in ACTION_SHOTS:
        for s, (rig, body) in rigs.items():
            rig.hide_render = body.hide_render = s != sid
        rig, body = rigs[sid]
        ba.assign_action(rig, f"{sid}_{act}")
        sc.frame_set(frame)
        b = footprint(body)
        span = max(b[1] - b[0], b[3] - b[2], 1.2)
        cam.data.lens = 50
        target = Vector(((b[0] + b[1]) / 2, rig.location.y, (b[2] + b[3]) / 2))
        bc.aim_camera(cam, -20, 10, span * 1.75 + 1.0, target)
        path = os.path.join(out_dir, f"action_{sid}_{act}.png")
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        shots.append((path, f"{rig['animal']}: {act}"))
        ba.assign_action(rig, f"{sid}_idle")
    for rig, body in rigs.values():
        rig.hide_render = body.hide_render = False
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype(bc.FONT_PATH, 22)
    cols = 4
    sheet = Image.new("RGB", (cols * size, math.ceil(len(shots) / cols) * size))
    d = ImageDraw.Draw(sheet)
    for i, (p, label) in enumerate(shots):
        x, y = (i % cols) * size, (i // cols) * size
        sheet.paste(Image.open(p).convert("RGB"), (x, y))
        tw = d.textlength(label, font=font)
        d.rounded_rectangle((x + 10, y + 10, x + 34 + tw, y + 44), radius=15, fill=(70, 74, 82))
        d.text((x + 22, y + 13), label, fill=(245, 245, 245), font=font)
    out = os.path.join(out_dir, "animals_actions.jpg")
    sheet.save(out, quality=88)
    return out


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--save")
    p.add_argument("--render")
    p.add_argument("--glb")
    p.add_argument("--engine", default="EEVEE", choices=["EEVEE", "CYCLES"])
    p.add_argument("--samples", type=int, default=32)
    args = p.parse_args(argv)
    rows = build_lineup()
    cam = bc.build_scene(args.engine)
    bc.set_engine(args.engine, args.samples)
    if args.render:
        render_rows(rows, cam, args.render)
        render_actions(rows, cam, args.render)
    if args.glb:
        for row in rows:
            for sid, rig, body in row:
                ba.export_glb(rig, body, os.path.join(args.glb, f"{sid}.glb"))
    bc.aim_camera(cam, -30, 15, 40, Vector((0, ROW_GAP, 1.5)))
    cam.data.lens = 35
    if args.save:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.save))


if __name__ == "__main__":
    main()
