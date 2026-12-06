"""
The movie cast: one spec per character, built by build_character.py.

A spec only lists what differs from DEFAULT_SPEC in build_character.py.
"extras" are functions of the body Layout that return boxes (see the part
helpers in build_character.py); "text" items are printed labels.

Coordinates are in pixels (1 px = 1/16 m). Adults: hips at z=12, neck 24,
top of head 32. Children: hips 8, neck 17, top 25. The body faces -Y; the
torso spans x -4..4 and y -2..2; the character's left arm is at x 4..8.
"""

from build_character import box, front, ring, sym

# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------
WHITE, BLACK, SILVER, GOLD = "#F4F4F4", "#1A1A1A", "#C9CED3", "#E8B931"
HIVIS, REFLECT = "#D8F23A", "#B8BCC0"
NAVY, NAVY_DARK = "#1F2D55", "#1B2547"


# ---------------------------------------------------------------------------
# Reusable outfit pieces
# ---------------------------------------------------------------------------
def belt(color=BLACK, buckle=SILVER, pouches=False):
    def f(lay):
        L = lay.L
        p = [ring("torso", color, (-4, 4), (L + 0.2, L + 1.3), t=0.22),
             front("torso", buckle, (-0.7, 0.7), (L + 0.1, L + 1.4), t=0.34, bevel=0.2)]
        if pouches:
            p += sym(front("torso", color, (2.2, 3.4), (L - 0.2, L + 1.7), t=0.55, bevel=0.5))
        return p
    return f


def open_front(inner, w=1.4):
    """Open jacket / coat: a strip of the inner shirt down the middle."""
    return lambda lay: [front("torso", inner, (-w, w), (lay.L + 0.1, lay.neck - 0.05), t=0.12, bevel=0.1)]


def vest(color, stripe=REFLECT, inner=None):
    """Hi-vis vest with reflective stripes."""
    def f(lay):
        L, n = lay.L, lay.neck
        p = [ring("torso", color, (-4, 4), (L + 0.5, n - 0.1), t=0.25)]
        for z in (L + 3, L + 6.2):
            p.append(ring("torso", stripe, (-4, 4), (z, z + 0.7), t=0.33, bevel=0.2))
        p += sym(front("torso", stripe, (1.7, 2.4), (L + 6.9, n - 0.1), t=0.38, bevel=0.2))
        if inner:
            p.append(front("torso", inner, (-1.1, 1.1), (n - 3.2, n - 0.1), t=0.3, bevel=0.1))
        return p
    return f


def body_stripes(color, torso_z=(), arm=(), leg=(), thick=0.7):
    """Bands around torso / arms / shins. z values are offsets: torso and arm
    from the hips (lay.L), legs from the floor."""
    def f(lay):
        p = []
        for z in torso_z:
            p.append(ring("torso", color, (-4, 4), (lay.L + z, lay.L + z + thick), t=0.22, bevel=0.2))
        for z in arm:
            bone = "upper_arm.L" if lay.L + z >= lay.elbow else "forearm.L"
            p += sym(ring(bone, color, (4, 8), (lay.L + z, lay.L + z + thick), t=0.2, bevel=0.2))
        for z in leg:
            p += sym(ring("shin.L", color, (0, 4), (z, z + thick), t=0.2, bevel=0.2))
        return p
    return f


def badge(color, x, z_from_neck, w=1.6, h=0.9, t=0.3):
    """A small plate on the chest. z is measured down from the neck."""
    return lambda lay: [front("torso", color, (x - w / 2, x + w / 2),
                              (lay.neck - z_from_neck - h, lay.neck - z_from_neck), t=t, bevel=0.2)]


def sleeve_patch(color, side="L"):
    sgn = 1 if side == "L" else -1

    def f(lay):
        z = lay.neck - 2.5
        xs = (8, 8.25) if sgn > 0 else (-8.25, -8)
        return [box(f"upper_arm.{side}", color, xs, (-1.0, 1.0), (z - 1.6, z), 0.2)]
    return f


def tie(color):
    return lambda lay: [front("torso", color, (-0.45, 0.45), (lay.neck - 7, lay.neck - 0.9), t=0.3, bevel=0.2),
                        front("torso", color, (-0.7, 0.7), (lay.neck - 1.0, lay.neck - 0.1), t=0.34, bevel=0.2)]


def collar(color):
    return lambda lay: sym(front("torso", color, (0.3, 2.2), (lay.neck - 1.0, lay.neck - 0.05), t=0.2, bevel=0.2))


def epaulettes(color=BLACK, stripe=GOLD):
    def f(lay):
        n = lay.neck
        return sym(box("upper_arm.L", color, (4.3, 7.7), (-1.4, 1.4), (n - 0.05, n + 0.25), 0.2),
                   box("upper_arm.L", stripe, (6.0, 6.5), (-1.45, 1.45), (n + 0.2, n + 0.32), 0.1),
                   box("upper_arm.L", stripe, (6.9, 7.4), (-1.45, 1.45), (n + 0.2, n + 0.32), 0.1))
    return f


def coat_tails(color):
    """A coat that hangs over the thighs."""
    return lambda lay: sym(ring("thigh.L", color, (0, 4), (lay.knee + 1.2, lay.L), t=0.2))


def apron(color, tag=WHITE):
    def f(lay):
        L, n = lay.L, lay.neck
        p = [front("torso", color, (-3.5, 3.5), (L - 0.1, n - 2.4), t=0.25),
             front("torso", tag, (1.2, 2.8), (n - 5.0, n - 4.2), t=0.36, bevel=0.2)]
        p += sym(front("torso", color, (2.4, 3.1), (n - 2.5, n - 0.05), t=0.25, bevel=0.2),
                 front("thigh.L", color, (0.15, 3.85), (lay.knee + 0.4, L), t=0.25))
        return p
    return f


def pockets(color, z_from_neck=3.0):
    return lambda lay: sym(front("torso", color, (1.2, 3.2), (lay.neck - z_from_neck - 1.6,
                                                              lay.neck - z_from_neck), t=0.18, bevel=0.2))


def chevrons(color=GOLD):
    def f(lay):
        z = lay.neck - 3.6
        bars = [box("upper_arm.L", color, (8, 8.22), (-1.2, 1.2), (z + i * 0.75, z + i * 0.75 + 0.42), 0.1)
                for i in range(3)]
        return sym(*bars)
    return f


def stethoscope(tube="#2E2E2E", piece=SILVER):
    def f(lay):
        n = lay.neck
        return [front("torso", tube, (1.1, 1.5), (n - 6.8, n - 0.05), t=0.32, bevel=0.1),
                front("torso", tube, (-1.5, -1.1), (n - 5.0, n - 0.05), t=0.32, bevel=0.1),
                front("torso", piece, (0.6, 2.0), (n - 7.8, n - 6.6), t=0.5, bevel=0.3),
                front("torso", piece, (-1.9, -0.7), (n - 5.7, n - 4.8), t=0.42, bevel=0.3)]
    return f


def neckerchief(color="#D62828"):
    def f(lay):
        n = lay.neck
        return [front("torso", color, (-2.6, 2.6), (n - 1.4, n - 0.05), t=0.3, bevel=0.2),
                front("torso", color, (-1.3, 1.3), (n - 2.6, n - 1.4), t=0.3, bevel=0.2),
                front("torso", color, (-0.5, 0.5), (n - 3.5, n - 2.6), t=0.3, bevel=0.2)]
    return f


def chef_buttons(color=BLACK):
    def f(lay):
        p = []
        for z in (lay.L + 2.0, lay.L + 4.6, lay.L + 7.2):
            p += sym(front("torso", color, (1.0, 1.6), (z, z + 0.6), t=0.18, bevel=0.2))
        return p
    return f


def lanyard_whistle(cord="#E36B2C", whistle=SILVER):
    def f(lay):
        n = lay.neck
        return sym(front("torso", cord, (1.0, 1.3), (n - 4.8, n - 0.05), t=0.2, bevel=0.1)) + [
            front("torso", whistle, (-0.9, 1.4), (n - 5.9, n - 4.8), t=0.55, bevel=0.3)]
    return f


def flower(petal=WHITE, center="#F5C518"):
    def f(lay):
        z = lay.L + lay.T / 2 + 0.5
        p = [front("torso", center, (-0.4, 0.4), (z - 0.4, z + 0.4), t=0.3, bevel=0.2)]
        for dx, dz in ((-0.8, 0), (0.8, 0), (0, 0.8), (0, -0.8)):
            p.append(front("torso", petal, (dx - 0.4, dx + 0.4), (z + dz - 0.4, z + dz + 0.4), t=0.22, bevel=0.3))
        return p
    return f


def star_of_life(color=WHITE, x=2.2, z_from_neck=3.0):
    def f(lay):
        z = lay.neck - z_from_neck
        return [front("torso", color, (x - 0.25, x + 0.25), (z - 1.6, z), t=0.25, bevel=0.1),
                front("torso", color, (x - 0.8, x + 0.8), (z - 1.05, z - 0.55), t=0.25, bevel=0.1)]
    return f


# --- props held in the hands / sitting on the shoulder ----------------------
def wrench(color="#9EA3A8"):
    def f(lay):
        L = lay.L
        return [box("forearm.L", color, (5.5, 6.5), (-3.4, -2.5), (L - 3, L + 5)),
                box("forearm.L", color, (4.8, 7.2), (-3.4, -2.5), (L + 4, L + 4.8)),
                box("forearm.L", color, (4.8, 5.5), (-3.4, -2.5), (L + 4.8, L + 6.2)),
                box("forearm.L", color, (6.5, 7.2), (-3.4, -2.5), (L + 4.8, L + 6.2)),
                box("forearm.L", color, (5.1, 6.9), (-3.4, -2.5), (L - 3.8, L - 2.6))]
    return f


def book(cover="#2F6B3A", pages="#F3EEDC"):
    def f(lay):
        L = lay.L
        return [box("forearm.R", cover, (-9.4, -8.0), (-2.7, 2.7), (L - 0.5, L + 6)),
                box("forearm.R", pages, (-9.2, -8.2), (-2.85, -2.6), (L - 0.3, L + 5.8), 0.2)]
    return f


def handheld_radio(body=BLACK, screen="#8FA9BE", keys="#5A5F66"):
    def f(lay):
        L = lay.L
        return [box("forearm.L", body, (4.9, 7.4), (-4.3, -2.1), (L + 0.5, L + 5)),
                front("forearm.L", screen, (5.3, 7.0), (L + 3.2, L + 4.5), depth=4.3, t=0.12, bevel=0.1),
                front("forearm.L", keys, (5.3, 7.0), (L + 1.0, L + 2.8), depth=4.3, t=0.12, bevel=0.1)]
    return f


def rolled_plans(paper="#EEF2F6", line="#7EA6D8"):
    def f(lay):
        L = lay.L
        return [box("forearm.L", paper, (5.2, 6.8), (-3.7, -2.2), (L - 2.5, L + 7.5), 1.0),
                ring("forearm.L", line, (5.2, 6.8), (L + 0.5, L + 0.9), depth=0, t=0.1, bevel=0.1)]
    return f


def barcode_scanner(body="#2E2E2E", light="#E53935"):
    def f(lay):
        L = lay.L
        return [box("forearm.L", body, (5.5, 6.5), (-3.3, -2.3), (L - 1, L + 2)),
                box("forearm.L", body, (5.0, 7.0), (-4.6, -2.3), (L + 2, L + 3.6)),
                front("forearm.L", light, (5.4, 6.6), (L + 2.3, L + 3.3), depth=4.6, t=0.1, bevel=0.1)]
    return f


def parrot(green="#3DBB3A", dark="#1F8A2A", beak="#F5A623"):
    """Perched on the left shoulder."""
    def f(lay):
        n = lay.neck
        return [box("upper_arm.L", green, (4.8, 7.2), (-1.0, 1.4), (n, n + 3.8)),
                box("upper_arm.L", green, (4.9, 7.1), (-1.6, 0.6), (n + 3.8, n + 5.9)),
                box("upper_arm.L", beak, (5.5, 6.5), (-2.5, -1.5), (n + 4.1, n + 5.0), 0.4),
                box("upper_arm.L", "#E53935", (4.95, 7.05), (-1.65, -0.6), (n + 3.5, n + 3.9), 0.2),
                box("upper_arm.L", dark, (5.4, 6.6), (1.4, 2.4), (n - 1.8, n + 1.2), 0.5),
                box("upper_arm.L", dark, (7.15, 7.45), (-0.7, 1.2), (n + 0.4, n + 3.3), 0.3),
                box("upper_arm.L", dark, (4.55, 4.85), (-0.7, 1.2), (n + 0.4, n + 3.3), 0.3),
                box("upper_arm.L", BLACK, (7.05, 7.2), (-1.2, -0.6), (n + 4.7, n + 5.3), 0.1),
                box("upper_arm.L", BLACK, (4.8, 4.95), (-1.2, -0.6), (n + 4.7, n + 5.3), 0.1)]
    return f


def text(s, color, x, z, size, bone="torso", depth=2.0):
    return dict(text=s, color=color, x=x, z=z, size=size, bone=bone, depth=depth)


# ---------------------------------------------------------------------------
# The cast (rows follow the reference sheet)
# ---------------------------------------------------------------------------
CAST = [
    # --- row 1 ------------------------------------------------------------
    dict(id="everyday", label="Everyday Person"),
    dict(id="police", label="Police", shirt=NAVY, pants=NAVY_DARK, shoes="#111111",
         hat="police_cap", hat_color=NAVY_DARK, hat_accent=WHITE,
         extras=[belt(pouches=True), sleeve_patch(GOLD, "R"), collar("#18234A"), badge(GOLD, -2.6, 1.4, 1.0, 1.1)],
         text=[text("POLICE", WHITE, 0.0, 19.6, 2.3)]),
    dict(id="fireman", label="Fireman", shirt="#C9A24A", pants="#C29A44", shoes="#1A1A1A",
         hat="fire_helmet", hat_color="#D7261E",
         extras=[body_stripes("#E8E23A", torso_z=(2.2, 6.4), arm=(3.4,), leg=(2.4,), thick=0.9),
                 body_stripes(SILVER, torso_z=(2.5, 6.7), arm=(3.7,), leg=(2.7,), thick=0.3),
                 belt(BLACK, BLACK), collar("#2A2A2A"), badge("#E8E23A", -2.3, 2.2, 1.4, 1.0)]),
    dict(id="doctor", label="Doctor", shirt="#F2F2F2", pants="#22305A",
         extras=[open_front("#7FB2E5", 1.3), coat_tails("#F2F2F2"), stethoscope(),
                 pockets("#E4E4E4", 7.5), badge("#7FB2E5", -2.4, 2.6, 1.2, 0.5, t=0.25)]),
    dict(id="army", label="Army Sergeant", shirt="camo", pants="camo", shoes="#1E1E1E",
         hat="beret", hat_color="#2F4A2A",
         extras=[chevrons(), belt("#3B3A2A", "#6B6A4A"), pockets("#4E5C33")]),
    dict(id="chef", label="Chef", shirt=WHITE, pants="#1E1E1E", shoes="#1E1E1E",
         hat="chef_hat", hat_color="#FAFAFA", extras=[neckerchief(), chef_buttons()]),
    dict(id="zookeeper", label="Zoo Keeper", shirt="#C8B68A", pants="#6E7A3C", shoes="#4A3626",
         hat="safari", hat_color="#C9AE7C", hat_accent="#5C4026",
         extras=[belt("#5C4026", "#C9A44A"), badge("#2F5E33", 2.0, 2.2, 3.4, 2.0, t=0.25),
                 pockets("#B8A67A"), parrot()],
         text=[text("ZOO", WHITE, 2.0, 20.75, 2.4, depth=2.25)]),

    # --- row 2 ------------------------------------------------------------
    dict(id="nurse", label="Nurse", shirt="#7FB6EC", pants="#7FB6EC", shoes="#EDEDED",
         hat="nurse_cap", hat_color="#FAFAFA",
         extras=[collar("#5E97CF"), badge(WHITE, 2.2, 3.5, 1.6, 0.9)]),
    dict(id="ambulance", label="Ambulance Officer", shirt="#1F5E3A", pants="#1A4D30", shoes="#111111",
         extras=[belt(pouches=True), body_stripes(REFLECT, leg=(2.2, 3.2), thick=0.5),
                 sleeve_patch("#2C6FD1", "R"), badge(GOLD, -2.6, 1.0, 1.0, 1.0, t=0.25)],
         text=[text("AMBULANCE", WHITE, 0.0, 19.8, 2.1)]),
    dict(id="parking", label="Parking Inspector", shirt=NAVY, pants=NAVY_DARK, shoes="#111111",
         hat="peaked_cap", hat_color=NAVY,
         extras=[vest(HIVIS, REFLECT, inner=NAVY), handheld_radio()],
         text=[text("P", WHITE, 0, 32.0, 3.4, bone="head", depth=4.6)]),
    dict(id="dad", label="Dad", hair="#5A3A22"),
    dict(id="mum", label="Mum", shirt="#9B5BC9", pants="#2D4E8A", hair="#6B4428", hair_style="long",
         lashes=True),
    dict(id="son", label="Son", body="child", shirt="#55B947", sleeve="short", pants="#5F7563",
         legwear="shorts", socks="#F2F2F2", shoes="#8A8F96"),
    dict(id="daughter", label="Daughter", body="child", shirt="#F48FB8", sleeve="short", legwear="dress",
         hair="#6B4428", hair_style="bob", hat="hair_clip", hat_color="#F06292", lashes=True,
         socks="#F2F2F2", shoes="#E35D92", extras=[flower()]),
    dict(id="construction", label="Construction Worker", shirt="#F26A1B", pants="#263A68", shoes="#2A2A2A",
         hat="hard_hat", hat_color="#F4F4F4",
         extras=[body_stripes(SILVER, torso_z=(3.0, 6.0), arm=(3.5, 8.0), thick=0.7),
                 lambda lay: sym(front("torso", SILVER, (1.6, 2.3), (lay.L + 6.7, lay.neck - 0.05), t=0.25,
                                       bevel=0.2))]),

    # --- row 3 ------------------------------------------------------------
    dict(id="teacher", label="Teacher", shirt="#9A6233", pants="#2B3F78", hair="#4B3020",
         glasses="glasses", extras=[open_front("#A98BD8", 1.6), book()]),
    dict(id="engineer", label="Engineer", shirt="#3FA66A", pants="#4A4A4A", shoes="#2A2A2A",
         hat="hard_hat", hat_color="#F4F4F4", extras=[vest(HIVIS, REFLECT, inner="#3FA66A"), rolled_plans()]),
    dict(id="mechanic", label="Mechanic", shirt="#2B4C8C", pants="#2B4C8C", shoes="#222222",
         extras=[pockets("#22407A"), collar("#22407A"), wrench()]),
    dict(id="pilot", label="Pilot", shirt="#F5F5F5", pants="#1E1E24", shoes="#111111", hair="#3B2A1E",
         glasses="sunglasses",
         extras=[tie("#1C2A4E"), epaulettes(), belt("#3A2A1E", GOLD), badge(GOLD, -2.3, 2.4, 1.8, 0.5, t=0.25),
                 pockets("#E6E6E6", 3.4)]),
    dict(id="busdriver", label="Bus Driver", shirt="#2D5BC0", pants="#1E2C55", shoes="#111111",
         hat="peaked_cap", hat_color="#1E2C55", hat_accent=GOLD,
         extras=[belt(), sleeve_patch(GOLD, "R"), badge("#F2C230", 2.2, 3.0, 1.6, 0.8)]),
    dict(id="paramedic", label="Paramedic", shirt="#2E8B57", pants="#1F6B43", shoes="#111111",
         extras=[belt(pouches=True), star_of_life(WHITE, 2.2, 2.4), sleeve_patch(GOLD, "R"),
                 body_stripes(WHITE, leg=(2.6,), thick=0.5)]),
    dict(id="lifeguard", label="Lifeguard", shirt="#F7D417", sleeve="short", pants="#E0302B",
         legwear="shorts", shoes="#E0A37A", extras=[lanyard_whistle()]),
    dict(id="security", label="Security Guard", shirt="#1E1E1E", pants="#151515", shoes="#0E0E0E",
         hat="peaked_cap", hat_color="#1E1E1E",
         extras=[belt(BLACK, SILVER, pouches=True), badge(SILVER, -2.2, 2.4, 1.2, 1.2), badge(WHITE, 2.2, 2.8, 1.6, 0.6)],
         text=[text("SECURITY", WHITE, 0, 32.0, 2.2, bone="head", depth=4.6)]),
    dict(id="shop", label="Shop Assistant", shirt="#86B9EA", pants="#3A3A44", shoes="#2A2A2A",
         hair="#6B4428", hair_style="ponytail", lashes=True,
         extras=[apron("#24386B"), barcode_scanner()]),
]

ROWS = [CAST[0:7], CAST[7:15], CAST[15:]]


def get(cast_id):
    for c in CAST:
        if c["id"] == cast_id:
            return c
    raise KeyError(f"no cast member '{cast_id}'. Choose from: {', '.join(c['id'] for c in CAST)}")
