"""
Posing, face, lip sync and the clay man's built-in actions.

    import animate as A
    A.pose(rig, A.EXPRESSIONS["happy"], frame=10)       # key a face
    A.say(rig, "Morning! Big news today.", start=20)    # lip sync from text
    A.say(rig, cues="line.tsv", start=20)               # ... or from Rhubarb

A pose is a dict of bone name -> rotation in degrees (x, y, z), or a dict
with "rot" / "loc", plus "face": {property: value} for the face shapes.
`sym()` writes a .L pose and its mirror for .R (X kept, Y and Z flipped,
which is how these bones mirror; see rig.py for what each axis does).
"""

import json
import math
import re

import bpy

from rig import FACE_PROPS

# ---------------------------------------------------------------------------
# Keying
# ---------------------------------------------------------------------------
LR_FLIP = (1, -1, -1)


def sym(**bones):
    """sym(upper_arm=(10, 0, -35)) -> {"upper_arm.L": ..., "upper_arm.R": mirrored}."""
    out = {}
    for name, v in bones.items():
        rot, loc = (v.get("rot"), v.get("loc")) if isinstance(v, dict) else (v, None)
        for s, k in (("L", 1), ("R", -1)):
            e = {}
            if rot is not None:
                # eyes turn together (a mirrored turn would make them diverge)
                flip = (1, 1, 1) if name == "eye" else LR_FLIP
                e["rot"] = tuple(a * (f if k < 0 else 1) for a, f in zip(rot, flip))
            if loc is not None:
                e["loc"] = (loc[0] * k, loc[1], loc[2])
            out[f"{name}.{s}"] = e
    return out


def merge(*poses):
    out = {}
    for p in poses:
        for k, v in p.items():
            if k == "face":
                out.setdefault("face", {}).update(v)
            else:
                out[k] = v
    return out


def rest(rig):
    for pb in rig.pose.bones:
        pb.rotation_euler = (0, 0, 0)
        pb.location = (0, 0, 0)
    for p in FACE_PROPS:
        rig.pose.bones["face"][p] = 0.0


def pose(rig, p, frame=None, keys=True):
    """Apply pose `p` on top of the current one; key it at `frame`."""
    pbs = rig.pose.bones
    for name, v in p.items():
        if name == "face":
            for prop, val in v.items():
                pbs["face"][prop] = float(val)
                if frame is not None and keys:
                    pbs["face"].keyframe_insert(f'["{prop}"]', frame=frame, group="face")
            continue
        pb = pbs[name]
        rot, loc = (v.get("rot"), v.get("loc")) if isinstance(v, dict) else (v, None)
        if rot is not None:
            pb.rotation_euler = [math.radians(a) for a in rot]
            if frame is not None and keys:
                pb.keyframe_insert("rotation_euler", frame=frame, group=name)
        if loc is not None:
            pb.location = loc
            if frame is not None and keys:
                pb.keyframe_insert("location", frame=frame, group=name)


def key_all(rig, frame):
    """Key every bone and face property where it is now."""
    for pb in rig.pose.bones:
        pb.keyframe_insert("rotation_euler", frame=frame, group=pb.name)
        pb.keyframe_insert("location", frame=frame, group=pb.name)
    for prop in FACE_PROPS:
        rig.pose.bones["face"].keyframe_insert(f'["{prop}"]', frame=frame, group="face")


# ---------------------------------------------------------------------------
# Poses
# ---------------------------------------------------------------------------
FINGERS = ("index", "middle", "ring", "pinky")


def hand(curl=12, thumb=8, spread=0.0):
    """Both hands: each finger joint curled `curl` degrees."""
    p = {}
    for i, f in enumerate(FINGERS):
        fan = (i - 1.5) * spread
        p.update(sym(**{f"{f}_01": (curl, 0, fan), f"{f}_02": (curl * 1.2, 0, 0)}))
    p.update(sym(thumb_01=(thumb, 0, 0), thumb_02=(thumb, 0, 0)))
    return p


def one_hand(side, curl=12, thumb=8):
    return {k: v for k, v in hand(curl, thumb).items() if k.endswith("." + side)}


def point_hand(side):
    p = one_hand(side, 85, 40)
    p[f"index_01.{side}"] = (0, 0, 0)
    p[f"index_02.{side}"] = (0, 0, 0)
    return p


RELAXED = merge(sym(upper_arm=(4, 0, -37), forearm=(14, 0, 0), hand=(0, 0, 0)), hand(14, 10))

EXPRESSIONS = {
    "neutral": {},
    "happy": merge(sym(brow={"loc": (0, 0, 0.003)}, lid=(8, 0, 0)), {"face": {"smile": 0.5, "beam": 0.55},
                                                                    "jaw": (3, 0, 0)}),
    "laugh": merge(sym(brow={"loc": (0, 0, 0.004)}, lid=(32, 0, 0)), {"face": {"smile": 0.4, "beam": 1.0},
                                                                     "jaw": (11, 0, 0)}),
    "surprised": merge(sym(brow={"loc": (0, 0, 0.009)}, lid=(-16, 0, 0)), {"face": {"pucker": 0.5},
                                                                           "jaw": (10, 0, 0)}),
    "sad": merge(sym(brow={"rot": (0, -16, 0), "loc": (0, 0, 0.002)}, lid=(16, 0, 0)), {"face": {"frown": 0.9}}),
    "angry": merge(sym(brow={"rot": (0, 16, 0), "loc": (0, 0, -0.004)}, lid=(14, 0, 0)),
                   {"face": {"frown": 0.5, "wide": 0.8, "sneer": 0.6}, "jaw": (2, 0, 0)}),
    "worried": merge(sym(brow={"rot": (0, -12, 0), "loc": (0, 0, 0.004)}, lid=(-4, 0, 0)),
                     {"face": {"frown": 0.4, "pucker": 0.2}}),
    "scared": merge(sym(brow={"rot": (0, -10, 0), "loc": (0, 0, 0.008)}, lid=(-15, 0, 0)),
                    {"face": {"wide": 1.0, "frown": 0.5}, "jaw": (4, 0, 0)}),
    "sleepy": merge(sym(brow={"loc": (0, 0, -0.002)}, lid=(38, 0, 0)), {"face": {"press": 0.3}}),
    "determined": merge(sym(brow={"rot": (0, 8, 0), "loc": (0, 0, -0.002)}, lid=(9, 0, 0)), {"face": {"press": 0.7}}),
    "wink": {"lid.L": (78, 0, 0), "brow.L": {"loc": (0, 0, -0.003)}, "brow.R": {"loc": (0, 0, 0.003)},
             "face": {"smirk": 1.0}},
    "confused": {"brow.L": {"loc": (0, 0, 0.008)}, "brow.R": {"rot": (0, 10, 0), "loc": (0, 0, -0.002)},
                 "face": {"smirk": 0.5, "frown": 0.2}},
    "blink": sym(lid=(78, 0, 0)),
    "look_left": sym(eye=(0, 0, 20)), "look_right": sym(eye=(0, 0, -20)),
    "look_up": merge(sym(eye=(14, 0, 0), lid=(-8, 0, 0))), "look_down": merge(sym(eye=(-16, 0, 0), lid=(14, 0, 0))),
}

# Mouth shapes, named as in the Blockworld lip sync (Rhubarb letters A-H and
# extra expression mouths): jaw opening in degrees and face shapes.
MOUTHS = {
    "rest": (0, {}),
    "mbp": (0, {"press": 1.0}),
    "ee": (3, {"wide": 0.8, "smile": 0.2}),
    "eh": (7, {"wide": 0.35}),
    "aa": (12, {"wide": 0.2}),
    "oh": (9, {"pucker": 0.55}),
    "oo": (4, {"pucker": 1.0}),
    "fv": (2, {"press": 0.5, "wide": 0.3, "sneer": 0.2}),
    "l": (6, {"wide": 0.25}),
    "smile": (0, {"smile": 1.0}),
    "grin": (5, {"beam": 1.0, "smile": 0.3}),
    "frown": (0, {"frown": 1.0}),
    "o": (10, {"pucker": 0.75}),
    "flat": (0, {"press": 0.5}),
    "smirk": (0, {"smirk": 1.0}),
    "grimace": (3, {"wide": 1.0, "frown": 0.6}),
    "wavy": (1, {"frown": 0.4, "pucker": 0.2}),
}
MOUTH_PROPS = ("smile", "beam", "frown", "smirk", "wide", "pucker", "press", "sneer")


def mouth(name, base=None):
    """The pose for one mouth shape (every mouth property set, so shapes
    replace each other cleanly). `base` blends an expression's mouth under
    the speech shape."""
    jaw, props = MOUTHS[name]
    face = {p: 0.0 for p in MOUTH_PROPS}
    for k, v in (base or {}).items():
        face[k] = v * 0.6
    for k, v in props.items():
        face[k] = max(face.get(k, 0), v) if k not in ("press", "pucker") else v
    return {"jaw": (jaw, 0, 0), "face": face}


# ---------------------------------------------------------------------------
# Lip sync
# ---------------------------------------------------------------------------
RHUBARB = {"A": "mbp", "B": "ee", "C": "eh", "D": "aa", "E": "oh", "F": "oo", "G": "fv", "H": "l", "X": "rest"}
_RULES = [
    ("ough", "oh"), ("augh", "aa"), ("tion", "ee"),
    ("ee", "ee"), ("ea", "ee"), ("ie", "ee"), ("ey", "ee"), ("oo", "oo"), ("ou", "oo"), ("ow", "oh"),
    ("oa", "oh"), ("oi", "oh"), ("au", "oh"), ("aw", "oh"), ("ai", "eh"), ("ay", "eh"), ("ue", "oo"),
    ("th", "l"), ("sh", "ee"), ("ch", "ee"), ("ph", "fv"), ("wh", "oo"), ("ck", "ee"), ("ng", "ee"),
    ("qu", "oo"), ("er", "oh"), ("ar", "aa"), ("or", "oh"),
    ("a", "aa"), ("e", "eh"), ("i", "eh"), ("o", "oh"), ("u", "eh"), ("y", "ee"),
    ("m", "mbp"), ("b", "mbp"), ("p", "mbp"), ("f", "fv"), ("v", "fv"), ("w", "oo"), ("l", "l"),
    ("r", "oh"), ("s", "ee"), ("z", "ee"), ("t", "ee"), ("d", "ee"), ("n", "ee"), ("k", "ee"),
    ("g", "ee"), ("c", "ee"), ("j", "ee"), ("x", "ee"), ("h", None), ("q", "oo"),
]
_VOWELS = {"aa", "eh", "oh", "oo"}
_PAUSE = {",": 5, ";": 6, ":": 6, ".": 9, "!": 9, "?": 9, "-": 4}


def text_cues(text, fps=24, rate=11.0):
    """A line of text -> [(seconds, mouth), ...] (vowels held 1.6x longer)."""
    cues, t = [], 0.0
    beat = 1.0 / rate
    for token in re.findall(r"[A-Za-z']+|[,.;:!?-]", text):
        if token in _PAUSE:
            cues.append((t, "rest"))
            t += _PAUSE[token] / fps
            continue
        word = token.lower().replace("'", "")
        if word.endswith("e") and len(word) > 2 and word[-2] not in "aeiouy":
            word = word[:-1]
        i = 0
        while i < len(word):
            for key, shape in _RULES:
                if word.startswith(key, i):
                    i += len(key)
                    if shape:
                        if cues and cues[-1][1] == shape and cues[-1][0] >= t - beat * 1.7:
                            t += beat * 0.5
                        else:
                            cues.append((t, shape))
                            t += beat * (1.6 if shape in _VOWELS else 1.0)
                    break
            else:
                i += 1
        t += beat * 0.4
    cues.append((t, "rest"))
    return cues


def read_cues(path):
    """Rhubarb Lip Sync output (.tsv or .json) -> [(seconds, mouth), ...]."""
    with open(path, encoding="utf-8") as fh:
        data = fh.read()
    if path.lower().endswith(".json"):
        return [(c["start"], RHUBARB[c["value"]]) for c in json.loads(data)["mouthCues"]]
    cues = []
    for line in data.splitlines():
        parts = line.strip().split()
        if len(parts) >= 2 and parts[1] in RHUBARB:
            cues.append((float(parts[0]), RHUBARB[parts[1]]))
    return cues


def say(rig, text=None, start=1, end=None, cues=None, expression=None, fps=None):
    """Key the jaw and mouth shapes for a line into the rig's current
    action, starting at `start`. Clay mouths ease between shapes over two
    frames, so speech looks sculpted, not snapped. Returns the end frame."""
    sc = bpy.context.scene
    fps = fps or sc.render.fps / sc.render.fps_base
    if cues is None:
        cues = text_cues(text, fps)
        if end is not None and cues[-1][0] > 0:
            k = (end - start) / fps / cues[-1][0]
            cues = [(t * k, m) for t, m in cues]
    elif isinstance(cues, str):
        cues = read_cues(cues)
    base = {}
    if expression:
        ex = EXPRESSIONS[expression]
        pose(rig, {k: v for k, v in ex.items() if k not in ("jaw",)}, start)
        base = ex.get("face", {})
    last_f = None
    for t, m in cues:
        f = start + round(t * fps)
        if last_f is not None and f <= last_f:
            f = last_f + 1
        pose(rig, mouth(m, base), f)
        last_f = f
    return last_f


# ---------------------------------------------------------------------------
# Actions
# ---------------------------------------------------------------------------
def new_action(rig, name, length):
    rest(rig)
    ad = rig.animation_data or rig.animation_data_create()
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    ad.action = act
    act.frame_start, act.frame_end = 1, length
    act.use_frame_range = True
    act.use_cyclic = name in CYCLIC
    pose(rig, RELAXED, None, keys=False)
    key_all(rig, 1)
    return act


def blink(rig, f):
    for fr, a in ((f - 1, 0), (f + 1, 78), (f + 3, 78), (f + 5, 0)):
        pose(rig, sym(lid=(a, 0, 0)), fr)


CYCLIC = {"idle", "walk", "talk", "sit"}


def act_idle(rig):
    new_action(rig, "idle", 96)
    for f, b in ((1, 0), (49, 1), (97, 0)):
        pose(rig, merge({"chest": (1.5 * b, 0, 0), "spine": (0, 0, 0), "head": (-1.5 * b, 2 * b, 0)},
                        sym(upper_arm=(4 + 2 * b, 0, -37 + b), forearm=(14 + 3 * b, 0, 0))), f)
    pose(rig, sym(eye=(0, 0, 0)), 30)
    pose(rig, sym(eye=(0, 0, 12)), 34)
    pose(rig, sym(eye=(0, 0, 12)), 54)
    pose(rig, sym(eye=(0, 0, 0)), 58)
    blink(rig, 70)


def act_walk(rig):
    new_action(rig, "walk", 32)
    L = {1: (24, -4, 12, 2), 9: (2, -10, 2, -10), 17: (-18, -14, -14, 4), 25: (14, -58, -6, -12), 33: (24, -4, 12, 2)}
    for f, (th, sh, ft, ar) in L.items():
        g = f + 16 if f + 16 <= 33 else f - 16
        thR, shR, ftR, arR = L[g if g in L else 1]
        bob = {1: -0.015, 9: 0.012, 17: -0.015, 25: 0.012, 33: -0.015}[f]
        pose(rig, {"thigh.L": (th, 0, 0), "shin.L": (sh, 0, 0), "foot.L": (ft, 0, 0),
                   "thigh.R": (thR, 0, 0), "shin.R": (shR, 0, 0), "foot.R": (ftR, 0, 0),
                   "upper_arm.L": (-th * 0.7, 0, -37), "upper_arm.R": (-thR * 0.7, 0, 37),
                   "forearm.L": (18 + max(0, -th) * 0.6, 0, 0), "forearm.R": (18 + max(0, -thR) * 0.6, 0, 0),
                   "hips": {"rot": (0, th * 0.25, 0), "loc": (0, bob, 0)},
                   "chest": (3, -th * 0.35, 0), "head": (-2, th * 0.1, 0)}, f)


def gesture_beats(rig, beats):
    """beats: [(frame, pose)], held between keys."""
    for f, p in beats:
        pose(rig, p, f)


def act_talk(rig):
    new_action(rig, "talk", 120)
    open_l = merge(sym(upper_arm=(28, 0, -30)), {"forearm.L": (60, 0, 0), "forearm.R": (60, 0, 0),
                                                 "hand.L": (0, 0, 20), "hand.R": (0, 0, -20)}, hand(6, 0, 6))
    explain = merge(open_l, {"upper_arm.L": (40, 0, -22), "forearm.L": (75, 0, 0), "hand.L": (-15, 0, 30)})
    gesture_beats(rig, [
        (12, merge(open_l, {"head": (2, -4, 0)})),
        (30, merge(explain, {"head": (-3, 6, 3), "chest": (2, 3, 0)})),
        (48, merge(open_l, {"head": (4, -2, 0)})),
        (70, merge(sym(upper_arm=(36, 0, -24), forearm=(64, 0, 0)), hand(30, 20), {"head": (-2, 3, -2)})),
        (95, merge(open_l, {"head": (2, -5, 2)})),
        (120, RELAXED),
    ])
    say(rig, "So here's the thing, it isn't about the money. It's about doing it properly.", start=8, end=112)
    blink(rig, 52)


def act_wave(rig):
    new_action(rig, "wave", 60)
    up = {"clavicle.R": (0, 0, -6), "upper_arm.R": (0, 90, -48), "forearm.R": (100, 0, 0), "hand.R": (0, 0, 0)}
    for f, sw in ((10, 0), (18, 1), (26, -1), (34, 1), (42, -1), (50, 0)):
        p = merge(up, {"upper_arm.R": (0, 90, -48 - 9 * sw), "forearm.R": (100 + 14 * sw, 0, 0)}, one_hand("R", 2, 0), EXPRESSIONS["happy"],
                  {"head": (0, -5, 4)})
        pose(rig, p, f)
    pose(rig, merge(RELAXED, {"clavicle.R": (0, 0, 0), "head": (0, 0, 0), "upper_arm.R": (4, 0, 37)}, EXPRESSIONS["neutral"],
                    {"face": {"smile": 0.3}}, sym(brow={"loc": (0, 0, 0)}, lid=(0, 0, 0))), 60)


def act_point(rig):
    new_action(rig, "point", 48)
    p = merge({"upper_arm.R": (62, 0, -12), "forearm.R": (8, 0, 0), "hand.R": (0, 0, 0), "chest": (0, -10, 0),
               "head": (-2, -12, 0)}, point_hand("R"), EXPRESSIONS["determined"], sym(eye=(0, 0, -8)))
    pose(rig, p, 12)
    pose(rig, p, 38)
    pose(rig, merge(RELAXED, {"chest": (0, 0, 0), "head": (0, 0, 0)}, sym(eye=(0, 0, 0), brow={"loc": (0, 0, 0)},
                                                                          lid=(0, 0, 0)), {"face": {"press": 0}}), 48)


def act_shrug(rig):
    new_action(rig, "shrug", 48)
    p = merge(sym(clavicle=(0, 0, 14), upper_arm=(10, 0, -30), forearm=(70, 0, 0), hand=(0, 0, 30)), hand(4, 0, 10),
              {"head": (4, 0, 8), "neck": (0, 0, 2)}, EXPRESSIONS["confused"])
    pose(rig, p, 14)
    pose(rig, p, 30)
    pose(rig, merge(RELAXED, sym(clavicle=(0, 0, 0)), {"head": (0, 0, 0), "neck": (0, 0, 0)},
                    {"brow.L": {"loc": (0, 0, 0)}, "brow.R": {"rot": (0, 0, 0), "loc": (0, 0, 0)},
                     "face": {"smirk": 0, "frown": 0}}), 48)


def act_nod(rig):
    new_action(rig, "nod", 36)
    for f, a in ((6, 12), (12, -4), (18, 10), (24, -2), (36, 0)):
        pose(rig, {"head": (a, 0, 0), "neck": (a * 0.3, 0, 0), "face": {"smile": 0.4 if f < 36 else 0}}, f)


def act_think(rig):
    new_action(rig, "think", 72)
    p = merge({"upper_arm.R": (45, -60, 65), "forearm.R": (118, 0, 0), "hand.R": (-30, 0, 0),
               "upper_arm.L": (30, 0, -20), "forearm.L": (95, 50, 0)}, one_hand("R", 40, 20), one_hand("L", 20, 10),
              {"head": (6, 8, -6)}, sym(eye=(16, 0, 6), brow={"rot": (0, -8, 0), "loc": (0, 0, 0.003)}),
              {"face": {"press": 0.6, "smirk": 0.3}})
    pose(rig, p, 16)
    pose(rig, merge(p, {"head": (5, 10, -8)}), 56)
    blink(rig, 40)
    pose(rig, merge(RELAXED, {"head": (0, 0, 0), "upper_arm.R": (4, 0, 37), "hand.R": (0, 0, 0)},
                    sym(eye=(0, 0, 0), brow={"rot": (0, 0, 0), "loc": (0, 0, 0)}), {"face": {"press": 0, "smirk": 0}}),
         72)


SIT = merge(sym(thigh=(88, 0, -4), shin=(-88, 0, 0), foot=(0, 0, 0), upper_arm=(22, 0, -30), forearm=(40, 0, 0),
                hand=(10, 0, 0)), {"hips": {"rot": (-4, 0, 0), "loc": (0, -0.43, 0.04)}, "chest": (4, 0, 0)})


def act_sit(rig):
    new_action(rig, "sit", 48)
    for f, b in ((1, 0), (25, 1), (49, 0)):
        pose(rig, merge(SIT, {"chest": (4 + 2 * b, 0, 0), "head": (-2 * b, 3 * b, 0)}), f)
    blink(rig, 30)


def act_look_around(rig):
    new_action(rig, "look_around", 96)
    for f, y, e in ((12, 30, 18), (34, 30, 18), (50, -28, -18), (72, -28, -18), (88, 0, 0)):
        pose(rig, merge({"head": (0, y * 0.7, 0), "neck": (0, y * 0.3, 0), "chest": (0, y * 0.15, 0)},
                        sym(eye=(0, 0, e))), f)
    blink(rig, 42)


ACTIONS = [act_idle, act_walk, act_talk, act_wave, act_point, act_shrug, act_nod, act_think, act_sit,
           act_look_around]


def build_actions(rig):
    acts = []
    for fn in ACTIONS:
        fn(rig)
        act = rig.animation_data.action
        for fc in getattr(act, "fcurves", []) or []:
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"
        acts.append(act)
    rig.animation_data.action = None
    rest(rig)
    return acts
