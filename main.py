#!/usr/bin/env python3
"""Sum up 27 November 2026's world news in one image.

A pure-standard-library program: it draws a newspaper-style front page
(masthead with the date, one lead story, six more stories with icons and a
closing ticker) onto a raster canvas with a hand-authored bitmap font,
supersamples it for smooth edges, and writes it as a PNG to
$MAKEFUN_OUTPUT_DIR/entry.png (default /output/entry.png).

The drawing is fully deterministic: no clock, no randomness, no network,
so two runs write byte-identical files.
"""

import os
import struct
import zlib

# --------------------------------------------------------------------------
# Hand-authored 5x9 bitmap font. Each glyph is 9 rows of 5 pixels, written
# as strings of '#' and '.'. Capitals occupy rows 1-7, lower case sits on
# rows 3-7 with ascenders to row 1 and descenders to row 8.
# --------------------------------------------------------------------------

FONT = {
    " ": (".....", ".....", ".....", ".....", ".....", ".....", ".....", ".....", "....."),
    "A": (".....", ".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#", "....."),
    "B": (".....", "####.", "#...#", "#...#", "####.", "#...#", "#...#", "####.", "....."),
    "C": (".....", ".####", "#....", "#....", "#....", "#....", "#....", ".####", "....."),
    "D": (".....", "####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####.", "....."),
    "E": (".....", "#####", "#....", "#....", "####.", "#....", "#....", "#####", "....."),
    "F": (".....", "#####", "#....", "#....", "####.", "#....", "#....", "#....", "....."),
    "G": (".....", ".####", "#....", "#....", "#.###", "#...#", "#...#", ".###.", "....."),
    "H": (".....", "#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#", "....."),
    "I": (".....", "#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####", "....."),
    "J": (".....", ".####", "....#", "....#", "....#", "....#", "#...#", ".###.", "....."),
    "K": (".....", "#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#", "....."),
    "L": (".....", "#....", "#....", "#....", "#....", "#....", "#....", "#####", "....."),
    "M": (".....", "#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#", "....."),
    "N": (".....", "#...#", "#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "....."),
    "O": (".....", ".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###.", "....."),
    "P": (".....", "####.", "#...#", "#...#", "####.", "#....", "#....", "#....", "....."),
    "Q": (".....", ".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#", "....."),
    "R": (".....", "####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#", "....."),
    "S": (".....", ".####", "#....", "#....", ".###.", "....#", "....#", "####.", "....."),
    "T": (".....", "#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#..", "....."),
    "U": (".....", "#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###.", "....."),
    "V": (".....", "#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#..", "....."),
    "W": (".....", "#...#", "#...#", "#...#", "#.#.#", "#.#.#", "#.#.#", ".#.#.", "....."),
    "X": (".....", "#...#", ".#.#.", "..#..", "..#..", "..#..", ".#.#.", "#...#", "....."),
    "Y": (".....", "#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#..", "....."),
    "Z": (".....", "#####", "....#", "...#.", "..#..", ".#...", "#....", "#####", "....."),
    "a": (".....", ".....", ".....", ".####", "....#", ".####", "#...#", ".####", "....."),
    "b": (".....", "#....", "#....", "####.", "#...#", "#...#", "#...#", "####.", "....."),
    "c": (".....", ".....", ".....", ".####", "#....", "#....", "#....", ".####", "....."),
    "d": (".....", "....#", "....#", ".####", "#...#", "#...#", "#...#", ".####", "....."),
    "e": (".....", ".....", ".....", ".###.", "#...#", "#####", "#....", ".###.", "....."),
    "f": (".....", "..###", "..#..", "..#..", "####.", "..#..", "..#..", "..#..", "....."),
    "g": (".....", ".....", ".....", ".####", "#...#", "#...#", ".####", "....#", ".###."),
    "h": (".....", "#....", "#....", "####.", "#...#", "#...#", "#...#", "#...#", "....."),
    "i": (".....", "..#..", ".....", ".###.", "..#..", "..#..", "..#..", ".###.", "....."),
    "j": (".....", "...#.", ".....", "..###", "...#", "...#", "...#", "...#", ".##.."),
    "k": (".....", "#....", "#....", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "....."),
    "l": (".....", "..#..", "..#..", "..#..", "..#..", "..#..", "..#..", ".###.", "....."),
    "m": (".....", ".....", ".....", "##.#.", "#.#.#", "#.#.#", "#.#.#", "#.#.#", "....."),
    "n": (".....", ".....", ".....", "####.", "#...#", "#...#", "#...#", "#...#", "....."),
    "o": (".....", ".....", ".....", ".###.", "#...#", "#...#", "#...#", ".###.", "....."),
    "p": (".....", ".....", ".....", "####.", "#...#", "#...#", "####.", "#....", "#...."),
    "q": (".....", ".....", ".....", ".####", "#...#", "#...#", ".####", "....#", "....#"),
    "r": (".....", ".....", ".....", "#.##.", "##..#", "#....", "#....", "#....", "....."),
    "s": (".....", ".....", ".....", ".####", "#....", ".###.", "....#", "####.", "....."),
    "t": (".....", ".....", "..#..", "####.", "..#..", "..#..", "..#..", "..##.", "....."),
    "u": (".....", ".....", ".....", "#...#", "#...#", "#...#", "#..##", ".##.#", "....."),
    "v": (".....", ".....", ".....", "#...#", "#...#", "#...#", ".#.#.", "..#..", "....."),
    "w": (".....", ".....", ".....", "#...#", "#.#.#", "#.#.#", "#.#.#", ".#.#.", "....."),
    "x": (".....", ".....", ".....", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "....."),
    "y": (".....", ".....", ".....", "#...#", "#...#", "#...#", ".####", "....#", ".###."),
    "z": (".....", ".....", ".....", "#####", "...#.", "..#..", ".#...", "#####", "....."),
    "0": (".....", ".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###.", "....."),
    "1": (".....", "..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###.", "....."),
    "2": (".....", ".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####", "....."),
    "3": (".....", "####.", "....#", "....#", ".###.", "....#", "....#", "####.", "....."),
    "4": (".....", "...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#.", "....."),
    "5": (".....", "#####", "#....", "####.", "....#", "....#", "#...#", ".###.", "....."),
    "6": (".....", ".###.", "#....", "#....", "####.", "#...#", "#...#", ".###.", "....."),
    "7": (".....", "#####", "....#", "...#.", "...#.", "..#..", "..#..", "..#..", "....."),
    "8": (".....", ".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###.", "....."),
    "9": (".....", ".###.", "#...#", "#...#", ".####", "....#", "....#", ".###.", "....."),
    ".": (".....", ".....", ".....", ".....", ".....", ".....", ".....", ".##..", ".##.."),
    ",": (".....", ".....", ".....", ".....", ".....", ".....", ".....", ".##..", ".#..."),
    ":": (".....", ".....", ".....", ".##..", ".##..", ".....", ".....", ".##..", ".##.."),
    ";": (".....", ".....", ".....", ".##..", ".##..", ".....", ".....", ".##..", ".#..."),
    "!": (".....", "..#..", "..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."),
    "?": (".....", ".###.", "#...#", "....#", "...#.", "..#..", "..#..", ".....", "..#.."),
    "-": (".....", ".....", ".....", ".....", ".####", ".....", ".....", ".....", "....."),
    "'": (".....", "..#..", "..#..", "..#..", ".....", ".....", ".....", ".....", "....."),
    '"': (".....", ".#.#.", ".#.#.", ".#.#.", ".....", ".....", ".....", ".....", "....."),
    "(": (".....", "...##", "..#..", "..#..", "..#..", "..#..", "..#..", "...##", "....."),
    ")": (".....", "##...", "..#..", "..#..", "..#..", "..#..", "..#..", "##...", "....."),
    "/": (".....", "....#", "....#", "...#.", "..#..", "..#..", ".#...", "#....", "....."),
    "%": (".....", ".##..", "#..#.", ".##.#", "..#..", ".#.##", "#..#.", ".##..", "....."),
    "$": (".....", "..#..", ".####", "#.#..", ".###.", "..#.#", "####.", "..#..", "....."),
    "&": (".....", ".##..", "#..#.", "#.#..", ".#...", "#.#.#", "#..#.", ".##.#", "....."),
    "+": (".....", ".....", "..#..", "..#..", ".####", "..#..", "..#..", ".....", "....."),
    "=": (".....", ".....", ".....", "#####", ".....", "#####", ".....", ".....", "....."),
    "#": (".....", ".#.#.", ".#.#.", "#####", ".#.#.", "#####", ".#.#.", ".#.#.", "....."),
    "*": (".....", ".....", ".#.#.", "..#..", ".#.#.", ".....", ".....", ".....", "....."),
}

# Characters that are drawn wider or mapped onto a plainer twin.
ALIASES = {"\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"',
           "\u2013": "-", "\u00b7": ".", "\u2022": "."}


# --------------------------------------------------------------------------
# Raster canvas. Everything is drawn on a supersampled buffer (SS x) and
# box-averaged down at the end, which anti-aliases the pixel font and the
# icon edges. All public coordinates are in final-image pixels.
# --------------------------------------------------------------------------

SS = 2
W, H = 1024, 1024


class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w * SS, h * SS
        self.buf = bytearray(bg) * (self.w * self.h)

    def _set(self, x, y, rgb):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.buf[i:i + 3] = bytes(rgb)

    def rect(self, x, y, w, h, rgb):
        x0, y0 = int(x * SS), int(y * SS)
        x1, y1 = int((x + w) * SS), int((y + h) * SS)
        x0, y0 = max(x0, 0), max(y0, 0)
        x1, y1 = min(x1, self.w), min(y1, self.h)
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(rgb) * (x1 - x0)
        for yy in range(y0, y1):
            i = (yy * self.w + x0) * 3
            self.buf[i:i + len(row)] = row

    def frame(self, x, y, w, h, rgb, t):
        self.rect(x, y, w, t, rgb)
        self.rect(x, y + h - t, w, t, rgb)
        self.rect(x, y, t, h, rgb)
        self.rect(x + w - t, y, t, h, rgb)

    def disc(self, cx, cy, r, rgb):
        x0, x1 = int((cx - r) * SS), int((cx + r) * SS) + 1
        y0, y1 = int((cy - r) * SS), int((cy + r) * SS) + 1
        rr = (r * SS) ** 2
        ccx, ccy = cx * SS, cy * SS
        for yy in range(max(y0, 0), min(y1, self.h)):
            dy = yy - ccy
            for xx in range(max(x0, 0), min(x1, self.w)):
                dx = xx - ccx
                if dx * dx + dy * dy <= rr:
                    self._set(xx, yy, rgb)

    def ellipse(self, cx, cy, rx, ry, rgb):
        x0, x1 = int((cx - rx) * SS), int((cx + rx) * SS) + 1
        y0, y1 = int((cy - ry) * SS), int((cy + ry) * SS) + 1
        for yy in range(max(y0, 0), min(y1, self.h)):
            dy = (yy / SS - cy) / ry
            for xx in range(max(x0, 0), min(x1, self.w)):
                dx = (xx / SS - cx) / rx
                if dx * dx + dy * dy <= 1.0:
                    self._set(xx, yy, rgb)

    def poly(self, pts, rgb):
        """Filled polygon from final-image (x, y) points, scanline fill."""
        sp = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in sp]
        y0, y1 = max(int(min(ys)), 0), min(int(max(ys)) + 1, self.h)
        n = len(sp)
        for yy in range(y0, y1):
            yc = yy + 0.5
            nodes = []
            for i in range(n):
                xa, ya = sp[i]
                xb, yb = sp[(i + 1) % n]
                if (ya <= yc < yb) or (yb <= yc < ya):
                    nodes.append(xa + (yc - ya) * (xb - xa) / (yb - ya))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                xa, xb = int(nodes[i]), int(nodes[i + 1]) + 1
                for xx in range(max(xa, 0), min(xb, self.w)):
                    self._set(xx, yy, rgb)

    def line(self, x1, y1, x2, y2, rgb, t):
        steps = max(int(max(abs(x2 - x1), abs(y2 - y1)) * SS), 1)
        for i in range(steps + 1):
            f = i / steps
            self.disc(x1 + (x2 - x1) * f, y1 + (y2 - y1) * f, t / 2, rgb)

    def downsample(self):
        sw, sh = self.w, self.h
        out = bytearray((sw // SS) * (sh // SS) * 3)
        ow = sw // SS
        for y in range(sh // SS):
            for x in range(ow):
                r = g = b = 0
                for dy in range(SS):
                    base = ((y * SS + dy) * sw + x * SS) * 3
                    for dx in range(SS):
                        i = base + dx * 3
                        r += self.buf[i]
                        g += self.buf[i + 1]
                        b += self.buf[i + 2]
                j = (y * ow + x) * 3
                n = SS * SS
                out[j] = r // n
                out[j + 1] = g // n
                out[j + 2] = b // n
        return bytes(out)


def text_width(s, cap, spacing=0.0):
    """Width in final pixels of a string whose capitals are `cap` px tall."""
    u = cap / 7.0
    return len(s) * (6 * u + spacing) - (spacing if s else 0)


def draw_text(cv, x, y, s, cap, rgb, bold=False, spacing=0.0):
    """Draw string s with its glyph grid top at y. Returns the end x."""
    u = cap / 7.0
    for ch in s:
        ch = ALIASES.get(ch, ch)
        glyph = FONT.get(ch, FONT[" "])
        for row_i, row in enumerate(glyph):
            run = None
            for col_i, px in enumerate(row + "."):
                if px == "#" and run is None:
                    run = col_i
                elif px != "#" and run is not None:
                    cv.rect(x + run * u, y + row_i * u,
                            (col_i - run) * u, u, rgb)
                    if bold:
                        cv.rect(x + run * u + u * 0.45, y + row_i * u,
                                (col_i - run) * u, u, rgb)
                    run = None
        x += 6 * u + spacing
    return x


def draw_centered(cv, cx, y, s, cap, rgb, bold=False, spacing=0.0):
    w = text_width(s, cap, spacing)
    return draw_text(cv, cx - w / 2, y, s, cap, rgb, bold, spacing)


def wrap(s, cap, max_w, spacing=0.0):
    """Greedy word wrap; returns a list of lines that fit max_w."""
    words = s.split()
    lines, cur = [], ""
    for wd in words:
        trial = wd if not cur else cur + " " + wd
        if text_width(trial, cap, spacing) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines


def write_png(path, w, h, rgb_bytes):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += rgb_bytes[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


# --------------------------------------------------------------------------
# Palette and icons. Every icon is drawn from flat geometric shapes inside
# a box centred on (cx, cy), in the same visual language.
# --------------------------------------------------------------------------

INK = (26, 26, 24)
PAPER = (246, 241, 229)
CARD = (255, 253, 246)
RED = (176, 44, 38)
BLUE = (36, 86, 166)
SKY = (96, 141, 196)
GOLD = (198, 146, 40)
YELLOW = (242, 194, 48)
GREY = (96, 96, 90)
SILVER = (176, 178, 172)
GREEN = (74, 128, 62)
ORANGE = (226, 114, 34)
WHITE = (255, 255, 255)


def icon_flags(cv, cx, cy):
    """Three flags (Ukraine, USA, Russia) and a dove: the peace-talks lead."""
    pole = GREY
    top = cy - 52
    for dx in (-86, 0, 86):
        cv.line(cx + dx, top, cx + dx, cy + 52, pole, 4)
        cv.disc(cx + dx, top - 3, 4, GOLD)
    fw, fh = 62, 40
    # Ukraine: blue over yellow.
    x = cx - 86
    cv.rect(x, top, fw, fh / 2, SKY)
    cv.rect(x, top + fh / 2, fw, fh / 2, YELLOW)
    cv.frame(x, top, fw, fh, INK, 1.2)
    # USA: stripes and a blue canton with dots.
    x = cx
    for i in range(7):
        cv.rect(x, top + i * fh / 7, fw, fh / 7 + 0.6,
                RED if i % 2 == 0 else WHITE)
    cv.rect(x, top, fw * 0.45, fh * 4 / 7, BLUE)
    for r in range(3):
        for c in range(4):
            cv.disc(x + 6 + c * 6.4, top + 5 + r * 6.4, 1.5, WHITE)
    cv.frame(x, top, fw, fh, INK, 1.2)
    # Russia: white, blue, red.
    x = cx + 86
    cv.rect(x, top, fw, fh / 3, WHITE)
    cv.rect(x, top + fh / 3, fw, fh / 3, BLUE)
    cv.rect(x, top + 2 * fh / 3, fw, fh / 3 + 0.6, RED)
    cv.frame(x, top, fw, fh, INK, 1.2)
    # Dove above the middle flag.
    dx, dy = cx, top - 34
    cv.ellipse(dx, dy, 17, 9, SKY)
    cv.disc(dx + 15, dy - 6, 6, SKY)
    cv.poly([(dx - 14, dy - 2), (dx - 30, dy - 12), (dx - 26, dy + 4),
             (dx - 12, dy + 4)], SKY)
    cv.poly([(dx - 2, dy - 6), (dx - 12, dy - 22), (dx + 6, dy - 12),
             (dx + 6, dy - 4)], SKY)
    cv.line(dx + 20, dy - 5, dx + 30, dy - 1, GREEN, 2.4)
    cv.ellipse(dx + 27, dy - 6, 4.5, 2.2, GREEN)
    cv.ellipse(dx + 31, dy - 1, 4.5, 2.2, GREEN)


def icon_tanker(cv, cx, cy):
    """A tanker under a flame: trouble in the Strait of Hormuz."""
    hull = [(cx - 62, cy + 8), (cx + 62, cy + 8), (cx + 48, cy + 26),
            (cx - 48, cy + 26)]
    cv.poly(hull, INK)
    cv.rect(cx - 62, cy + 2, 124, 7, RED)
    cols = [BLUE, GOLD, GREEN, RED, SKY]
    for i in range(5):
        cv.rect(cx - 58 + i * 20, cy - 12, 17, 13, cols[i])
    for i in range(4):
        cv.rect(cx - 58 + i * 20 + 10, cy - 24, 17, 11, cols[(i + 2) % 5])
    cv.rect(cx + 40, cy - 30, 16, 18, WHITE)
    cv.frame(cx + 40, cy - 30, 16, 18, INK, 1.6)
    # Flame over the middle container.
    fx, fy = cx - 8, cy - 30
    cv.poly([(fx - 8, fy + 4), (fx, fy - 12), (fx + 8, fy + 4),
             (fx + 4, fy + 9), (fx - 4, fy + 9)], ORANGE)
    cv.poly([(fx - 4, fy + 6), (fx, fy - 5), (fx + 4, fy + 6),
             (fx, fy + 9)], YELLOW)
    # Waves.
    for k in range(2):
        yy = cy + 32 + k * 8
        for i in range(9):
            x0 = cx - 64 + i * 16
            cv.line(x0, yy, x0 + 8, yy - 5, BLUE, 2.6)
            cv.line(x0 + 8, yy - 5, x0 + 16, yy, BLUE, 2.6)


def icon_storm(cv, cx, cy):
    """Storm cloud, lightning bolt and snow: the US holiday storm."""
    cv.ellipse(cx, cy - 12, 44, 17, (112, 122, 138))
    cv.disc(cx - 24, cy - 20, 15, (112, 122, 138))
    cv.disc(cx + 4, cy - 24, 17, (112, 122, 138))
    cv.disc(cx + 28, cy - 19, 13, (112, 122, 138))
    bolt = [(cx + 4, cy - 2), (cx - 10, cy + 22), (cx - 1, cy + 22),
            (cx - 6, cy + 42), (cx + 14, cy + 16), (cx + 5, cy + 16)]
    cv.poly(bolt, YELLOW)
    import math
    for dx in (-38, 34):
        for a in range(3):
            ang = a * math.pi / 3
            ex, ey = 7 * math.cos(ang), 7 * math.sin(ang)
            cv.line(cx + dx - ex, cy + 26 - ey, cx + dx + ex, cy + 26 + ey,
                    SKY, 2.2)
    for dx in (-52, -20, 48):
        cv.line(cx + dx, cy + 8, cx + dx - 4, cy + 18, SKY, 2.2)


def icon_radiation(cv, cx, cy):
    """The radiation trefoil: nuclear signals."""
    import math
    cv.disc(cx, cy, 31, YELLOW)
    for k in range(3):
        mid = -90 + k * 120
        # One blade: an annular sector between r=11 and r=25.
        pts = []
        for a in range(-25, 26, 5):
            ang = math.radians(mid + a)
            pts.append((cx + 25 * math.cos(ang), cy + 25 * math.sin(ang)))
        for a in range(25, -26, -5):
            ang = math.radians(mid + a)
            pts.append((cx + 11 * math.cos(ang), cy + 11 * math.sin(ang)))
        cv.poly(pts, INK)
    cv.disc(cx, cy, 5.5, INK)


def icon_scales(cv, cx, cy):
    """Scales of justice: OpenAI v Apple."""
    cv.line(cx, cy - 34, cx, cy + 26, INK, 4.5)
    cv.line(cx - 42, cy - 28, cx + 42, cy - 28, INK, 4.5)
    cv.disc(cx, cy - 34, 5, GOLD)
    for sx in (-42, 42):
        cv.line(cx + sx, cy - 28, cx + sx - 11, cy + 2, INK, 2.2)
        cv.line(cx + sx, cy - 28, cx + sx + 11, cy + 2, INK, 2.2)
        cv.ellipse(cx + sx, cy + 5, 14, 5.5, GOLD)
    cv.poly([(cx - 16, cy + 38), (cx + 16, cy + 38), (cx + 8, cy + 27),
             (cx - 8, cy + 27)], INK)
    cv.rect(cx - 3, cy - 30, 6, 58, INK)


def icon_ballot(cv, cx, cy):
    """A ballot going into a box, over Spain's red-gold-red."""
    cv.rect(cx - 46, cy - 40, 92, 13, RED)
    cv.rect(cx - 46, cy - 27, 92, 14, YELLOW)
    cv.rect(cx - 46, cy - 13, 92, 13, RED)
    paper = [(cx - 15, cy - 34), (cx + 15, cy - 34), (cx + 15, cy + 2),
             (cx - 15, cy + 2)]
    cv.poly(paper, WHITE)
    cv.line(cx - 8, cy - 18, cx - 2, cy - 11, RED, 3.4)
    cv.line(cx - 2, cy - 11, cx + 9, cy - 25, RED, 3.4)
    box = [(cx - 40, cy + 4), (cx + 40, cy + 4), (cx + 33, cy + 38),
           (cx - 33, cy + 38)]
    cv.poly(box, BLUE)
    cv.rect(cx - 20, cy + 8, 40, 5, INK)


def icon_gavel(cv, cx, cy):
    """A judge's gavel and sound block: the Kenya verdict."""
    import math
    ang = math.radians(-32)
    hx, hy = cx - 8, cy - 14
    dx, dy = math.cos(ang), math.sin(ang)
    px, py = -dy, dx
    hl, hw = 21, 10
    corners = [(hx + dx * hl + px * hw, hy + dy * hl + py * hw),
               (hx + dx * hl - px * hw, hy + dy * hl - py * hw),
               (hx - dx * hl - px * hw, hy - dy * hl - py * hw),
               (hx - dx * hl + px * hw, hy - dy * hl + py * hw)]
    cv.poly(corners, GOLD)
    for f in (-0.78, 0.78):
        bx, by = hx + dx * hl * f, hy + dy * hl * f
        band = [(bx + px * (hw + 3), by + py * (hw + 3)),
                (bx - px * (hw + 3), by - py * (hw + 3)),
                (bx - px * (hw + 3) + dx * 5, by - py * (hw + 3) + dy * 5),
                (bx + px * (hw + 3) + dx * 5, by + py * (hw + 3) + dy * 5)]
        cv.poly(band, INK)
    cv.line(hx, hy, hx + 44 * math.cos(math.radians(38)),
            hy + 44 * math.sin(math.radians(38)), (122, 84, 40), 6)
    cv.rect(cx - 34, cy + 30, 68, 6, INK)
    cv.rect(cx - 24, cy + 39, 48, 5, INK)


# --------------------------------------------------------------------------
# The page: a newspaper front page for Friday 27 November 2026.
# --------------------------------------------------------------------------

LEAD_TAG = "UKRAINE - DIPLOMACY AND WAR"
LEAD_HEAD = "PEACE TALKS WIDEN, WAR GOES ON"
LEAD_BODY = ("Russia agrees Europe will join US-led peace talks in early "
             "December, and Kyiv offers a Black Sea truce to reopen food "
             "exports. Yet Zelenskyy warns a major Russian strike is "
             "imminent, and Russian attacks kill five.")

PANELS = [
    ("MIDDLE EAST - THE GULF", "TENSIONS FLARE IN THE GULF",
     "Iran reports blasts on three tankers in the Strait of Hormuz. "
     "Kuwait summons Iran's envoy after a drone strike killed two "
     "Italians; Iran denies blame.",
     icon_tanker),
    ("UNITED STATES - WEATHER", "STORM BATTERS HOLIDAY TRAVEL",
     "A Thanksgiving storm cancels more than 400 flights and leaves over "
     "600,000 homes without power. New York postpones its parade to "
     "Saturday.",
     icon_storm),
    ("ASIA AND RUSSIA - SECURITY", "NUCLEAR ARMS SIGNALS",
     "Kim Jong Un calls for a faster expansion of North Korea's nuclear "
     "programme. In Moscow, Putin unveils a new nuclear submarine.",
     icon_radiation),
    ("TECHNOLOGY - LAW", "OPENAI SUES APPLE",
     "OpenAI accuses Apple of stealing trade secrets and blocking its "
     "access to hardware suppliers, in a lawsuit reported by the "
     "Financial Times.",
     icon_scales),
    ("EUROPE - ELECTIONS", "SPAIN VOTES ON SUNDAY",
     "Spaniards vote on Sunday in a snap election called amid anger over "
     "housing costs and immigration. The far-right Vox party eyes a "
     "share of power.",
     icon_ballot),
    ("AFRICA - JUSTICE", "CULT LEADER CONVICTED",
     "Preacher Paul Mackenzie is found guilty of manslaughter over the "
     "deaths of 123 followers who starved after being told to fast to "
     "meet Jesus.",
     icon_gavel),
]

TICKER = ("ALSO ON FRIDAY - Oil posts its first weekly gain of November "
          "- S&P cuts France's outlook to negative - Colombia frees all "
          "hostages in siege")


def panel(cv, x, y, w, h, tag, head, body, icon):
    cv.rect(x, y, w, h, CARD)
    cv.frame(x, y, w, h, INK, 2)
    cx = x + w / 2
    icon(cv, cx, y + 45)
    draw_centered(cv, cx, y + 90, tag, 12, RED, bold=True)
    lines = wrap(head, 18, w - 24)
    ly = y + 109
    for ln in lines:
        draw_centered(cv, cx, ly, ln, 18, INK, bold=True)
        ly += 22
    blines = wrap(body, 12, w - 20)
    by = y + 154
    for ln in blines:
        draw_text(cv, x + 10, by, ln, 12, (52, 50, 46))
        by += 14.4


def render():
    cv = Canvas(W, H, PAPER)
    # Masthead.
    draw_centered(cv, W / 2, 26, "THE WORLD'S NEWS IN ONE IMAGE", 16,
                  INK, bold=True, spacing=3)
    draw_centered(cv, W / 2, 56, "FRIDAY 27 NOVEMBER 2026", 47, INK,
                  bold=True)
    cv.rect(26, 128, W - 52, 5, INK)
    cv.rect(26, 138, W - 52, 1.8, INK)

    # Lead story.
    lx, ly, lw, lh = 26, 152, W - 52, 240
    cv.rect(lx, ly, lw, lh, CARD)
    cv.frame(lx, ly, lw, lh, INK, 2)
    icon_flags(cv, lx + 148, ly + lh / 2)
    cv.line(lx + 292, ly + 18, lx + 292, ly + lh - 18, SILVER, 2)
    tx = lx + 318
    draw_text(cv, tx, ly + 18, LEAD_TAG, 14.5, RED, bold=True)
    hl = wrap(LEAD_HEAD, 31, lw - 344)
    hy = ly + 44
    for ln in hl:
        draw_text(cv, tx, hy, ln, 31, INK, bold=True)
        hy += 39
    bl = wrap(LEAD_BODY, 15.5, lw - 344)
    by = hy + 6
    for ln in bl:
        draw_text(cv, tx, by, ln, 15.5, (52, 50, 46))
        by += 20.5

    # Six panels in two rows of three.
    pw, ph, gap = 312, 254, 18
    grid_y = 404
    for i, (tag, head, body, icon) in enumerate(PANELS):
        px = 26 + (i % 3) * (pw + gap)
        py = grid_y + (i // 3) * (ph + 10)
        panel(cv, px, py, pw, ph, tag, head, body, icon)

    # Ticker: a black band, wrapped to fit.
    tlines = wrap(TICKER, 11.5, W - 92)
    ty = grid_y + 2 * ph + 18
    th = len(tlines) * 21 + 16
    cv.rect(26, ty, W - 52, th, INK)
    for j, ln in enumerate(tlines):
        draw_centered(cv, W / 2, ty + 9 + j * 21, ln, 11.5, PAPER, bold=True)

    return cv.downsample()


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    pixels = render()
    size = write_png(os.path.join(out_dir, "entry.png"), W, H, pixels)
    print(f"entry.png: {W}x{H}, {size} bytes")


if __name__ == "__main__":
    main()
