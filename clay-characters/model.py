"""
The clay characters' sculpt: every part is a signed-distance shape (see
sdf.py) meshed into its own Blender object, plus materials in a modern clay
style (soft subsurface, fingerprint bump, knit and hair grooves).

Each character is an entry in CHARACTERS; configure(id) selects one before
building. They share one body and skeleton, and differ in face shape, eyes,
hair, colours and outfit.

Units are metres; a character stands at the origin facing -Y, about 1.85 m
tall. His left (".L") is +X.
"""

import math
import random

import bpy
import numpy as np
from mathutils import Matrix, Vector

import sdf
from sdf import (box, capsule, chain, ellipsoid, round_cone, smax, smin, sphere, ssub, union, vec)

SIDES = {"L": 1, "R": -1}

CHARACTERS = {
    # Ellis: dark rope-curl hair, cream shirt, olive knit vest, maroon tie
    "ellis": dict(
        spec=dict(name="Ellis", skin="#DDA886", lid="#D19777", lips="#C47E6C", hair="#3D3631", beard="#3A302A",
                  brows="#352C26", iris="#3D93DA", shirt="#E8D8B6", vest="#6C6A3A", tie="#5A2530",
                  trousers="#4B4239", belt="#3A2A20", shoes="#4A2E1E", buttons="#E8D8B6"),
        beard_on=False,          # True gives him a short clay beard and moustache
        vest_on=True, tie_on=True, glasses_on=False, buttons_on=False,
        eye=(0.0355, -0.0845, 1.707), eye_r=0.0142, brow=(0.035, -0.096, 1.737),
        brow_pts=((0.012, -0.0955, 1.7315), (0.028, -0.0975, 1.7375), (0.047, -0.0925, 1.738),
                  (0.061, -0.0825, 1.7335)), brow_r=(0.0052, 0.0058, 0.0049, 0.0032),
        # a slim oval face, a long straight narrow nose, almond eyes
        face=dict(face_r=(0.07, 0.077, 0.08), jaw=(0.043, 1.632, 0.022),
                  cheek=((0.044, -0.058, 1.685), (0.015, 0.012, 0.012)), chin=(0.026, 0.022, 0.022),
                  nose_r=0.0105, ear=(0.011, 0.021, 0.032),
                  nose=dict(bridge_top=(-0.0915, 1.729), bridge_end=(-0.119, 1.668), bridge_r=(0.0054, 0.0086),
                            tip=(-0.12, 1.6635), alae=(0.0099, -0.1055, 1.6595, 0.0074))),
        up_lid=67, low_lid=49,
        hair_style="mop", hair_styles=("mop", "curtains", "spiky", "quiff_fade", "shaggy"),
        hairline=[(0, 29), (25, 28), (50, 17), (66, -14), (78, -16), (86, 15), (102, 15), (118, -2), (145, -32),
                  (180, -36)],
    ),
    # Graham: silver hair swept up and back, black rectangular glasses, a big
    # friendly grin, wide jaw and round cheeks, blue button-up shirt
    "graham": dict(
        spec=dict(name="Graham", skin="#D98D62", lid="#CC7F58", lips="#BF6E5A", hair="#A39E97", beard="#A39E97",
                  brows="#62584F", iris="#3F7FC6", shirt="#4F7FC0", vest="#4F7FC0", tie="#4F7FC0",
                  trousers="#3B3E46", belt="#1F1F22", shoes="#2E2620", buttons="#DCE3EA", glasses="#141416"),
        beard_on=False,
        vest_on=False, tie_on=False, glasses_on=False, buttons_on=True,
        eye=(0.0355, -0.0845, 1.7065), eye_r=0.0142, brow=(0.035, -0.096, 1.736),
        brow_pts=((0.012, -0.0955, 1.7305), (0.028, -0.0975, 1.7355), (0.047, -0.0925, 1.7365),
                  (0.061, -0.0825, 1.7325)), brow_r=(0.0042, 0.0045, 0.0039, 0.0026),
        # a slim oval face, defined jaw, a long straight narrow nose,
        # almond eyes under a slightly hooded lid
        face=dict(face_r=(0.071, 0.077, 0.081), jaw=(0.044, 1.631, 0.022),
                  cheek=((0.045, -0.058, 1.684), (0.016, 0.012, 0.012)), chin=(0.026, 0.022, 0.022),
                  nose_r=0.0108, ear=(0.012, 0.022, 0.034),
                  nose=dict(bridge_top=(-0.0915, 1.728), bridge_end=(-0.1195, 1.668), bridge_r=(0.0056, 0.0088),
                            tip=(-0.1205, 1.6635), alae=(0.0102, -0.1055, 1.6595, 0.0076))),
        up_lid=67, low_lid=49,
        hair_style="swept", hair_styles=("swept", "side_part", "crew", "slick", "curly_top"),
        hairline=[(0, 31), (28, 29), (52, 17), (68, -2), (80, -10), (90, 10), (104, 10), (120, -6), (150, -30),
                  (180, -34)],
    ),
    # Finn: a boy with a short blonde crop, a round freckled face, a small
    # upturned nose and big blue eyes; child-sized, in a grey T-shirt and shorts
    "finn": dict(
        spec=dict(name="Finn", skin="#E9B08E", lid="#DDA082", lips="#CF8676", hair="#CDAA62", beard="#CDAA62",
                  brows="#BC9A60", iris="#5E93C4", shirt="#A6A8AC", vest="#A6A8AC", tie="#A6A8AC",
                  trousers="#2F3B5E", belt="#2F3B5E", shoes="#E6E2DA", buttons="#A6A8AC",
                  badge="#27357E", badge_trim="#F2F0EA", freckles="#B8774E"),
        beard_on=False, vest_on=False, tie_on=False, glasses_on=False, buttons_on=False,
        collar_on=False, belt_on=False, tee=True, shorts=True, badge_on=True,
        scale=0.74, head_scale=1.6, portrait_dist=1.36,          # about 1.4 m tall, with a child's larger head
        eye=(0.036, -0.0835, 1.7035), eye_r=0.015, brow=(0.036, -0.095, 1.736),
        brow_pts=((0.013, -0.0945, 1.7315), (0.029, -0.0965, 1.7375), (0.047, -0.092, 1.7375),
                  (0.06, -0.083, 1.733)), brow_r=(0.0034, 0.0038, 0.0033, 0.0022),
        # a round face with full cheeks, a small soft chin, a short upturned
        # nose and ears that stand out a little
        face=dict(face_r=(0.076, 0.077, 0.077), jaw=(0.047, 1.635, 0.024),
                  cheek=((0.046, -0.06, 1.678), (0.02, 0.015, 0.017)), chin=(0.024, 0.02, 0.019),
                  nose_r=0.0102, ear=(0.014, 0.022, 0.033),
                  nose=dict(bridge_top=(-0.087, 1.712), bridge_end=(-0.1055, 1.679), bridge_r=(0.005, 0.0088),
                            tip=(-0.109, 1.6745), alae=(0.0105, -0.1, 1.6695, 0.0078))),
        up_lid=62, low_lid=46,
        hair_style="crop", hair_styles=("crop", "spiky", "curtains", "mop", "side_part"),
        hairline=[(0, 27), (25, 26), (50, 18), (66, -6), (78, -10), (88, 14), (102, 14), (118, -2), (145, -28),
                  (180, -32)],
    ),
}
CHARACTER = "ellis"


def configure(cid):
    """Select the character that the shape functions and build_model() make."""
    c = CHARACTERS[cid]
    g = globals()
    g.update(CHARACTER=cid, SPEC=dict(c["spec"], beard_on=c["beard_on"], vest_on=c["vest_on"],
                                      tie_on=c["tie_on"], glasses_on=c["glasses_on"],
                                      buttons_on=c["buttons_on"], collar_on=c.get("collar_on", True),
                                      belt_on=c.get("belt_on", True), tee=c.get("tee", False),
                                      shorts=c.get("shorts", False), badge_on=c.get("badge_on", False)),
             SCALE=c.get("scale", 1.0), HEAD_SCALE=c.get("head_scale", 1.24),
             PORTRAIT_DIST=c.get("portrait_dist", 1.25),
             EYE=c["eye"], EYE_R=c["eye_r"], BROW=c["brow"], BROW_PTS=c["brow_pts"], BROW_RADII=c["brow_r"],
             FACE=c["face"], HAIR_STYLE=c["hair_style"], HAIR_STYLE_LIST=c["hair_styles"], HAIRLINE=c["hairline"],
             UP_LID_DEG=c.get("up_lid", 66), LOW_LID_DEG=c.get("low_lid", 47))
    _MATS.clear()


# ---------------------------------------------------------------------------
# Skeleton landmarks (shared by the sculpt and the rig)
# ---------------------------------------------------------------------------
def mirror(p, side):
    return Vector((p[0] * side, p[1], p[2]))


HIP, KNEE, ANKLE = (0.095, 0.0, 0.925), (0.10, -0.012, 0.505), (0.105, 0.03, 0.092)
BALL, TOE = (0.11, -0.085, 0.022), (0.115, -0.17, 0.022)
CLAVICLE, SHOULDER = (0.025, -0.01, 1.452), (0.185, 0.01, 1.442)
PELVIS, SPINE, CHEST, NECK, HEAD = (0, 0.01, 0.98), (0, 0.0, 1.1), (0, -0.002, 1.26), (0, 0.008, 1.47), \
    (0, 0.012, 1.615)
HEAD_TOP = (0, 0.014, 1.835)
JAW = ((0, 0.004, 1.662), (0, -0.088, 1.598))
LID_REST = 0            # degrees the upper lid tips forward at rest
HEAD_SCALE, HEAD_PIVOT = 1.24, Vector((0, 0.01, 1.56))   # a cartoon-sized head (set per character)
SCALE = 1.0                                              # whole-character scale (set per character)
HEAD_OFFSET = Vector((0, 0, -0.018))                     # ... sat a little lower on a shorter neck
MOUTH_Z = 1.632                                         # height of the closed lips' seam (head space)


def headpt(p):
    """Where a point sculpted in head space ends up once the head is scaled."""
    return HEAD_PIVOT + (Vector(p) - HEAD_PIVOT) * HEAD_SCALE + HEAD_OFFSET


def head_np(v):
    pv = np.array(HEAD_PIVOT, np.float32)
    return pv + (v - pv) * HEAD_SCALE + np.array(HEAD_OFFSET, np.float32)


def arm(side):
    """Shoulder, elbow, wrist, and the hand's frame: d along the hand, w
    across it towards the thumb, n out of the palm."""
    S = mirror(SHOULDER, side)
    E = S + Vector((0.70 * side, 0.02, -0.71)).normalized() * 0.285
    d = Vector((0.60 * side, -0.16, -0.78)).normalized()
    W = E + d * 0.255
    fwd = Vector((0, -1, 0))
    w = (fwd - d * d.dot(fwd)).normalized()
    n = side * d.cross(w)
    return S, E, W, d, w, n


FINGERS = {  # name: (offset across the knuckles, length)
    "index": (0.026, 0.074), "middle": (0.009, 0.081), "ring": (-0.009, 0.077), "pinky": (-0.025, 0.062),
}


def fingers(side):
    """Joint chains [base, middle, tip] for each finger and the thumb."""
    S, E, W, d, w, n = arm(side)
    K = W + d * 0.088
    out = {}
    for name, (o, L) in FINGERS.items():
        base = K + w * o
        mid = base + d * L * 0.55 + n * L * 0.06
        tip = mid + (d * 0.85 + n * 0.5).normalized() * L * 0.45
        out[name] = [base, mid, tip]
    t0 = W + d * 0.02 + w * 0.03 + n * 0.012
    dt = (d * 0.45 + w * 0.6 + n * 0.55).normalized()
    t1 = t0 + dt * 0.036
    t2 = t1 + (dt + n * 0.3).normalized() * 0.03
    out["thumb"] = [t0, t1, t2]
    return out


# ---------------------------------------------------------------------------
# Shapes
# ---------------------------------------------------------------------------
def torso_core(P):
    chest = ellipsoid(P, (0, 0.005, 1.31), (0.172, 0.115, 0.165))
    belly = ellipsoid(P, (0, 0.0, 1.12), (0.152, 0.105, 0.135))
    pelvis = ellipsoid(P, (0, 0.012, 0.955), (0.165, 0.112, 0.12))
    shoulders = capsule(P, (-0.165, 0.01, 1.425), (0.165, 0.01, 1.425), 0.068)
    return union(chest, belly, pelvis, shoulders, k=0.06)


def leg(P, side):
    h, k, a = mirror(HIP, side), mirror(KNEE, side), mirror(ANKLE, side)
    thigh = round_cone(P, h, k, 0.094, 0.064)
    shin = round_cone(P, k, a + Vector((0, 0, 0.02)), 0.062, 0.046)
    calf = ellipsoid(P, (0.1 * side, 0.025, 0.36), (0.05, 0.055, 0.12))
    return union(thigh, shin, calf, k=0.03)


def shoe(P, side):
    heel = ellipsoid(P, (0.105 * side, 0.03, 0.055), (0.046, 0.056, 0.056))
    toe = ellipsoid(P, (0.11 * side, -0.095, 0.042), (0.05, 0.088, 0.043))
    d = smin(heel, toe, 0.035)
    return smax(d, -P[:, 2], 0.004)                  # flat sole


def arm_sdf(P, side):
    S, E, W, d, w, n = arm(side)
    upper = round_cone(P, S, E, 0.06, 0.048)
    fore = round_cone(P, E, W, 0.049, 0.039)
    return smin(upper, fore, 0.02)


def body_parts(P):
    """Each clothing / body region's distance, for meshing and labelling."""
    parts = {
        "torso": torso_core(P),
        "neck": capsule(P, (0, 0.008, 1.40), (0, 0.012, 1.60), 0.062),
        "arm.L": arm_sdf(P, 1), "arm.R": arm_sdf(P, -1),
        "leg.L": leg(P, 1), "leg.R": leg(P, -1),
        "shoe.L": shoe(P, 1), "shoe.R": shoe(P, -1),
    }
    return parts


def body_sdf(P):
    p = body_parts(P)
    d = smin(p["torso"], p["neck"], 0.03)
    d = smin(d, smin(p["leg.L"], p["leg.R"], 0.03), 0.05)
    d = smin(d, p["arm.L"], 0.03)
    d = smin(d, p["arm.R"], 0.03)
    d = smin(d, p["shoe.L"], 0.012)
    return smin(d, p["shoe.R"], 0.012)


def hand_sdf(P, side):
    S, E, W, d, w, n = arm(side)
    axes = np.array([d, w, n], dtype=np.float32)
    palm = box(P, W + d * 0.046, (0.045, 0.039, 0.0135), 0.012, axes)
    wrist = capsule(P, W - d * 0.03, W + d * 0.02, 0.027)
    h = smin(palm, wrist, 0.015)
    for name, pts in fingers(side).items():
        r = (0.0128, 0.0102, 0.0092) if name == "thumb" else (0.0095, 0.0089, 0.0079)
        pts = [pts[0] - (pts[1] - pts[0]).normalized() * (0.014 if name == "thumb" else 0.006)] + pts[1:] \
            if name == "thumb" else pts
        h = smin(h, chain(P, pts, r, 0.004), 0.007)
    return h


NOSE_DEFAULT = dict(bridge_top=(-0.0885, 1.716), bridge_end=(-0.111, 1.676), bridge_r=(0.0052, 0.0112),
                    tip=(-0.1145, 1.672), alae=(0.0125, -0.1025, 1.667, 0.0092))


def head_parts(P, slit=True):
    """The head, and the pieces carved out of it."""
    cranium = ellipsoid(P, (0, 0.014, 1.728), (0.087, 0.098, 0.097))
    F = FACE
    face = ellipsoid(P, (0, -0.03, 1.672), F["face_r"])
    h = smin(cranium, face, 0.03)
    jx, jz, jr = F["jaw"]
    (cx, cy, cz), cr = F["cheek"]
    for s in (1, -1):
        h = smin(h, sphere(P, (jx * s, -0.022, jz), jr), 0.03)                              # jaw corners
        h = smin(h, ellipsoid(P, (cx * s, cy, cz), cr), 0.02)                               # cheeks
        h = smin(h, capsule(P, (0.02 * s, -0.079, 1.745), (0.05 * s, -0.072, 1.744), 0.007), 0.015)  # brow ridge
    h = smin(h, ellipsoid(P, (0, -0.074, 1.603), F["chin"]), 0.022)                         # chin
    # nose
    N = dict(NOSE_DEFAULT, **F.get("nose", {}))
    (by, bz), (ty, tz) = N["bridge_top"], N["bridge_end"]
    nose = round_cone(P, (0, by, bz), (0, ty, tz), *N["bridge_r"])        # the bridge
    nose = smin(nose, sphere(P, (0, *N["tip"]), F["nose_r"]), 0.008)        # the tip
    ax, ay, az_, ar = N["alae"]
    for s in (1, -1):
        nose = smin(nose, sphere(P, (ax * s, ay, az_), ar), 0.006)          # the nostril wings
    h = smin(h, nose, 0.0055)
    h = smin(h, lips_sdf(P), 0.006)
    # ears
    for s in (1, -1):
        ear = ellipsoid(P, ((F["face_r"][0] + 0.01) * s, 0.018, 1.69), F["ear"])
        ear = ssub(ear, sphere(P, ((F["face_r"][0] + 0.024) * s, 0.014, 1.692), F["ear"][0] * 1.15), 0.003)
        h = smin(h, ear, 0.006)
    # neck stub that tucks over the body's neck
    h = smin(h, capsule(P, (0, 0.012, 1.588), (0, 0.008, 1.665), 0.054 * 1.24 / HEAD_SCALE), 0.02)
    # eye sockets
    for s in (1, -1):
        # a hair smaller than the eyeball: the skin closes snugly onto the
        # eye all round, no crevice
        # shifted a touch toward the nose: the face is fuller on that side,
        # so this opens the inner corner and the white shows evenly round the iris
        h = ssub(h, sphere(P, ((EYE[0] - SOCKET_SHIFT) * s, EYE[1], EYE[2]), EYE_R - 0.0004 - SOCKET_SHIFT), 0.002)
    if slit:
        h = ssub(h, ellipsoid(P, (0, -0.1, MOUTH_Z), (0.0225, 0.022, 0.0012 * 1.24 / HEAD_SCALE)), 0.0015)
        h = np.maximum(h, -mouth_hollow(P))
    return h


def lips_sdf(P):
    zu, zl = MOUTH_Z + 0.0052, MOUTH_Z - 0.0058
    upper = smin(capsule(P, (-0.019, -0.1005, zu), (0.019, -0.1005, zu), 0.0046),
                 sphere(P, (0, -0.1025, zu + 0.001), 0.0048), 0.005)
    lower = capsule(P, (-0.0155, -0.0995, zl), (0.0155, -0.0995, zl), 0.0054)
    return smin(upper, lower, 0.004)


def mouth_hollow(P):
    return ellipsoid(P, (0, -0.074, MOUTH_Z - 0.0015), (0.021, 0.024, 0.0125))


# --- hair regions (angles around the skull centre) ---------------------------
# HAIRLINE (set per character): (azimuth from the front, lowest elevation
# with hair), degrees.
LID_GAP = 0.0007      # lids hug the eyeball, so only their edges show
UP_LID_DEG = 66      # upper lid reaches down over the top of the iris
LOW_LID_DEG = 47     # lower lid rises to just touch the iris
SOCKET_SHIFT = 0.0018   # how far the socket opening moves toward the nose
EYE_TOE = 0.0      # degrees each eye turns in at rest
SKULL = Vector((0, 0.014, 1.712))


def sph(P):
    q = P - vec(SKULL)
    az = np.degrees(np.arctan2(np.abs(q[:, 0]), -q[:, 1]))
    el = np.degrees(np.arctan2(q[:, 2], np.hypot(q[:, 0], q[:, 1])))
    return az, el


def hairline_el(az):
    a = [p[0] for p in HAIRLINE]
    e = [p[1] for p in HAIRLINE]
    return np.interp(az, a, e)


def lock_profile(phi, spacing):
    """Molded locks: 1 across each broad rounded lock, dipping to 0 in a
    narrow groove between neighbours. phi and spacing in degrees."""
    return np.abs(np.sin(np.radians(phi) * 180.0 / spacing)) ** 0.45


def _fib_dirs(n, min_el):
    """Roughly even directions over the sphere above elevation min_el (deg)."""
    i = np.arange(n * 4) + 0.5
    zc = 1 - 2 * i / (n * 4)
    th = np.pi * (1 + 5 ** 0.5) * i
    d = np.stack([np.sqrt(1 - zc ** 2) * np.cos(th), np.sqrt(1 - zc ** 2) * np.sin(th), zc], 1)
    el = np.degrees(np.arcsin(d[:, 2]))
    return d[el > min_el].astype(np.float32)


def tufts(q, dirs, radius_deg, power=1.3):
    """1 at each tuft's centre falling to 0 at radius_deg away (for spikes and curls)."""
    n = q / np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-6)
    out = np.zeros(len(q), np.float32)
    cr = math.cos(math.radians(radius_deg))
    for d in dirs:
        c = n @ d
        np.maximum(out, np.clip((c - cr) / (1 - cr), 0, 1) ** power, out=out)
    return out


# Hair styles. Each takes the point context c and returns (thickness of the
# shell over the scalp, elevation of its lower edge), both per point.
def _swept(c):
    """Swept up off the forehead into a big quiff, then straight back."""
    q, P, az, t = c["q"], c["P"], c["az"], c["taper"]
    lock = lock_profile(np.degrees(np.arctan2(q[:, 0], q[:, 2] + 0.02)), 17.0)
    front_top = sdf.smoothstep(1.73, 1.80, P[:, 2]) * sdf.smoothstep(0.06, -0.07, P[:, 1])
    thick = 0.011 + 0.011 * t + 0.024 * front_top
    depth = 0.0045 * (0.4 + 0.6 * t)
    return thick - depth * (1.0 - lock), c["hl"] - 2.5 * lock * sdf.smoothstep(40.0, 90.0, az)


def _mop(c):
    """A full rounded mop: locks fall from the crown, with scalloped tips."""
    az, el, t = c["az"], c["el"], c["taper"]
    lock = lock_profile(c["side"] * az + 0.35 * el, 24.0)
    thick = 0.013 + 0.011 * t + 0.007 * sdf.smoothstep(25.0, 75.0, el)
    depth = 0.0055 * sdf.smoothstep(78.0, 55.0, el)
    return thick - depth * (1.0 - lock), c["hl"] - 4.0 * lock * sdf.smoothstep(25.0, 60.0, az)


def _side_part(c):
    """Classic side part on his left, combed across in a soft wave over the brow."""
    q, P, az, t = c["q"], c["P"], c["az"], c["taper"]
    xp = 0.03
    lock = lock_profile(np.degrees(np.arctan2(q[:, 0] - xp, q[:, 2] + 0.03)), 12.0)
    top = sdf.smoothstep(1.735, 1.77, P[:, 2])
    part = np.exp(-((q[:, 0] - xp) / 0.0032) ** 2) * top * sdf.smoothstep(0.07, 0.02, q[:, 1])
    wave = (sdf.smoothstep(1.71, 1.78, P[:, 2]) * sdf.smoothstep(0.05, -0.08, P[:, 1])
            * sdf.smoothstep(xp + 0.002, xp - 0.03, q[:, 0]))
    thick = 0.009 + 0.007 * t + 0.012 * wave - 0.008 * part
    thick = thick - 0.003 * (1.0 - lock) * (0.4 + 0.6 * t)
    return thick, c["hl"] - 1.5 * lock * sdf.smoothstep(40.0, 90.0, az)


def _crew(c):
    """Short crew cut: a close shell of fine bristly tufts, a touch longer at the front."""
    q, P, az, t = c["q"], c["P"], c["az"], c["taper"]
    brush = tufts(q, _BRUSH_DIRS, 7.5, power=1.0)
    front = sdf.smoothstep(1.74, 1.80, P[:, 2]) * sdf.smoothstep(0.05, -0.07, P[:, 1])
    thick = 0.0035 + 0.004 * t + 0.005 * front + 0.0035 * brush
    return thick, c["hl"] + 1.0 + 3.0 * sdf.smoothstep(50.0, 90.0, az)


def _slick(c):
    """Slicked straight back: close and glossy, deep comb lines, receding temples,
    a little lift at the front and a flick at the nape."""
    q, P, az, el, t = c["q"], c["P"], c["az"], c["el"], c["taper"]
    lock = lock_profile(np.degrees(np.arctan2(q[:, 0], q[:, 2] + 0.03)), 8.0)
    front = sdf.smoothstep(1.74, 1.79, P[:, 2]) * sdf.smoothstep(0.04, -0.07, P[:, 1])
    nape = sdf.smoothstep(130.0, 170.0, az) * sdf.smoothstep(0.0, -25.0, el)
    thick = 0.007 + 0.006 * t + 0.007 * front + 0.004 * nape - 0.0032 * (1.0 - lock)
    edge = c["hl"] + 7.0 * np.exp(-((az - 32.0) / 12.0) ** 2) + 2.0 * sdf.smoothstep(15.0, 0.0, az)
    return thick, edge


_CURL_DIRS = _fib_dirs(70, 18.0)
_SPIKE_DIRS = _fib_dirs(24, 24.0)
_BRUSH_DIRS = _fib_dirs(170, -50.0)


def _curly_top(c):
    """Short tight curls piled on top, clipped short at the back and sides."""
    q, el, t = c["q"], c["el"], c["taper"]
    curls = tufts(q, _CURL_DIRS, 9.0, power=0.6)
    top = sdf.smoothstep(22.0, 42.0, el)
    thick = 0.004 + 0.003 * t + top * (0.007 + 0.012 * curls)
    return thick, c["hl"] + 1.0


def _curtains(c):
    """Centre-parted curtains falling either side of the forehead."""
    q, P, az, t = c["q"], c["P"], c["az"], c["taper"]
    lock = lock_profile(np.degrees(np.arctan2(-q[:, 1], q[:, 2])), 13.0)
    part = (np.exp(-(q[:, 0] / 0.0035) ** 2) * sdf.smoothstep(1.735, 1.77, P[:, 2])
            * sdf.smoothstep(0.06, 0.0, q[:, 1]))
    wings = sdf.smoothstep(0.0, 0.03, np.abs(q[:, 0])) * sdf.smoothstep(1.70, 1.77, P[:, 2]) \
        * sdf.smoothstep(0.0, -0.08, P[:, 1])
    thick = 0.011 + 0.009 * t + 0.006 * wings - 0.009 * part - 0.0035 * (1.0 - lock)
    fr = sdf.smoothstep(55.0, 30.0, az)
    edge = c["hl"] - fr * (13.0 * sdf.smoothstep(2.0, 20.0, az) + 2.5 * lock)
    return thick, edge


def _spiky(c):
    """Lego-style spiky top: chunky tufts pulled up into points, short sides."""
    q, el, t = c["q"], c["el"], c["taper"]
    spikes = tufts(q, _SPIKE_DIRS, 14.0, power=2.2)
    top = sdf.smoothstep(18.0, 38.0, el)
    thick = 0.006 + 0.004 * t + top * (0.004 + 0.032 * spikes)
    return thick, c["hl"]


def _quiff_fade(c):
    """Faded short sides and a long top lifted into a quiff swept to his right."""
    q, P, el, t = c["q"], c["P"], c["el"], c["taper"]
    lock = lock_profile(np.degrees(np.arctan2(q[:, 0] + 0.01, q[:, 2] + 0.02)), 14.0)
    top = sdf.smoothstep(36.0, 50.0, el)
    quiff = (sdf.smoothstep(1.73, 1.80, P[:, 2]) * sdf.smoothstep(0.05, -0.08, P[:, 1])
             * sdf.smoothstep(0.05, -0.02, q[:, 0]))
    thick = 0.0028 + 0.002 * t + top * (0.011 + 0.004 * t) + 0.02 * quiff - 0.003 * (1.0 - lock) * top
    return thick, c["hl"] + 1.5


def _shaggy(c):
    """Longer shaggy layers over the ears and down to the collar, a side fringe."""
    az, el, t, side = c["az"], c["el"], c["taper"], c["side"]
    lock = lock_profile(side * az + 0.25 * el + 0.3 * np.minimum(az, 40.0), 13.0)
    ears = np.exp(-((az - 92.0) / 26.0) ** 2)
    low = sdf.smoothstep(10.0, -25.0, el) * sdf.smoothstep(55.0, 85.0, az)
    thick = 0.012 + 0.009 * t + 0.006 * low + 0.004 * ears - 0.004 * (1.0 - lock)
    # a fringe swept across to his right: long on that side, short on the other
    fringe = sdf.smoothstep(50.0, 5.0, az) * np.where(side < 0, 15.0, 2.0 + 5.0 * sdf.smoothstep(30.0, 10.0, az))
    edge = (c["hl"] - 36.0 * ears - 8.0 * sdf.smoothstep(110.0, 170.0, az) - fringe
            - 3.0 * lock * sdf.smoothstep(15.0, 50.0, az) * sdf.smoothstep(150.0, 120.0, az))
    return thick, edge


_CROP_DIRS = _fib_dirs(60, 15.0)


def _crop(c):
    """A short choppy crop brushed forward into a short straight fringe, clipped sides."""
    q, az, el, t = c["q"], c["az"], c["el"], c["taper"]
    lock = lock_profile(np.degrees(np.arctan2(q[:, 0], q[:, 2] + 0.03)), 9.0)
    chop = tufts(q, _CROP_DIRS, 10.0, power=0.7)
    top = sdf.smoothstep(18.0, 42.0, el)
    thick = 0.0045 + 0.004 * t + top * (0.005 + 0.005 * chop) - 0.003 * (1.0 - lock) * top
    fringe = sdf.smoothstep(48.0, 18.0, az)
    edge = c["hl"] - fringe * (5.0 + 1.3 * lock) + 2.0 * sdf.smoothstep(55.0, 90.0, az)
    return thick, edge


HAIR_STYLES = {
    "crop": ("Short textured crop", _crop),
    "swept": ("Swept-back quiff", _swept), "side_part": ("Classic side part", _side_part),
    "crew": ("Short crew cut", _crew), "slick": ("Slicked back", _slick),
    "curly_top": ("Curly top, short sides", _curly_top),
    "mop": ("Moulded mop", _mop), "curtains": ("Centre-parted curtains", _curtains),
    "spiky": ("Spiky top", _spiky), "quiff_fade": ("Faded sides, side quiff", _quiff_fade),
    "shaggy": ("Shaggy layers", _shaggy),
}


def hair_cap_sdf(P, style=None):
    """One solid, chunky moulded hairpiece (toy-figure style): a thick shell
    over the scalp with a clean rounded edge, shaped by the hair style."""
    h = head_parts(P, slit=False)
    az, el = sph(P)
    q = P - vec(SKULL)
    hl = hairline_el(az)
    c = dict(P=P, q=q, az=az, el=el, side=np.sign(q[:, 0]), hl=hl,
             taper=sdf.smoothstep(0.0, 22.0, el - hl))
    thick, edge = HAIR_STYLES[style or HAIR_STYLE][1](c)
    return smax(h - thick, (edge - el) * 0.0018, 0.005)


def hair_taper(p):
    """0 at the hairline, 1 well above it (for a point on the skull)."""
    az, el = sph(np.array([p], np.float32))
    return float(sdf.smoothstep(0.0, 16.0, el - hairline_el(az))[0])


def beard_sdf(P):
    h = head_parts(P, slit=False)
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    ax = np.abs(x)
    cheek = 1.627 + np.maximum(0.0, ax - 0.03) * 0.5                     # a short, trimmed beard
    cheek = cheek + sdf.smoothstep(0.062, 0.08, ax) * 0.045               # narrow sideburns
    m = z - cheek
    m = np.maximum(m, 1.566 - z)
    m = np.maximum(m, y - (0.004 + np.clip((1.615 - z) * 1.2, 0.0, 0.035)))
    lips = ((x / 0.023) ** 2 + ((z - 1.6150) / 0.0068) ** 2)
    m = np.maximum(m, np.where(y < -0.08, (1.0 - lips) * 0.01, -1.0))
    t = 0.001 + 0.0028 * sdf.smoothstep(0.0, 0.01, -m)        # thins out towards its edge
    beard = smax(h - t, m, 0.002)
    goatee = ellipsoid(P, (0, -0.094, 1.596), (0.013, 0.011, 0.012))
    stache = chain(P, [(-0.032, -0.098, 1.617), (-0.017, -0.1085, 1.6305), (0, -0.1115, 1.6335),
                       (0.017, -0.1085, 1.6305), (0.032, -0.098, 1.617)], [0.0032, 0.0052, 0.005, 0.0052, 0.0032],
                   0.004)
    return union(beard, goatee, stache, k=0.004)


def brow_sdf(P, side):
    pts = [mirror(p, side) for p in BROW_PTS]
    return chain(P, pts, BROW_RADII, 0.003)


def rounded_rect(u, v, hu, hv, r):
    qu, qv = np.abs(u) - hu + r, np.abs(v) - hv + r
    return np.hypot(np.maximum(qu, 0), np.maximum(qv, 0)) + np.minimum(np.maximum(qu, qv), 0) - r


GLASS_HU, GLASS_HV = 0.0265, 0.018   # half width / height of each lens


def glasses_sdf(P):
    """Black rectangular frames (head space): two rims, a bridge on the
    nose and arms back to the ears. The front wraps a little round the face."""
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    ex, ey, ez = EYE
    fy = -0.0985                       # the eyes' front surface
    plane = fy - 0.0145 + (x / 0.07) ** 2 * 0.012
    d = None
    for s in (1, -1):
        rim = np.abs(rounded_rect(x - (ex + 0.004) * s, z - (ez - 0.002), GLASS_HU, GLASS_HV,
                                  0.007)) - 0.0031
        d = rim if d is None else np.minimum(d, rim)
    d = np.maximum(d, np.abs(y - plane) - 0.0026)
    bx = ex + 0.004 - GLASS_HU
    bridge = capsule(P, (-bx, fy - 0.0142, ez + 0.004), (bx, fy - 0.0142, ez + 0.004), 0.0027)
    d = np.minimum(d, bridge)
    for s in (1, -1):
        hx = ex + 0.004 + GLASS_HU + 0.002
        hinge = (hx * s, fy - 0.0145 + (hx / 0.07) ** 2 * 0.012, ez + 0.006)
        arm_ = capsule(P, hinge, ((FACE["face_r"][0] + 0.013) * s, 0.012, ez - 0.002), 0.0019)
        d = np.minimum(d, arm_)
    return d


def placket_sdf(P):
    """The buttoned front strip of a shirt."""
    zs = np.linspace(0.98, 1.49, 24)
    ys = np.array([front_y(z) for z in zs])
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    yc = np.interp(z, zs, ys) - 0.0008
    return np.maximum.reduce([np.abs(x) - 0.0115, np.abs(y - yc) - 0.0016, z - 1.455, 1.0 - z]) - 0.0008


def buttons_sdf(P):
    d = None
    for z in (1.43, 1.345, 1.26, 1.175, 1.09):
        b = ellipsoid(P, (0, front_y(z) - 0.0035, z), (0.0058, 0.0024, 0.0058))
        d = b if d is None else np.minimum(d, b)
    return d


def teeth_sdf(P, zc, rx, ry, front, hh=0.005, tooth=0.0085):
    """A curved row of teeth: part of an elliptic band behind the lips, with
    soft notches between the teeth (a gap on the centre line)."""
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    cy = front + ry
    e = np.sqrt((x / rx) ** 2 + ((y - cy) / ry) ** 2)
    band = np.abs(e - 1) * min(rx, ry) - 0.0022
    d = np.maximum.reduce([band, np.abs(z - zc) - hh, y - (cy - ry * 0.3)]) - 0.0008
    notch = np.maximum(np.cos(2 * np.pi * x / tooth), 0.0) ** 10
    return d + 0.0007 * notch


def tongue_sdf(P):
    return ellipsoid(P, (0, -0.079, MOUTH_Z - 0.0105), (0.0165, 0.02, 0.0055))


def vest_mask(P):
    """Positive where the sweater vest is cut away (hem, armholes, neck, V)."""
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    hem = 0.99 - z
    arms = [-ellipsoid(P, (0.205 * s, 0.005, 1.375), (0.07, 0.095, 0.125)) for s in (1, -1)]
    neck = -(np.hypot(x, y - 0.012) - 0.072)
    neck = np.where(z > 1.40, neck, -1.0)
    vee = -np.maximum.reduce([(np.abs(x) - (z - 1.235) * 0.48) * 0.9, 1.235 - z, y + 0.02])
    return np.maximum.reduce([hem, arms[0], arms[1], neck, vee])


def vest_sdf(P):
    core = torso_core(P)
    roll = sdf.smoothstep(-0.03, 0.0, vest_mask(P)) * 0.006      # ribbed edges roll a little thicker
    shell = np.maximum(core - 0.019 - roll, -(core - 0.006))
    return smax(shell, vest_mask(P), 0.002)


def collar_sdf(P):
    """A shirt collar: a low stand round the neck, and a leaf folded over
    it that flares onto the shoulders and ends in two points at the front."""
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    r = np.hypot(x, y - 0.01)
    stand = np.maximum.reduce([np.abs(r - 0.064) - 0.004, z - 1.53, 1.47 - z])
    front = sdf.smoothstep(0.0, -0.05, y) * (1 - sdf.smoothstep(0.03, 0.065, np.abs(x)))
    low = 1.497 - 0.05 * front                                # the points hang lower at the front
    flare = 0.068 + (1.532 - z) * 0.75
    leaf = np.maximum.reduce([np.abs(r - flare) - 0.0035, z - 1.532, low - z])
    d = smin(stand, leaf, 0.004)
    gap = np.maximum(np.abs(x) - (0.004 + (1.532 - z) * 0.55), y + 0.02)       # the V at the throat
    return smax(d, -gap, 0.002)


def front_y(z, x=0.0):
    """Where the shirt front is, at height z (bisection on the body)."""
    lo, hi = -0.25, 0.0
    for _ in range(30):
        mid = (lo + hi) / 2
        d = body_sdf(np.array([[x, mid, z]], np.float32))[0]
        if d > 0:
            lo = mid
        else:
            hi = mid
    return lo


def tie_sdf(P):
    """One continuous tie: a knot, then a blade that widens as it runs down
    the shirt front, following the chest's curve."""
    zs = np.linspace(1.03, 1.50, 24)
    ys = np.array([front_y(z) for z in zs])
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    yc = np.interp(z, zs, ys) - 0.0055
    t = np.clip((1.47 - z) / 0.41, 0, 1)
    half = 0.011 + 0.021 * t
    tip = 1.06 + np.abs(x) * 0.6                            # pointed end
    blade = np.maximum.reduce([np.abs(x) - half, np.abs(y - yc) - 0.0026, tip - z, z - 1.47]) - 0.0015
    knot = box(P, (0, front_y(1.485) - 0.012, 1.487), (0.0145, 0.01, 0.018), 0.007)
    return smin(blade, knot, 0.004)


SHORTS_Z = 0.57          # where a pair of shorts ends (just above the knee)
TEE_SLEEVE = 0.62      # how far down the upper arm a T-shirt sleeve reaches (0 shoulder, 1 elbow)
BADGE_C, BADGE_R = (0.0, 1.30), 0.056      # chest print: centre (x, z) and radius


NECKLINE_R = 0.079      # a T-shirt's round neckline, measured from the neck's axis


def neckline(P):
    """Negative inside a T-shirt's neck opening: a circle round the neck on
    the shoulders, cut straight across the throat (lower) and the nape (higher)."""
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    floor = np.maximum(1.456 - 2.0 * np.maximum(y + 0.03, 0.0), 1.485 - 2.0 * np.maximum(0.045 - y, 0.0))
    return np.maximum(np.hypot(x, y - 0.012) - NECKLINE_R, floor - z)


def arm_t(P, side):
    """Position along the upper arm: 0 at the shoulder, 1 at the elbow."""
    S, E = arm(side)[:2]
    a, b = np.array(S, np.float32), np.array(E, np.float32)
    return ((P - a) @ (b - a)) / float((b - a) @ (b - a))


def neck_rib_sdf(P):
    """The rolled rib round a T-shirt's neck: a band lying on the body along the neckline."""
    band = np.maximum.reduce([np.abs(body_sdf(P) - 0.0015) - 0.0032, np.abs(neckline(P)) - 0.0052, 1.40 - P[:, 2]])
    return band - 0.0015


def hems_sdf(P):
    """The T-shirt's bottom hem and the shorts' cuffs: bands standing just proud of the body."""
    z = P[:, 2]
    shell = np.abs(body_sdf(P) - 0.0015) - 0.003
    waist = np.maximum.reduce([shell, np.abs(z - 1.0) - 0.011, np.abs(P[:, 0]) - 0.24])
    cuffs = np.maximum(shell, np.abs(z - SHORTS_Z) - 0.01)
    return np.minimum(waist, cuffs) - 0.001


def sleeves_sdf(P):
    """The hems of a T-shirt's short sleeves: a band standing just proud of each arm."""
    d = None
    for side in (1, -1):
        band = np.maximum(np.abs(arm_sdf(P, side) - 0.0015) - 0.003, np.abs(arm_t(P, side) - TEE_SLEEVE) * 0.285 - 0.009)
        d = band if d is None else np.minimum(d, band)
    return d - 0.001


def badge_sdf(P):
    """A round print on the chest, lying on the shirt."""
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    disc = np.hypot(x - BADGE_C[0], z - BADGE_C[1]) - BADGE_R
    return np.maximum.reduce([np.abs(body_sdf(P) - 0.0008) - 0.0014, disc, y + 0.02])


def badge_trim(c):
    """Which of the badge's faces are its white trim: a tilted orbit ring and a few stars."""
    x, z = c[:, 0] - BADGE_C[0], c[:, 2] - BADGE_C[1]
    a = math.radians(24)
    u, v = x * math.cos(a) + z * math.sin(a), -x * math.sin(a) + z * math.cos(a)
    ring = np.abs(np.hypot(u / 0.043, v / 0.017) - 1.0) < 0.13
    stars = np.zeros(len(c), bool)
    for sx, sz, sr in ((-0.026, 0.03, 0.0042), (0.024, 0.033, 0.003), (0.034, -0.012, 0.0035), (-0.03, -0.03, 0.003),
                       (0.006, -0.04, 0.0042)):
        stars |= np.hypot(x - sx, z - sz) < sr
    return ring | stars


def add_freckles(mat, hex_):
    """Scatter small darker dots where the mesh's `freckle` attribute is set
    (uses the `rest` attribute, so they stay put when the face moves)."""
    nt = mat.node_tree
    N, L = nt.nodes, nt.links
    bsdf = N["Principled BSDF"]
    rest = N.new("ShaderNodeAttribute")
    rest.attribute_name = "rest"
    mask = N.new("ShaderNodeAttribute")
    mask.attribute_name = "freckle"
    vor = N.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 270
    vor.inputs["Randomness"].default_value = 1.0
    L.new(rest.outputs["Vector"], vor.inputs["Vector"])
    dot = N.new("ShaderNodeMapRange")                 # 1 in the middle of each cell, 0 outside the dot
    dot.inputs["From Min"].default_value, dot.inputs["From Max"].default_value = 0.36, 0.22
    L.new(vor.outputs["Distance"], dot.inputs["Value"])
    sep = N.new("ShaderNodeSeparateColor")            # a random value per cell: drops some dots, fades others
    L.new(vor.outputs["Color"], sep.inputs["Color"])
    keep = N.new("ShaderNodeMapRange")
    keep.inputs["From Min"].default_value, keep.inputs["From Max"].default_value = 0.25, 0.6
    L.new(sep.outputs["Red"], keep.inputs["Value"])
    m1 = N.new("ShaderNodeMath")
    m1.operation = "MULTIPLY"
    L.new(dot.outputs["Result"], m1.inputs[0])
    L.new(keep.outputs["Result"], m1.inputs[1])
    m2 = N.new("ShaderNodeMath")
    m2.operation = "MULTIPLY"
    L.new(m1.outputs[0], m2.inputs[0])
    L.new(mask.outputs["Fac"], m2.inputs[1])
    m3 = N.new("ShaderNodeMath")
    m3.operation = "MULTIPLY"
    L.new(m2.outputs[0], m3.inputs[0])
    m3.inputs[1].default_value = 0.8
    mix = N.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["A"].default_value = bsdf.inputs["Base Color"].default_value[:]
    mix.inputs["B"].default_value = hex_rgba(hex_)
    L.new(m3.outputs[0], mix.inputs["Factor"])
    L.new(mix.outputs["Result"], bsdf.inputs["Base Color"])


def belt_sdf(P):
    core = torso_core(P)
    z = P[:, 2]
    return np.maximum(np.abs(core + 0.004) - 0.006, np.abs(z - 0.985) - 0.018)


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------
def hex_rgba(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c) + (1.0,)


_MATS = {}


def clay(name, hex_, rough=0.55, sss=0.08, finger=0.12, pattern=None, pattern_strength=0.35, scale=1.0, bump_dist=0.0004):
    """Clay: soft subsurface, faint fingerprints and smudges, plus an
    optional pattern: "knit", "rib", "grooves" (hair / beard), "fabric"."""
    if name in _MATS:
        return _MATS[name]
    m = bpy.data.materials.new(f"clay_{name}")
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    bsdf = N["Principled BSDF"]
    col = hex_rgba(hex_)
    bsdf.inputs["Base Color"].default_value = col
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Subsurface Weight"].default_value = sss
    bsdf.inputs["Subsurface Radius"].default_value = (0.9, 0.45, 0.3)
    bsdf.inputs["Subsurface Scale"].default_value = 0.004
    m.diffuse_color = col
    tc = N.new("ShaderNodeTexCoord")
    coord = tc.outputs["Object"]
    height = None

    def add(socket, strength):
        nonlocal height
        if height is None:
            height = (socket, strength)
            return
        mx = N.new("ShaderNodeMath")
        mx.operation = "MULTIPLY_ADD"
        L.new(socket, mx.inputs[0])
        mx.inputs[1].default_value = strength / max(height[1], 1e-6)
        L.new(height[0], mx.inputs[2])
        height = (mx.outputs[0], height[1])

    noise = N.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 260 * scale
    noise.inputs["Detail"].default_value = 6
    L.new(coord, noise.inputs["Vector"])
    add(noise.outputs["Fac"], finger)
    smudge = N.new("ShaderNodeTexVoronoi")
    smudge.inputs["Scale"].default_value = 40 * scale
    L.new(coord, smudge.inputs["Vector"])
    add(smudge.outputs["Distance"], finger * 0.6)
    if pattern:
        wave = N.new("ShaderNodeTexWave")
        wave.wave_profile = "SIN"
        L.new(coord, wave.inputs["Vector"])
        if pattern == "knit":
            wave.bands_direction = "X"                  # knit columns
            wave.inputs["Scale"].default_value = 210
            wave.inputs["Distortion"].default_value = 0.0
            chev = N.new("ShaderNodeTexWave")            # the stitches stacked in each column
            chev.bands_direction = "Z"
            chev.wave_profile = "SIN"
            chev.inputs["Scale"].default_value = 330
            chev.inputs["Distortion"].default_value = 0.0
            L.new(coord, chev.inputs["Vector"])
            add(wave.outputs["Fac"], pattern_strength)
            add(chev.outputs["Fac"], pattern_strength * 0.6)
        elif pattern == "rib":
            wave.bands_direction = "Z"
            wave.inputs["Scale"].default_value = 230
            add(wave.outputs["Fac"], pattern_strength)
        elif pattern == "grooves":
            wave.bands_direction = "Z"
            wave.inputs["Scale"].default_value = 110
            wave.inputs["Distortion"].default_value = 6.0
            wave.inputs["Detail"].default_value = 2.0
            wave.inputs["Detail Scale"].default_value = 1.5
            add(wave.outputs["Fac"], pattern_strength)
        elif pattern == "fabric":
            wave.bands_direction = "X"
            wave.inputs["Scale"].default_value = 420
            add(wave.outputs["Fac"], pattern_strength)
    bump = N.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 1.0
    bump.inputs["Distance"].default_value = bump_dist
    L.new(height[0], bump.inputs["Height"])
    L.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    _MATS[name] = m
    return m


def eye_material(iris_hex):
    """A human eye: warm white sclera going faintly pink toward the corners,
    a dark limbal ring, a streaked iris with a warm ring round the pupil,
    and a glossy wet coat. Reads the eye's own object space (front is -Y)."""
    m = bpy.data.materials.new("clay_eye")
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    bsdf = N["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.2
    bsdf.inputs["Coat Weight"].default_value = 1.0
    bsdf.inputs["Coat Roughness"].default_value = 0.02
    bsdf.inputs["Subsurface Weight"].default_value = 0.05
    tc = N.new("ShaderNodeTexCoord")
    nrm = N.new("ShaderNodeVectorMath")
    nrm.operation = "NORMALIZE"
    L.new(tc.outputs["Object"], nrm.inputs[0])
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(nrm.outputs[0], sep.inputs[0])
    fwd = N.new("ShaderNodeMath")
    fwd.operation = "MULTIPLY"
    fwd.inputs[1].default_value = -1.0
    L.new(sep.outputs["Y"], fwd.inputs[0])            # 1 straight ahead, cos of the angle off the axis

    def ramp(stops, fac):
        r = N.new("ShaderNodeValToRGB")
        el = r.color_ramp.elements
        el[0].position, el[0].color = stops[0][0], hex_rgba(stops[0][1])
        el[1].position, el[1].color = stops[-1][0], hex_rgba(stops[-1][1])
        for pos, c in stops[1:-1]:
            e = el.new(pos)
            e.color = hex_rgba(c)
        L.new(fac, r.inputs["Fac"])
        return r.outputs["Color"]

    iris = hex_rgba(iris_hex)
    dark = "#%02X%02X%02X" % tuple(int(v ** (1 / 2.2) * 255 * 0.45) for v in iris[:3])
    base = ramp([(0.0, "#E3B9AE"), (0.55, "#EADCD2"), (0.80, "#F1ECE6"), (0.858, "#EFEAE3"), (0.866, dark),
                 (0.874, iris_hex), (0.945, iris_hex), (0.962, "#9C8448"), (0.975, "#5A4524"),
                 (0.9775, "#050505"), (1.0, "#000000")], fwd.outputs[0])
    # radial streaks: noise read on the direction round the eye's axis
    # (seamless, no angle wrap) plus a little along the radius
    flat = N.new("ShaderNodeCombineXYZ")
    L.new(sep.outputs["X"], flat.inputs["X"])
    L.new(sep.outputs["Z"], flat.inputs["Y"])
    ring = N.new("ShaderNodeVectorMath")
    ring.operation = "NORMALIZE"
    L.new(flat.outputs[0], ring.inputs[0])
    big = N.new("ShaderNodeVectorMath")
    big.operation = "SCALE"
    big.inputs["Scale"].default_value = 9.0
    L.new(ring.outputs[0], big.inputs[0])
    rad = N.new("ShaderNodeCombineXYZ")
    rad_s = N.new("ShaderNodeMath")
    rad_s.operation = "MULTIPLY"
    rad_s.inputs[1].default_value = 14.0
    L.new(fwd.outputs[0], rad_s.inputs[0])
    L.new(rad_s.outputs[0], rad.inputs["Z"])
    vec_ = N.new("ShaderNodeVectorMath")
    vec_.operation = "ADD"
    L.new(big.outputs[0], vec_.inputs[0])
    L.new(rad.outputs[0], vec_.inputs[1])
    noise = N.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 1.0
    noise.inputs["Detail"].default_value = 4.0
    L.new(vec_.outputs[0], noise.inputs["Vector"])
    streak = ramp([(0.3, "#6A6A6A"), (0.7, "#FFFFFF")], noise.outputs["Fac"])
    mask = N.new("ShaderNodeMapRange")                # 1 inside the iris only
    mask.inputs["From Min"].default_value = 0.866
    mask.inputs["From Max"].default_value = 0.872
    L.new(fwd.outputs[0], mask.inputs["Value"])
    mix = N.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    L.new(mask.outputs[0], mix.inputs["Factor"])
    L.new(base, mix.inputs["A"])
    L.new(streak, mix.inputs["B"])
    L.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    return m


def plain(name, hex_, rough=0.5):
    m = bpy.data.materials.new(f"clay_{name}")
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = hex_rgba(hex_)
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = rough
    return m


# ---------------------------------------------------------------------------
# Meshing into Blender
# ---------------------------------------------------------------------------
def to_object(name, verts, quads, coll, mats=(), face_mat=None, smooth_iters=2, subsurf=1, head=False):
    if smooth_iters:
        verts = sdf.smooth(verts, quads, smooth_iters)
    if head:
        verts = head_np(verts)
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(len(verts))
    mesh.vertices.foreach_set("co", verts.astype(np.float32).ravel())
    mesh.loops.add(len(quads) * 4)
    mesh.loops.foreach_set("vertex_index", quads.astype(np.int32).ravel())
    mesh.polygons.add(len(quads))
    mesh.polygons.foreach_set("loop_start", np.arange(0, len(quads) * 4, 4, dtype=np.int32))
    mesh.polygons.foreach_set("loop_total", np.full(len(quads), 4, np.int32))
    mesh.update(calc_edges=True)
    mesh.validate()
    for m in mats:
        mesh.materials.append(m)
    if face_mat is not None:
        mesh.polygons.foreach_set("material_index", np.asarray(face_mat, np.int32))
    mesh.shade_smooth()
    ob = bpy.data.objects.new(name, mesh)
    coll.objects.link(ob)
    if subsurf:
        mod = ob.modifiers.new("subsurf", "SUBSURF")
        mod.levels, mod.render_levels = 0, subsurf
    return ob


def centroids(verts, quads):
    return verts[quads].mean(axis=1)


def label(fns, P):
    """Index of the nearest of several distance functions, per point."""
    return np.argmin(np.stack([f(P) for f in fns]), axis=0)


# ---------------------------------------------------------------------------
# Hair strands: clay coils over a cap
# ---------------------------------------------------------------------------
CAP_R = Vector((0.083, 0.098, 0.097))
CAP_C = Vector((0, 0.014, 1.728))


def on_cap(p, lift):
    """Push p onto the skull ellipsoid, `lift` above it."""
    q = (p - CAP_C)
    s = Vector((q.x / CAP_R.x, q.y / CAP_R.y, q.z / CAP_R.z)).length
    on = CAP_C + q / s
    nrm = Vector(((on - CAP_C).x / CAP_R.x ** 2, (on - CAP_C).y / CAP_R.y ** 2, (on - CAP_C).z / CAP_R.z ** 2))
    nrm.normalize()
    return on + nrm * lift, nrm


def strand_paths(seed=4, count=230):
    if HAIR_STYLE == "swept":
        return swept_paths(seed)
    rng = random.Random(seed)
    parting = Vector((0.03, -0.02, 1.83))
    paths = []
    tries = 0
    while len(paths) < count and tries < count * 40:
        tries += 1
        u, v = rng.uniform(-1, 1), rng.uniform(-1, 1)
        w = rng.uniform(0.0, 1.0)
        p = Vector((u, v * 1.1, w)).normalized()
        p = CAP_C + Vector((p.x * CAP_R.x, p.y * CAP_R.y, p.z * CAP_R.z))
        az, el = sph(np.array([p], np.float32))
        if el[0] < hairline_el(az[0]) + 6:
            continue
        lift0 = 0.006 + 0.015 * hair_taper(p) + rng.uniform(-0.002, 0.006)
        p, nrm = on_cap(p, lift0)
        front = p.y < -0.03 and p.z > 1.74
        length = rng.uniform(0.06, 0.1) if front else rng.uniform(0.07, 0.13)
        steps = 16
        pts = [p]
        flow = (p - parting)
        flow.z -= 0.05 if not front else 0.0
        curl_dir = rng.choice((-1, 1))
        turns = rng.uniform(0.9, 1.6)
        for i in range(1, steps + 1):
            t = i / steps
            nrm = on_cap(pts[-1], 0)[1]
            fdir = flow - nrm * flow.dot(nrm)
            fdir.z -= 0.25 * t
            if front:
                fdir = fdir + Vector((0.6 * (1 if p.x > 0.01 else -1), -0.3, -0.5))
            fdir = fdir - nrm * fdir.dot(nrm)
            fdir.normalize()
            if t > 0.45:                                    # the curl at the end
                ang = curl_dir * turns * 2 * math.pi * ((t - 0.45) / 0.55) ** 1.3
                fdir = (Matrix.Rotation(ang, 3, nrm) @ fdir).normalized()
            step = length / steps * (1.0 - 0.45 * max(0.0, t - 0.45))
            q = pts[-1] + fdir * step
            q, _ = on_cap(q, lift0 + 0.006 * t + (0.006 if t > 0.6 else 0.0))
            pts.append(q)
        paths.append((pts, rng.uniform(0.0088, 0.0125)))
    return paths


def swept_paths(seed=7, count=250):
    """Short hair brushed up off the forehead and back over the crown, with
    neat short sides: thick clay ribbons, no curls."""
    rng = random.Random(seed)
    paths, tries = [], 0
    while len(paths) < count and tries < count * 40:
        tries += 1
        p = Vector((rng.uniform(-1, 1), rng.uniform(-1.1, 1.0), rng.uniform(-0.1, 1.0))).normalized()
        p = CAP_C + Vector((p.x * CAP_R.x, p.y * CAP_R.y, p.z * CAP_R.z))
        az, el = sph(np.array([p], np.float32))
        if el[0] < hairline_el(az[0]) + 3:
            continue
        top = p.z > 1.765
        front = p.y < -0.02
        tp = hair_taper(p)
        lift0 = 0.004 + (0.009 + (0.012 if front and top else 0.0)) * tp + rng.uniform(-0.001, 0.004)
        p, nrm = on_cap(p, lift0)
        length = rng.uniform(0.08, 0.13) if top else rng.uniform(0.045, 0.075)
        side_sweep = rng.uniform(-0.15, 0.25)
        steps = 14
        pts = [p]
        for i in range(1, steps + 1):
            t = i / steps
            nrm = on_cap(pts[-1], 0)[1]
            flow = Vector((side_sweep * (1 if p.x >= 0 else -1) + (0.25 if p.x > 0 else -0.25) * (not top),
                           1.0, -0.15 if top else -0.55))
            fdir = (flow - nrm * flow.dot(nrm)).normalized()
            step = length / steps
            q = pts[-1] + fdir * step
            quiff = 0.016 * math.sin(math.pi * min(1.0, t * 1.2)) * (1.0 if front and top else 0.35 if top else 0.0)
            q, _ = on_cap(q, lift0 + quiff + 0.002 * t)
            pts.append(q)
        paths.append((pts, rng.uniform(0.009, 0.0125) if top else rng.uniform(0.0065, 0.009)))
    return paths


def build_hair_strands(coll, mat):
    cu = bpy.data.curves.new("hair_coils", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 1.0
    cu.bevel_resolution = 2
    cu.resolution_u = 4
    cu.use_fill_caps = True
    for pts, r in strand_paths():
        sp = cu.splines.new("NURBS")
        sp.points.add(len(pts) - 1)
        for i, p in enumerate(pts):
            t = i / (len(pts) - 1)
            sp.points[i].co = (*p, 1.0)
            sp.points[i].radius = r * (0.85 + 0.3 * math.sin(math.pi * min(1, t * 1.6))) * (1 - 0.7 * t ** 2)
        sp.order_u = 4
        sp.use_endpoint_u = True
    ob = bpy.data.objects.new("hair_coils", cu)
    coll.objects.link(ob)
    cu.materials.append(mat)
    # bake to a mesh (exports, and skinning by vertex groups)
    dg = bpy.context.evaluated_depsgraph_get()
    mesh = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    mesh.name = "hair_coils"
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)
    out = bpy.data.objects.new("hair_coils", mesh)
    coll.objects.link(out)
    mesh.transform(Matrix.Translation(HEAD_PIVOT + HEAD_OFFSET) @ Matrix.Scale(HEAD_SCALE, 4) @ Matrix.Translation(-HEAD_PIVOT))
    mesh.shade_smooth()
    return out


# ---------------------------------------------------------------------------
# Eyes and lids
# ---------------------------------------------------------------------------
def sphere_cap(name, coll, center, radius, theta_max, axis, mat, rings=14, segs=32):
    """A spherical cap of `radius` around `axis`, out to theta_max (degrees)."""
    import bmesh
    bm = bmesh.new()
    axis = Vector(axis).normalized()
    rot = axis.to_track_quat("Z", "Y").to_matrix()
    rows = []
    top = bm.verts.new(Vector(center) + rot @ Vector((0, 0, radius)))
    for i in range(1, rings + 1):
        th = math.radians(theta_max) * i / rings
        row = []
        for j in range(segs):
            ph = 2 * math.pi * j / segs
            p = Vector((math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th))) * radius
            row.append(bm.verts.new(Vector(center) + rot @ p))
        rows.append(row)
    for j in range(segs):
        bm.faces.new((top, rows[0][j], rows[0][(j + 1) % segs]))
    for a, b in zip(rows, rows[1:]):
        for j in range(segs):
            bm.faces.new((a[j], b[j], b[(j + 1) % segs], a[(j + 1) % segs]))
    # a thick rounded rim: a second, slightly smaller shell joined at the edge
    inner = [bm.verts.new(Vector(center) + (v.co - Vector(center)) * 0.93) for v in rows[-1]]
    for j in range(segs):
        bm.faces.new((rows[-1][j], inner[j], inner[(j + 1) % segs], rows[-1][(j + 1) % segs]))
    mesh = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat)
    mesh.shade_smooth()
    ob = bpy.data.objects.new(name, mesh)
    coll.objects.link(ob)
    return ob


def build_lashes(name, coll, side, mat, lower=False):
    """Fine lashes along a lid's edge, longest toward the outer corner,
    curving away from the eye (in the eye's own frame)."""
    if lower:
        R_, th, axis = (EYE_R + LID_GAP * 0.8) * HEAD_SCALE, math.radians(LOW_LID_DEG), Vector((0, -0.25, -1)).normalized()
    else:
        R_, th, axis = (EYE_R + LID_GAP) * HEAD_SCALE, math.radians(UP_LID_DEG), Vector((0, 0, 1))
    rot = axis.to_track_quat("Z", "Y").to_matrix()

    def rim(ph):
        d = rot @ Vector((math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)))
        return d * R_, d

    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 1.0
    cu.bevel_resolution = 1
    cu.resolution_u = 4
    cu.use_fill_caps = True

    def spline(pts, radii):
        sp = cu.splines.new("NURBS")
        sp.points.add(len(pts) - 1)
        for i, (p, r) in enumerate(zip(pts, radii)):
            sp.points[i].co = (*p, 1.0)
            sp.points[i].radius = r
        sp.order_u = min(4, len(pts))
        sp.use_endpoint_u = True

    # the edge points that face forward: find the arc of the rim in front
    import random
    rnd = random.Random(11 + (5 if lower else 0) + (side > 0))
    cands = [(i / 400.0) * 2 * math.pi for i in range(400)]
    front = [ph for ph in cands if rim(ph)[1].y < -0.55]
    front.sort(key=lambda ph: rim(ph)[1].x * side)          # inner corner -> outer corner
    lo, hi = front[0], front[-1]
    xs = [rim(ph)[1].x * side for ph in front]
    away = Vector((0, 0, -1)) if lower else Vector((0, 0, 1))
    count = 16 if lower else 34
    line = []
    for k in range(count):
        t = (k + 0.5) / count
        ph = front[min(len(front) - 1, int(t * len(front)))]
        p0, n = rim(ph)
        line.append(p0)
        ln = (0.0035 + 0.0025 * t) * (0.55 if lower else 1.0) * rnd.uniform(0.85, 1.15)
        out = Vector((side * (0.25 + 0.6 * t), 0, 0))
        tip_dir = (n * 0.55 + away * 0.75 + out * 0.4).normalized()
        pts = [p0, p0 + n * ln * 0.45 + away * ln * 0.12, p0 + tip_dir * ln]
        r0 = 0.00028 if lower else 0.00034
        spline(pts, (r0, r0 * 0.7, r0 * 0.15))
    if not lower:                                           # a fine dark line along the lid edge
        spline(line, [0.00045] * len(line))
    ob = bpy.data.objects.new(name, cu)
    coll.objects.link(ob)
    cu.materials.append(mat)
    dg = bpy.context.evaluated_depsgraph_get()
    mesh = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)
    mesh.name = name
    mesh.shade_smooth()
    out_ob = bpy.data.objects.new(name, mesh)
    coll.objects.link(out_ob)
    return out_ob


def build_eyes(coll, skin_mat):
    eye_m = eye_material(SPEC["iris"])
    lid_mat = clay("eyelid", SPEC["lid"], rough=0.45, sss=0.12)
    lash_m = clay("lashes", "#1E1714", rough=0.5, sss=0.0, finger=0.02)
    car_m = clay("caruncle", "#D88A86", rough=0.25, sss=0.2, finger=0.02)
    eyes, lids = {}, {}
    for s, side in (("L", 1), ("R", -1)):
        c = headpt(mirror(EYE, side))
        me = bpy.data.meshes.new(f"eye.{s}")
        import bmesh
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=128, v_segments=96, radius=EYE_R * HEAD_SCALE)   # fine, so the iris rings stay round
        bm.to_mesh(me)
        bm.free()
        me.materials.append(eye_m)
        me.shade_smooth()
        ob = bpy.data.objects.new(f"eye.{s}", me)
        coll.objects.link(ob)
        ob.location = c
        # toed in a little at rest: wide-set cartoon eyes looking straight
        # ahead read as drifting apart
        ob.rotation_euler = (0, 0, -side * math.radians(EYE_TOE))
        eyes[s] = ob
        # upper lid: a cap around "up", tipped forward so its edge rests on the iris
        up = sphere_cap(f"lid_upper.{s}", coll, (0, 0, 0), (EYE_R + LID_GAP) * HEAD_SCALE, UP_LID_DEG, (0, 0, 1), lid_mat)
        up.location = c
        up.rotation_euler = (math.radians(LID_REST), 0, 0)
        low = sphere_cap(f"lid_lower.{s}", coll, (0, 0, 0), (EYE_R + LID_GAP * 0.8) * HEAD_SCALE, LOW_LID_DEG, (0, -0.25, -1),
                         lid_mat)
        low.location = c
        lash = build_lashes(f"lash.{s}", coll, side, lash_m)
        lash.location = c
        lash_low = build_lashes(f"lashlow.{s}", coll, side, lash_m, lower=True)
        lash_low.location = c
        # the pink inner corner (caruncle)
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.0021 * HEAD_SCALE)
        cme = bpy.data.meshes.new(f"caruncle.{s}")
        bm.to_mesh(cme)
        bm.free()
        cme.materials.append(car_m)
        cme.shade_smooth()
        car = bpy.data.objects.new(f"caruncle.{s}", cme)
        coll.objects.link(car)
        car.location = c + Vector((-side * 0.86, -0.5, -0.06)).normalized() * EYE_R * HEAD_SCALE * 0.97
        car.scale = (0.8, 1.0, 1.25)
        lids[s] = (up, low, lash, lash_low, car)
    return eyes, lids


# ---------------------------------------------------------------------------
# The whole sculpt
# ---------------------------------------------------------------------------
def build_model(coll, fine=1.0):
    """Mesh every part. `fine` < 1 makes coarser (faster) meshes."""
    S = SPEC
    _MATS.clear()
    skin = clay("skin", S["skin"], rough=0.5, sss=0.12)
    lips = clay("lips", S["lips"], rough=0.45, sss=0.12)
    mouth = clay("mouth", "#5A2026", rough=0.6, sss=0.0, finger=0.02)
    hair_m = clay("hair", S["hair"], rough=0.38, sss=0.02, finger=0.08)
    beard_m = clay("beard", S["beard"], rough=0.6, sss=0.02, pattern="grooves", pattern_strength=0.35, scale=1.3,
                   bump_dist=0.0009)
    brow_m = clay("brows", S["brows"], rough=0.6, sss=0.02, pattern="grooves", pattern_strength=0.6, scale=1.6,
                   bump_dist=0.0007)
    shirt = clay("shirt", S["shirt"], rough=0.62, sss=0.04, pattern="fabric", pattern_strength=0.12)
    trousers = clay("trousers", S["trousers"], rough=0.65, sss=0.03, pattern="fabric", pattern_strength=0.1)
    shoes = clay("shoes", S["shoes"], rough=0.38, sss=0.02, finger=0.06)
    vest = clay("vest", S["vest"], rough=0.75, sss=0.03, pattern="knit", pattern_strength=0.3, bump_dist=0.0006)
    tie = clay("tie", S["tie"], rough=0.45, sss=0.04, pattern="fabric", pattern_strength=0.08)
    belt = clay("belt", S["belt"], rough=0.4, sss=0.0)
    teeth_m = clay("teeth", "#F5F1E8", rough=0.25, sss=0.05, finger=0.03)
    buttons_m = clay("buttons", S["buttons"], rough=0.3, sss=0.02, finger=0.03)

    obs = {}
    st = lambda s: s / fine  # noqa: E731

    # body (clothes, neck)
    v, q = sdf.mesh_sdf(body_sdf, (-0.75, -0.3, -0.01), (0.75, 0.2, 1.68), st(0.006))
    c = centroids(v, q)
    parts = body_parts(c)
    names = list(parts)
    lab = np.argmin(np.stack([parts[n] for n in names]), axis=0)
    region = np.array([names[i].split(".")[0] for i in lab])
    idx = np.zeros(len(q), np.int32)                      # 0 shirt
    idx[(region == "leg") | ((region == "torso") & (c[:, 2] < 0.998))] = 1     # trousers
    idx[region == "shoe"] = 2
    idx[region == "neck"] = 3                             # skin
    idx[(region == "neck") & (c[:, 2] < 1.47)] = 0
    if S["tee"]:                                          # short sleeves, a round neck
        full = np.array(names)[lab]
        for s, side in SIDES.items():
            idx[(full == f"arm.{s}") & (arm_t(c, side) > TEE_SLEEVE)] = 3
        idx[(region == "neck") | (region == "torso")] = 0
        idx[(neckline(c) < 0.004) & (c[:, 2] > 1.40)] = 3      # the edge hides under the rib
        idx[(region == "torso") & (c[:, 2] < 0.998)] = 1
    if S["shorts"]:
        idx[(region == "leg") & (c[:, 2] < SHORTS_Z)] = 3
    obs["body"] = to_object("body", v, q, coll, (shirt, trousers, shoes, skin), idx)

    # hands
    for s, side in SIDES.items():
        S_, E, W, d, w, n = arm(side)
        lo = np.array(W) - 0.13
        hi = np.array(W) + 0.13
        v, q = sdf.mesh_sdf(lambda P, side=side: hand_sdf(P, side), lo, hi, st(0.0022))
        obs[f"hand.{s}"] = to_object(f"hand.{s}", v, q, coll, (skin,))

    # head, with lips and the inside of the mouth
    v, q = sdf.mesh_sdf(head_parts, (-0.12, -0.145, 1.55), (0.12, 0.135, 1.845), st(0.0024))
    c = centroids(v, q)
    idx = np.zeros(len(q), np.int32)
    lip_zone = (lips_sdf(c) < 0.0012) & (c[:, 1] < -0.094)
    idx[lip_zone] = 1
    idx[mouth_hollow(c) < 0.0035] = 2
    idx[(np.abs(c[:, 2] - MOUTH_Z) < 0.0022) & (np.abs(c[:, 0]) < 0.022) & (c[:, 1] > -0.104) & (c[:, 1] < -0.05)] = 2
    face_skin = skin
    if S.get("freckles"):
        face_skin = skin.copy()
        face_skin.name = "clay_skin_face"
        add_freckles(face_skin, S["freckles"])
    obs["head"] = to_object("head", v, q, coll, (face_skin, lips, mouth), idx, head=True)
    if S.get("freckles"):
        # freckles across the nose and cheeks: a mask and the rest positions for the shader
        me = obs["head"].data
        V = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", V)
        V = V.reshape(-1, 3)
        H = np.array(HEAD_PIVOT, np.float32) + (V - np.array(HEAD_PIVOT + HEAD_OFFSET, np.float32)) / HEAD_SCALE
        band = np.exp(-((H[:, 2] - 1.689) / 0.019) ** 2) * sdf.smoothstep(0.066, 0.045, np.abs(H[:, 0])) \
            * sdf.smoothstep(-0.07, -0.085, H[:, 1])
        me.attributes.new("freckle", "FLOAT", "POINT").data.foreach_set("value", band.astype(np.float32))
        me.attributes.new("rest", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", V.ravel())

    # hair cap and coils, beard, brows
    v, q = sdf.mesh_sdf(hair_cap_sdf, (-0.15, -0.16, 1.58), (0.15, 0.17, 1.96), st(0.0025))
    obs["hair_cap"] = to_object("hair_cap", v, q, coll, (hair_m,), smooth_iters=3, head=True)
    # the other hair styles, hidden: show one and hide hair_cap to swap
    alt = bpy.data.collections.new("hair_styles")
    coll.children.link(alt)
    for style in HAIR_STYLE_LIST:
        if style == HAIR_STYLE:
            continue
        v, q = sdf.mesh_sdf(lambda P, s=style: hair_cap_sdf(P, s), (-0.15, -0.16, 1.56), (0.15, 0.17, 1.96),
                            st(0.0025))
        ob = obs[f"hair_{style}"] = to_object(f"hair_{style}", v, q, alt, (hair_m,), smooth_iters=3, head=True)
        ob.hide_render = ob.hide_viewport = True
    if S["beard_on"]:
        v, q = sdf.mesh_sdf(beard_sdf, (-0.11, -0.13, 1.55), (0.11, 0.06, 1.72), st(0.0022))
        obs["beard"] = to_object("beard", v, q, coll, (beard_m,), head=True)
    for s, side in SIDES.items():
        cx = 0.036 * side
        v, q = sdf.mesh_sdf(lambda P, side=side: brow_sdf(P, side), (cx - 0.04, -0.11, 1.71), (cx + 0.04, -0.06, 1.755),
                            st(0.0012))
        obs[f"brow.{s}"] = to_object(f"brow.{s}", v, q, coll, (brow_m,), head=True)

    # eyes and lids
    eyes, lids = build_eyes(coll, skin)
    for s in SIDES:
        obs[f"eye.{s}"] = eyes[s]
        (obs[f"lid_upper.{s}"], obs[f"lid_lower.{s}"], obs[f"lash.{s}"], obs[f"lashlow.{s}"],
         obs[f"caruncle.{s}"]) = lids[s]

    # teeth: curved rows, the upper on the head, the lower on the jaw
    # the upper row is tall, so a grin shows a full row of teeth
    for nm, zc, hh, rx, ry, front in (("teeth_upper", MOUTH_Z + 0.0045, 0.0068, 0.026, 0.03, -0.0925),
                                      ("teeth_lower", MOUTH_Z - 0.0068, 0.0045, 0.023, 0.028, -0.0895)):
        v, q = sdf.mesh_sdf(lambda P, a=(zc, rx, ry, front, hh): teeth_sdf(P, *a), (-0.034, -0.1, zc - 0.011),
                            (0.034, -0.05, zc + 0.011), 0.0008)
        obs[nm] = to_object(nm, v, q, coll, (teeth_m,), smooth_iters=1, head=True)
    v, q = sdf.mesh_sdf(tongue_sdf, (-0.022, -0.105, MOUTH_Z - 0.02), (0.022, -0.055, MOUTH_Z), 0.001)
    obs["tongue"] = to_object("tongue", v, q, coll, (clay("tongue", "#B85F5C", rough=0.35, sss=0.15, finger=0.04),),
                              smooth_iters=1, head=True)

    if S["glasses_on"]:
        frame = clay("glasses", S["glasses"], rough=0.42, sss=0.0, finger=0.03)
        frame.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.25
        v, q = sdf.mesh_sdf(glasses_sdf, (-0.105, -0.12, 1.68), (0.105, 0.03, 1.735), st(0.0011))
        obs["glasses"] = to_object("glasses", v, q, coll, (frame,), smooth_iters=1, head=True)

    # clothes on top: vest (knit body, rolled trims), collar, tie or buttoned front, belt
    if S["vest_on"]:
        v, q = sdf.mesh_sdf(vest_sdf, (-0.26, -0.16, 0.96), (0.26, 0.16, 1.53), st(0.004))
        obs["vest"] = to_object("vest", v, q, coll, (vest,))
    if S["collar_on"]:
        v, q = sdf.mesh_sdf(collar_sdf, (-0.1, -0.11, 1.42), (0.1, 0.1, 1.56), st(0.0016))
        obs["collar"] = to_object("collar", v, q, coll, (shirt,))
    if S["tee"]:
        v, q = sdf.mesh_sdf(neck_rib_sdf, (-0.1, -0.1, 1.40), (0.1, 0.1, 1.56), st(0.0018))
        obs["collar"] = to_object("collar", v, q, coll, (shirt,))
        v, q = sdf.mesh_sdf(sleeves_sdf, (-0.5, -0.12, 1.1), (0.5, 0.14, 1.5), st(0.0028))
        obs["sleeves"] = to_object("sleeves", v, q, coll, (shirt,))
    if S["tee"] and S["shorts"]:
        v, q = sdf.mesh_sdf(hems_sdf, (-0.26, -0.18, 0.54), (0.26, 0.18, 1.03), st(0.003))
        c = centroids(v, q)
        obs["hems"] = to_object("hems", v, q, coll, (shirt, trousers), (c[:, 2] < 0.8).astype(np.int32))
    if S["badge_on"]:
        badge_m = clay("badge", S["badge"], rough=0.5, sss=0.0, finger=0.04)
        trim_m = clay("badge_trim", S["badge_trim"], rough=0.5, sss=0.0, finger=0.04)
        v, q = sdf.mesh_sdf(badge_sdf, (-0.07, -0.2, 1.23), (0.07, -0.04, 1.37), 0.0011)
        obs["badge"] = to_object("badge", v, q, coll, (badge_m, trim_m), badge_trim(centroids(v, q)).astype(np.int32),
                                 smooth_iters=1)
    if S["tie_on"]:
        v, q = sdf.mesh_sdf(tie_sdf, (-0.06, -0.2, 1.04), (0.06, -0.05, 1.51), st(0.0016))
        obs["tie"] = to_object("tie", v, q, coll, (tie,))
    if S["buttons_on"]:
        v, q = sdf.mesh_sdf(placket_sdf, (-0.03, -0.2, 0.98), (0.03, -0.05, 1.47), st(0.0018))
        obs["placket"] = to_object("placket", v, q, coll, (shirt,))
        v, q = sdf.mesh_sdf(buttons_sdf, (-0.012, -0.2, 1.07), (0.012, -0.05, 1.45), 0.0009)
        obs["buttons"] = to_object("buttons", v, q, coll, (buttons_m,), smooth_iters=1)
    if S["belt_on"]:
        v, q = sdf.mesh_sdf(belt_sdf, (-0.22, -0.16, 0.95), (0.22, 0.16, 1.02), st(0.003))
        obs["belt"] = to_object("belt", v, q, coll, (belt,))
    return obs


configure(CHARACTER)
