#!/usr/bin/env python3
"""One Image: The Cat Is Innocent -- make.fun bounty entry.

Draws a single 1024x1024 picture: an orange tabby sits upright, wide-eyed
and perfectly calm, staring straight at the viewer -- while beside it lies
the evidence of its own harmless mischief: a tipped-over flower pot, spilled
soil, and a trail of muddy paw prints that runs from the pot straight to the
cat's paws (with one guilty print on its chest and a leaf stuck on its head).

No caption: the joke has to read from the image alone, even at thumbnail
size, so the cat is big, the pot and the paw-print trail are bold, and the
colours are flat and high-contrast.

Pure Python standard library only: no network, no external files, no
Pillow. The PNG is encoded by hand (IHDR / IDAT / IEND chunks, zlib
compression) and the output is fully deterministic -- running the script
twice produces byte-identical files.

Usage:
    python3 main.py
    MAKEFUN_OUTPUT_DIR=/some/dir python3 main.py   # writes entry.png there
"""

import math
import os
import struct
import zlib

# ---------------------------------------------------------------- canvas size
W, H = 1024, 1024

# ------------------------------------------------------------------- colours
WALL = (250, 240, 214)       # warm cream wall
FLOOR = (198, 150, 96)       # wooden floor
FLOOR_DARK = (172, 124, 74)  # floor planks / shadow
BASEBOARD = (255, 252, 240)  # baseboard strip
GLOW = (255, 243, 186)       # soft halo of innocence behind the cat
ORANGE = (240, 150, 60)      # tabby fur
ORANGE_DARK = (214, 110, 32) # tabby stripes / ear backs
CREAM = (255, 226, 178)      # chest, muzzle, inner ears
PINK = (244, 150, 150)       # nose, inner ear, blush
INK = (30, 24, 18)           # outlines, pupils, whiskers
WHITE = (255, 255, 255)      # eye whites, highlights
POT = (198, 90, 52)          # terracotta pot
POT_DARK = (164, 66, 36)     # pot rim / shadow side
SOIL = (92, 58, 32)          # spilled soil, muddy paw prints
LEAF = (74, 148, 72)         # plant leaves
LEAF_DARK = (52, 116, 52)    # leaf shadow side


# ------------------------------------------------------------ PNG encoding
def _chunk(kind, data):
    body = kind + data
    return (struct.pack(">I", len(data)) + body +
            struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))


def encode_png(width, height, raw_rgb):
    """Hand-rolled PNG: signature, IHDR, one IDAT, IEND."""
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    out = bytearray(b"\x89PNG\r\n\x1a\n")
    out += _chunk(b"IHDR", ihdr)
    out += _chunk(b"IDAT", zlib.compress(raw_rgb, 9))
    out += _chunk(b"IEND", b"")
    return bytes(out)


def _scanlines(width, height, px):
    """Raw RGB scanlines, one filter-type-0 byte ahead of each row."""
    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)  # filter type 0 (None) for every scanline
        raw += px[y * stride:(y + 1) * stride]
    return bytes(raw)


# ------------------------------------------------------------------- canvas
class Canvas:
    """A plain RGB pixel buffer with tiny drawing primitives."""

    def __init__(self, width, height, bg):
        self.w = width
        self.h = height
        self.px = bytearray(width * height * 3)
        self.rect(0, 0, width, height, bg)

    def put(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i], self.px[i + 1], self.px[i + 2] = color

    def rect(self, x, y, w, h, color):
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.w, x + w)
        y1 = min(self.h, y + h)
        r, g, b = color
        for yy in range(y0, y1):
            base = (yy * self.w + x0) * 3
            for xx in range(x0, x1):
                i = base + (xx - x0) * 3
                self.px[i], self.px[i + 1], self.px[i + 2] = r, g, b

    def line(self, x0, y0, x1, y1, color):
        """Bresenham line."""
        dx = abs(x1 - x0)
        sx = 1 if x0 < x1 else -1
        dy = -abs(y1 - y0)
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            self.put(x0, y0, color)
            if x0 == x1 and y0 == y1:
                return
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def thick_line(self, x0, y0, x1, y1, width, color):
        """A line drawn by stamping filled circles along its path."""
        steps = max(abs(x1 - x0), abs(y1 - y0), 1) * 2
        r = width // 2
        for i in range(steps + 1):
            t = i / steps
            self.fill_circle(round(x0 + (x1 - x0) * t),
                             round(y0 + (y1 - y0) * t), r, color)

    def fill_circle(self, cx, cy, r, color):
        self.fill_ellipse(cx, cy, r, r, color)

    def fill_ellipse(self, cx, cy, rx, ry, color):
        """Scanline-filled axis-aligned ellipse."""
        for dy in range(-ry, ry + 1):
            t = 1.0 - (dy * dy) / float(ry * ry)
            if t < 0:
                continue
            hw = int(rx * math.sqrt(t))
            self.rect(cx - hw, cy + dy, hw * 2 + 1, 1, color)

    def circle(self, cx, cy, r, color):
        """Midpoint circle outline."""
        x = 0
        y = r
        d = 1 - r
        while x <= y:
            for sx, sy in ((x, y), (y, x), (-x, y), (-y, x),
                           (x, -y), (y, -x), (-x, -y), (-y, -x)):
                self.put(cx + sx, cy + sy, color)
            if d < 0:
                d += 2 * x + 3
            else:
                d += 2 * (x - y) + 5
                y -= 1
            x += 1

    def fill_polygon(self, points, color):
        """Scanline fill of a simple polygon (list of (x, y))."""
        ys = [p[1] for p in points]
        for y in range(max(0, min(ys)), min(self.h, max(ys) + 1)):
            xs = []
            n = len(points)
            for i in range(n):
                x0, y0 = points[i]
                x1, y1 = points[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                x0 = max(0, int(math.ceil(xs[i])))
                x1 = min(self.w, int(math.floor(xs[i + 1])))
                if x1 >= x0:
                    self.rect(x0, y, x1 - x0 + 1, 1, color)

    # ------------------------------------------------------------ PNG out
    def to_png_bytes(self):
        return encode_png(self.w, self.h,
                          _scanlines(self.w, self.h, self.px))


# ------------------------------------------------------------------- helpers
def paw_print(c, x, y, scale, color):
    """One muddy paw print: a big pad plus three toe dots, facing up."""
    c.fill_ellipse(x, y + 6 * scale, 9 * scale, 7 * scale, color)
    for dx in (-10, 0, 10):
        c.fill_circle(x + dx * scale, y - 4 * scale, 4 * scale, color)


def draw_room(c):
    """Cream wall, wooden floor and baseboard; returns the floor line."""
    floor_y = 700
    c.rect(0, floor_y, W, H - floor_y, FLOOR)
    for x in range(0, W, 128):  # plank seams
        c.line(x, floor_y, x - 40, H, FLOOR_DARK)
    c.rect(0, floor_y - 14, W, 14, BASEBOARD)
    c.line(0, floor_y - 14, W, floor_y - 14, FLOOR_DARK)
    return floor_y


def draw_tipped_pot(c):
    """The crime scene, left: pot on its side, soil spilled, leaves out."""
    # shadow under the pot
    c.fill_ellipse(240, 862, 130, 22, FLOOR_DARK)
    # pot body lying on its side: narrow base left, wide mouth right
    c.fill_polygon([(138, 762), (318, 728), (332, 842), (152, 852)], POT)
    # darker shading along the pot's lower edge
    c.fill_polygon([(138, 812), (326, 786), (332, 842), (152, 852)],
                   POT_DARK)
    # rim ring at the mouth
    c.fill_ellipse(326, 785, 14, 58, POT_DARK)
    c.fill_ellipse(326, 785, 9, 46, SOIL)
    # spilled soil heap pouring out of the mouth
    c.fill_ellipse(392, 812, 78, 34, SOIL)
    c.fill_ellipse(452, 838, 40, 16, SOIL)
    for (sx, sy, sr) in ((330, 852, 9), (360, 862, 7), (420, 866, 6),
                         (300, 868, 6), (470, 856, 5)):
        c.fill_circle(sx, sy, sr, SOIL)
    # the plant, flopped out of the pot: three leaves
    c.fill_polygon([(322, 748), (268, 668), (352, 716)], LEAF)
    c.fill_polygon([(330, 742), (398, 668), (392, 748)], LEAF_DARK)
    c.fill_polygon([(326, 760), (372, 700), (386, 770)], LEAF)


def draw_paw_trail(c):
    """Muddy prints curving from the spilled soil to the cat's paws."""
    # the trail stays visible: its last print peeks out just left of the paws
    trail = [(430, 880, 1), (486, 902, 1), (536, 920, 1),
             (556, 944, 1)]
    for (x, y, s) in trail:
        paw_print(c, x, y, s, SOIL)


def draw_cat(c):
    """The suspect: upright, wide-eyed, far too calm about everything."""
    # soft glow behind the head -- the halo of a cat with nothing to hide
    c.fill_circle(640, 460, 215, GLOW)
    # tail curled around the base on the floor, tip flicked up at the end
    c.thick_line(806, 872, 836, 924, 34, ORANGE)
    c.thick_line(836, 924, 800, 962, 34, ORANGE)
    c.thick_line(800, 962, 736, 968, 34, ORANGE)
    c.fill_circle(736, 968, 17, ORANGE_DARK)
    # body, sitting upright
    c.fill_ellipse(640, 760, 178, 195, ORANGE)
    # pale chest patch
    c.fill_ellipse(640, 800, 105, 135, CREAM)
    # the one print that gives the game away, stamped on its chest
    paw_print(c, 640, 700, 1, SOIL)
    # stripes down the flanks
    for (sx, sy) in ((478, 700), (474, 760), (480, 820),
                     (802, 700), (806, 760), (800, 820)):
        c.thick_line(sx, sy, sx + 26, sy + 8, 10, ORANGE_DARK)
    # front paws, planted neatly together -- one of them muddy
    c.fill_ellipse(576, 922, 48, 32, CREAM)
    c.fill_ellipse(704, 922, 48, 32, CREAM)
    paw_print(c, 576, 916, 1, SOIL)
    # head
    c.fill_circle(640, 460, 158, ORANGE)
    # ears, with pink insides
    c.fill_polygon([(516, 372), (552, 252), (626, 340)], ORANGE)
    c.fill_polygon([(664, 340), (738, 252), (774, 372)], ORANGE)
    c.fill_polygon([(544, 348), (566, 288), (606, 338)], PINK)
    c.fill_polygon([(684, 338), (724, 288), (746, 348)], PINK)
    # forehead stripes
    for dx in (-46, 0, 46):
        c.thick_line(640 + dx, 318, 640 + dx, 352, 10, ORANGE_DARK)
    # a leaf from the plant, stuck on top of its head at a guilty angle
    c.fill_polygon([(640, 310), (600, 252), (664, 272)], LEAF_DARK)
    c.fill_polygon([(640, 310), (664, 272), (686, 306)], LEAF)
    # the eyes: huge, round, staring straight at you, totally innocent
    for ex in (580, 700):
        c.fill_circle(ex, 448, 46, WHITE)
        c.circle(ex, 448, 46, INK)
        c.fill_circle(ex, 452, 22, INK)
        c.fill_circle(ex - 8, 442, 8, WHITE)
    # blush, nose, mouth
    c.fill_ellipse(516, 522, 26, 14, PINK)
    c.fill_ellipse(764, 522, 26, 14, PINK)
    c.fill_polygon([(624, 502), (656, 502), (640, 524)], PINK)
    c.line(640, 524, 622, 546, INK)
    c.line(640, 524, 658, 546, INK)
    # whiskers, perfectly still
    for (x0, y0, x1, y1) in ((520, 492, 428, 470), (520, 508, 430, 508),
                             (520, 524, 434, 546), (760, 492, 852, 470),
                             (760, 508, 850, 508), (760, 524, 846, 546)):
        c.line(x0, y0, x1, y1, INK)


def draw_picture():
    c = Canvas(W, H, WALL)
    floor_y = draw_room(c)
    # floor shadow grounding both the pot and the cat
    c.fill_ellipse(640, 956, 235, 28, FLOOR_DARK)
    draw_tipped_pot(c)
    draw_paw_trail(c)
    draw_cat(c)
    if floor_y != 700:
        raise ValueError("floor moved")
    return c


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    canvas = draw_picture()
    data = canvas.to_png_bytes()
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as f:
        f.write(data)
    print("Wrote %s (%d bytes)" % (path, len(data)))


if __name__ == "__main__":
    main()
