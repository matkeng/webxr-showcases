"""
Lay the preview stills (previews/shots) out as labelled contact sheets.

    python compose_sheets.py graham       # needs Pillow
"""

import os

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
SHOTS = OUT = None
BG, INK = (236, 229, 219), (60, 48, 40)


def font(size):
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


def sheet(name, title, items, cols, cell, pad=16, label_h=34):
    """items: [(shot file stem, label)]."""
    w, h = cell
    rows = (len(items) + cols - 1) // cols
    W = cols * w + (cols + 1) * pad
    H = 80 + rows * (h + label_h + pad) + pad
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.text((pad, 20), title, fill=INK, font=font(38))
    for i, (stem, label) in enumerate(items):
        path = os.path.join(SHOTS, stem + ".jpg")
        if not os.path.exists(path):
            continue
        shot = Image.open(path).convert("RGB")
        shot.thumbnail((w, h))
        x = pad + (i % cols) * (w + pad)
        y = 80 + (i // cols) * (h + label_h + pad)
        im.paste(shot, (x + (w - shot.width) // 2, y))
        d.text((x + 4, y + h + 6), label, fill=INK, font=font(22))
    im.save(os.path.join(OUT, name), quality=90)
    print("wrote", name)


def main(cid="ellis"):
    global SHOTS, OUT
    OUT = os.path.join(HERE, "previews", cid)
    SHOTS = os.path.join(OUT, "shots")
    nm = cid.capitalize()
    sheet(f"{cid}_turnaround.jpg", f"{nm} - clay character turnaround (rest A-pose / relaxed)",
          [(f"turnaround_rest_{a:03d}", f"rest {a}°") for a in (0, 35, 90, 180)] +
          [(f"turnaround_relaxed_{a:03d}", f"relaxed {a}°") for a in (0, 35, 90, 180)], 4, (420, 584))
    faces = ("neutral", "happy", "laugh", "surprised", "sad", "angry", "worried", "scared", "sleepy",
             "determined", "wink", "confused", "look_left", "look_up")
    sheet(f"{cid}_expressions.jpg", f"{nm} - expressions (brows, lids, eyes, face shapes)",
          [(f"face_{n}", n) for n in faces], 7, (300, 355))
    mouths = ("rest", "mbp", "ee", "eh", "aa", "oh", "oo", "fv", "l", "smile", "grin", "frown")
    sheet(f"{cid}_mouths.jpg", f"{nm} - lip-sync mouths (jaw bone + shape keys)",
          [(f"mouth_{n}", n) for n in mouths], 6, (300, 355))
    poses = [("idle", 49), ("walk", 1), ("walk", 25), ("talk", 30), ("wave", 26), ("point", 24), ("shrug", 20),
             ("think", 30), ("nod", 6), ("look_around", 20), ("sit", 25)]
    sheet(f"{cid}_poses.jpg", f"{nm} - frames from the built-in actions",
          [("portrait", "portrait")] + [(f"pose_{a}_{f:02d}", f"{a} f{f}") for a, f in poses], 6, (330, 458))


if __name__ == "__main__":
    import sys
    main(sys.argv[1] if len(sys.argv) > 1 else "ellis")
