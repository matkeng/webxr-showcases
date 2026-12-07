"""
Extra motions for the blockworld cast, plus helpers to direct a shot.

Actions (built once per body type, shared by every rig; children get
"child_" versions). Loops repeat; one-shots end on a pose that holds.

  Talking       talk, talk_excited, point, shrug, nod, shake_head, think
  Feelings      cheer, clap, dance, cower, look_around
  Everyday      pick_up, carry, sit_chair, type, drive, push, throw, salute,
                kneel, jump
  Action        climb, fall, get_up, fall_back
  TV studio     sit_talk, sit_listen, present, operate_camera, hold_boom, cue,
                stir, pour

Shot helpers (see the README for a worked example):
  perform(rig, [("walk", 48), ("wave", 32), ...], start)
                          queue actions on the rig's NLA with short blends
  walk_path(rig, points, start, gait="walk")
                          move the rig along a path at the gait's real speed
                          (no foot sliding) and play the gait while it moves
  climb_to(rig, height, start)
                          rise up a ladder while playing "climb"
  turn_to(rig, target, frame)
                          turn on the spot to face a point or a direction
  grab(prop, rig, frame) / release(prop, frame)
                          put a prop in a hand from a frame, and let go

Bone axes are the cast's: +X rotation swings or bends forward (knees bend
with negative values), Y twists, Z moves sideways (+ moves .L outward).
"""

import math

import bpy
from mathutils import Matrix, Vector

import build_character as bc

P = bc.P
SIDE_OUT = bc.SIDE_OUT


def anim(rig, name, length, cyclic=True):
    return bc.Animator(rig, name, length, cyclic)


def squat(a, f, lay, angle, lean=0.0):
    """Bend both knees by `angle` keeping the feet planted under the hips."""
    a.loc("hips", f, up=-lay.L * (1 - math.cos(math.radians(angle))))
    for side in ("L", "R"):
        a.rot(f"thigh.{side}", f, x=angle)
        a.rot(f"shin.{side}", f, x=-2 * angle)
    a.rot("torso", f, x=lean)


def arms(a, f, x=0.0, z=4.0, fore=8.0, sides=("L", "R")):
    """Both arms alike. z is outward for both sides."""
    for side in sides:
        a.rot(f"upper_arm.{side}", f, x=x, z=z * SIDE_OUT[side])
        a.rot(f"forearm.{side}", f, x=fore)


def seated(a, f, lay, lean=0.0):
    """Sitting on a chair or seat at knee height: thighs level, shins down."""
    a.loc("hips", f, up=-(lay.L - lay.knee))
    for side in ("L", "R"):
        a.rot(f"thigh.{side}", f, x=90, z=-3 * SIDE_OUT[side])
        a.rot(f"shin.{side}", f, x=-90)
    a.rot("torso", f, x=lean)


def walk_legs(a, f, t, amp=32, knee=35):
    s = math.sin(2 * math.pi * t)
    for side, sg in (("L", 1), ("R", -1)):
        a.rot(f"thigh.{side}", f, x=amp * s * sg)
        ph = 2 * math.pi * t + (0 if sg > 0 else math.pi)
        a.rot(f"shin.{side}", f, x=-max(0.0, math.cos(ph)) * knee)
    a.loc("hips", f, up=0.6 * abs(math.cos(2 * math.pi * t)) - 0.6)


# ---------------------------------------------------------------------------
# Talking
# ---------------------------------------------------------------------------
def make_talk(rig, lay, name):
    """Relaxed conversation: hands come up to explain, head nods along."""
    a = anim(rig, name, 96)
    keys = [  # (frame, R upper x, R fore, L upper x, L fore, head x, head y, torso y)
        (1, 10, 40, 4, 12, 0, 0, 0), (14, 25, 75, 6, 14, 4, -4, 3), (26, 18, 60, 22, 70, -2, 3, -2),
        (40, 30, 85, 18, 55, 3, 6, 2), (54, 12, 45, 28, 80, -3, -3, -3), (68, 26, 80, 10, 30, 4, 2, 2),
        (82, 16, 55, 6, 14, -1, -4, 0), (97, 10, 40, 4, 12, 0, 0, 0)]
    for f, rx, rf, lx, lf, hx, hy, ty in keys:
        a.rot("upper_arm.R", f, x=rx, z=-8)
        a.rot("forearm.R", f, x=rf)
        a.rot("upper_arm.L", f, x=lx, z=8)
        a.rot("forearm.L", f, x=lf)
        a.rot("head", f, x=hx, y=hy)
        a.rot("torso", f, y=ty)
        a.loc("hips", f, up=-0.1)
    a.face(1, "neutral", mouth=None)
    return a.finish()


def make_talk_excited(rig, lay, name):
    """Big, bouncy gestures with both arms."""
    a = anim(rig, name, 48)
    for f, lift, spread, bob in ((1, 20, 20, 0), (12, 60, 45, 1.0), (24, 30, 25, 0), (36, 70, 55, 1.0),
                                 (49, 20, 20, 0)):
        for side in ("L", "R"):
            a.rot(f"upper_arm.{side}", f, x=lift, z=spread * SIDE_OUT[side])
            a.rot(f"forearm.{side}", f, x=40 + lift / 2)
        a.loc("hips", f, up=bob)
        a.rot("head", f, x=-6 * bob, y=4 * bob)
        a.rot("torso", f, x=-3 * bob)
    a.face(1, "happy", mouth=None)
    return a.finish()


def make_point(rig, lay, name):
    """Point ahead with the right arm, then hold."""
    a = anim(rig, name, 24, cyclic=False)
    arms(a, 1)
    a.rot("upper_arm.R", 10, x=60, z=-6)
    a.rot("forearm.R", 10, x=20)
    a.rot("upper_arm.R", 16, x=88, z=-4)
    a.rot("forearm.R", 16, x=0)
    a.rot("torso", 16, y=-8, x=3)
    a.rot("head", 16, x=-3, y=-4)
    a.face(1, "neutral", mouth=None)
    a.face(12, "determined", mouth=None)
    return a.finish()


def make_shrug(rig, lay, name):
    a = anim(rig, name, 32, cyclic=False)
    arms(a, 1)
    for f in (10, 22):
        for side in ("L", "R"):
            a.rot(f"upper_arm.{side}", f, x=15, z=28 * SIDE_OUT[side])
            a.rot(f"forearm.{side}", f, x=85, y=-25 * SIDE_OUT[side])
        a.rot("head", f, z=8)
        a.loc("hips", f, up=0.4)
    arms(a, 32)
    a.rot("head", 32)
    a.loc("hips", 32)
    a.face(1, "neutral", mouth=None)
    a.face(8, "confused")
    a.face(30, "neutral")
    return a.finish()


def make_nod(rig, lay, name):
    a = anim(rig, name, 20)
    for f, x in ((1, 0), (6, 14), (11, 0), (16, 10), (21, 0)):
        a.rot("head", f, x=x)
    arms(a, 1)
    a.face(1, "happy", mouth=None)
    return a.finish()


def make_shake_head(rig, lay, name):
    a = anim(rig, name, 24)
    for f, y in ((1, 0), (5, 18), (11, -18), (17, 14), (21, -6), (25, 0)):
        a.rot("head", f, y=y)
    arms(a, 1)
    a.face(1, "determined", mouth=None)
    return a.finish()


def make_think(rig, lay, name):
    """Hand on chin, weight shifting, eyes up."""
    a = anim(rig, name, 96)

    def pose(f, t):
        s = math.sin(2 * math.pi * t)
        a.rot("upper_arm.R", f, x=40, z=32)
        a.rot("forearm.R", f, x=118)
        a.rot("upper_arm.L", f, x=35, z=-40)
        a.rot("forearm.L", f, x=95)
        a.rot("head", f, x=-6 + 2 * s, z=4)
        a.rot("torso", f, y=3 * s)
        a.loc("hips", f, up=-0.15 + 0.15 * s)

    bc.cycle(a, 4, pose)
    a.face(1, "look_up", mouth="flat")
    a.face(48, "confused", mouth=None)
    return a.finish()


# ---------------------------------------------------------------------------
# Feelings
# ---------------------------------------------------------------------------
def make_cheer(rig, lay, name):
    a = anim(rig, name, 24)

    def pose(f, t):
        s = math.sin(2 * math.pi * t)
        for side, sg in (("L", 1), ("R", -1)):
            a.rot(f"upper_arm.{side}", f, z=(150 + 12 * s * sg) * SIDE_OUT[side])
            a.rot(f"forearm.{side}", f, x=10 + 15 * abs(s))
        a.loc("hips", f, up=2.0 * abs(s))
        a.rot("head", f, x=-8)

    bc.cycle(a, 8, pose)
    a.face(1, "laugh")
    return a.finish()


def make_clap(rig, lay, name):
    a = anim(rig, name, 12)
    for f, close in ((1, 1), (4, 0), (7, 1), (10, 0), (13, 1)):
        for side in ("L", "R"):
            a.rot(f"upper_arm.{side}", f, x=55, z=(-14 if close else 6) * SIDE_OUT[side])
            a.rot(f"forearm.{side}", f, x=55, z=(-10 if close else 0) * SIDE_OUT[side])
        a.rot("head", f, x=-2 * close)
    a.face(1, "happy", mouth="smile")
    return a.finish()


def make_dance(rig, lay, name):
    a = anim(rig, name, 48)

    def pose(f, t):
        s, c = math.sin(2 * math.pi * t), math.cos(4 * math.pi * t)
        a.loc("hips", f, up=-0.8 + 0.8 * c, side=1.5 * s)
        a.rot("hips", f, y=12 * s)
        a.rot("torso", f, z=-6 * s, y=-10 * s)
        for side, sg in (("L", 1), ("R", -1)):
            up = max(0.0, s * sg)
            a.rot(f"upper_arm.{side}", f, x=30 + 60 * up, z=(30 + 70 * up) * SIDE_OUT[side])
            a.rot(f"forearm.{side}", f, x=60 - 30 * up)
            a.rot(f"thigh.{side}", f, x=25 * max(0.0, -s * sg), z=4 * SIDE_OUT[side])
            a.rot(f"shin.{side}", f, x=-40 * max(0.0, -s * sg))
        a.rot("head", f, z=8 * s, x=-3 * c)

    bc.cycle(a, 16, pose)
    a.face(1, "happy", mouth="smile")
    a.face(25, "wink", mouth="grin")
    return a.finish()


def make_cower(rig, lay, name):
    """Crouched, arms up in front of the face, trembling."""
    a = anim(rig, name, 12)

    def pose(f, t):
        j = 1.5 * math.sin(4 * math.pi * t)
        squat(a, f, lay, 35, lean=12)
        for side in ("L", "R"):
            a.rot(f"upper_arm.{side}", f, x=105 + j, z=-12 * SIDE_OUT[side])
            a.rot(f"forearm.{side}", f, x=95 - j)
        a.rot("head", f, x=10, y=j)

    bc.cycle(a, 4, pose)
    a.face(1, "scared")
    return a.finish()


def make_look_around(rig, lay, name):
    a = anim(rig, name, 96)
    for f, y in ((1, 0), (12, 38), (36, 38), (52, -38), (78, -38), (97, 0)):
        a.rot("head", f, y=y)
        a.rot("torso", f, y=y * 0.25)
    arms(a, 1)
    a.face(1, "neutral", mouth=None)
    a.face(10, "look_left", mouth=None)
    a.face(46, "look_right", mouth=None)
    a.face(80, "neutral", mouth=None)
    return a.finish()


# ---------------------------------------------------------------------------
# Everyday
# ---------------------------------------------------------------------------
def make_pick_up(rig, lay, name):
    """Squat, take hold of something at the feet and lift it to the chest.
    Ends in the carry pose. Use grab() at frame 24 to attach the prop."""
    a = anim(rig, name, 44, cyclic=False)
    arms(a, 1)
    a.rot("head", 1)
    squat(a, 16, lay, 70, lean=55)
    arms(a, 16, x=-22, z=-6, fore=8)
    a.rot("head", 16, x=-30)
    squat(a, 24, lay, 70, lean=55)
    arms(a, 24, x=-20, z=-9, fore=12)
    squat(a, 40, lay, 0)
    arms(a, 40, x=40, z=-10, fore=60)
    a.rot("head", 40)
    a.face(1, "neutral", mouth=None)
    a.face(18, "determined")
    a.face(38, "neutral")
    return a.finish()


def make_carry(rig, lay, name):
    """Walk holding something in both hands at the chest."""
    a = anim(rig, name, 24)

    def pose(f, t):
        walk_legs(a, f, t, amp=26, knee=30)
        arms(a, f, x=40, z=-10, fore=60)
        a.rot("torso", f, x=-3, y=2 * math.sin(2 * math.pi * t))

    bc.cycle(a, 8, pose)
    a.face(1, "neutral", mouth=None)
    return a.finish()


def make_sit_chair(rig, lay, name):
    """Sitting on a seat at knee height. Put the root in front of the seat,
    with the seat top at knee height (lay.knee px)."""
    a = anim(rig, name, 96)

    def pose(f, t):
        s = math.sin(2 * math.pi * t)
        seated(a, f, lay, lean=-2 + s)
        arms(a, f, x=35, z=3, fore=45)
        a.rot("head", f, x=-s, y=3 * math.sin(4 * math.pi * t))

    bc.cycle(a, 4, pose)
    a.face(1, "neutral", mouth=None)
    a.face(50, "blink", mouth=None)
    a.face(53, "neutral", mouth=None)
    return a.finish()


def make_type(rig, lay, name):
    """Seated, typing at a desk."""
    a = anim(rig, name, 16)
    for f, k in ((1, 0), (5, 1), (9, 0), (13, 1), (17, 0)):
        seated(a, f, lay, lean=6)
        for side, sg in (("L", 1), ("R", -1)):
            tap = k if sg > 0 else 1 - k
            a.rot(f"upper_arm.{side}", f, x=40, z=-6 * SIDE_OUT[side])
            a.rot(f"forearm.{side}", f, x=45 - 8 * tap)
        a.rot("head", f, x=8)
    a.face(1, "determined", mouth=None)
    return a.finish()


def make_drive(rig, lay, name):
    """Seated, hands on the wheel, steering a little. Seat at knee height,
    wheel about 0.5 m in front of the chest."""
    a = anim(rig, name, 96)
    for f, steer, look in ((1, 0, 0), (20, 10, 6), (40, 0, 0), (60, -12, -10), (80, -4, -2), (97, 0, 0)):
        seated(a, f, lay, lean=-6)
        for side, sg in (("L", 1), ("R", -1)):
            a.rot(f"upper_arm.{side}", f, x=62 + steer * sg, z=-6 * SIDE_OUT[side])
            a.rot(f"forearm.{side}", f, x=22)
        a.rot("torso", f, y=steer * 0.3)
        a.rot("head", f, y=look)
    a.face(1, "determined", mouth=None)
    return a.finish()


def make_push(rig, lay, name):
    """Lean in and push something heavy (walks forward slowly)."""
    a = anim(rig, name, 32)

    def pose(f, t):
        walk_legs(a, f, t, amp=28, knee=40)
        a.rot("torso", f, x=24)
        arms(a, f, x=64, z=-5, fore=18)
        a.rot("head", f, x=-18)

    bc.cycle(a, 8, pose)
    a.face(1, "determined", mouth="grimace")
    return a.finish()


def make_throw(rig, lay, name):
    """Overarm throw with the right hand. Release at frame 14."""
    a = anim(rig, name, 28, cyclic=False)
    arms(a, 1)
    a.rot("upper_arm.R", 9, x=-40, z=-120)
    a.rot("forearm.R", 9, x=70)
    a.rot("torso", 9, y=20, x=-6)
    a.rot("upper_arm.L", 9, x=60, z=10)
    a.rot("thigh.L", 9, x=18)
    a.rot("upper_arm.R", 14, x=120, z=-30)
    a.rot("forearm.R", 14, x=10)
    a.rot("torso", 14, y=-18, x=12)
    a.rot("upper_arm.L", 14, x=-20, z=10)
    a.rot("thigh.L", 14, x=0)
    a.rot("upper_arm.R", 20, x=50, z=-10)
    a.rot("forearm.R", 20, x=10)
    a.rot("torso", 20, y=-10, x=8)
    arms(a, 28)
    a.rot("torso", 28)
    a.face(1, "determined", mouth=None)
    a.face(14, "determined", mouth="grimace")
    a.face(24, "happy")
    return a.finish()


def make_salute(rig, lay, name):
    a = anim(rig, name, 20, cyclic=False)
    arms(a, 1)
    a.rot("upper_arm.R", 10, x=80, z=-62)
    a.rot("forearm.R", 10, x=135)
    a.rot("head", 10, x=-3)
    a.loc("hips", 10, up=0.3)
    a.face(1, "neutral", mouth=None)
    a.face(10, "determined")
    return a.finish()


def make_kneel(rig, lay, name):
    """Down on the right knee, left foot planted."""
    a = anim(rig, name, 48)

    def pose(f, t):
        s = math.sin(2 * math.pi * t)
        a.loc("hips", f, up=-(lay.L - lay.knee - 1.0) - 0.2 * s)
        a.rot("thigh.L", f, x=90)
        a.rot("shin.L", f, x=-90)
        a.rot("thigh.R", f, x=-8)
        a.rot("shin.R", f, x=-82)
        a.rot("torso", f, x=4)
        a.rot("upper_arm.L", f, x=40, z=4)
        a.rot("forearm.L", f, x=40)
        arms(a, f, x=8, fore=10, sides=("R",))
        a.rot("head", f, x=6 + s)

    bc.cycle(a, 4, pose)
    a.face(1, "neutral", mouth=None)
    return a.finish()


def make_jump(rig, lay, name):
    """Crouch, spring up with arms raised, land."""
    a = anim(rig, name, 32, cyclic=False)
    squat(a, 1, lay, 0)
    arms(a, 1)
    squat(a, 7, lay, 45, lean=18)
    arms(a, 7, x=-35, fore=20)
    for f in (13, 17):
        a.loc("hips", f, up=8 if f == 13 else 9)
        for side in ("L", "R"):
            a.rot(f"thigh.{side}", f, x=12)
            a.rot(f"shin.{side}", f, x=-30)
        a.rot("torso", f, x=-4)
        arms(a, f, x=0, z=150, fore=10)
    squat(a, 24, lay, 35, lean=12)
    arms(a, 24, x=20, z=20, fore=20)
    squat(a, 32, lay, 0)
    arms(a, 32)
    a.face(1, "determined", mouth=None)
    a.face(12, "laugh")
    a.face(30, "happy")
    return a.finish()


# ---------------------------------------------------------------------------
# Action
# ---------------------------------------------------------------------------
CLIMB_RISE = 0.5   # metres the body rises per climb cycle (one rung per step)


def make_climb(rig, lay, name):
    """Climbing a ladder in front (-Y). Plays on the spot: move the rig up
    CLIMB_RISE metres per cycle (climb_to does this)."""
    a = anim(rig, name, 24)

    def pose(f, t):
        s = math.sin(2 * math.pi * t)
        for side, sg in (("L", 1), ("R", -1)):
            k = 0.5 + 0.5 * s * sg          # 1 = this side reaching / stepping up
            a.rot(f"upper_arm.{side}", f, x=125 + 40 * k, z=-4 * SIDE_OUT[side])
            a.rot(f"forearm.{side}", f, x=60 - 40 * k)
            a.rot(f"thigh.{side}", f, x=15 + 55 * k)
            a.rot(f"shin.{side}", f, x=-20 - 70 * k)
        a.rot("torso", f, x=6)
        a.rot("head", f, x=-12)

    bc.cycle(a, 8, pose)
    a.face(1, "determined", mouth=None)
    return a.finish()


def lie_face_down(a, f, lay, arms_x=150, head=-55):
    a.loc("hips", f, up=-(lay.L - 2.1))
    a.rot("hips", f, x=90)
    for side in ("L", "R"):
        a.rot(f"thigh.{side}", f, x=0, z=4 * SIDE_OUT[side])
        a.rot(f"shin.{side}", f, x=0)
        a.rot(f"upper_arm.{side}", f, x=arms_x, z=20 * SIDE_OUT[side])
        a.rot(f"forearm.{side}", f, x=10)
    a.rot("torso", f)
    a.rot("head", f, x=head)


def make_fall(rig, lay, name):
    """Trip forward and land flat on the belly. Ends lying face down."""
    a = anim(rig, name, 36, cyclic=False)
    squat(a, 1, lay, 0)
    arms(a, 1)
    # trip: back leg kicks up, arms fly up
    a.rot("thigh.R", 7, x=-35)
    a.rot("shin.R", 7, x=-50)
    a.rot("thigh.L", 7, x=10)
    a.rot("hips", 7, x=20)
    a.loc("hips", 7, up=0.5)
    arms(a, 7, x=110, z=25, fore=20)
    # airborne
    a.rot("hips", 14, x=50)
    a.loc("hips", 14, up=-2)
    arms(a, 14, x=150, z=25, fore=10)
    a.rot("thigh.R", 14, x=-15)
    a.rot("shin.R", 14, x=-30)
    a.rot("thigh.L", 14, x=-5)
    # impact, small bounce, settle
    lie_face_down(a, 19, lay, head=-20)
    a.loc("hips", 23, up=-(lay.L - 3.0))
    a.rot("hips", 23, x=86)
    lie_face_down(a, 27, lay, head=-40)
    lie_face_down(a, 36, lay)
    a.face(1, "neutral", mouth=None)
    a.face(6, "surprised")
    a.face(19, "dizzy")
    return a.finish()


def make_get_up(rig, lay, name):
    """From lying face down (the end of fall) back to standing."""
    a = anim(rig, name, 48, cyclic=False)
    lie_face_down(a, 1, lay)
    # push up on straight arms: shoulders one arm's length off the floor
    arm = lay.shoulder - lay.L
    a.loc("hips", 12, up=arm * (1 - math.cos(math.radians(70))) - lay.L)
    a.rot("hips", 12, x=70)
    arms(a, 12, x=70, z=8, fore=0)
    a.rot("head", 12, x=-50)
    for side in ("L", "R"):
        a.rot(f"thigh.{side}", 12, x=30)
        a.rot(f"shin.{side}", 12, x=-60)
    # crouch
    a.rot("hips", 26, x=0)
    squat(a, 26, lay, 60, lean=40)
    arms(a, 26, x=-10, z=8, fore=20)
    a.rot("head", 26, x=-15)
    # stand
    squat(a, 40, lay, 0)
    arms(a, 40)
    a.rot("head", 40)
    a.rot("hips", 40)
    a.face(1, "dizzy")
    a.face(30, "worried", mouth=None)
    a.face(42, "neutral")
    return a.finish()


def make_fall_back(rig, lay, name):
    """Slip backwards and land sitting on the floor."""
    a = anim(rig, name, 30, cyclic=False)
    squat(a, 1, lay, 0)
    arms(a, 1)
    a.rot("thigh.L", 6, x=45)
    a.rot("thigh.R", 6, x=20)
    a.rot("torso", 6, x=-25)
    arms(a, 6, x=100, z=40, fore=30)
    a.loc("hips", 6, up=-1)
    for f in (14, 30):
        a.loc("hips", f, up=-lay.L + (1.2 if f == 14 else 0), forward=0)
        for side in ("L", "R"):
            a.rot(f"thigh.{side}", f, x=90 if f == 30 else 105, z=-4 * SIDE_OUT[side])
            a.rot(f"shin.{side}", f, x=0 if f == 30 else -20)
        a.rot("torso", f, x=-20 if f == 30 else -30)
        for side in ("L", "R"):
            a.rot(f"upper_arm.{side}", f, x=-35, z=18 * SIDE_OUT[side])
            a.rot(f"forearm.{side}", f, x=0)
        a.rot("head", f, x=6 if f == 30 else 15)
    a.face(1, "neutral", mouth=None)
    a.face(5, "surprised")
    a.face(16, "dizzy")
    a.face(28, "confused")
    return a.finish()


# ---------------------------------------------------------------------------
# TV studio: presenters at a desk or on a sofa, weather wall, crew
# ---------------------------------------------------------------------------
def make_sit_talk(rig, lay, name):
    """Seated and talking: hands explain above a desk, head nods along."""
    a = anim(rig, name, 96)
    keys = [  # (frame, R upper x, R fore, L upper x, L fore, head x, head y, torso y)
        (1, 38, 52, 36, 50, 0, 0, 0), (16, 48, 78, 38, 54, 4, -5, 3), (30, 40, 60, 50, 80, -2, 4, -2),
        (46, 52, 88, 42, 62, 3, 6, 2), (60, 38, 55, 52, 86, -3, -3, -3), (76, 50, 80, 38, 56, 4, 2, 2),
        (97, 38, 52, 36, 50, 0, 0, 0)]
    for f, rx, rf, lx, lf, hx, hy, ty in keys:
        seated(a, f, lay, lean=4)
        a.rot("upper_arm.R", f, x=rx, z=-10)
        a.rot("forearm.R", f, x=rf)
        a.rot("upper_arm.L", f, x=lx, z=10)
        a.rot("forearm.L", f, x=lf)
        a.rot("head", f, x=hx, y=hy)
        a.rot("torso", f, x=4, y=ty)
    return a.finish()


def make_sit_listen(rig, lay, name):
    """Seated, hands resting forward (on a desk or knees), nodding now and then."""
    a = anim(rig, name, 96)
    for f, hx, hy in ((1, 0, 0), (20, 6, 0), (30, 0, 0), (40, 6, 0), (52, 0, 0), (75, -2, 8), (97, 0, 0)):
        seated(a, f, lay, lean=3)
        arms(a, f, x=36, z=8, fore=48)
        a.rot("head", f, x=hx, y=hy)
    a.face(1, "happy", mouth=None)
    a.face(60, "blink", mouth=None)
    a.face(63, "happy", mouth=None)
    return a.finish()


def make_present(rig, lay, name):
    """Weather presenter: the right arm sweeps across a screen on the
    presenter's right while the left hand gestures. Stand with the screen
    to the character's right (-X when facing -Y)."""
    a = anim(rig, name, 96)
    for f, sweep, lift, lx, lf, hy in ((1, 62, 30, 20, 40, -12), (24, 70, 52, 30, 60, -22),
                                       (48, 66, 18, 18, 35, -8), (72, 74, 40, 28, 62, -20),
                                       (97, 62, 30, 20, 40, -12)):
        a.rot("upper_arm.R", f, x=lift, z=-sweep)
        a.rot("forearm.R", f, x=12)
        a.rot("upper_arm.L", f, x=lx, z=8)
        a.rot("forearm.L", f, x=lf)
        a.rot("head", f, y=hy)
        a.rot("torso", f, y=hy / 3)
    return a.finish()


def make_operate_camera(rig, lay, name):
    """Hands on a studio camera's pan bars, eyes on the viewfinder."""
    a = anim(rig, name, 96)
    for f, pan, tilt in ((1, 0, 0), (30, 5, 1), (60, -4, -1), (97, 0, 0)):
        arms(a, f, x=48, z=14, fore=42)
        a.rot("torso", f, x=6, y=pan)
        a.rot("head", f, x=10 + tilt, y=pan / 2)
    a.face(1, "determined", mouth=None)
    return a.finish()


def make_hold_boom(rig, lay, name):
    """Holding a boom pole up over the action."""
    a = anim(rig, name, 96)
    for f, sway in ((1, 0), (48, 1), (97, 0)):
        a.rot("upper_arm.R", f, x=155 + 4 * sway, z=-6)
        a.rot("forearm.R", f, x=10)
        a.rot("upper_arm.L", f, x=128 + 4 * sway, z=14)
        a.rot("forearm.L", f, x=28)
        a.rot("torso", f, x=-4, y=6 * sway - 3)
        a.rot("head", f, x=-14)
    return a.finish()


def make_cue(rig, lay, name):
    """Floor manager: count down with a raised hand, then cue the presenter."""
    a = anim(rig, name, 48, cyclic=False)
    arms(a, 1)
    a.rot("upper_arm.R", 8, x=155, z=-10)
    a.rot("forearm.R", 8, x=20)
    for f in (14, 20, 26):
        a.rot("head", f - 3, x=0)
        a.rot("head", f, x=6)
    a.rot("upper_arm.R", 30, x=150, z=-10)
    a.rot("forearm.R", 30, x=10)
    a.rot("upper_arm.R", 38, x=82, z=-6)
    a.rot("forearm.R", 38, x=0)
    a.rot("upper_arm.R", 48, x=80, z=-6)
    a.rot("forearm.R", 48, x=0)
    a.rot("head", 48, x=0)
    a.face(1, "determined", mouth=None)
    return a.finish()


def make_stir(rig, lay, name):
    """Standing at a counter, stirring a pot with the right hand while the
    left steadies it. Counter top at about 0.9 m, just in front."""
    a = anim(rig, name, 32)

    def pose(f, t):
        c, s_ = math.cos(2 * math.pi * t), math.sin(2 * math.pi * t)
        a.rot("upper_arm.R", f, x=46 + 6 * s_, z=-8 + 8 * c)
        a.rot("forearm.R", f, x=46 - 6 * s_)
        a.rot("upper_arm.L", f, x=38, z=10)
        a.rot("forearm.L", f, x=52)
        a.rot("torso", f, x=6, y=2 * c)
        a.rot("head", f, x=14, y=3 * s_)

    bc.cycle(a, 8, pose)
    return a.finish()


def make_pour(rig, lay, name):
    """Holding a flask up in the right hand and tipping it into a beaker
    held in the left (science experiments, pouring batter)."""
    a = anim(rig, name, 72)
    for f, tip, lift in ((1, 0, 0), (18, 0, 6), (30, -55, 8), (48, -60, 8), (60, 0, 4), (73, 0, 0)):
        a.rot("upper_arm.R", f, x=62 + lift, z=-14)
        a.rot("forearm.R", f, x=38, y=tip)
        a.rot("upper_arm.L", f, x=44, z=6)
        a.rot("forearm.L", f, x=48)
        a.rot("torso", f, x=4)
        a.rot("head", f, x=12, y=-6)
    a.face(1, "determined", mouth=None)
    a.face(30, "surprised", mouth=None)
    a.face(56, "happy", mouth=None)
    return a.finish()


MOTION_MAKERS = [
    ("talk", make_talk), ("talk_excited", make_talk_excited), ("point", make_point), ("shrug", make_shrug),
    ("nod", make_nod), ("shake_head", make_shake_head), ("think", make_think),
    ("cheer", make_cheer), ("clap", make_clap), ("dance", make_dance), ("cower", make_cower),
    ("look_around", make_look_around),
    ("pick_up", make_pick_up), ("carry", make_carry), ("sit_chair", make_sit_chair), ("type", make_type),
    ("drive", make_drive), ("push", make_push), ("throw", make_throw), ("salute", make_salute),
    ("kneel", make_kneel), ("jump", make_jump),
    ("climb", make_climb), ("fall", make_fall), ("get_up", make_get_up), ("fall_back", make_fall_back),
    ("sit_talk", make_sit_talk), ("sit_listen", make_sit_listen), ("present", make_present),
    ("operate_camera", make_operate_camera), ("hold_boom", make_hold_boom), ("cue", make_cue),
    ("stir", make_stir), ("pour", make_pour),
]


# ---------------------------------------------------------------------------
# Shot helpers
# ---------------------------------------------------------------------------
def _act(rig, base):
    name = bc.action_prefix(rig.get("body_type", "adult")) + base
    if name not in bpy.data.actions:
        raise KeyError(f"no action {name!r}; actions: idle walk run sit lie wave + motions.MOTION_MAKERS")
    return bpy.data.actions[name]


def _strip(track, name, start, act, frames):
    st = track.strips.new(name, int(start), act)
    if hasattr(st, "action_slot") and st.action_slot is None and len(act.slots):
        st.action_slot = act.slots[0]
    length = act.frame_range[1] - act.frame_range[0]
    if act.use_cyclic:
        st.repeat = max(frames / length, 0.01)
    else:                       # one-shot: play once, then hold its last pose
        st.action_frame_end = st.action_frame_start + max(frames, 1)
    return st


def body_tracks(rig):
    """The two NLA tracks body actions alternate on (so they can cross-fade).
    They're kept at the bottom of the stack, under the dialogue track."""
    ad = rig.animation_data_create()
    if ad.action is not None and not _is_motion_action(ad.action):
        ad.action = None             # body poses come from the NLA from now on
    if "body_0" not in ad.nla_tracks:
        first = ad.nla_tracks[0] if len(ad.nla_tracks) else None
        if first is None:
            t0 = ad.nla_tracks.new()
            t0.name = "body_0"
            t1 = ad.nla_tracks.new(prev=t0)
            t1.name = "body_1"
        else:  # tracks exist (e.g. dialogue): nothing can be inserted below them, so rebuild order
            raise RuntimeError("call perform()/walk_path() before lipsync.say() on a new rig")
    return [ad.nla_tracks["body_0"], ad.nla_tracks["body_1"]]


def _is_motion_action(act):
    return bool(act.get("blockworld_motion", False))


def _extend(st, frames):
    """Make a strip `frames` longer (looping or holding its last pose)."""
    if frames <= 0:
        return
    act = st.action
    if act.use_cyclic:
        length = act.frame_range[1] - act.frame_range[0]
        st.repeat += frames / length
    else:
        st.action_frame_end += frames


def perform(rig, steps, start=None, blend=6):
    """Queue body actions on the rig's NLA, one after another, cross-fading
    `blend` frames between them. steps: [(action, frames), ...]:
        end = perform(rig, [("walk", 48), ("wave", 32), ("talk", 96)], start=1)
    Base names: children get their child_ versions automatically. Looping
    actions repeat to fill their frames, one-shots play once and hold.
    Without `start` it carries on where the previous perform() ended. The
    last action keeps playing (or holding) after the end. Returns the end
    frame."""
    tracks = body_tracks(rig)
    prev = None
    if "_nla_strip" in rig:
        prev = tracks[rig["_nla_track"]].strips.get(rig["_nla_strip"])
    if start is None:
        start = rig.get("_nla_end", 1)
    if prev is not None:
        if start < prev.frame_end - 0.5:
            raise ValueError(f"perform: start {start} is before the previous step ends ({prev.frame_end:.0f})")
        _extend(prev, start - prev.frame_end)
    parity = rig["_nla_track"] if prev is not None else 1
    f = float(start)
    for base, frames in steps:
        act = _act(rig, base)
        t = (parity + 1) % 2
        s0 = f - blend if prev is not None else f
        st = _strip(tracks[t], f"{base}_{int(f)}", s0, act, frames + (f - s0))
        st.extrapolation = "NOTHING"
        if prev is None:
            st.extrapolation = "HOLD" if not len(tracks[(t + 1) % 2].strips) else "NOTHING"
        else:
            if prev.extrapolation == "HOLD_FORWARD":
                prev.extrapolation = "NOTHING"
            if t == 1:
                st.blend_in = blend       # upper track fades in over the lower
            else:
                prev.blend_out = blend    # upper track fades out to reveal the lower
        prev, parity = st, t
        f += frames
    if prev.extrapolation != "HOLD":
        prev.extrapolation = "HOLD_FORWARD"
    rig["_nla_track"], rig["_nla_strip"] = parity, prev.name
    rig["_nla_end"] = f
    return f


def _motion_action(rig):
    """The rig's active action holds only its object-level movement (location
    and rotation); body poses come from the NLA tracks under it."""
    ad = rig.animation_data_create()
    if ad.action is None or not _is_motion_action(ad.action):
        act = bpy.data.actions.new(f"move_{rig.name}")
        act["blockworld_motion"] = True
        ad.action = act
        if hasattr(ad, "action_slot") and ad.action_slot is None and len(act.slots):
            ad.action_slot = act.slots[0]
    return ad.action


def _key_transform(rig, frame, loc=None, yaw=None):
    _motion_action(rig)
    if loc is not None:
        rig.location = loc
        rig.keyframe_insert("location", frame=frame)
    if yaw is not None:
        rig.rotation_euler.z = yaw
        rig.keyframe_insert("rotation_euler", index=2, frame=frame)
    ad = rig.animation_data
    if hasattr(ad, "action_slot") and ad.action_slot is None and len(ad.action.slots):
        ad.action_slot = ad.action.slots[0]


def _linear(rig):
    for fc in bc.channelbag(rig.animation_data.action, rig).fcurves:
        if fc.data_path == "location":
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"


def gait_speed(rig, gait):
    """Metres per frame (24 fps) that matches the gait's footsteps."""
    leg = bc.BODY_TYPES[rig.get("body_type", "adult")]["leg"] * P
    dist, frames = {"walk": (2 * 2 * leg * math.sin(math.radians(32)), 24),
                    "carry": (2 * 2 * leg * math.sin(math.radians(26)), 24),
                    "push": (2 * 2 * leg * math.sin(math.radians(28)) * 0.6, 32),
                    "run": (2 * leg * (math.sin(math.radians(58)) + math.sin(math.radians(42))), 16)}[gait]
    return dist / frames


def walk_path(rig, points, start=None, gait="walk", then=(("idle", 48),), turn_frames=6):
    """Move the rig through `points` [(x, y), ...] in metres at the gait's
    natural speed (walk, run, carry or push), turning to face each leg of
    the path, and play the gait for exactly as long as it moves; then the
    `then` steps. Without `start` it carries on after the last perform().
    Returns the frame it arrives."""
    if start is None:
        start = rig.get("_nla_end", 1)
    speed = gait_speed(rig, gait)
    pts = [Vector((p[0], p[1], rig.location.z)) for p in points]
    f = float(start)
    yaw = rig.rotation_euler.z
    _key_transform(rig, f, pts[0], yaw)
    for a, b in zip(pts, pts[1:]):
        d = b - a
        if d.length < 1e-4:
            continue
        new_yaw = math.atan2(d.x, -d.y)          # characters face -Y at yaw 0
        while new_yaw - yaw > math.pi:
            new_yaw -= 2 * math.pi
        while new_yaw - yaw < -math.pi:
            new_yaw += 2 * math.pi
        _key_transform(rig, f + min(turn_frames, d.length / speed / 2), None, new_yaw)
        yaw = new_yaw
        f += d.length / speed
        _key_transform(rig, f, b, yaw)
    _linear(rig)
    perform(rig, [(gait, f - start)] + list(then), start)
    return f


def climb_to(rig, height, start=None, then=(("idle", 48),)):
    """Rise `height` metres up a ladder in front of the rig, playing climb at
    its natural pace. Returns the arrival frame."""
    if start is None:
        start = rig.get("_nla_end", 1)
    frames = height / CLIMB_RISE * 24
    _key_transform(rig, start, rig.location.copy())
    loc = rig.location.copy()
    loc.z += height
    _key_transform(rig, start + frames, loc)
    _linear(rig)
    perform(rig, [("climb", frames)] + list(then), start)
    return start + frames


def _constant(ob):
    ad = ob.animation_data
    if ad and ad.action:
        if hasattr(ad, "action_slot") and ad.action_slot is None and len(ad.action.slots):
            ad.action_slot = ad.action.slots[0]
        for fc in bc.channelbag(ad.action, ob).fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "CONSTANT"


def grab(prop, rig, frame, side="R"):
    """From `frame` on, `prop` follows the hand (forearm.<side>) from where
    it is at that frame. With pick_up, grab at the pick-up's frame 24."""
    sc = bpy.context.scene
    sc.frame_set(int(frame))
    bone = rig.pose.bones[f"forearm.{side}"]
    con = prop.constraints.new("CHILD_OF")
    con.name = f"held_{rig.name}_{int(frame)}"
    con.target = rig
    con.subtarget = bone.name
    con.inverse_matrix = (rig.matrix_world @ bone.matrix).inverted()
    con.influence = 0.0
    con.keyframe_insert("influence", frame=frame - 1)
    con.influence = 1.0
    con.keyframe_insert("influence", frame=frame)
    _constant(prop)
    return con


def release(prop, frame):
    """Let go at `frame`: the prop stays where the hand left it (put it down
    or drop it from there with your own keys)."""
    sc = bpy.context.scene
    sc.frame_set(int(frame))
    held = [c for c in prop.constraints if c.type == "CHILD_OF" and c.influence > 0.5]
    if not held:
        return
    world = prop.matrix_world.copy()
    prop.keyframe_insert("location", frame=frame - 1)            # keep the basis while held
    prop.keyframe_insert("rotation_euler", frame=frame - 1)
    for c in held:
        c.keyframe_insert("influence", frame=frame - 1)
        c.influence = 0.0
        c.keyframe_insert("influence", frame=frame)
    bpy.context.view_layer.update()
    prop.matrix_world = world
    prop.keyframe_insert("location", frame=frame)
    prop.keyframe_insert("rotation_euler", frame=frame)
    _constant(prop)


def turn_to(rig, target, frame, frames=8):
    """Turn the rig on the spot to face `target`, a point (x, y) or a yaw in
    degrees (0 faces -Y, the default camera side), over `frames` frames."""
    sc = bpy.context.scene
    sc.frame_set(int(frame))
    yaw = rig.matrix_world.to_euler().z
    if isinstance(target, (int, float)):
        new = math.radians(target)
    else:
        d = Vector((target[0], target[1])) - rig.matrix_world.translation.xy
        new = math.atan2(d.x, -d.y)
    while new - yaw > math.pi:
        new -= 2 * math.pi
    while new - yaw < -math.pi:
        new += 2 * math.pi
    _key_transform(rig, frame, yaw=yaw)
    _key_transform(rig, frame + frames, yaw=new)
