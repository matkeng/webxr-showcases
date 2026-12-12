"""
The clay man's skeleton, skin weights and face controls.

Bones are rolled so their local axes mean the same thing everywhere:
  * spine, neck, head: +X bends forward, +Y turns to his left, +Z tilts to his right
  * legs: +X swings the thigh forward; the knee bends with -X; +X lifts the toes
  * arms (A-pose rest): +X swings forward, Z * side raises the arm outward
    (side = +1 for .L, -1 for .R), +X bends the elbow
  * fingers and thumb: +X curls towards the palm
  * jaw: +X opens; eyes: +X looks up, +Z looks to his left;
    upper lids: +X closes, -X opens wide
  * brows: location Z raises, rotation Y * side lifts the outer end

Face shape keys (smile.L/R, beam, frown.L/R, wide, pucker, press, sneer) are
driven by custom properties on the "face" bone, so a whole performance
(body, jaw, eyes, brows and mouth) lives in one armature action.
"""

import math

import bpy
import numpy as np
from mathutils import Vector

import model as M
from model import arm, fingers, headpt, mirror

SIDES = {"L": 1, "R": -1}
FACE_PROPS = ["smile", "beam", "frown", "smirk", "wide", "pucker", "press", "sneer"]


# ---------------------------------------------------------------------------
# Bones
# ---------------------------------------------------------------------------
def bone_table():
    """(name, head, tail, parent, roll target, weight radius)."""
    fwd, up, down = Vector((0, -1, 0)), Vector((0, 0, 1)), Vector((0, 0, -1))
    B = [
        ("root", (0, 0, 0), (0, 0.3, 0), None, up, 0),
        ("hips", (0, 0.01, 0.93), (0, 0.01, 1.04), "root", fwd, 0.15),
        ("spine", (0, 0.01, 1.04), (0, 0.0, 1.2), "hips", fwd, 0.15),
        ("chest", (0, 0.0, 1.2), (0, 0.008, 1.42), "spine", fwd, 0.17),
        ("neck", (0, 0.008, 1.42), (0, 0.012, 1.56), "chest", fwd, 0.06),
        ("head", (0, 0.012, 1.56), headpt(M.HEAD_TOP), "neck", fwd, 0.1),
        ("face", headpt((0, -0.06, 1.80)), headpt((0, -0.06, 1.84)), "head", fwd, 0),
        ("jaw", headpt(M.JAW[0]), headpt(M.JAW[1]), "head", down, 0),
    ]
    for s, side in SIDES.items():
        e = headpt(mirror(M.EYE, side))
        B += [
            (f"eye.{s}", e, e + Vector((0, -0.03, 0)), "head", up, 0),
            (f"lid.{s}", e, e + Vector((0, -0.025, 0)), "head", down, 0),
            (f"brow.{s}", headpt(mirror(M.BROW, side)), headpt(mirror(M.BROW, side)) + Vector((0, -0.025, 0)),
             "head", up, 0),
        ]
        S, E, W, d, w, n = arm(side)
        K = W + d * 0.088
        B += [
            (f"clavicle.{s}", mirror(M.CLAVICLE, side), S, "chest", fwd, 0.07),
            (f"upper_arm.{s}", S, E, f"clavicle.{s}", fwd, 0.06),
            (f"forearm.{s}", E, W, f"upper_arm.{s}", fwd, 0.05),
            (f"hand.{s}", W, K, f"forearm.{s}", n, 0.035),
        ]
        for f, pts in fingers(side).items():
            parent = f"hand.{s}"
            for i, (a, b) in enumerate(zip(pts, pts[1:])):
                nm = f"{f}_{i + 1:02d}.{s}"
                B.append((nm, a, b, parent, n, 0.011))
                parent = nm
        B += [
            (f"thigh.{s}", mirror(M.HIP, side), mirror(M.KNEE, side), "hips", fwd, 0.09),
            (f"shin.{s}", mirror(M.KNEE, side), mirror(M.ANKLE, side), f"thigh.{s}", fwd, 0.06),
            (f"foot.{s}", mirror(M.ANKLE, side), mirror(M.BALL, side), f"shin.{s}", up, 0.05),
            (f"toe.{s}", mirror(M.BALL, side), mirror(M.TOE, side), f"foot.{s}", up, 0.04),
        ]
    return B


def build_armature(coll):
    arm_data = bpy.data.armatures.new("clay_rig")
    rig = bpy.data.objects.new("clay_rig", arm_data)
    coll.objects.link(rig)
    rig.show_in_front = True
    arm_data.display_type = "STICK"
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones
    for name, h, t, parent, roll_to, _ in bone_table():
        b = eb.new(name)
        b.head, b.tail = Vector(h), Vector(t)
        b.align_roll(roll_to)
        if parent:
            b.parent = eb[parent]
            b.use_connect = (b.head - eb[parent].tail).length < 1e-4 and name not in ("head",)
        b.use_deform = name not in ("root", "face")
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in rig.pose.bones:
        pb.rotation_mode = "XYZ"
    face = rig.pose.bones["face"]
    for p in FACE_PROPS:
        face[p] = 0.0
        face.id_properties_ui(p).update(min=0.0, max=1.0, soft_min=0.0, soft_max=1.0,
                                        description=f"Face shape: {p}")
    # bone groups as collections, so animators can hide the fiddly ones
    cols = {n: arm_data.collections.new(n) for n in ("body", "face", "fingers")}
    for b in arm_data.bones:
        key = "fingers" if "_0" in b.name else ("face" if b.name.split(".")[0] in
                                                ("face", "jaw", "eye", "lid", "brow") else "body")
        cols[key].assign(b)
    return rig


# ---------------------------------------------------------------------------
# Skin weights
# ---------------------------------------------------------------------------
def seg_dist(V, a, b):
    a, b = np.asarray(a, np.float32), np.asarray(b, np.float32)
    ab = b - a
    t = np.clip(((V - a) @ ab) / max(float(ab @ ab), 1e-12), 0, 1)
    return np.linalg.norm(V - (a + t[:, None] * ab), axis=1)


def distance_weights(V, names, tau=0.22):
    """Weights from each vertex's distance to the bones in `names`
    (normalised by each bone's radius). A vertex is shared only between its
    nearest bone and that bone's parent and children, so the left knee never
    drags the right one along; the blend at each joint is a soft-min."""
    table = {b[0]: b for b in bone_table()}
    D = np.stack([seg_dist(V, table[n][1], table[n][2]) / table[n][5] for n in names])   # (nb, nv)
    idx = {n: i for i, n in enumerate(names)}
    fam = np.eye(len(names), dtype=bool)
    for n in names:
        p = table[n][3]
        if p in idx:
            fam[idx[n], idx[p]] = fam[idx[p], idx[n]] = True
    best = D.argmin(axis=0)
    W = np.exp(-(D - D.min(axis=0)) / tau) * fam[best].T
    W /= W.sum(axis=0)
    return {n: W[i] for i, n in enumerate(names)}


def assign(ob, weights):
    for name, w in weights.items():
        vg = ob.vertex_groups.get(name) or ob.vertex_groups.new(name=name)
        w = np.broadcast_to(np.asarray(w, np.float32), (len(ob.data.vertices),))
        nz = np.nonzero(w > 0.002)[0]
        for val in np.unique(np.round(w[nz], 3)):
            sel = nz[np.round(w[nz], 3) == val]
            vg.add(sel.tolist(), float(val), "REPLACE")


def head_space(V):
    pv = np.array(M.HEAD_PIVOT, np.float32)
    return pv + (V - pv - np.array(M.HEAD_OFFSET, np.float32)) / M.HEAD_SCALE


def jaw_weight(V):
    """How much of each vertex (head space) belongs to the lower jaw: below
    a line from the mouth slit back to the jaw hinge, and not the throat."""
    x, y, z = V[:, 0], V[:, 1], V[:, 2]
    line = M.MOUTH_Z + (y + 0.1) * 0.33 + np.maximum(0.0, np.abs(x) - 0.018) * 0.2
    jw = M.sdf.smoothstep(-0.005, 0.01, line - z)
    jw *= M.sdf.smoothstep(0.03, -0.015, y)                     # the front of the head only
    throat = M.sdf.smoothstep(-0.055, -0.02, y) * M.sdf.smoothstep(1.6, 1.575, z)
    return jw * (1 - throat)


def head_group_weights(V, jaw=True):
    Vh = head_space(V)
    neck = M.sdf.smoothstep(1.592, 1.565, Vh[:, 2]) * M.sdf.smoothstep(-0.07, -0.03, Vh[:, 1])
    jw = jaw_weight(Vh) if jaw else np.zeros(len(V), np.float32)
    jw = jw * (1 - neck)
    return {"head": 1 - jw - neck, "jaw": jw, "neck": neck}


SPINE = ["hips", "spine", "chest", "neck"]


def skin(rig, obs):
    body_bones = SPINE + [f"{b}.{s}" for s in SIDES for b in ("clavicle", "upper_arm", "forearm", "hand", "thigh",
                                                               "shin", "foot", "toe")]
    for name, ob in obs.items():
        V = np.array([v.co for v in ob.data.vertices], np.float32)
        base = name.split(".")[0]
        s = name.split(".")[1] if "." in name else None
        if name == "body":
            w = distance_weights(V, body_bones)
        elif base == "hand":
            names = [f"forearm.{s}", f"hand.{s}"] + [f"{f}_{i:02d}.{s}" for f in fingers(1) for i in (1, 2)]
            w = distance_weights(V, names, tau=0.18)
        elif name in ("vest", "belt", "tie", "collar", "placket", "buttons", "sleeves", "badge"):
            names = SPINE + [f"clavicle.{s}" for s in SIDES] + ([f"upper_arm.{s}" for s in SIDES]
                                                                if name in ("vest", "sleeves") else [])
            w = distance_weights(V, names, tau=0.3)
        elif name == "hems":
            w = distance_weights(V, ["hips", "spine"] + [f"{b}.{s}" for s in SIDES for b in ("thigh", "shin")])
        elif name in ("head", "beard"):
            w = head_group_weights(V)
        elif name.startswith("hair_") or name in ("teeth_upper", "glasses"):
            w = {"head": 1.0}
        elif name in ("teeth_lower", "tongue"):
            w = {"jaw": 1.0}
        elif base == "eye":
            # bone-parented, not skinned: the iris shader reads the eye's own
            # object space, which has to stay centred on the eyeball
            mw = ob.matrix_world.copy()
            ob.parent, ob.parent_type, ob.parent_bone = rig, "BONE", name
            bpy.context.view_layer.update()
            ob.matrix_world = mw
            continue
        elif base == "brow":
            w = {f"{base}.{s}": 1.0}
        elif base in ("lid_upper", "lash"):
            w = {f"lid.{s}": 1.0}
        elif base in ("lid_lower", "lashlow", "caruncle"):
            w = {"head": 1.0}
        else:
            raise KeyError(name)
        # bake object transforms (eyes and lids are placed with them) into the mesh
        ob.data.transform(ob.matrix_basis)
        ob.matrix_basis.identity()
        assign(ob, w)
        ob.parent = rig
        mod = ob.modifiers.new("rig", "ARMATURE")
        mod.object = rig
        if ob.modifiers.get("subsurf"):                       # deform first, then smooth
            bpy.context.view_layer.objects.active = ob
            bpy.ops.object.modifier_move_to_index(modifier="rig", index=0)


# ---------------------------------------------------------------------------
# Face shape keys
# ---------------------------------------------------------------------------
def falloff(Vh, c, r):
    d = np.linalg.norm(Vh - np.asarray(c, np.float32), axis=1)
    t = np.clip(1 - d / r, 0, 1)
    return t * t * (3 - 2 * t)


def face_offsets(Vh):
    """Head-space displacement fields for each shape key."""
    x, y, z = Vh[:, 0], Vh[:, 1], Vh[:, 2]
    mouth_c = (0, -0.1, M.MOUTH_Z)
    out = {}
    for s, side in SIDES.items():
        corner = (0.022 * side, -0.097, M.MOUTH_Z)
        f = falloff(Vh, corner, 0.03) * (x * side > -0.006)
        cheek = falloff(Vh, (0.04 * side, -0.085, 1.66), 0.035)
        out[f"smile.{s}"] = (f[:, None] * np.array([0.006 * side, 0.005, 0.0075])
                             + cheek[:, None] * np.array([0.001 * side, -0.002, 0.003]))
        out[f"frown.{s}"] = f[:, None] * np.array([0.0015 * side, 0.001, -0.0055])
    near = falloff(Vh, mouth_c, 0.034)
    out["wide"] = near[:, None] * np.stack([np.clip(x / 0.025, -1, 1) * 0.006, np.full_like(x, 0.0015),
                                            np.zeros_like(x)], 1)
    pk = falloff(Vh, mouth_c, 0.03)
    out["pucker"] = pk[:, None] * np.stack([-x * 0.45, np.full_like(x, -0.007), (M.MOUTH_Z - z) * 0.15], 1)
    lips = falloff(Vh, mouth_c, 0.022)
    out["press"] = lips[:, None] * np.stack([np.zeros_like(x), np.full_like(x, 0.0012), (M.MOUTH_Z - z) * 0.55], 1)
    # beam: a big open grin that shows the teeth (corners up and out, upper
    # lip lifted, lower lip dropped, cheeks pushed up)
    beam = np.zeros_like(Vh)
    for s, side in SIDES.items():
        corner = (0.022 * side, -0.097, M.MOUTH_Z)
        f = falloff(Vh, corner, 0.034) * (x * side > -0.004)
        beam += f[:, None] * np.array([0.0075 * side, 0.006, 0.0085])
        cheek = falloff(Vh, (0.045 * side, -0.07, 1.665), 0.04)
        beam += cheek[:, None] * np.array([0.0015 * side, -0.0025, 0.0045])
    front = M.sdf.smoothstep(-0.085, -0.095, y)
    upper = falloff(Vh, (0, -0.1, M.MOUTH_Z + 0.004), 0.024) * (z >= M.MOUTH_Z) * front
    lower = falloff(Vh, (0, -0.1, M.MOUTH_Z - 0.006), 0.026) * (z < M.MOUTH_Z) * front
    beam += upper[:, None] * np.array([0.0, -0.0005, 0.0045])
    beam += lower[:, None] * np.array([0.0, 0.0015, -0.006])
    out["beam"] = beam
    nose = falloff(Vh, (0, -0.105, 1.645), 0.028)
    out["sneer"] = nose[:, None] * np.array([0.0, 0.0005, 0.0045])
    return out


def add_shape_keys(ob):
    V = np.array([v.co for v in ob.data.vertices], np.float32)
    Vh = head_space(V)
    ob.shape_key_add(name="Basis", from_mix=False)
    for name, off in face_offsets(Vh).items():
        k = ob.shape_key_add(name=name, from_mix=False)
        k.data.foreach_set("co", (V + off.astype(np.float32) * M.HEAD_SCALE).ravel())
        k.slider_max = 1.0


def drive_shape_keys(rig, ob):
    """Each key follows the face bone's properties (smirk adds to smile.L)."""
    exprs = {"smile.L": "smile + smirk", "smile.R": "smile", "frown.L": "frown", "frown.R": "frown",
             "wide": "wide", "pucker": "pucker", "press": "press", "sneer": "sneer", "beam": "beam"}
    for key, expr in exprs.items():
        kb = ob.data.shape_keys.key_blocks[key]
        fc = kb.driver_add("value")
        drv = fc.driver
        drv.type = "SCRIPTED"
        drv.expression = f"min(1.0, {expr})"
        for p in FACE_PROPS:
            if p in expr:
                v = drv.variables.new()
                v.name = p
                v.targets[0].id = rig
                v.targets[0].data_path = f'pose.bones["face"]["{p}"]'


def build_rig(coll, obs):
    rig = build_armature(coll)
    faces = [n for n in ("head", "beard") if n in obs]
    for name in faces:
        add_shape_keys(obs[name])
    skin(rig, obs)
    for name in faces:
        drive_shape_keys(rig, obs[name])
    return rig
