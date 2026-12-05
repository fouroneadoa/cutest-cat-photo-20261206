#!/usr/bin/env python3
"""Cutest Cat Photo Contest — entry program.

Draws ONE picture of the entrant's own cat (an original illustration,
drawn from scratch with Pillow) and writes it to /output/entry.png.

The picture: a ginger kitten peeking over a folded knitted blanket,
big glossy eyes, tiny paws with pink toe beans gripping the blanket
edge. One idea, readable in one second: the kitten IS the picture.

Gate: whole PNG, at most 1 MiB, at most 1024x1024 pixels.
Drawn at 2x supersampling (2048) and downscaled to 1024 for smooth edges.
Deterministic: no randomness, no time, no network — two runs are
byte-identical.
"""

import os
from PIL import Image, ImageDraw, ImageFilter, ImageFont

S = 2                      # supersampling factor
W = 1024 * S               # working canvas width
H = 1024 * S               # working canvas height
OUT_W, OUT_H = 1024, 1024

# Palette — warm morning light, cream + ginger + sage blanket.
CREAM_TOP = (255, 243, 224)
CREAM_BOT = (247, 214, 170)
BOKEH = [(255, 214, 150), (255, 190, 130), (250, 200, 160)]
FUR = (232, 144, 79)
FUR_DARK = (201, 111, 46)
FUR_LIGHT = (245, 190, 130)
CREAM_FUR = (250, 224, 188)
PINK = (240, 140, 150)
PINK_DARK = (226, 110, 122)
NOSE = (228, 110, 118)
EYE_AMBER = (214, 138, 31)
EYE_DARK = (120, 70, 10)
PUPIL = (38, 24, 12)
BLANKET = (168, 186, 148)
BLANKET_DARK = (138, 158, 118)
BLANKET_LIGHT = (196, 210, 176)
TEXT_BROWN = (122, 84, 52)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def background(img):
    """Warm vertical gradient + soft bokeh light spots."""
    d = ImageDraw.Draw(img)
    for y in range(H):
        d.line([(0, y), (W, y)], fill=lerp(CREAM_TOP, CREAM_BOT, y / H))
    spots = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(spots)
    for (x, y, r, col) in [
        (340, 300, 210, BOKEH[0]), (1720, 260, 170, BOKEH[1]),
        (1860, 900, 230, BOKEH[2]), (180, 1150, 190, BOKEH[1]),
        (1024, 180, 150, BOKEH[0]),
    ]:
        sd.ellipse([x - r, y - r, x + r, y + r], fill=col + (70,))
    spots = spots.filter(ImageFilter.GaussianBlur(90))
    img.alpha_composite(spots)
    # Gentle vignette: warm corners, keeps the face the brightest thing.
    vig = Image.new("L", (W, H), 0)
    vd = ImageDraw.Draw(vig)
    vd.ellipse([-W * 0.25, -H * 0.25, W * 1.25, H * 1.25], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(220))
    dark = Image.new("RGBA", (W, H), (120, 70, 30, 0))
    img.paste(Image.composite(Image.new("RGBA", (W, H), (150, 90, 40, 46)),
                              Image.new("RGBA", (W, H), (0, 0, 0, 0)), vig),
              (0, 0), Image.composite(Image.new("RGBA", (W, H), (150, 90, 40, 46)),
                                       Image.new("RGBA", (W, H), (0, 0, 0, 0)), vig))
    return img


def rounded_triangle(d, p1, p2, p3, fill, width=1):
    """Plain triangle: any tip circle, however small, reads as a knob on
    the ear at 2x zoom. The 2x supersample + LANCZOS downscale already
    softens the point enough."""
    d.polygon([p1, p2, p3], fill=fill)


def ear(d, cx, cy, mirror):
    """One upright ear with a pink inner ear."""
    s = -1 if mirror else 1
    tip = (cx + s * 150, cy - 330)
    outer_l = (cx - s * 260, cy + 130)
    outer_r = (cx + s * 300, cy + 90)
    rounded_triangle(d, tip, outer_l, outer_r, FUR)
    tip2 = (cx + s * 130, cy - 210)
    in_l = (cx - s * 150, cy + 70)
    in_r = (cx + s * 180, cy + 50)
    rounded_triangle(d, tip2, in_l, in_r, PINK)
    # Ear fur tuft at the base.
    d.ellipse([cx - 150, cy + 40, cx + 150, cy + 170], fill=FUR_LIGHT)


def eye(d, cx, cy, r):
    """One huge glossy amber eye, looking slightly up."""
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 255, 255))
    d.ellipse([cx - r + 14, cy - r + 14, cx + r - 14, cy + r - 14],
              fill=EYE_AMBER)
    d.ellipse([cx - r + 52, cy - r + 52, cx + r - 52, cy + r - 52],
              fill=EYE_DARK)
    # Vertical slit pupil, tall and soft.
    d.ellipse([cx - 34, cy - r + 66, cx + 34, cy + r - 66], fill=PUPIL)
    # Two catchlights: one big, one small — the "alive" look.
    d.ellipse([cx - r + 52, cy - r + 46, cx - r + 132, cy - r + 126],
              fill=(255, 255, 255))
    d.ellipse([cx + r - 118, cy + r - 128, cx + r - 66, cy + r - 76],
              fill=(255, 255, 255, 220))
    # Upper lid line, gives the eye its shape.
    d.arc([cx - r - 8, cy - r - 8, cx + r + 8, cy + r + 8],
          start=195, end=345, fill=FUR_DARK, width=14)


def whiskers(d, side):
    """Three long curved whiskers per cheek."""
    s = 1 if side == "right" else -1
    base_x = 1024 + s * 330
    base_y = 1180
    for i, (dy, bend) in enumerate([(-70, -90), (10, -20), (90, 60)]):
        pts = []
        for t in range(0, 21):
            tt = t / 20
            x = base_x + s * tt * 330
            y = base_y + dy + bend * tt * tt + (i - 1) * 12 * tt
            pts.append((x, y))
        d.line(pts, fill=(90, 60, 35, 200), width=7, joint="curve")


def paw(d, cx, cy):
    """One front paw gripping the blanket edge, pink toe beans."""
    d.ellipse([cx - 175, cy - 120, cx + 175, cy + 150], fill=FUR)
    d.ellipse([cx - 175, cy - 120, cx + 175, cy + 40], fill=FUR_LIGHT)
    # Three toe beans + main pad, soft pink.
    for dx in (-105, 0, 105):
        d.ellipse([cx + dx - 42, cy - 52, cx + dx + 42, cy + 32],
                  fill=PINK)
    d.ellipse([cx - 78, cy + 18, cx + 78, cy + 118], fill=PINK_DARK)
    # Toe separations.
    for dx in (-58, 58):
        d.line([(cx + dx, cy + 30), (cx + dx, cy + 95)],
               fill=FUR_DARK, width=6)


def blanket(d, img):
    """Folded knitted blanket across the bottom; the kitten peeks over it."""
    top = 1500
    d.rectangle([0, top, W, H], fill=BLANKET)
    d.rectangle([0, top, W, top + 34], fill=BLANKET_DARK)
    # Folded top edge, lighter.
    d.rounded_rectangle([0, top - 26, W, top + 60], radius=30,
                        fill=BLANKET_LIGHT)
    # Knit stitches: rows of small V arcs.
    for row_y in range(top + 130, H - 60, 130):
        for x in range(40, W, 120):
            d.arc([x, row_y, x + 90, row_y + 90], start=0, end=180,
                  fill=BLANKET_DARK, width=9)
    # Soft shadow where the blanket meets the wall.
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.rectangle([0, top - 60, W, top + 10], fill=(90, 70, 40, 70))
    sh = sh.filter(ImageFilter.GaussianBlur(18))
    img.alpha_composite(sh)


def kitten(d, img):
    """The kitten: huge face, ears, eyes, nose, paws over the blanket."""
    cx, cy, r = 1024, 900, 640
    # Soft drop shadow behind the head.
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.ellipse([cx - r - 10, cy - r + 60, cx + r + 10, cy + r + 60],
               fill=(120, 70, 30, 60))
    sh = sh.filter(ImageFilter.GaussianBlur(40))
    img.alpha_composite(sh)

    ear(d, cx - 430, cy - 430, mirror=False)
    ear(d, cx + 430, cy - 430, mirror=True)

    # Head.
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=FUR)
    # Forehead tabby stripes: three short rounded vertical marks.
    for dx in (-210, 0, 210):
        x = cx + dx
        y0, y1 = cy - r + 150, cy - r + 320
        d.line([(x, y0), (x, y1)], fill=FUR_DARK, width=30)
        d.ellipse([x - 15, y0 - 15, x + 15, y0 + 15], fill=FUR_DARK)
        d.ellipse([x - 15, y1 - 15, x + 15, y1 + 15], fill=FUR_DARK)
    # Cream muzzle.
    d.ellipse([cx - 330, cy + 180, cx + 330, cy + r + 40], fill=CREAM_FUR)

    # Blush, soft and low.
    bl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bl)
    for sx in (-1, 1):
        bd.ellipse([cx + sx * 430 - 110, cy + 210, cx + sx * 430 + 110,
                    cy + 330], fill=(244, 150, 140, 110))
    bl = bl.filter(ImageFilter.GaussianBlur(30))
    img.alpha_composite(bl)

    eye(d, cx - 270, cy - 90, 165)
    eye(d, cx + 270, cy - 90, 165)

    # Nose + mouth.
    d.polygon([(cx - 72, cy + 190), (cx + 72, cy + 190), (cx, cy + 268)],
              fill=NOSE)
    d.ellipse([cx - 72, cy + 178, cx + 72, cy + 210], fill=NOSE)
    d.arc([cx - 110, cy + 250, cx, cy + 360], start=10, end=170,
          fill=(120, 70, 40), width=12)
    d.arc([cx, cy + 250, cx + 110, cy + 360], start=10, end=170,
          fill=(120, 70, 40), width=12)

    whiskers(d, "left")
    whiskers(d, "right")

    # Paws gripping the blanket edge.
    paw(d, cx - 300, 1560)
    paw(d, cx + 300, 1560)


def caption(d):
    """A tiny photo-caption on the blanket, naming the cat."""
    try:
        font = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 52)
    except OSError:
        font = ImageFont.load_default()
    text = "peek-a-boo  ·  my cat Milo"
    bbox = d.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    d.text((1024 - tw // 2, 1900), text, font=font, fill=TEXT_BROWN)


def draw():
    img = Image.new("RGBA", (W, H))
    background(img)
    d = ImageDraw.Draw(img)
    blanket(d, img)
    d = ImageDraw.Draw(img)
    kitten(d, img)
    d = ImageDraw.Draw(img)
    caption(d)
    return img.convert("RGB").resize((OUT_W, OUT_H), Image.LANCZOS)


def output_path():
    """Grader-set output dir first, local fallback for a dev run."""
    env = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if env:
        os.makedirs(env, exist_ok=True)
        return os.path.join(env, "entry.png")
    env = os.environ.get("OUT_DIR")
    if env:
        os.makedirs(env, exist_ok=True)
        return os.path.join(env, "entry.png")
    try:
        os.makedirs("/output", exist_ok=True)
        probe = "/output/.write-test"
        with open(probe, "w") as f:
            f.write("ok")
        os.remove(probe)
        return "/output/entry.png"
    except OSError:
        os.makedirs("output", exist_ok=True)
        return "output/entry.png"


def validate(path):
    """Re-read the output and fail loudly if it is not a valid entry.

    Gate: whole PNG or JPEG, at most 1 MiB (1,048,576 bytes) and at
    most 1024x1024 pixels; exactly one image file at the output path.
    """
    from PIL import Image as _Image
    assert os.path.isfile(path), f"missing output: {path}"
    size = os.path.getsize(path)
    assert size > 0, "output is empty"
    assert size <= 1_048_576, f"output too big: {size} bytes (> 1 MiB)"
    with _Image.open(path) as im:
        assert im.format in ("PNG", "JPEG"), f"bad format: {im.format}"
        assert im.size[0] <= 1024 and im.size[1] <= 1024, (
            f"too large: {im.size}")
        assert im.size == (OUT_W, OUT_H), f"unexpected size: {im.size}"
        im.load()  # whole image must decode, not just the header
    print(f"validate OK: {path} {size} bytes, {OUT_W}x{OUT_H}")


def main():
    img = draw()
    path = output_path()
    img.save(path, format="PNG", optimize=True)
    validate(path)
    print("wrote", path, img.size, os.path.getsize(path), "bytes")


if __name__ == "__main__":
    main()
