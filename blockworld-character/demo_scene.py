"""
A short worked example of directing a scene with the cast: walking along
paths, queued actions, lip sync from text, a prop picked up and carried,
a trip and fall. Read it as a template for your own shots.

  blender --background --python demo_scene.py -- --save demo.blend \
      --render previews/demo --engine CYCLES --samples 12

--render writes the frames, captioned with the dialogue, plus demo.mp4
if ffmpeg is installed.
"""

import argparse
import os
import shutil
import subprocess
import sys

import bpy
from mathutils import Vector


def _here():
    try:
        return os.path.dirname(os.path.abspath(__file__))
    except NameError:
        return os.path.dirname(bpy.path.abspath(bpy.context.space_data.text.filepath))


sys.path.insert(0, _here())
import build_character as bc  # noqa: E402
import cast  # noqa: E402
import lipsync  # noqa: E402
import motions as mo  # noqa: E402

LINES = []   # (start, end, speaker, text) for the captions


def line(rig, start, text, expression=None):
    end = lipsync.say(rig, text, start, expression=expression)
    LINES.append((start, end + 6, rig["character"], text))
    return end


def box_prop(name, size=0.36, colour="#C8935A"):
    """A cardboard box with its origin on the bottom face."""
    import bmesh
    from mathutils import Matrix
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=size, matrix=Matrix.Translation((0, 0, size / 2)))
    bm.to_mesh(mesh)
    bm.free()
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    mesh.materials.append(bc.color_material(colour))
    bev = ob.modifiers.new("bevel", "BEVEL")
    bev.width, bev.segments = 0.02, 2
    return ob


def build():
    bc.clear_scene()
    LINES.clear()
    mum, _ = bc.build_character(cast.get("mum"), (-6.0, -0.4, 0))
    police, _ = bc.build_character(cast.get("police"), (0.7, 0.0, 0))
    son, _ = bc.build_character(cast.get("son"), (-9.0, -1.4, 0))
    police.rotation_euler.z = -1.2        # turned towards where mum will stop

    # Mum walks in, waves, and asks for help. Everything after is timed from
    # when the lines actually end, so nobody talks over anyone else.
    arrive = mo.walk_path(mum, [(-6.0, -0.4), (-1.0, -0.4)], start=1, then=())
    mo.turn_to(mum, 60, arrive, 8)        # towards the officer, three-quarters to camera
    end = line(mum, arrive + 4, "Hello officer!", "happy")
    asked = line(mum, end + 8, "Have you seen my son? He's ever so small.", "worried")
    mo.perform(mum, [("wave", 30), ("talk", asked - arrive - 30), ("look_around", 60), ("idle", 30)])

    # The officer answers and points, nods, then picks up a parcel and leaves.
    reply = asked + 10
    mo.perform(police, [("idle", reply - 1), ("talk", 50)], start=1)
    answered = line(police, reply + 2, "Don't worry, madam. He's right behind you!", "happy")
    mo.perform(police, [("point", answered - reply - 50 + 16), ("nod", 24)])
    pick = int(police["_nla_end"])
    mo.perform(police, [("pick_up", 44)])
    mo.turn_to(police, -20, pick - 10, 10)          # face the parcel, away from mum
    # Put the parcel exactly between the hands at the grab frame (pick_up's
    # frame 24), and make it tall enough for the hands to hold its middle.
    bpy.context.scene.frame_set(pick + 24)
    hands = [police.matrix_world @ police.pose.bones[f"forearm.{s}"].tail for s in "LR"]
    mid = (hands[0] + hands[1]) / 2
    box = box_prop("parcel", size=max(0.3, 2 * mid.z))
    box.location = (mid.x, mid.y, 0)
    mo.grab(box, police, pick + 24)
    mo.walk_path(police, [(0.7, 0.0), (7.0, 0.6)], gait="carry", then=())

    # The son runs in as the officer points, trips, gets up and cheers.
    arrive = mo.walk_path(son, [(-9.0, -1.4), (-2.6, -1.4)], start=answered - 30, gait="run", then=())
    mo.perform(son, [("fall", 36), ("get_up", 48)])
    mo.turn_to(son, mum.location.xy, arrive + 84, 8)
    mo.perform(son, [("cheer", 64), ("idle", 60)])
    oh = line(mum, arrive + 6, "Oh no!", "surprised")
    mo.perform(mum, [("clap", 46), ("idle", 120)], start=max(int(mum["_nla_end"]), int(arrive + 100)))
    said = line(son, arrive + 92, "Mum! I saw a giraffe!", "laugh")
    line(mum, said + 10, "Silly sausage.", "love")

    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, int(said + 60)
    return mum, police, son


def caption(path, frame):
    from PIL import Image, ImageDraw, ImageFont
    now = [(who, text) for s, e, who, text in LINES if s <= frame <= e]
    if not now:
        return
    im = Image.open(path).convert("RGB")
    d = ImageDraw.Draw(im)
    font = ImageFont.truetype(bc.FONT_PATH, max(14, im.height // 22))
    y = im.height - 12
    for who, text in reversed(now):
        msg = f"{who}: {text}"
        tw = d.textlength(msg, font=font)
        y -= font.size + 14
        d.rounded_rectangle(((im.width - tw) / 2 - 12, y - 4, (im.width + tw) / 2 + 12, y + font.size + 8),
                            radius=10, fill=(20, 22, 28))
        d.text(((im.width - tw) / 2, y), msg, fill=(255, 255, 255), font=font)
    im.save(path)


def render(out_dir, size=(960, 540), step=1):
    os.makedirs(out_dir, exist_ok=True)
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = size
    for f in range(sc.frame_start, sc.frame_end + 1, step):
        sc.frame_set(f)
        path = os.path.join(out_dir, f"frame_{f:04d}.png")
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        caption(path, f)
    if shutil.which("ffmpeg"):
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(24 // step), "-i",
                        os.path.join(out_dir, "frame_%04d.png"), "-pix_fmt", "yuv420p", "-vf",
                        "scale=trunc(iw/2)*2:trunc(ih/2)*2", os.path.join(out_dir, "demo.mp4")], check=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--save")
    p.add_argument("--render")
    p.add_argument("--engine", default="EEVEE", choices=["EEVEE", "CYCLES"])
    p.add_argument("--samples", type=int, default=12)
    p.add_argument("--step", type=int, default=1, help="render every Nth frame")
    args = p.parse_args(argv)
    build()
    cam = bc.build_scene(args.engine)
    bc.set_engine(args.engine, args.samples)
    cam.data.lens = 35
    bc.aim_camera(cam, -4, 8, 11, Vector((-0.8, 0, 0.9)))
    if args.save:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.save))
    if args.render:
        render(args.render, step=args.step)


if __name__ == "__main__":
    main()
