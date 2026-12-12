"""
Render a character's hair styles (front, side and back of the head) and lay
them out as previews/<id>/<id>_hair_styles.jpg.

    python render_hair_styles.py --character graham [--quick]
"""

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bpy  # noqa: E402

import animate as A  # noqa: E402
import build_clay_character as B  # noqa: E402
import compose_sheets as C  # noqa: E402
import model as M  # noqa: E402
import rig as R  # noqa: E402

VIEWS = (("front", 18, 4), ("side", 80, 4), ("back", 155, 10))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--character", default="ellis", choices=sorted(M.CHARACTERS))
    ap.add_argument("--quick", action="store_true", help="coarse meshes, few samples")
    ap.add_argument("--styles", help="comma-separated styles to render (default all)")
    ap.add_argument("--out", help="folder for the stills and sheet (default previews/<id>)")
    args = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
    cid = args.character
    M.configure(cid)
    out = args.out or os.path.join(HERE, "previews", cid)
    B.SHOTS = os.path.join(out, "shots")
    os.makedirs(B.SHOTS, exist_ok=True)
    sc = B.reset()
    char = bpy.data.collections.new(M.SPEC["name"])
    sc.collection.children.link(char)
    obs = M.build_model(char, fine=0.6 if args.quick else 1.0)
    rig = R.build_rig(char, obs)
    A.build_actions(rig)
    rig.scale = (M.SCALE,) * 3
    studio_coll, cam = B.studio(sc)
    B.build_stool(studio_coll)
    B.set_render(sc, 24 if args.quick else 80, (480, 560) if args.quick else (640, 760))
    B.posed(sc, rig, B.face_of(A.EXPRESSIONS["neutral"]))
    target = M.headpt((0, 0.0, 1.73))
    hair = {s: obs["hair_cap" if s == M.HAIR_STYLE else f"hair_{s}"] for s in M.HAIR_STYLE_LIST}
    items = []
    todo = args.styles.split(",") if args.styles else M.HAIR_STYLE_LIST
    for style in todo:
        for s, ob in hair.items():
            ob.hide_render = s != style
        for view, az, el in VIEWS:
            back = az > 120
            if back:
                B.spin_studio(1)
            B.orbit(cam, az, el, 1.0, target, 70)
            stem = f"hair_{style}_{view}"
            B.shoot(sc, stem)
            if back:
                B.spin_studio(-1)
            items.append((stem, M.HAIR_STYLES[style][0] if view == "front" else view))
    C.SHOTS, C.OUT = B.SHOTS, out
    C.sheet(f"{cid}_hair_styles.jpg", f"{M.SPEC['name']} - hair styles", items, 3, (320, 380))


if __name__ == "__main__":
    main()
