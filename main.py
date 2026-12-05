"""Cutest Cat Photo Contest - Milo peeking over a blanket.

Pure Python standard library only: no Pillow, no third-party packages,
no font files, no system paths. Renders a 1024x1024 PNG (entry.png)
from a 2048x2048 working buffer, downscaled by 2x2 averaging for
smooth edges. Deterministic: two runs produce byte-identical output.
"""

import math
import os
import struct
import sys
import zlib

W = 2048
H = 2048
OW = 1024
OH = 1024

buf = bytearray(W * H * 3)


def _row(y):
    return y * W * 3


def _hspan(y, x0, x1, col):
    """Fill a horizontal span on row y (inclusive bounds, clipped)."""
    if y < 0 or y >= H:
        return
    if x0 < 0:
        x0 = 0
    if x1 >= W:
        x1 = W - 1
    if x1 < x0:
        return
    base = _row(y) + x0 * 3
    buf[base:base + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)


def fill_ellipse(cx, cy, rx, ry, col):
    if rx <= 0 or ry <= 0:
        return
    for y in range(max(0, cy - ry), min(H, cy + ry + 1)):
        dy = (y - cy) / ry
        q = 1.0 - dy * dy
        if q < 0.0:
            continue
        dx = rx * math.sqrt(q)
        _hspan(y, int(cx - dx), int(cx + dx), col)


def fill_circle(cx, cy, r, col):
    fill_ellipse(cx, cy, r, r, col)


def fill_poly(pts, col):
    """Scanline polygon fill (even-odd via sorted edge crossings)."""
    n = len(pts)
    ys = [p[1] for p in pts]
    ymin = max(0, min(ys))
    ymax = min(H - 1, max(ys))
    for y in range(ymin, ymax + 1):
        xs = []
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            if (y0 <= y < y1) or (y1 <= y < y0):
                t = (y - y0) / (y1 - y0)
                xs.append(x0 + t * (x1 - x0))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _hspan(y, int(xs[i]), int(xs[i + 1]), col)


def line(x0, y0, x1, y1, col, w=3):
    """Thick line drawn as a chain of small filled circles."""
    steps = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
    r = w // 2 + 1
    for i in range(steps + 1):
        t = i / steps
        fill_circle(int(x0 + (x1 - x0) * t), int(y0 + (y1 - y0) * t), r, col)


def vgrad(top, bot):
    """Vertical gradient, top colour at row 0, bottom colour at row H-1."""
    for y in range(H):
        t = y / (H - 1)
        col = (int(top[0] + (bot[0] - top[0]) * t),
               int(top[1] + (bot[1] - top[1]) * t),
               int(top[2] + (bot[2] - top[2]) * t))
        base = _row(y)
        buf[base:base + W * 3] = bytes(col) * W


def bokeh(cx, cy, r, col, strength):
    """Soft light spot: radial falloff, alpha-blended onto the buffer."""
    r2 = r * r
    for y in range(max(0, cy - r), min(H, cy + r + 1)):
        dy = y - cy
        for x in range(max(0, cx - r), min(W, cx + r + 1)):
            dx = x - cx
            d2 = dx * dx + dy * dy
            if d2 >= r2:
                continue
            a = strength * (1.0 - d2 / r2) ** 2
            i = (y * W + x) * 3
            buf[i] = int(buf[i] + (col[0] - buf[i]) * a)
            buf[i + 1] = int(buf[i + 1] + (col[1] - buf[i + 1]) * a)
            buf[i + 2] = int(buf[i + 2] + (col[2] - buf[i + 2]) * a)


# ---------------------------------------------------------------- PNG output

def _chunk(typ, data):
    out = struct.pack(">I", len(data)) + typ + data
    out += struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)
    return out


def encode_png(rgb, w, h):
    """8-bit RGB PNG: signature + IHDR + IDAT (zlib, filter 0) + IEND."""
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr)
            + _chunk(b"IDAT", zlib.compress(bytes(raw), 6))
            + _chunk(b"IEND", b""))


def resolve_outdir():
    """MAKEFUN_OUTPUT_DIR first, else OUT_DIR, else a writable /output,
    else a local output/ directory. Never removes, renames or chmods
    the output directory itself."""
    for var in ("MAKEFUN_OUTPUT_DIR", "OUT_DIR"):
        v = os.environ.get(var)
        if v:
            return v
    try:
        os.makedirs("/output", exist_ok=True)
        if os.access("/output", os.W_OK):
            return "/output"
    except OSError:
        pass
    return "output"


def validate(path):
    """Re-read the written file with stdlib only and prove it decodes."""
    data = open(path, "rb").read()
    assert 0 < len(data) <= 1048576, "file size out of range: %d" % len(data)
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "bad PNG signature"
    pos = 8
    idat = bytearray()
    seen_iend = False
    while pos < len(data):
        ln = struct.unpack(">I", data[pos:pos + 4])[0]
        typ = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + ln]
        crc = struct.unpack(">I", data[pos + 8 + ln:pos + 12 + ln])[0]
        assert (zlib.crc32(typ + body) & 0xFFFFFFFF) == crc, \
            "bad CRC in %r" % typ
        if typ == b"IHDR":
            w, h, bitd, ctype = struct.unpack(">IIBB", body[:10])
            assert (w, h) == (1024, 1024), "wrong size: %dx%d" % (w, h)
            assert bitd == 8 and ctype == 2, "wrong IHDR format"
        elif typ == b"IDAT":
            idat += body
        elif typ == b"IEND":
            seen_iend = True
            break
        pos += 12 + ln
    assert seen_iend, "missing IEND"
    raw = zlib.decompress(bytes(idat))
    assert len(raw) == 1024 * (1 + 1024 * 3), \
        "bad decompressed size: %d" % len(raw)
    print("validated %s: 1024x1024 PNG, %d bytes, decodes OK"
          % (path, len(data)))


# ------------------------------------------------------------- palette + font

CREAM_TOP = (255, 243, 224)
CREAM_BOT = (247, 214, 170)
GOLD = (255, 222, 160)
PEACH = (255, 200, 170)
SAGE = (168, 186, 148)
SAGE_DARK = (138, 158, 118)
SAGE_LIGHT = (196, 210, 176)
KNIT_LINE = (150, 170, 130)
GINGER = (232, 144, 79)
GINGER_DARK = (201, 111, 46)
GINGER_LIGHT = (245, 190, 130)
CREAM_FUR = (250, 224, 188)
PINK_EAR = (238, 140, 150)
AMBER = (214, 138, 31)
RIM = (120, 70, 10)
PUPIL = (38, 24, 12)
NOSE = (228, 110, 118)
BLUSH = (240, 140, 150)
BEAN_DARK = (226, 110, 122)
BROWN = (122, 84, 52)
WHISKER = (90, 60, 40)
WHITE = (255, 255, 255)

# Tiny built-in 5x7 bitmap font ('#' = ink). Only the characters the
# caption needs; no font files, no system paths.
FONT = {
    "a": (".....", ".....", ".###.", "....#", ".####", "#...#", ".###."),
    "b": ("#....", "#....", "####.", "#...#", "#...#", "#...#", "####."),
    "c": (".....", ".....", ".####", "#....", "#....", "#....", ".####"),
    "e": (".....", ".....", ".###.", "#...#", "#####", "#....", ".###."),
    "i": ("..#..", ".....", ".##..", "..#..", "..#..", "..#..", ".###."),
    "k": ("#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"),
    "l": (".##..", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "m": (".....", ".....", "##.##", "#.#.#", "#.#.#", "#...#", "#...#"),
    "o": (".....", ".....", ".###.", "#...#", "#...#", "#...#", ".###."),
    "p": (".....", ".....", "####.", "#...#", "#...#", "####.", "#...."),
    "t": ("..#..", "..#..", ".###.", "..#..", "..#..", "..#..", "..#.."),
    "y": ("#...#", "#...#", ".###.", "..#..", "..#..", ".#...", "#...."),
    "M": ("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"),
    "-": (".....", ".....", ".....", "#####", ".....", ".....", "....."),
    "·": (".....", ".....", ".....", "..##.", "..##.", ".....", "....."),
    " ": (".....", ".....", ".....", ".....", ".....", ".....", "....."),
}

CAPTION = "peek-a-boo · my cat Milo"
GLYPH_W = 5
GLYPH_H = 7
GLYPH_S = 4


def draw_text(text, x0, y0, col):
    x = x0
    for ch in text:
        glyph = FONT.get(ch)
        if glyph is None:
            x += (GLYPH_W + 1) * GLYPH_S
            continue
        for r in range(GLYPH_H):
            row = glyph[r]
            for c in range(GLYPH_W):
                if row[c] == "#":
                    for dy in range(GLYPH_S):
                        _hspan(y0 + r * GLYPH_S + dy,
                               x + c * GLYPH_S,
                               x + (c + 1) * GLYPH_S - 1, col)
        x += (GLYPH_W + 1) * GLYPH_S


def draw_caption():
    width = len(CAPTION) * (GLYPH_W + 1) * GLYPH_S - GLYPH_S
    draw_text(CAPTION, (W - width) // 2, 1690, BROWN)


# ------------------------------------------------------------------- scene

def draw_background():
    vgrad(CREAM_TOP, CREAM_BOT)
    bokeh(350, 350, 260, GOLD, 0.30)
    bokeh(1750, 300, 300, PEACH, 0.28)
    bokeh(150, 900, 200, GOLD, 0.25)
    bokeh(1900, 950, 220, PEACH, 0.25)
    bokeh(1024, 250, 180, GOLD, 0.22)


def draw_blanket():
    # folded sage blanket across the lower third, gently wavy top edge
    fill_poly([(0, 1400), (512, 1360), (1024, 1385), (1536, 1355),
               (2048, 1395), (2048, 2048), (0, 2048)], SAGE)
    # lighter top edge strip following the wave
    fill_poly([(0, 1400), (512, 1360), (1024, 1385), (1536, 1355),
               (2048, 1395), (2048, 1415), (1536, 1375), (1024, 1405),
               (512, 1380), (0, 1420)], SAGE_LIGHT)
    # darker fold bands
    fill_poly([(0, 1560), (512, 1545), (1024, 1570), (1536, 1550),
               (2048, 1565), (2048, 1625), (1536, 1610), (1024, 1630),
               (512, 1605), (0, 1620)], SAGE_DARK)
    fill_poly([(0, 1800), (512, 1785), (1024, 1810), (1536, 1790),
               (2048, 1805), (2048, 1860), (1536, 1845), (1024, 1865),
               (512, 1840), (0, 1855)], SAGE_DARK)
    # subtle knit texture lines (kept clear of the caption band)
    for y in range(1450, 2048, 26):
        if 1670 <= y <= 1730:
            continue
        _hspan(y, 0, W - 1, KNIT_LINE)
        _hspan(y + 1, 0, W - 1, KNIT_LINE)


def draw_paw(cx, cy):
    # one front paw: a rounded cream paw straddling the bottom edge of
    # the face, with three small toe beans and one larger pad. Cream
    # reads against both the ginger chin and the sage blanket.
    fill_ellipse(cx, cy, 150, 105, CREAM_FUR)
    fill_circle(cx, cy - 5, 30, BEAN_DARK)
    for bx, by in ((cx - 55, cy + 55), (cx, cy + 62), (cx + 55, cy + 55)):
        fill_circle(bx, by, 20, BLUSH)


def draw_kitten():
    # ears (behind the face; the face ellipse covers their bases)
    fill_poly([(520, 540), (700, 150), (880, 560)], GINGER)
    fill_poly([(1168, 560), (1348, 150), (1528, 540)], GINGER)
    fill_poly([(600, 470), (700, 250), (800, 480)], PINK_EAR)
    fill_poly([(1248, 480), (1348, 250), (1448, 470)], PINK_EAR)
    # face: ~68% of the frame wide
    fill_ellipse(1024, 1050, 700, 620, GINGER)
    # lighter forehead highlight
    fill_ellipse(1024, 820, 360, 200, GINGER_LIGHT)
    # cream muzzle
    fill_ellipse(1024, 1245, 270, 150, CREAM_FUR)
    # three darker forehead stripes
    fill_poly([(990, 560), (1058, 560), (1052, 760), (996, 760)],
              GINGER_DARK)
    fill_poly([(860, 600), (920, 580), (880, 760), (830, 750)],
              GINGER_DARK)
    fill_poly([(1128, 580), (1188, 600), (1218, 750), (1168, 760)],
              GINGER_DARK)
    # big amber eyes with dark rims, near-black pupils, catchlights
    for cx in (800, 1248):
        fill_ellipse(cx, 980, 140, 160, RIM)
        fill_ellipse(cx, 980, 128, 148, AMBER)
        fill_ellipse(cx, 980, 54, 96, PUPIL)
        fill_circle(cx - 28, 928, 20, WHITE)
    # pink nose + mouth
    fill_poly([(978, 1198), (1070, 1198), (1024, 1262)], NOSE)
    line(1024, 1262, 1000, 1290, WHISKER, 5)
    line(1000, 1290, 962, 1300, WHISKER, 5)
    line(1024, 1262, 1048, 1290, WHISKER, 5)
    line(1048, 1290, 1086, 1300, WHISKER, 5)
    # pink blush cheeks
    fill_ellipse(655, 1225, 95, 58, BLUSH)
    fill_ellipse(1393, 1225, 95, 58, BLUSH)
    # thin dark whiskers, three per side
    line(730, 1170, 400, 1090, WHISKER, 4)
    line(725, 1225, 395, 1225, WHISKER, 4)
    line(730, 1280, 410, 1360, WHISKER, 4)
    line(1318, 1170, 1648, 1090, WHISKER, 4)
    line(1323, 1225, 1653, 1225, WHISKER, 4)
    line(1318, 1280, 1638, 1360, WHISKER, 4)
    # front paws gripping the bottom edge of the face, cream paws with
    # pink toe beans + pads (the old ginger paws were invisible on the
    # ginger chin, leaving only the pink dots floating)
    draw_paw(745, 1560)
    draw_paw(1303, 1560)


def draw_scene():
    draw_background()
    draw_blanket()
    draw_kitten()
    draw_caption()


# -------------------------------------------------------------- downscale + run

def downscale():
    """Average each 2x2 block of the 2048 buffer into one 1024 pixel."""
    out = bytearray(OW * OH * 3)
    for oy in range(OH):
        sy = oy * 2
        for ox in range(OW):
            sx = ox * 2
            i0 = (sy * W + sx) * 3
            i1 = i0 + 3
            i2 = ((sy + 1) * W + sx) * 3
            i3 = i2 + 3
            o = (oy * OW + ox) * 3
            out[o] = (buf[i0] + buf[i1] + buf[i2] + buf[i3]) // 4
            out[o + 1] = (buf[i0 + 1] + buf[i1 + 1]
                          + buf[i2 + 1] + buf[i3 + 1]) // 4
            out[o + 2] = (buf[i0 + 2] + buf[i1 + 2]
                          + buf[i2 + 2] + buf[i3 + 2]) // 4
    return out


def main():
    try:
        draw_scene()
        rgb = downscale()
        png = encode_png(rgb, OW, OH)
        outdir = resolve_outdir()
        os.makedirs(outdir, exist_ok=True)
        path = os.path.join(outdir, "entry.png")
        with open(path, "wb") as f:
            f.write(png)
        validate(path)
        print("wrote " + path)
        return 0
    except Exception as exc:
        print("error: " + str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
