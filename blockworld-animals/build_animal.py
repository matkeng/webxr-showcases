"""
Blockworld zoo animals for Blender (4.2+ / 5.x), in the same toy style as the
blockworld cast: soft-bevelled blocks, rigid skinning (each block follows
exactly one bone), a skeleton per animal and ready-made animations.

Three skeleton types:
  quad    body, 4 legs (upper + lower), neck chain, head, tail chain, and
          optional ears, jaw, trunk           -> idle, walk, run, eat, rest
                                                 (+ call: roar / snap / trumpet)
  bird    body, 2 legs, 2 wings, neck, head, tail
                                              -> idle, walk, flap, peck
  hopper  kangaroo: big legs, small arms, ears, thick tail
                                              -> idle, hop, eat

Every species is a short function below (SPECIES). Units are pixels:
1 px = 1/16 m, the same scale as the cast (adults are 32 px = 2 m tall).
Animals face -Y and stand on their own origin.

Bone axes (same idea as the cast): every bone's local X axis points to the
animal's right, so for every bone
  +X rotation  = pitch "nose up": legs swing forward, neck and head lift,
                 jaw closes, tail droops, trunk curls forward
  Y            = twist / roll
  Z            = sideways (for .L bones positive moves outward)

Headless:
  blender --background --python build_animal.py -- --species lion --save lion.blend
"""

import argparse
import math
import os
import sys

import bpy  # noqa: I001  (bpy must be imported before bmesh)
import bmesh
from mathutils import Matrix, Vector


def _here():
    try:
        return os.path.dirname(os.path.abspath(__file__))
    except NameError:  # run from Blender's text editor
        return os.path.dirname(bpy.path.abspath(bpy.context.space_data.text.filepath))


sys.path.insert(0, os.path.join(_here(), "..", "blockworld-character"))
import build_character as bc  # noqa: E402

P = bc.P
BLACK, WHITE = "#151515", "#F7F7F7"


# ---------------------------------------------------------------------------
# Animal description: bones + boxes
# ---------------------------------------------------------------------------
class Animal:
    def __init__(self, sid, label, kind):
        self.id, self.label, self.kind = sid, label, kind
        self.bones = {}          # name -> (head, tail, parent, connected, deform)
        self.parts = []          # (bone, colour, xs, ys, zs, bevel)
        self.legs = []           # (upper, lower, "front"/"back", side)
        self.neck, self.tail, self.trunk = [], [], []
        self.ears, self.wings, self.arms = [], [], []
        self.jaw = None
        self.belly = 0.0         # height of the body's underside
        self.size = 1.0          # speed / stride scaling
        self.stride = 22.0
        self.graze = 40.0        # how far the neck bends down to eat
        self.walk_len = 32
        self.extra_actions = []  # e.g. ["call"]

    # -- bones -------------------------------------------------------------
    def bone(self, name, head, tail, parent=None, conn=False, deform=True):
        self.bones[name] = (Vector(head), Vector(tail), parent, conn, deform)

    def sym_bone(self, name, head, tail, parent=None, conn=False, deform=True):
        """Create name.L at the given (left, +X) position and its mirror .R."""
        for side, sg in (("L", 1), ("R", -1)):
            p = f"{parent}.{side}" if parent and f"{parent}.L" in self.bones else parent
            self.bone(f"{name}.{side}", (head[0] * sg, head[1], head[2]),
                      (tail[0] * sg, tail[1], tail[2]), p, conn, deform)

    # -- boxes -------------------------------------------------------------
    def box(self, bone, col, xs, ys, zs, bevel=1.0):
        self.parts.append((bone, col, tuple(sorted(xs)), tuple(sorted(ys)), tuple(sorted(zs)), bevel))

    def sym_box(self, bone, col, xs, ys, zs, bevel=1.0):
        """bone is a base name ("ear") or a plain bone ("head"). Left box at
        +X plus mirrored right box."""
        for side, sg in (("L", 1), ("R", -1)):
            b = f"{bone}.{side}" if f"{bone}.L" in self.bones else bone
            x = sorted((xs[0] * sg, xs[1] * sg))
            self.box(b, col, x, ys, zs, bevel)

    def seg_box(self, bone, col, a, b, w, bevel=1.0, wx=None):
        """Box around the segment a-b (axis-aligned bounds), thickness w."""
        wx = w if wx is None else wx
        xs = (min(a[0], b[0]) - wx / 2, max(a[0], b[0]) + wx / 2)
        ys = (min(a[1], b[1]) - w / 2, max(a[1], b[1]) + w / 2)
        zs = (min(a[2], b[2]) - w / 2, max(a[2], b[2]) + w / 2)
        self.box(bone, col, xs, ys, zs, bevel)

    # -- building blocks -----------------------------------------------------
    def body(self, col, xs, ys, zs):
        cy, cz = (ys[0] + ys[1]) / 2, (zs[0] + zs[1]) / 2
        self.bone("root", (0, 0, 0), (0, 8, 0), None, False, False)
        self.bone("body", (0, cy, cz), (0, ys[0], cz), "root")
        self.box("body", col, xs, ys, zs)
        self.belly = zs[0]
        self.body_box = (xs, ys, zs)

    def leg(self, prefix, group, top, knee, foot, w, col, foot_col=None, foot_h=1.4, foot_ext=(0, 0),
            parent="body", lower_col=None):
        """A two-bone leg on the left (+X) side, mirrored to the right.
        foot_ext: extra length of the foot box (forward, back)."""
        self.sym_bone(f"{prefix}_upper", top, knee, parent)
        self.sym_bone(f"{prefix}_lower", knee, foot, f"{prefix}_upper", True)
        for side, sg in (("L", 1), ("R", -1)):
            t, k, f = [(p[0] * sg, p[1], p[2]) for p in (top, knee, foot)]
            self.seg_box(f"{prefix}_upper.{side}", col, t, k, w)
            lc = lower_col or col
            if foot_col:
                self.seg_box(f"{prefix}_lower.{side}", lc, k, (f[0], f[1], f[2] + foot_h), w * 0.95)
                self.box(f"{prefix}_lower.{side}", foot_col, (f[0] - w * 0.55, f[0] + w * 0.55),
                         (f[1] - w * 0.55 - foot_ext[0], f[1] + w * 0.55 + foot_ext[1]), (f[2], f[2] + foot_h), 0.6)
            else:
                self.seg_box(f"{prefix}_lower.{side}", lc, k, (f[0], f[1], f[2] + w / 2), w * 0.95)
                if foot_ext != (0, 0):
                    self.box(f"{prefix}_lower.{side}", lc, (f[0] - w * 0.5, f[0] + w * 0.5),
                             (f[1] - w * 0.5 - foot_ext[0], f[1] + w * 0.5 + foot_ext[1]), (f[2], f[2] + w * 0.6), 0.6)
            self.legs.append((f"{prefix}_upper.{side}", f"{prefix}_lower.{side}", group, side))

    def chain(self, prefix, parent, pts, ws, col, store=None, bevel=1.0):
        """A chain of bones prefix.1..n through the points, with a box per
        segment (ws: thickness per segment, or one number)."""
        names = []
        for i in range(len(pts) - 1):
            name = f"{prefix}.{i + 1}"
            self.bone(name, pts[i], pts[i + 1], parent if i == 0 else names[-1], i > 0)
            w = ws[i] if isinstance(ws, (list, tuple)) else ws
            self.seg_box(name, col, pts[i], pts[i + 1], w, bevel)
            names.append(name)
        if store is not None:
            store.extend(names)
        return names

    def head(self, col, start, xs, ys, zs, parent):
        """Head bone pointing forward from `start`; box given in absolute px."""
        self.bone("head", start, (start[0], min(ys) + 0.5, start[2]), parent, False)
        self.box("head", col, xs, ys, zs)
        self.head_box = (tuple(sorted(xs)), tuple(sorted(ys)), tuple(sorted(zs)))

    def jaw_split(self, col, mouth_z, hinge_y, inside="#C2565E"):
        """Split the head box at mouth_z: the part below becomes a jaw bone."""
        xs, ys, zs = self.head_box
        self.parts = [p for p in self.parts if not (p[0] == "head" and p[2:5] == (xs, ys, zs))]
        self.box("head", col, xs, (ys[0], ys[1]), (mouth_z, zs[1]))
        self.bone("jaw", (0, hinge_y, mouth_z), (0, ys[0] + 0.5, mouth_z), "head")
        self.box("jaw", col, (xs[0] + 0.3, xs[1] - 0.3), (ys[0] + 0.2, hinge_y + 1.0), (zs[0], mouth_z))
        self.box("jaw", inside, (xs[0] + 1.0, xs[1] - 1.0), (ys[0] + 0.8, hinge_y), (mouth_z - 0.4, mouth_z + 0.05), 0.2)
        self.jaw = "jaw"
        self.extra_actions.append("call")

    def eyes(self, style="side", size=1.3, z=None, y=None, inset=1.2, bone="head", col=BLACK):
        xs, ys, zs = self.head_box
        z1 = zs[1] - inset if z is None else z
        if style == "side":
            y0 = ys[0] + 1.0 if y is None else y
            self.sym_box(bone, col, (xs[1] - 0.05, xs[1] + 0.25), (y0, y0 + size), (z1 - size, z1), 0.3)
            self.sym_box(bone, WHITE, (xs[1] + 0.2, xs[1] + 0.32), (y0 + 0.1, y0 + 0.45), (z1 - 0.45, z1 - 0.1), 0.1)
        else:  # on the front face, like the cast
            cx = (xs[1] - xs[0]) * 0.24 if y is None else y
            self.sym_box(bone, col, (cx - size / 2, cx + size / 2), (ys[0] - 0.25, ys[0] + 0.05), (z1 - size, z1), 0.3)
            self.sym_box(bone, WHITE, (cx + size / 2 - 0.45, cx + size / 2 - 0.1), (ys[0] - 0.32, ys[0] - 0.2),
                         (z1 - 0.45, z1 - 0.1), 0.1)

    def ear(self, col, base, top, xs, ys, zs, inner=None):
        """An ear bone pointing from base to top (left side, mirrored)."""
        self.sym_bone("ear", base, top, "head")
        self.sym_box("ear", col, xs, ys, zs, 0.6)
        if inner:
            iy = (ys[0] - 0.15, ys[0] + 0.05)
            self.sym_box("ear", inner, (xs[0] + 0.4, xs[1] - 0.4), iy, (zs[0] + 0.4, zs[1] - 0.4), 0.2)
        self.ears = ["ear.L", "ear.R"]

    def wing(self, col, shoulder, length, xs, zs, tip=None):
        """A wing panel hanging below a bone that runs backwards from the
        shoulder (left side, mirrored). Flapping twists it outward."""
        sx, sy, sz = shoulder
        self.sym_bone("wing", (sx, sy, sz), (sx, sy + length, sz), "body")
        self.sym_box("wing", col, xs, (sy - 0.3, sy + length), zs, 0.8)
        if tip:
            self.sym_box("wing", tip, xs, (sy + length * 0.65, sy + length + 0.3), (zs[0] - 0.2, zs[0] + (zs[1] - zs[0]) * 0.5), 0.5)
        self.wings = ["wing.L", "wing.R"]

    def band(self, bone, col, xs, ys, zs, t=0.18, bevel=0.3):
        """A stripe/patch wrapped around a box (slightly larger)."""
        self.box(bone, col, (xs[0] - t, xs[1] + t), (ys[0] - t, ys[1] + t), (zs[0] - t, zs[1] + t), bevel)


# ---------------------------------------------------------------------------
# Species
# ---------------------------------------------------------------------------
def standard_quad(a, col, body, leg_w, front_y, back_y, leg_x, top, hoof=None, foot_h=1.4,
                  front_top=None, back_top=None, lower_col=None, foot_ext=(0, 0)):
    xs, ys, zs = body
    a.body(col, xs, ys, zs)
    ft, bt = front_top or top, back_top or top
    a.leg("front_leg", "front", (leg_x, front_y, ft), (leg_x, front_y, ft * 0.5), (leg_x, front_y, 0), leg_w, col,
          hoof, foot_h, lower_col=lower_col, foot_ext=foot_ext)
    a.leg("back_leg", "back", (leg_x, back_y, bt), (leg_x, back_y, bt * 0.5), (leg_x, back_y, 0), leg_w, col,
          hoof, foot_h, lower_col=lower_col, foot_ext=foot_ext)


def elephant():
    a = Animal("elephant", "Elephant", "quad")
    g, nail = "#8E9196", "#D8D2C4"
    standard_quad(a, g, ((-9, 9), (-15, 15), (15, 33)), 6.5, -9, 9, 5.5, 18, nail, 1.6)
    a.chain("neck", "body", [(0, -14, 27), (0, -17, 28)], 10, g, a.neck)
    a.head(g, (0, -17, 28), (-6.5, 6.5), (-15, -27), (22, 35), "neck.1")
    a.chain("trunk", "head", [(0, -25.5, 24), (0, -26.5, 17), (0, -27, 11), (0, -27.3, 6)], [4.6, 3.8, 3.2], g, a.trunk)
    a.ear(g, (7, -19, 34), (7, -19, 24), (6.5, 7.5), (-23, -12), (20, 36), inner="#C9A0A6")
    a.sym_box("head", "#F4EFE0", (2.6, 4.0), (-27, -31), (22.5, 24), 0.5)          # tusks
    a.sym_box("head", "#F4EFE0", (2.6, 4.0), (-30, -31.5), (24, 26), 0.5)
    a.eyes("side", 1.4, z=31, y=-25)
    a.chain("tail", "body", [(0, 15, 29), (0, 17, 23), (0, 18, 18)], [1.6, 1.4], g, a.tail)
    a.box("tail.2", "#3A3A3A", (-1, 1), (17, 19), (16.5, 19), 0.5)
    a.size, a.stride, a.walk_len, a.graze = 1.6, 16, 44, 25
    a.extra_actions.append("call")
    return a


def giraffe():
    a = Animal("giraffe", "Giraffe", "quad")
    y, b, hoof = "#E7B740", "#8A5A2B", "#4A3424"
    standard_quad(a, y, ((-5, 5), (-11, 11), (30, 42)), 3.2, -8, 8, 3.4, 33, hoof, 1.5)
    a.chain("neck", "body", [(0, -9, 40), (0, -11, 52), (0, -13, 63), (0, -14, 72)], [5, 4.6, 4.2], y, a.neck)
    a.head(y, (0, -14, 73), (-2.6, 2.6), (-11.5, -22), (71, 76.5), "neck.3")
    a.box("head", "#C99A3A", (-2.2, 2.2), (-19, -22.4), (70.6, 74), 0.6)            # muzzle
    for sx in (-1.4, 1.4):
        a.box("head", b, (sx - 0.5, sx + 0.5), (-12.5, -13.5), (76.5, 79.5), 0.4)
        a.box("head", "#5A3A1E", (sx - 0.7, sx + 0.7), (-12.3, -13.7), (79.0, 80.0), 0.4)
    a.ear(y, (2.8, -13, 76), (4.8, -13, 77.5), (2.6, 4.8), (-12.6, -13.8), (75.6, 77.2))
    a.eyes("side", 1.0, z=75.6, y=-17.5)
    for i, (sy, sz) in enumerate(((-8, 36), (-3, 38.5), (2, 35.5), (6.5, 38.2), (-5.5, 32.5), (4.0, 32.2), (-0.5, 33))):
        a.sym_box("body", b, (4.9, 5.2), (sy, sy + 2.6), (sz, sz + 2.4), 0.2)
    for i, (sy, sz) in enumerate(((-6, 40.6), (2, 40.8))):
        a.box("body", b, (-2.6, 2.6), (sy, sy + 2.8), (41.9, 42.2), 0.2)
    for n, z in (("neck.1", 45), ("neck.2", 56), ("neck.3", 66)):
        a.sym_box(n, b, (2.2, 2.6), (-12.5, -10), (z, z + 2.6), 0.2)
    for n, (y0, z0, y1, z1) in (("neck.1", (-8.6, 41, -10.4, 52)), ("neck.2", (-10.6, 52, -12.4, 63)),
                                 ("neck.3", (-12.6, 63, -13.4, 71))):
        a.box(n, b, (-0.5, 0.5), (y0 + 2.3, y1 + 2.3), (z0, z1), 0.3)                 # mane
    a.chain("tail", "body", [(0, 11, 40), (0, 13, 33), (0, 13.5, 28)], [1.0, 0.9], y, a.tail)
    a.box("tail.2", "#3A2A1A", (-0.9, 0.9), (12.6, 14.4), (26.5, 29.5), 0.4)
    a.size, a.stride, a.walk_len, a.graze = 1.8, 18, 44, 55
    return a


def big_cat(sid, label, col, light, mane=None, stripes=None):
    a = Animal(sid, label, "quad")
    standard_quad(a, col, ((-4.6, 4.6), (-10, 10), (10, 19)), 3.2, -7, 7, 2.9, 12.5, col, 1.0)
    a.box("body", light, (-3.6, 3.6), (-8, 8), (9.8, 10.4), 0.3)                       # belly
    a.chain("neck", "body", [(0, -9, 16), (0, -11, 18)], 5.5, col, a.neck)
    a.head(col, (0, -11, 18.5), (-3.6, 3.6), (-9.5, -17.2), (15.5, 22.5), "neck.1")
    a.box("head", light, (-2.2, 2.2), (-16.5, -18.6), (15.6, 18.6), 0.6)                # muzzle
    a.box("head", "#2A1A14", (-0.8, 0.8), (-18.4, -18.8), (17.6, 18.6), 0.3)          # nose
    a.jaw_split(col, 16.4, -11.5)
    a.box("jaw", light, (-2.0, 2.0), (-16.2, -18.3), (15.2, 16.4), 0.5)
    a.ear(col, (2.6, -10.5, 22.3), (2.6, -10.5, 24.2), (1.6, 3.4), (-10.0, -11.2), (22.2, 24.2), inner="#5A3A2A")
    a.eyes("side", 1.0, z=21.4, y=-15.2)
    a.chain("tail", "body", [(0, 10, 17.5), (0, 15, 15), (0, 19, 12.5)], [1.1, 1.0], col, a.tail)
    if mane:
        a.box("head", mane, (-6, 6), (-8.2, -12.8), (12.2, 26.2), 1.4)
        a.box("head", mane, (-4.8, 4.8), (-12.6, -13.6), (13.4, 25.0), 1.0)
        a.box("neck.1", mane, (-4.6, 4.6), (-7.5, -10.5), (13, 21), 1.0)
        a.box("tail.2", mane, (-1.0, 1.0), (18, 20.4), (11.2, 13.4), 0.5)
        a.parts = [p for p in a.parts if not p[0].startswith("ear")]               # ears hidden in the mane
    if stripes:
        for y in (-7.5, -4.5, -1.5, 1.5, 4.5, 7.5):
            a.band("body", stripes, (-4.6, 4.6), (y, y + 0.8), (14, 19), 0.12)
        for z in (5.0, 9.0):
            for prefix in ("front_leg", "back_leg"):
                bone = f"{prefix}_upper" if z > 6.25 else f"{prefix}_lower"
                for side, sg in (("L", 1), ("R", -1)):
                    yy = -7 if prefix == "front_leg" else 7
                    a.band(f"{bone}.{side}", stripes, sorted((sg * 1.3, sg * 4.5)), (yy - 1.6, yy + 1.6), (z, z + 0.6), 0.1)
        for y in (12.5, 15.5):
            a.box("tail.1", stripes, (-0.7, 0.7), (y, y + 0.7), (13.4, 17.0), 0.2)
        a.box("head", stripes, (-0.4, 0.4), (-10, -14), (22.4, 22.7), 0.1)
        a.box("tail.2", stripes, (-0.7, 0.7), (18, 19.6), (11.8, 13.2), 0.3)
    a.size, a.stride, a.walk_len, a.graze = 1.0, 24, 28, 35
    return a


def lion():
    return big_cat("lion", "Lion", "#CC9A4E", "#E8C88E", mane="#7A4A22")


def tiger():
    return big_cat("tiger", "Tiger", "#E7832A", "#F3EDE2", stripes="#1E1E1E")


def zebra():
    a = Animal("zebra", "Zebra", "quad")
    w, s = "#F4F4F4", "#1C1C1C"
    standard_quad(a, w, ((-4.2, 4.2), (-9, 9), (13, 22)), 2.6, -6.5, 6.5, 2.4, 15, s, 1.2)
    a.chain("neck", "body", [(0, -8, 19), (0, -10, 25), (0, -11, 28)], [4.2, 3.8], w, a.neck)
    a.head(w, (0, -11, 28.5), (-2.3, 2.3), (-8.8, -17.6), (25.2, 30.4), "neck.2")
    a.box("head", s, (-2.0, 2.0), (-15.6, -17.9), (25.0, 27.6), 0.5)                  # muzzle
    a.ear(w, (1.6, -9.6, 30.2), (1.8, -9.6, 32.6), (1.0, 2.6), (-9.0, -10.2), (30.2, 32.8), inner=s)
    a.eyes("side", 0.9, z=29.6, y=-12.6)
    a.box("neck.1", s, (-0.5, 0.5), (-7.6, -9.4), (20, 26), 0.2)                      # mane
    a.box("neck.2", s, (-0.5, 0.5), (-9.4, -10.4), (25.5, 30), 0.2)
    for y in (-8.0, -5.2, -2.4, 0.4, 3.2, 6.0):
        a.band("body", s, (-4.2, 4.2), (y, y + 1.1), (16.2, 22), 0.12)
    for z in (2.5, 5.0, 9.0, 11.6):
        for prefix, yy in (("front_leg", -6.5), ("back_leg", 6.5)):
            bone = f"{prefix}_upper" if z > 7.5 else f"{prefix}_lower"
            for side, sg in (("L", 1), ("R", -1)):
                a.band(f"{bone}.{side}", s, sorted((sg * 1.1, sg * 3.7)), (yy - 1.3, yy + 1.3), (z, z + 0.7), 0.1)
    for z in (21.5, 24.0):
        a.band("neck.1", s, (-2.1, 2.1), (-10.2, -8.5), (z, z + 0.8), 0.1)
    for y in (-11.5, -13.5):
        a.band("head", s, (-2.3, 2.3), (y, y + 0.7), (28.2, 30.4), 0.1)
    a.chain("tail", "body", [(0, 9, 20.5), (0, 11, 16), (0, 11.5, 13)], [0.9, 0.8], w, a.tail)
    a.box("tail.2", s, (-0.8, 0.8), (10.8, 12.4), (12.2, 14.6), 0.4)
    a.size, a.stride, a.walk_len, a.graze = 1.1, 22, 30, 45
    return a


def hippo():
    a = Animal("hippo", "Hippo", "quad")
    c, pink = "#8E8297", "#E6A4AE"
    standard_quad(a, c, ((-8, 8), (-13, 13), (6, 19)), 5.0, -8.5, 8.5, 4.8, 8.5, "#6E6377", 1.0)
    a.box("body", "#A99EB0", (-6.5, 6.5), (-11, 11), (5.8, 6.4), 0.3)
    a.chain("neck", "body", [(0, -12, 13), (0, -14, 14)], 11, c, a.neck)
    a.head(c, (0, -14, 14), (-6.0, 6.0), (-12, -26), (8, 20.5), "neck.1")
    a.jaw_split(c, 12.6, -15, inside=pink)
    for sx in (-3.6, 3.6):
        a.box("jaw", WHITE, (sx - 0.6, sx + 0.6), (-24.8, -25.6), (12.6, 14.0), 0.3)
        a.box("head", "#4A4050", (sx * 0.5 - 0.5, sx * 0.5 + 0.5), (-25.9, -26.2), (18.6, 19.4), 0.2)
    a.sym_box("head", c, (2.6, 5.4), (-15, -18.5), (20.5, 22.6), 0.6)                  # eye bumps
    a.ear(c, (4.6, -12.6, 20.4), (4.8, -12.6, 22.4), (3.8, 5.6), (-12.2, -13.4), (20.3, 22.6), inner=pink)
    a.head_box = ((-5.4, 5.4), (-15, -18.5), (20.5, 22.6))
    a.eyes("side", 1.1, z=22.2, y=-17.6)
    a.chain("tail", "body", [(0, 13, 15), (0, 15, 12)], 1.2, c, a.tail)
    a.size, a.stride, a.walk_len, a.graze = 1.3, 16, 36, 20
    return a


def rhino():
    a = Animal("rhino", "Rhino", "quad")
    c, d = "#8D8C86", "#77766F"
    standard_quad(a, c, ((-6.5, 6.5), (-13, 13), (9, 22)), 4.6, -8.5, 8.5, 4.0, 11, d, 1.2)
    for y in (-5, 4):
        a.band("body", d, (-6.5, 6.5), (y, y + 0.7), (12, 22), 0.12)
    a.chain("neck", "body", [(0, -12, 18), (0, -14, 17)], 8, c, a.neck)
    a.head(c, (0, -14, 17), (-3.8, 3.8), (-12.5, -25), (11.5, 19.5), "neck.1")
    a.box("head", "#E4DCC8", (-1.2, 1.2), (-21.5, -24.4), (19.5, 24.5), 0.8)         # front horn
    a.box("head", "#E4DCC8", (-0.9, 0.9), (-22, -23.6), (24.5, 26.3), 0.5)
    a.box("head", "#E4DCC8", (-0.9, 0.9), (-17.5, -19.5), (19.5, 21.8), 0.6)         # back horn
    a.ear(c, (2.8, -13, 19.4), (3.0, -13, 22.2), (2.0, 3.8), (-12.6, -13.8), (19.4, 22.4), inner="#5E5D57")
    a.eyes("side", 0.9, z=17.6, y=-17.6)
    a.chain("tail", "body", [(0, 13, 19), (0, 15, 14)], 1.0, c, a.tail)
    a.size, a.stride, a.walk_len, a.graze = 1.3, 18, 36, 25
    a.extra_actions.append("call")
    return a


def ape(sid, label, col, face, size, tail=False):
    a = Animal(sid, label, "quad")
    k = size
    a.body(col, (-6 * k, 6 * k), (-4 * k, 4 * k), (9 * k, 25 * k))
    a.box("body", face, (-4 * k, 4 * k), (-4.2 * k, -3.6 * k), (12 * k, 22 * k), 0.4)   # chest
    ax = 8.4 * k
    a.leg("front_leg", "front", (ax, -1 * k, 23.5 * k), (ax, -1 * k, 12 * k), (ax, -2.5 * k, 0), 4.6 * k, col,
          face if sid == "monkey" else "#26262A", 1.4 * k)
    a.leg("back_leg", "back", (3.3 * k, 2 * k, 11 * k), (3.3 * k, 0, 5.5 * k), (3.3 * k, 1 * k, 0), 4.6 * k, col,
          "#26262A" if sid != "monkey" else face, 1.2 * k)
    a.chain("neck", "body", [(0, -2 * k, 24 * k), (0, -3 * k, 26 * k)], 5 * k, col, a.neck)
    a.head(col, (0, -3 * k, 26.5 * k), (-4.2 * k, 4.2 * k), (0.5 * k, -7.5 * k), (23 * k, 31.5 * k), "neck.1")
    a.box("head", face, (-3.4 * k, 3.4 * k), (-7.5 * k, -7.9 * k), (23.4 * k, 29 * k), 0.5)
    a.box("head", col, (-4.2 * k, 4.2 * k), (-7.4 * k, -8.6 * k), (28.6 * k, 30 * k), 0.6)   # brow
    a.box("head", face, (-2.2 * k, 2.2 * k), (-7.8 * k, -9.4 * k), (23.2 * k, 25.8 * k), 0.5)  # muzzle
    a.box("head", BLACK, (-1.2 * k, 1.2 * k), (-9.3 * k, -9.5 * k), (24.8 * k, 25.4 * k), 0.2)
    a.ear(face, (4.3 * k, -3 * k, 27 * k), (5.4 * k, -3 * k, 28.5 * k), (4.1 * k, 5.4 * k), (-2 * k, -4 * k),
          (26 * k, 28.6 * k))
    a.head_box = ((-4.2 * k, 4.2 * k), (-7.9 * k, 0.5 * k), (23 * k, 28.6 * k))
    a.eyes("front", 1.2 * k, z=28.2 * k)
    if tail:
        a.chain("tail", "body", [(0, 4 * k, 11 * k), (0, 10 * k, 8 * k), (0, 14 * k, 12 * k), (0, 13 * k, 17 * k)],
                1.2 * k, col, a.tail)
    a.size, a.stride, a.walk_len, a.graze = 1.0 * k, 22, 30, 15
    return a


def gorilla():
    return ape("gorilla", "Gorilla", "#3B3B40", "#66666C", 1.0)


def monkey():
    return ape("monkey", "Monkey", "#8B5A2B", "#E2B98F", 0.6, tail=True)


def bear(sid, label, col, muzzle, nose=BLACK):
    a = Animal(sid, label, "quad")
    standard_quad(a, col, ((-6.2, 6.2), (-11, 11), (8.5, 20.5)), 4.6, -7, 7, 3.9, 11, None, 1.2,
                  foot_ext=(1.2, 0))
    a.chain("neck", "body", [(0, -10, 17), (0, -13, 17.5)], 8, col, a.neck)
    a.head(col, (0, -13, 18), (-3.8, 3.8), (-10.5, -19), (14.5, 21.5), "neck.1")
    a.box("head", muzzle, (-2.2, 2.2), (-18, -21.4), (14.6, 17.8), 0.6)
    a.box("head", nose, (-1.0, 1.0), (-21.2, -21.6), (16.4, 17.6), 0.3)
    a.ear(col, (2.8, -11.5, 21.3), (3.0, -11.5, 23.2), (1.8, 3.8), (-11.0, -12.2), (21.2, 23.2), inner=muzzle)
    a.eyes("side", 0.9, z=20.0, y=-15.5)
    a.chain("tail", "body", [(0, 11, 18.5), (0, 12.5, 17)], 1.8, col, a.tail)
    a.size, a.stride, a.walk_len, a.graze = 1.1, 20, 32, 35
    return a


def polar_bear():
    return bear("polar_bear", "Polar Bear", "#F1EEE4", "#E3DED0")


def brown_bear():
    return bear("brown_bear", "Brown Bear", "#6B4423", "#A9805A")


def panda():
    a = Animal("panda", "Panda", "quad")
    w, k = "#F4F4F2", "#1B1B1B"
    standard_quad(a, w, ((-6.5, 6.5), (-9, 9), (7, 19)), 4.8, -5.5, 5.5, 4.2, 9.5, None, 1.2, lower_col=k,
                  foot_ext=(1.0, 0))
    for p in list(a.parts):          # black legs all the way up
        if p[0].startswith(("front_leg_upper", "back_leg_upper")):
            a.parts.remove(p)
            a.parts.append((p[0], k) + p[2:])
    a.band("body", k, (-6.5, 6.5), (-6.5, -2.5), (7, 19), 0.15)                          # shoulder band
    a.chain("neck", "body", [(0, -8, 16), (0, -10, 17)], 8, w, a.neck)
    a.head(w, (0, -10, 17.5), (-5, 5), (-7.5, -17), (13, 22), "neck.1")
    a.box("head", WHITE, (-2.2, 2.2), (-16.6, -18.4), (13.4, 16.4), 0.6)
    a.box("head", k, (-0.9, 0.9), (-18.3, -18.6), (15.4, 16.4), 0.3)
    a.sym_box("head", k, (1.0, 3.6), (-16.9, -17.2), (16.6, 19.6), 0.3)                    # eye patches
    a.sym_box("head", WHITE, (1.9, 2.6), (-17.15, -17.35), (18.2, 18.9), 0.1)
    a.sym_box("head", k, (2.0, 2.5), (-17.3, -17.45), (17.4, 18.3), 0.1)
    a.ear(k, (3.8, -8.5, 21.8), (4.0, -8.5, 24.2), (2.6, 5.0), (-8.0, -9.4), (21.6, 24.2))
    a.chain("tail", "body", [(0, 9, 16.5), (0, 10.5, 15)], 1.8, w, a.tail)
    a.size, a.stride, a.walk_len, a.graze = 1.0, 18, 34, 35
    return a


def camel():
    a = Animal("camel", "Camel", "quad")
    c, d = "#C9A06A", "#A8824F"
    standard_quad(a, c, ((-4.5, 4.5), (-10, 10), (22, 31)), 2.8, -7, 7, 2.8, 24, d, 1.4)
    a.box("body", c, (-3.6, 3.6), (-6.5, -1.5), (31, 35.5), 1.4)
    a.box("body", c, (-2.8, 2.8), (-5.5, -2.5), (35.5, 37), 1.0)
    a.box("body", c, (-3.6, 3.6), (1.5, 6.5), (31, 35), 1.4)
    a.box("body", c, (-2.8, 2.8), (2.5, 5.5), (35, 36.4), 1.0)
    a.chain("neck", "body", [(0, -9, 27), (0, -15, 25.5), (0, -17.5, 33)], [4.4, 3.8], c, a.neck)
    a.head(c, (0, -17.5, 34), (-2.2, 2.2), (-15.6, -24.4), (31.6, 36.2), "neck.2")
    a.box("head", d, (-1.9, 1.9), (-22.5, -24.6), (31.4, 33.6), 0.5)
    a.ear(c, (1.6, -16, 36), (1.8, -16, 37.4), (1.0, 2.4), (-15.7, -16.6), (35.9, 37.6))
    a.eyes("side", 0.9, z=35.6, y=-19.6)
    a.chain("tail", "body", [(0, 10, 29.5), (0, 11, 23.5)], 1.0, c, a.tail)
    a.box("tail.1", "#5A3E22", (-0.8, 0.8), (10.3, 11.7), (22.5, 25), 0.4)
    a.size, a.stride, a.walk_len, a.graze = 1.4, 20, 40, 45
    return a


def crocodile():
    a = Animal("crocodile", "Crocodile", "quad")
    g, belly, d = "#4E7A3A", "#B8C98A", "#3A5E2A"
    a.body(g, (-4.6, 4.6), (-10, 10), (2.2, 7.2))
    a.box("body", belly, (-4.0, 4.0), (-9, 9), (2.0, 2.4), 0.3)
    for y in range(-8, 9, 3):
        a.sym_box("body", d, (1.0, 2.6), (y, y + 1.6), (7.1, 7.9), 0.4)
    for prefix, grp, y in (("front_leg", "front", -6.5), ("back_leg", "back", 6.5)):
        a.leg(prefix, grp, (4.6, y, 5.2), (6.6, y, 3.6), (6.6, y - 0.5, 0), 2.6, g, None, foot_ext=(1.2, 0))
    a.chain("neck", "body", [(0, -10, 5), (0, -11.5, 5)], 6, g, a.neck)
    a.head(g, (0, -11.5, 5), (-3.4, 3.4), (-10.5, -25), (2.4, 7.0), "neck.1")
    a.jaw_split(g, 4.4, -12, inside="#D98C8C")
    a.box("jaw", belly, (-3.0, 3.0), (-11, -24.6), (2.2, 2.6), 0.2)
    for y in range(-24, -13, 2):
        a.sym_box("head", WHITE, (2.6, 3.2), (y, y + 0.6), (3.7, 4.5), 0.1)
    a.sym_box("head", g, (1.2, 3.0), (-12.5, -15.2), (7.0, 8.4), 0.6)                    # eye bumps
    a.head_box = ((-3.0, 3.0), (-15.2, -12.5), (7.0, 8.4))
    a.eyes("side", 0.8, z=8.2, y=-14.6)
    a.box("head", d, (-0.6, 0.6), (-24, -25.2), (6.6, 7.4), 0.3)                         # nostrils
    a.chain("tail", "body", [(0, 10, 4.8), (0, 17, 4.2), (0, 23, 3.6), (0, 29, 3.0)], [4.6, 3.6, 2.4], g, a.tail)
    for i, y in enumerate((11, 14, 17, 20, 23, 26)):
        bone = "tail.1" if y < 17 else ("tail.2" if y < 23 else "tail.3")
        a.box(bone, d, (-0.5, 0.5), (y, y + 1.6), (6.4 - i * 0.4, 7.4 - i * 0.5), 0.3)
    a.size, a.stride, a.walk_len, a.graze = 0.9, 20, 36, 5
    return a


def tortoise():
    a = Animal("tortoise", "Tortoise", "quad")
    sh, skin, d = "#6B7F3A", "#9A8F6A", "#4E5E2A"
    a.body(sh, (-6, 6), (-7, 7), (3, 8))
    a.box("body", sh, (-4.8, 4.8), (-5.6, 5.6), (8, 10.2), 1.2)
    a.box("body", sh, (-3.0, 3.0), (-3.6, 3.6), (10.2, 11.4), 1.0)
    a.box("body", "#C9B98A", (-5.6, 5.6), (-6.6, 6.6), (2.8, 3.4), 0.3)
    for x, y in ((-2.6, -2.8), (1.0, -2.8), (-2.6, 1.0), (1.0, 1.0)):
        a.box("body", d, (x, x + 1.6), (y, y + 1.8), (10.15, 10.4), 0.2)
    a.box("body", d, (-1.0, 1.0), (-1.4, 1.4), (11.35, 11.6), 0.2)
    for prefix, grp, y in (("front_leg", "front", -4.6), ("back_leg", "back", 4.6)):
        a.leg(prefix, grp, (4.6, y, 4.8), (5.0, y, 2.4), (5.0, y, 0), 2.8, skin, None)
    a.chain("neck", "body", [(0, -6.5, 6), (0, -8.5, 6.8)], 2.6, skin, a.neck)
    a.head(skin, (0, -8.5, 7), (-1.8, 1.8), (-7.6, -12), (5.4, 8.8), "neck.1")
    a.eyes("side", 0.7, z=8.2, y=-10.8)
    a.chain("tail", "body", [(0, 7, 4.5), (0, 8.6, 3.6)], 1.0, skin, a.tail)
    a.size, a.stride, a.walk_len, a.graze = 0.6, 16, 64, 15
    return a


# --- birds ------------------------------------------------------------------
def bird_legs(a, hip, knee, foot, w, col, foot_col, toe=(1.6, 0.4)):
    a.leg("leg", "bird", hip, knee, foot, w, col, None, parent="body")
    for side, sg in (("L", 1), ("R", -1)):
        f = (foot[0] * sg, foot[1], foot[2])
        a.box(f"leg_lower.{side}", foot_col, (f[0] - w * 0.9, f[0] + w * 0.9), (f[1] - toe[0], f[1] + toe[1]),
              (0, 0.6), 0.3)


def penguin():
    a = Animal("penguin", "Penguin", "bird")
    k, o = "#1E1E22", "#F5A623"
    a.body(k, (-4.2, 4.2), (-3.4, 3.4), (2.4, 15.5))
    a.box("body", WHITE, (-3.3, 3.3), (-3.6, -3.3), (3.0, 13.5), 0.4)
    a.chain("neck", "body", [(0, 0, 15), (0, -0.4, 16)], 6, k, a.neck)
    a.head(k, (0, -0.4, 16.5), (-3.6, 3.6), (2.8, -3.4), (15.6, 21.6), "neck.1")
    a.box("head", WHITE, (-2.6, 2.6), (-3.5, -3.2), (16.0, 18.0), 0.3)
    a.sym_box("head", "#F2C230", (3.5, 3.7), (-1.6, 0.6), (17.0, 19.0), 0.2)
    a.box("head", o, (-0.7, 0.7), (-3.4, -5.4), (17.6, 18.6), 0.4)
    a.eyes("side", 0.9, z=20.0, y=-2.6)
    a.wing(k, (4.2, -1.6, 13.8), 4.4, (4.15, 4.9), (5.0, 13.8))
    bird_legs(a, (2.0, 0, 3.6), (2.0, 0, 1.8), (2.0, 0, 0), 1.6, o, o, (2.4, 0.4))
    a.chain("tail", "body", [(0, 3.4, 3.6), (0, 4.8, 2.6)], 1.4, k, a.tail)
    a.size, a.stride, a.walk_len = 0.5, 16, 20
    a.waddle = True
    return a


def flamingo():
    a = Animal("flamingo", "Flamingo", "bird")
    p, d = "#F48FB1", "#E2608E"
    a.body(p, (-3.0, 3.0), (-4.6, 5.4), (22, 28))
    a.box("body", p, (-2.4, 2.4), (5.4, 7.6), (24.5, 27.4), 0.6)                         # tail feathers
    a.chain("neck", "body", [(0, -4, 26.5), (0, -5.5, 31), (0, -4, 35), (0, -6, 39)], [2.0, 1.8, 1.8], p, a.neck)
    a.head(p, (0, -6, 39.5), (-1.3, 1.3), (-4.6, -8.6), (38.4, 41.2), "neck.3")
    a.box("head", "#F4EFE0", (-0.8, 0.8), (-8.4, -10.4), (38.4, 39.8), 0.3)
    a.box("head", BLACK, (-0.7, 0.7), (-10.2, -11.0), (37.6, 39.4), 0.3)
    a.eyes("side", 0.6, z=40.8, y=-6.8)
    a.wing(d, (3.0, -3.4, 27.6), 7.4, (2.95, 3.5), (23.0, 27.6), tip=BLACK)
    bird_legs(a, (1.3, 1.0, 23), (1.3, 2.0, 12), (1.3, 1.0, 0), 1.1, "#E26A96", "#E26A96", (2.2, 0.4))
    a.size, a.stride, a.walk_len = 1.0, 22, 36
    a.one_leg = True
    return a


def parrot():
    a = Animal("parrot", "Parrot", "bird")
    g, b, y, r = "#2EA043", "#1F6FD1", "#F2C230", "#D7322A"
    a.body(g, (-2.2, 2.2), (-2.0, 2.0), (4.6, 10.8))
    a.box("body", y, (-1.8, 1.8), (-2.2, -1.9), (5.2, 9.2), 0.3)
    a.chain("neck", "body", [(0, -0.3, 10.4), (0, -0.6, 11.2)], 3.6, g, a.neck)
    a.head(g, (0, -0.6, 11.4), (-2.0, 2.0), (1.6, -2.6), (10.8, 14.6), "neck.1")
    a.box("head", r, (-2.05, 2.05), (1.0, -1.6), (13.6, 14.7), 0.3)
    a.box("head", "#3A3A3A", (-0.8, 0.8), (-2.5, -3.8), (11.6, 13.0), 0.4)                 # beak
    a.box("head", "#3A3A3A", (-0.6, 0.6), (-3.2, -3.8), (10.8, 11.8), 0.3)
    a.box("head", WHITE, (-1.95, 1.95), (-1.4, -2.65), (11.8, 13.6), 0.3)
    a.eyes("side", 0.6, z=13.2, y=-1.9)
    a.wing(b, (2.2, -1.4, 10.4), 4.6, (2.15, 2.6), (5.4, 10.4), tip=r)
    bird_legs(a, (1.0, 0, 5.0), (1.0, 0, 2.5), (1.0, -0.2, 0), 0.8, "#6A6A6A", "#6A6A6A", (1.2, 0.6))
    a.chain("tail", "body", [(0, 1.6, 5.4), (0, 3.4, 2.0), (0, 4.2, 0.4)], [1.6, 1.2], b, a.tail)
    a.size, a.stride, a.walk_len = 0.4, 16, 20
    return a


def ostrich():
    a = Animal("ostrich", "Ostrich", "bird")
    k, s = "#2A2A2C", "#D9AFA0"
    a.body(k, (-4.5, 4.5), (-6, 6), (25, 34))
    a.box("body", WHITE, (-3.4, 3.4), (5.6, 8.6), (28, 33.4), 1.0)
    a.chain("neck", "body", [(0, -5, 32.5), (0, -6, 40), (0, -7, 47), (0, -7.5, 53)], [2.2, 2.0, 1.9], s, a.neck)
    a.head(s, (0, -7.5, 53.5), (-1.6, 1.6), (-6.2, -10.2), (52.2, 55.4), "neck.3")
    a.box("head", "#B88A6A", (-1.2, 1.2), (-10, -11.8), (52.6, 53.6), 0.3)
    a.eyes("side", 0.8, z=55.0, y=-8.8)
    a.wing(k, (4.5, -3.6, 33.0), 9.0, (4.45, 5.2), (26.5, 33.0), tip=WHITE)
    bird_legs(a, (2.6, 1, 27), (2.6, 2.4, 14), (2.6, 1.0, 0), 2.0, s, s, (3.0, 0.6))
    a.size, a.stride, a.walk_len = 1.3, 26, 30
    return a


def kangaroo():
    a = Animal("kangaroo", "Kangaroo", "hopper")
    c, l = "#B07A4A", "#E0C39A"
    a.body(c, (-4.0, 4.0), (-3.4, 3.4), (11, 24))
    a.box("body", l, (-3.0, 3.0), (-3.6, -3.3), (12, 21), 0.4)
    a.leg("leg", "hind", (3.4, 1.0, 13.5), (3.4, -2.5, 7.5), (3.4, 2.0, 0.9), 3.4, c, None, foot_ext=(0, 0))
    for side, sg in (("L", 1), ("R", -1)):
        a.box(f"leg_lower.{side}", c, (sg * 3.4 - 1.5, sg * 3.4 + 1.5), (-5.5, 3.0), (0, 1.6), 0.6)
    for side, sg in (("L", 1), ("R", -1)):
        a.bone(f"arm.{side}", (sg * 4.6, -2.0, 21.5), (sg * 4.8, -4.0, 16.5), "body")
        a.seg_box(f"arm.{side}", c, (sg * 4.6, -2.0, 21.5), (sg * 4.8, -4.0, 16.5), 1.8)
    a.arms = ["arm.L", "arm.R"]
    a.chain("neck", "body", [(0, -0.8, 23.5), (0, -1.2, 25.5)], 4.4, c, a.neck)
    a.head(c, (0, -1.2, 26), (-2.6, 2.6), (0.8, -6.4), (24.6, 30), "neck.1")
    a.box("head", l, (-1.8, 1.8), (-5.0, -7.2), (24.6, 27.0), 0.5)
    a.box("head", BLACK, (-0.7, 0.7), (-7.1, -7.4), (26.0, 26.8), 0.2)
    a.ear(c, (1.6, -0.2, 29.8), (1.8, -0.2, 34), (1.0, 2.6), (0.4, -1.0), (29.6, 34.2), inner=l)
    a.eyes("side", 0.8, z=29.2, y=-3.8)
    a.chain("tail", "body", [(0, 3.0, 13), (0, 9, 7), (0, 15, 2.6)], [3.0, 2.2], c, a.tail)
    a.size, a.stride, a.walk_len = 1.0, 20, 24
    return a


SPECIES = {f.__name__: f for f in (elephant, giraffe, lion, tiger, zebra, hippo, rhino, gorilla, monkey, panda,
                                    polar_bear, brown_bear, camel, crocodile, tortoise, penguin, flamingo,
                                    parrot, ostrich, kangaroo)}


# ---------------------------------------------------------------------------
# Building the rig and mesh
# ---------------------------------------------------------------------------
def build_rig(a, collection, name):
    arm = bpy.data.armatures.new(name)
    rig = bpy.data.objects.new(name, arm)
    collection.objects.link(rig)
    rig.show_in_front = True
    bc.set_active(rig)
    bpy.ops.object.mode_set(mode="EDIT")
    for bname, (h, t, parent, conn, deform) in a.bones.items():
        eb = arm.edit_bones.new(bname)
        eb.head, eb.tail = h * P, t * P
        eb.use_deform = deform
        d = (t - h).normalized()
        # local Z = direction rotated -90 degrees about X, so local X always
        # points to the animal's right and +X rotation is "nose up".
        eb.align_roll(Vector((0, d.z, -d.y)) if abs(d.x) < 0.99 else Vector((0, 0, 1)))
    for bname, (h, t, parent, conn, deform) in a.bones.items():
        if parent:
            arm.edit_bones[bname].parent = arm.edit_bones[parent]
            arm.edit_bones[bname].use_connect = conn and (arm.edit_bones[parent].tail - arm.edit_bones[bname].head).length < 1e-4
    bpy.ops.object.mode_set(mode="POSE")
    for pb in rig.pose.bones:
        pb.rotation_mode = "XYZ"
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig


def build_body_mesh(a, rig, collection, name):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    keys = []
    for p in a.parts:
        if p[1] not in keys:
            keys.append(p[1])
    for k in keys:
        mesh.materials.append(bc.color_material(k))
    groups = [n for n, b in a.bones.items() if b[4]]
    for g in groups:
        obj.vertex_groups.new(name=g)
    bm = bmesh.new()
    deform = bm.verts.layers.deform.verify()
    bw = bm.edges.layers.float.new("bevel_weight_edge")
    for bone, col, xs, ys, zs, bevel in a.parts:
        size = Vector((xs[1] - xs[0], ys[1] - ys[0], zs[1] - zs[0])) * P
        if min(size) <= 0:
            continue
        c = Vector((sum(xs) / 2, sum(ys) / 2, sum(zs) / 2)) * P
        geom = bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(c) @ Matrix.Diagonal((*size, 1)))
        gi = groups.index(bone)
        for v in geom["verts"]:
            v[deform][gi] = 1.0
        for e in {e for v in geom["verts"] for e in v.link_edges}:
            e[bw] = min(1.0, bevel)
        for f in {f for v in geom["verts"] for f in v.link_faces}:
            f.material_index = keys.index(col)
            f.smooth = True
    bm.to_mesh(mesh)
    bm.free()
    bev = obj.modifiers.new("ToyBevel", "BEVEL")
    bev.width = 0.4 * P
    bev.segments = 3
    bev.limit_method = "WEIGHT"
    bev.harden_normals = True
    obj.parent = rig
    obj.modifiers.new("Armature", "ARMATURE").object = rig
    return obj


def build_animal(sid, location=(0, 0, 0), parent_collection=None, rot=0.0, name=None):
    """Build one animal. Returns (rig, body). The species' actions are made
    once and shared by every animal of that species."""
    a = SPECIES[sid]()
    name = name or sid
    coll = bpy.data.collections.new(a.label if not parent_collection else name)
    (parent_collection or bpy.context.scene.collection).children.link(coll)
    rig = build_rig(a, coll, f"rig_{name}")
    body = build_body_mesh(a, rig, coll, f"body_{name}")
    rig["species"] = sid
    rig["animal"] = a.label
    ensure_actions(a, rig)
    rest_pose(rig)
    assign_action(rig, f"{sid}_idle")
    rig.location = location
    rig.rotation_euler.z = math.radians(rot)
    return rig, body


# ---------------------------------------------------------------------------
# Animation
# ---------------------------------------------------------------------------
class Anim:
    """Keyframing helper for animal rigs. Angles in degrees, offsets in px."""

    def __init__(self, rig, name, length, cyclic=True):
        self.rig, self.length = rig, length
        act = bpy.data.actions.new(name)
        act.use_fake_user = True
        act.use_frame_range = True
        act.frame_start, act.frame_end = 1, length + 1 if cyclic else length
        act.use_cyclic = cyclic
        self.action, self.cyclic = act, cyclic
        rig.animation_data_create()
        rig.animation_data.action = act
        for pb in rig.pose.bones:
            pb.location = (0, 0, 0)
            pb.rotation_euler = (0, 0, 0)
            pb.keyframe_insert("location", frame=1, group=pb.name)
            pb.keyframe_insert("rotation_euler", frame=1, group=pb.name)

    def has(self, bone):
        return bone in self.rig.pose.bones

    def rot(self, bone, f, x=0.0, y=0.0, z=0.0):
        if not self.has(bone):
            return
        pb = self.rig.pose.bones[bone]
        pb.rotation_euler = (math.radians(x), math.radians(y), math.radians(z))
        pb.keyframe_insert("rotation_euler", frame=f, group=bone)

    def body(self, f, up=0.0, forward=0.0, side=0.0):
        """Body location: the body bone points forward, local Z is up."""
        pb = self.rig.pose.bones["body"]
        pb.location = (-side * P, forward * P, up * P)
        pb.keyframe_insert("location", frame=f, group="body")

    def finish(self):
        if self.cyclic:
            for fc in bc.channelbag(self.action, self.rig).fcurves:
                fc.modifiers.new("CYCLES")
        return self.action


def cycle(anim, keys, fn):
    for i in range(keys + 1):
        fn(1 + anim.length * i / keys, (i % keys) / keys)


TAU = 2 * math.pi


def spread(names, total, fn_each):
    """Spread a rotation over a chain: fn_each(i, share) for each bone."""
    n = max(1, len(names))
    for i, b in enumerate(names):
        fn_each(i, b, total / n)


def quad_actions(a, rig):
    sid = a.id
    leg_phase = {("back", "L"): 0.0, ("front", "L"): 0.25, ("back", "R"): 0.5, ("front", "R"): 0.75}

    # --- idle ---------------------------------------------------------------
    m = Anim(rig, f"{sid}_idle", 96)

    def idle(f, t):
        s = math.sin(TAU * t)
        m.body(f, up=0.25 * s * a.size)
        for i, b in enumerate(a.neck):
            m.rot(b, f, x=2 * s)
        m.rot("head", f, x=-3 * s, z=18 * math.sin(TAU * t + 0.6))
        for i, b in enumerate(a.tail):
            m.rot(b, f, x=4 * s, z=12 * math.sin(2 * TAU * t + i * 0.8))
        for i, b in enumerate(a.trunk):
            m.rot(b, f, x=10 + 12 * math.sin(TAU * t + i * 0.7), z=6 * math.sin(TAU * t))
        for b, sg in zip(a.ears, (1, -1)):
            m.rot(b, f, z=sg * (8 + 10 * max(0.0, math.sin(4 * TAU * t)) ** 8))
    cycle(m, 16, idle)
    m.finish()

    # --- walk ---------------------------------------------------------------
    m = Anim(rig, f"{sid}_walk", a.walk_len)

    def walk(f, t):
        for up, lo, grp, side in a.legs:
            ph = TAU * (t + leg_phase[(grp, side)])
            m.rot(up, f, x=a.stride * math.sin(ph))
            m.rot(lo, f, x=-a.stride * 1.2 * max(0.0, math.cos(ph)))
        m.body(f, up=-0.3 * abs(math.cos(2 * TAU * t)) * a.size)
        m.rot("body", f, y=2 * math.sin(TAU * t))
        for b in a.neck:
            m.rot(b, f, x=3 * math.sin(2 * TAU * t))
        m.rot("head", f, x=-3 * math.sin(2 * TAU * t))
        for i, b in enumerate(a.tail):
            m.rot(b, f, z=10 * math.sin(TAU * t + i * 0.9))
        for i, b in enumerate(a.trunk):
            m.rot(b, f, x=12 + 10 * math.sin(TAU * t + i * 0.6))
    cycle(m, 16, walk)
    m.finish()

    # --- run (bound / gallop) -------------------------------------------------
    m = Anim(rig, f"{sid}_run", max(12, int(a.walk_len * 0.5)))
    run_phase = {("front", "L"): 0.0, ("front", "R"): 0.08, ("back", "L"): 0.5, ("back", "R"): 0.58}

    def run(f, t):
        for up, lo, grp, side in a.legs:
            ph = TAU * (t + run_phase[(grp, side)])
            m.rot(up, f, x=(a.stride * 1.9) * math.sin(ph))
            m.rot(lo, f, x=-a.stride * 1.8 * max(0.0, math.cos(ph)))
        m.body(f, up=1.2 * a.size * math.sin(TAU * t))
        m.rot("body", f, x=6 * math.sin(TAU * t + 1.2))
        for b in a.neck:
            m.rot(b, f, x=-5 - 4 * math.sin(TAU * t))
        m.rot("head", f, x=4)
        for i, b in enumerate(a.tail):
            m.rot(b, f, x=-15, z=6 * math.sin(TAU * t + i))
        for i, b in enumerate(a.trunk):
            m.rot(b, f, x=25 + 10 * math.sin(TAU * t + i * 0.5))
    cycle(m, 8, run)
    m.finish()

    # --- eat (head down, chewing) --------------------------------------------
    m = Anim(rig, f"{sid}_eat", 48)

    def eat(f, t):
        for b in a.neck:
            m.rot(b, f, x=-a.graze / max(1, len(a.neck)))
        m.rot("head", f, x=-10 + 4 * math.sin(2 * TAU * t))
        if a.jaw:
            m.rot(a.jaw, f, x=-6 * max(0.0, math.sin(4 * TAU * t)))
        for i, b in enumerate(a.trunk):
            m.rot(b, f, x=40 * (i + 1) * max(0.0, math.sin(TAU * t)) / len(a.trunk) + 5)
        for up, lo, grp, side in a.legs:
            m.rot(up, f, x=6 if grp == "front" else -4)
        for i, b in enumerate(a.tail):
            m.rot(b, f, z=10 * math.sin(TAU * t + i))
    cycle(m, 8, eat)
    m.finish()

    # --- rest (lying down) ---------------------------------------------------
    m = Anim(rig, f"{sid}_rest", 64)

    def rest(f, t):
        s = math.sin(TAU * t)
        m.body(f, up=-(a.belly - 0.6) + 0.15 * s)
        for up, lo, grp, side in a.legs:
            m.rot(up, f, x=80 if grp == "front" else -80, z=(4 if side == "L" else -4))
            m.rot(lo, f, x=0)
        for b in a.neck:
            m.rot(b, f, x=-6)
        m.rot("head", f, x=4 + 2 * s, z=8)
        for i, b in enumerate(a.tail):
            m.rot(b, f, x=10, z=15 + 5 * math.sin(TAU * t + i))
        for b in a.trunk:
            m.rot(b, f, x=25)
    cycle(m, 4, rest)
    m.finish()

    # --- call: roar / snap / trumpet -----------------------------------------
    if "call" in a.extra_actions:
        m = Anim(rig, f"{sid}_call", 48, cyclic=False)
        for f, lift, jaw, trunk in ((1, 0, 0, 0), (10, -8, -4, 10), (18, 14, -32, 70), (34, 14, -32, 75),
                                    (42, 2, -3, 15), (48, 0, 0, 0)):
            for b in a.neck:
                m.rot(b, f, x=lift / max(1, len(a.neck)))
            m.rot("head", f, x=lift * 0.6)
            if a.jaw:
                m.rot(a.jaw, f, x=jaw)
            for i, b in enumerate(a.trunk):
                m.rot(b, f, x=trunk * (0.6 + 0.4 * i))
            for b, sg in zip(a.ears, (1, -1)):
                m.rot(b, f, z=sg * abs(jaw) * 0.6 + sg * trunk * 0.3)
        m.finish()


def bird_actions(a, rig):
    sid = a.id
    waddle = getattr(a, "waddle", False)
    m = Anim(rig, f"{sid}_idle", 96)

    def idle(f, t):
        s = math.sin(TAU * t)
        m.body(f, up=0.15 * s * a.size)
        m.rot("head", f, z=25 * math.sin(TAU * t + 0.5), x=4 * math.sin(2 * TAU * t))
        for b in a.neck:
            m.rot(b, f, x=2 * s)
        for b, sg in zip(a.wings, (-1, 1)):
            m.rot(b, f, y=sg * 3 * max(0.0, math.sin(3 * TAU * t)))
        for b in a.tail:
            m.rot(b, f, z=6 * math.sin(2 * TAU * t))
        if getattr(a, "one_leg", False):                       # flamingo stands on one leg
            m.rot("leg_upper.R", f, x=55)
            m.rot("leg_lower.R", f, x=-130)
            m.body(f, up=0.15 * s, side=-0.6)
    cycle(m, 16, idle)
    m.finish()

    m = Anim(rig, f"{sid}_walk", a.walk_len)

    def walk(f, t):
        s = math.sin(TAU * t)
        for up, lo, grp, side in a.legs:
            sg = 1 if side == "L" else -1
            ph = TAU * t + (0 if sg > 0 else math.pi)
            m.rot(up, f, x=a.stride * math.sin(ph))
            m.rot(lo, f, x=-a.stride * 1.3 * max(0.0, math.cos(ph)))
        m.body(f, up=-0.3 * abs(math.cos(TAU * t)) * a.size, side=(0.5 * s if waddle else 0))
        m.rot("body", f, y=(10 if waddle else 2) * s)
        for b in a.neck:
            m.rot(b, f, x=6 * math.sin(2 * TAU * t))
        m.rot("head", f, x=-5 * math.sin(2 * TAU * t))
        for b, sg in zip(a.wings, (-1, 1)):
            m.rot(b, f, y=sg * (25 if waddle else 3))
    cycle(m, 16, walk)
    m.finish()

    m = Anim(rig, f"{sid}_flap", 24)

    def flap(f, t):
        s = math.sin(TAU * 2 * t)
        for b, sg in zip(a.wings, (-1, 1)):
            m.rot(b, f, y=sg * (45 + 40 * s), x=10)
        m.body(f, up=0.6 * a.size * max(0.0, s))
        m.rot("head", f, x=8)
        for b in a.neck:
            m.rot(b, f, x=6)
    cycle(m, 12, flap)
    m.finish()

    m = Anim(rig, f"{sid}_peck", 32)

    def peck(f, t):
        down = max(0.0, math.sin(2 * TAU * t)) ** 2
        n = max(1, len(a.neck))
        for b in a.neck:
            m.rot(b, f, x=-55 * down / n * (2 if n == 1 else 1))
        m.rot("body", f, x=-10 * down)
        m.rot("head", f, x=-25 * down)
    cycle(m, 16, peck)
    m.finish()


def hopper_actions(a, rig):
    sid = a.id
    m = Anim(rig, f"{sid}_idle", 96)

    def idle(f, t):
        s = math.sin(TAU * t)
        m.body(f, up=0.2 * s)
        m.rot("head", f, z=20 * math.sin(TAU * t + 0.4))
        for b, sg in zip(a.ears, (1, -1)):
            m.rot(b, f, z=sg * 8 * math.sin(3 * TAU * t), x=-5)
        for b in a.arms:
            m.rot(b, f, x=8 * s)
        for i, b in enumerate(a.tail):
            m.rot(b, f, z=4 * math.sin(TAU * t + i))
    cycle(m, 16, idle)
    m.finish()

    m = Anim(rig, f"{sid}_hop", 24)

    def hop(f, t):
        air = max(0.0, math.sin(TAU * t))
        crouch = max(0.0, -math.sin(TAU * t))
        m.body(f, up=10 * air - 2.5 * crouch, forward=0)
        m.rot("body", f, x=-18 * air + 6 * crouch)
        for up, lo, grp, side in a.legs:
            m.rot(up, f, x=20 * crouch - 35 * air)
            m.rot(lo, f, x=-25 * crouch + 25 * air)
        for i, b in enumerate(a.tail):
            m.rot(b, f, x=-20 * air + 10 * crouch)
        for b in a.arms:
            m.rot(b, f, x=20 * air)
        m.rot("head", f, x=15 * air)
    cycle(m, 12, hop)
    m.finish()

    m = Anim(rig, f"{sid}_eat", 48)

    def eat(f, t):
        m.body(f, up=-4)
        m.rot("body", f, x=-45)
        for up, lo, grp, side in a.legs:
            m.rot(up, f, x=50)
            m.rot(lo, f, x=-25)
        for b in a.arms:
            m.rot(b, f, x=35)
        m.rot("head", f, x=-10 + 5 * math.sin(2 * TAU * t))
        for b in a.neck:
            m.rot(b, f, x=-15)
        for i, b in enumerate(a.tail):
            m.rot(b, f, x=30)
    cycle(m, 8, eat)
    m.finish()


def action_names(sid):
    return sorted(a.name[len(sid) + 1:] for a in bpy.data.actions if a.name.startswith(sid + "_")
                  and a.name[len(sid) + 1:] in ("idle", "walk", "run", "eat", "rest", "call", "flap", "peck", "hop"))


def ensure_actions(a, rig):
    if f"{a.id}_idle" in bpy.data.actions:
        return
    {"quad": quad_actions, "bird": bird_actions, "hopper": hopper_actions}[a.kind](a, rig)


def assign_action(rig, name):
    act = bpy.data.actions[name]
    rig.animation_data_create()
    rig.animation_data.action = act
    if rig.animation_data.action_slot is None and len(act.slots):
        rig.animation_data.action_slot = act.slots[0]


def play(rig, name, offset=0, frames=1000):
    """Loop an action through the NLA, starting `offset` frames into its
    cycle, so a herd sharing one action doesn't move in lockstep."""
    act = bpy.data.actions[name]
    ad = rig.animation_data_create()
    ad.action = None
    for t in list(ad.nla_tracks):
        ad.nla_tracks.remove(t)
    length = act.frame_range[1] - act.frame_range[0]
    track = ad.nla_tracks.new()
    track.name = name
    strip = track.strips.new(name, int(1 - offset % length), act)
    if hasattr(strip, "action_slot") and len(act.slots):
        strip.action_slot = act.slots[0]
    strip.repeat = math.ceil((frames + length) / length)
    strip.extrapolation = "HOLD"
    return strip


def rest_pose(rig):
    if rig.animation_data:
        rig.animation_data.action = None
    for pb in rig.pose.bones:
        pb.location = (0, 0, 0)
        pb.rotation_euler = (0, 0, 0)


def export_glb(rig, body, path):
    """One glTF animation clip per action of the species."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    sid = rig["species"]
    ad = rig.animation_data
    ad.action = None
    tracks = []
    for base in action_names(sid):
        act = bpy.data.actions[f"{sid}_{base}"]
        tr = ad.nla_tracks.new()
        tr.name = base
        st = tr.strips.new(base, int(act.frame_start), act)
        if getattr(st, "action_slot", 1) is None and len(act.slots):
            st.action_slot = act.slots[0]
        tr.mute = True
        tracks.append(tr)
    for o in bpy.context.view_layer.objects:
        o.select_set(o in (rig, body))
    loc, rot = rig.location.copy(), rig.rotation_euler.copy()
    rig.location, rig.rotation_euler = (0, 0, 0), (0, 0, 0)
    bpy.ops.export_scene.gltf(filepath=os.path.abspath(path), export_format="GLB", use_selection=True,
                              export_apply=True, export_animation_mode="NLA_TRACKS")
    rig.location, rig.rotation_euler = loc, rot
    for tr in tracks:
        ad.nla_tracks.remove(tr)
    assign_action(rig, f"{sid}_idle")


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--species", default="lion", choices=sorted(SPECIES))
    p.add_argument("--save")
    p.add_argument("--export")
    args = p.parse_args(argv)
    bc.clear_scene()
    rig, body = build_animal(args.species)
    bc.build_scene("EEVEE")
    if args.export:
        export_glb(rig, body, args.export)
    if args.save:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.save))


if __name__ == "__main__":
    main()
