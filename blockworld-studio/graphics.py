"""
Screen graphics for the Blockworld Breakfast studio, drawn with Pillow in
the cast's pixel style: the video wall behind the news desk, the weather
map, the desk front, the studio monitors and the lounge "window".

    python3 graphics.py            # writes textures/*.png

build_studio.py calls make_all() itself, so this only needs running by hand
to tweak the pictures. Edit the text constants below to change headlines,
forecast icons or temperatures.
"""

import math
import os
import random

from PIL import Image, ImageDraw, ImageFont

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
SHOW = "BLOCKWORLD BREAKFAST"
HEADLINE = "BABY GIRAFFE TAKES FIRST STEPS"
TICKER = "TRAFFIC: QUIET ON MAIN STREET  •  AIRPORT: ALL FLIGHTS ON TIME  •  ZOO OPENS 9AM"
FORECAST = [  # (longitude, latitude, icon, temperature, place, icon offset in pixels) on the mirrored map
    (153.0, -27.6, "sun_cloud", 24, "BLOCKTOWN", (-60, -40)),
    (151.1, -33.9, "rain", 19, "AIRPORT", (-150, 10)),
    (145.0, -37.8, "cloud", 17, "ZOO", (40, -60)),
    (133.9, -24.0, "sun", 35, "RED CENTRE", (0, 0)),
    (131.0, -13.0, "rain", 31, "TOP END", (0, 30)),
    (116.0, -31.9, "sun", 26, "WEST BAY", (-60, 0)),
    (146.6, -42.0, "snow", 4, "ISLAND", (250, -25)),
]

# Australia's outline (longitude, latitude), clockwise from North West Cape,
# and Tasmania. The weather map draws them mirror-imaged (east on the left).
MAINLAND = [
    (113.5, -22.0), (114.2, -26.5), (115.0, -30.0), (115.0, -33.5), (115.5, -34.3), (117.9, -35.1),
    (121.9, -33.9), (124.0, -33.0), (126.0, -32.3), (129.0, -31.6), (131.5, -31.5), (134.0, -32.6),
    (135.6, -34.8), (136.6, -33.6), (137.6, -33.0), (137.8, -34.8), (138.5, -34.9), (138.2, -35.6),
    (139.6, -36.8), (140.6, -38.0), (141.6, -38.4), (143.5, -38.8), (144.9, -37.9), (145.5, -38.6),
    (146.3, -39.1), (147.6, -38.0), (148.2, -37.8), (150.0, -37.4), (150.9, -34.5), (151.3, -33.8),
    (152.5, -32.0), (153.6, -28.2), (153.1, -25.5), (151.0, -23.5), (149.2, -21.0), (146.8, -19.2),
    (145.4, -16.4), (145.3, -14.9), (143.5, -14.0), (142.5, -10.7), (141.6, -12.6), (141.5, -15.5),
    (140.8, -17.5), (139.2, -17.4), (137.0, -16.0), (135.5, -14.8), (136.8, -12.2), (135.0, -12.0),
    (132.6, -11.5), (131.0, -12.2), (130.1, -13.2), (129.5, -15.0), (127.7, -14.1), (125.8, -14.5),
    (124.0, -16.2), (122.2, -17.8), (120.0, -19.8), (117.0, -20.6), (114.6, -21.8),
]
TASMANIA = [(144.6, -40.7), (146.6, -41.1), (148.3, -40.9), (148.3, -42.2), (147.9, -43.2), (146.8, -43.6),
            (145.9, -43.4), (145.2, -42.2)]

ORANGE, YELLOW, NAVY, RED = (255, 140, 40), (255, 205, 60), (22, 30, 64), (226, 50, 50)


def font(size):
    return ImageFont.truetype(FONT, size)


def _text_c(d, xy, msg, f, fill, shadow=None, off=6):
    w = d.textlength(msg, font=f)
    x, y = xy[0] - w / 2, xy[1]
    if shadow:
        d.text((x + off, y + off), msg, font=f, fill=shadow)
    d.text((x, y), msg, font=f, fill=fill)


# ---------------------------------------------------------------------------
# Pixel icons (each char is one block)
# ---------------------------------------------------------------------------
ICONS = {
    "sun": ["....Y..Y....", ".Y........Y.", "...YYYYYY...", "..YYYYYYYY..", "Y.YYYYYYYY.Y",
            "..YYYYYYYY..", "..YYYYYYYY..", "Y.YYYYYYYY.Y", "..YYYYYYYY..", "...YYYYYY...",
            ".Y........Y.", "....Y..Y...."],
    "cloud": ["............", "............", "....WWWW....", "...WWWWWW...", ".WWWWWWWWWW.",
              "WWWWWWWWWWWW", "WWWWWWWWWWWW", "GGGGGGGGGGGG", ".GGGGGGGGGG.", "............",
              "............", "............"],
    "sun_cloud": ["..Y..Y......", "...YYYY.....", ".YYYYYYY....", "..YYYYWWWW..", ".YYYYWWWWWW.",
                  "..YWWWWWWWWW", "..WWWWWWWWWW", "..GGGGGGGGGG", "...GGGGGGGG.", "............",
                  "............", "............"],
    "rain": ["....GGGG....", "...GGGGGG...", ".GGGGGGGGGG.", "GGGGGGGGGGGG", "DDDDDDDDDDDD",
             ".DDDDDDDDDD.", "............", ".B...B...B..", "B...B...B...", "............",
             "..B...B...B.", ".B...B...B.."],
    "snow": ["....WWWW....", "...WWWWWW...", ".WWWWWWWWWW.", "WWWWWWWWWWWW", "GGGGGGGGGGGG",
             ".GGGGGGGGGG.", "............", ".W...W...W..", "WWW.WWW.WWW.", ".W...W...W..",
             "....W...W...", "...WWW.WWW.."],
    "flask": ["....GGGG....", "....G..G....", "....G..G....", "....G..G....", "...G....G...",
              "..G......G..", "..GPPPPPPG..", ".GPPPPPPPPG.", ".GPPWPPPPPG.", "GPPPPPPWPPPG",
              "GPPPPPPPPPPG", "GGGGGGGGGGGG"],
    "whisk": [".....OO.....", "....O..O....", "...O.OO.O...", "...O.OO.O...", "...O.OO.O...",
              "....O..O....", ".....OO.....", ".....SS.....", ".....SS.....", ".....SS.....",
              ".....SS.....", ".....SS....."],
}
ICON_COLOURS = {"Y": (255, 204, 40), "W": (250, 250, 250), "G": (196, 204, 214), "D": (120, 130, 145),
                "B": (80, 170, 255), "P": (120, 230, 120),
                "O": (230, 236, 240), "S": (176, 112, 60)}


def draw_icon(d, name, cx, cy, block):
    rows = ICONS[name]
    x0, y0 = cx - len(rows[0]) * block / 2, cy - len(rows) * block / 2
    for j, row in enumerate(rows):
        for i, c in enumerate(row):
            if c in ICON_COLOURS:
                d.rectangle((x0 + i * block, y0 + j * block, x0 + (i + 1) * block - 1, y0 + (j + 1) * block - 1),
                            fill=ICON_COLOURS[c])


# ---------------------------------------------------------------------------
# Pictures
# ---------------------------------------------------------------------------
def sunrise_skyline(w=320, h=160, seed=4):
    """Low-res pixel sunrise over a blocky skyline (scale it up NEAREST)."""
    rng = random.Random(seed)
    im = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(im)
    bands = [(32, 40, 92), (60, 52, 120), (120, 70, 140), (200, 92, 120), (246, 130, 90), (255, 176, 92),
             (255, 212, 130)]
    bh = h * 0.72 / len(bands)
    for i, c in enumerate(bands):
        d.rectangle((0, i * bh, w, (i + 1) * bh + 1), fill=c)
    # the sun, rising
    cx, cy, r = w * 0.5, h * 0.72, h * 0.22
    for y in range(int(cy - r), int(cy) + 1):
        dx = math.sqrt(max(0.0, r * r - (y - cy) ** 2))
        d.rectangle((cx - dx, y, cx + dx, y), fill=(255, 232, 150))
    d.rectangle((0, h * 0.72, w, h), fill=(40, 32, 70))
    # skyline
    x = 0
    while x < w:
        bw = rng.randint(8, 22)
        near_sun = abs(x + bw / 2 - w * 0.5) < w * 0.16
        top = h * 0.72 - (rng.randint(2, 8) if near_sun else rng.randint(8, 30))
        col = rng.choice([(44, 36, 84), (54, 44, 98), (36, 30, 72)])
        d.rectangle((x, top, x + bw - 1, h), fill=col)
        for wy in range(int(top) + 3, int(h * 0.92), 5):
            for wx in range(x + 2, x + bw - 3, 4):
                if rng.random() < 0.35:
                    d.rectangle((wx, wy, wx + 1, wy + 1), fill=(255, 214, 110))
        x += bw + rng.randint(0, 3)
    return im


def logo_wall(path, w=1920, h=960):
    im = sunrise_skyline().resize((w, h), Image.NEAREST)
    d = ImageDraw.Draw(im)
    _text_c(d, (w / 2, h * 0.16), "BLOCKWORLD", font(int(h * 0.19)), (255, 255, 255), (150, 50, 40), 10)
    _text_c(d, (w / 2, h * 0.40), "BREAKFAST", font(int(h * 0.13)), YELLOW, (150, 50, 40), 8)
    d.rounded_rectangle((60, 50, 300, 140), 20, fill=RED)
    d.text((95, 62), "LIVE", font=font(64), fill=(255, 255, 255))
    d.rounded_rectangle((w - 330, 50, w - 60, 140), 20, fill=NAVY)
    d.text((w - 300, 62), "06:30", font=font(64), fill=(255, 255, 255))
    im.save(path)


def map_projection(w, h, top=150, bottom=100, margin=110):
    """(lon, lat) -> pixel, mirrored left-right so east is on the left."""
    lon0, lon1, lat0, lat1 = 112.5, 154.5, -10.0, -44.0
    k = math.cos(math.radians(27))
    sx = (w - 2 * margin) / ((lon1 - lon0) * k)
    sy = (h - top - bottom) / (lat0 - lat1)
    s_ = min(sx, sy)
    ox = (w - (lon1 - lon0) * k * s_) / 2
    return lambda lon, lat: (ox + (lon1 - lon) * k * s_, top + (lat0 - lat) * s_)


def weather_map(path, w=1920, h=1080, block=10):
    """Mirror-image Australia (with Tasmania) in pixel blocks: sandy coast,
    a green rim and a red desert centre, with forecast icons on top."""
    from PIL import ImageFilter
    proj = map_projection(w, h)
    lw, lh = w // block, h // block
    mask = Image.new("L", (lw, lh), 0)
    md = ImageDraw.Draw(mask)
    for shape in (MAINLAND, TASMANIA):
        md.polygon([(x / block, y / block) for x, y in (proj(*p) for p in shape)], fill=255)
    inner = [mask]
    for _ in range(4):
        inner.append(inner[-1].filter(ImageFilter.MinFilter(5 if len(inner) > 1 else 3)))
    im = Image.new("RGB", (lw, lh))
    px = im.load()
    rng = random.Random(5)
    for y in range(lh):
        for x in range(lw):
            depth = sum(1 for m in inner if m.getpixel((x, y)) > 128)
            j = rng.randint(-6, 6)
            if depth == 0:
                k = 6 if (x * 7 + y * 13) % 11 == 0 else 0
                px[x, y] = (40 + k, 110 + k, 190 + k)
            elif depth == 1:
                px[x, y] = (226 + j, 206 + j, 140 + j)                  # beach
            elif depth <= 2 or (y < lh * 0.36 and depth <= 3):
                px[x, y] = (86 + j, 168 + j, 70 + j)                     # green rim (and the tropical north)
            elif depth == 3:
                px[x, y] = (196 + j, 150 + j, 80 + j)                    # dry scrub
            else:
                px[x, y] = (204 + j, 104 + j, 52 + j)                    # red centre
    im = im.resize((w, h), Image.NEAREST)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w, 130), fill=NAVY)
    d.text((50, 28), "BLOCKWORLD WEATHER", font=font(70), fill=(255, 255, 255))
    d.rounded_rectangle((w - 360, 24, w - 50, 108), 18, fill=YELLOW)
    d.text((w - 318, 32), "TODAY", font=font(62), fill=NAVY)
    for lon, lat, icon, temp, place, (ox, oy) in FORECAST:
        cx, cy = proj(lon, lat)
        cx, cy = cx + ox, cy + oy
        draw_icon(d, icon, cx, cy, 11)
        tc = (255, 150, 40) if temp >= 15 else (90, 170, 255)
        bx = cx + 76 if cx < w * 0.8 else cx - 216          # temperature box, kept on the screen
        d.rounded_rectangle((bx, cy - 34, bx + 140, cy + 34), 16, fill=tc)
        _text_c(d, (bx + 70, cy - 28), f"{temp}\u00b0", font(48), (255, 255, 255))
        ly = cy + 72 if cy + 110 < h - 80 else cy - 112          # label above the icon near the footer
        _text_c(d, (cx, ly), place, font(30), (255, 255, 255), (20, 30, 50), 3)
    d.rectangle((0, h - 80, w, h), fill=(16, 22, 48))
    d.text((40, h - 66), "SUNRISE 06:42   \u2022   SUNSET 19:15   \u2022   WIND: LIGHT WESTERLY",
           font=font(42), fill=(255, 255, 255))
    im.save(path)


def desk_front(path, w=2048, h=320):
    im = Image.new("RGB", (w, h), NAVY)
    d = ImageDraw.Draw(im)
    for i in range(0, w, 32):          # pixel stripes
        d.rectangle((i, h - 70, i + 30, h - 40), fill=ORANGE if (i // 32) % 2 else YELLOW)
    draw_icon(d, "sun", 200, 130, 14)
    _text_c(d, (w / 2 + 120, 84), SHOW, font(100), (255, 255, 255))
    im.save(path)


def program_monitor(path, w=1280, h=720):
    """What the floor monitors show: the programme with its graphics."""
    im = sunrise_skyline(seed=9).resize((w, h), Image.NEAREST)
    d = ImageDraw.Draw(im)
    _text_c(d, (w / 2, 120), "GOOD MORNING", font(110), (255, 255, 255), (150, 50, 40), 6)
    d.rectangle((0, h - 190, w, h - 90), fill=(255, 255, 255))
    d.rectangle((0, h - 190, 210, h - 90), fill=RED)
    d.text((26, h - 170), "NEWS", font=font(58), fill=(255, 255, 255))
    d.text((236, h - 168), HEADLINE, font=font(52), fill=NAVY)
    d.rectangle((0, h - 90, w, h), fill=NAVY)
    d.text((20, h - 72), TICKER, font=font(38), fill=YELLOW)
    im.save(path)


def kitchen_sign(path, w=1800, h=400):
    """Neon-style sign for the kitchen & science set."""
    im = Image.new("RGB", (w, h), (24, 26, 40))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((12, 12, w - 12, h - 12), 40, outline=ORANGE, width=14)
    draw_icon(d, "whisk", 190, h / 2, 20)
    draw_icon(d, "flask", w - 190, h / 2, 20)
    _text_c(d, (w / 2, 60), "KITCHEN", font(170), (255, 214, 120), (190, 80, 20), 6)
    _text_c(d, (w / 2, 250), "& SCIENCE LAB", font(92), (120, 230, 200))
    im.save(path)


def periodic_poster(path, w=1200, h=800):
    """A blocky periodic table for the lab wall."""
    im = Image.new("RGB", (w, h), (245, 242, 232))
    d = ImageDraw.Draw(im)
    _text_c(d, (w / 2, 30), "THE ELEMENTS", font(70), NAVY)
    cols = [(255, 140, 40), (255, 205, 60), (120, 200, 120), (90, 170, 255), (200, 120, 230), (240, 110, 110)]
    shape = [(0, 0), (17, 0)] + [(c, 1) for c in (0, 1, 12, 13, 14, 15, 16, 17)] + \
            [(c, 2) for c in (0, 1, 12, 13, 14, 15, 16, 17)] + [(c, r) for r in (3, 4, 5, 6) for c in range(18)]
    cw, ch = (w - 80) / 18, (h - 160) / 7
    for c, r in shape:
        col = cols[0 if c < 2 else 5 if c > 16 else 3 if c > 11 else 2 if r > 4 else 4 if c > 2 else 1]
        x, y = 40 + c * cw, 130 + r * ch
        d.rectangle((x + 3, y + 3, x + cw - 3, y + ch - 3), fill=col)
    im.save(path)


def teleprompter(path, w=800, h=600):
    im = Image.new("RGB", (w, h), (8, 8, 10))
    d = ImageDraw.Draw(im)
    lines = ["GOOD MORNING,", "AND WELCOME TO", "BLOCKWORLD", "BREAKFAST!", "", "COMING UP..."]
    for i, line in enumerate(lines):
        _text_c(d, (w / 2, 40 + i * 92), line, font(70), (240, 240, 240))
    im.save(path)


def window_view(path, town_image=None, w=1600, h=900):
    """The lounge window: a town render if one is given, else a sunrise."""
    if town_image and os.path.exists(town_image):
        im = Image.open(town_image).convert("RGB").resize((w, h))
    else:
        im = sunrise_skyline(seed=21).resize((w, h), Image.NEAREST)
    im.save(path)


def make_all(out_dir, town_image=None):
    os.makedirs(out_dir, exist_ok=True)
    paths = {}
    for name, fn in (("logo_wall", logo_wall), ("weather_map", weather_map), ("desk_front", desk_front),
                     ("program", program_monitor), ("prompter", teleprompter),
                     ("kitchen_sign", kitchen_sign), ("periodic", periodic_poster)):
        paths[name] = os.path.join(out_dir, f"{name}.png")
        fn(paths[name])
    paths["window"] = os.path.join(out_dir, "window.png")
    window_view(paths["window"], town_image)
    return paths


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    town = os.path.join(here, "..", "blockworld-town", "previews", "weather_sunrise.jpg")
    print(make_all(os.path.join(here, "textures"), town))
