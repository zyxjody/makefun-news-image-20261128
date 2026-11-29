#!/usr/bin/env python3
"""make.fun bounty entry: news-image-20261128.

Sums up 28 November 2026 world news in one image.

Pure Python standard library only: no Pillow, no system fonts, no
network, no randomness, no timestamps. It draws a 1024x1024 newspaper
front page on its own framebuffer, encodes the PNG by hand (zlib) and
writes it to /output/entry.png (or ./output/entry.png when /output
does not exist). Running it twice writes byte-identical PNGs.

The glyphs it draws live in fonts.dat beside this file (DejaVu bitmaps
baked by gen_font.py); they are loaded by their path next to this
file, so the program works from any working directory and on a
read-only copy of the repository.

Requires: Python 3.13, standard library only.
Run: python3 main.py
"""

import math
import struct
import sys
import zlib
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

# ---------------------------------------------------------------- constants

W, H = 1024, 1024
MASTHEAD_H = 168
RULE_H = 6
FOOTER_H = 72

NAVY = (14, 42, 71)          # masthead / footer / story 1 & 6
GOLD = (201, 151, 28)        # date line / story 5
RED = (192, 57, 43)          # rule / story 2 & 4
TEAL = (15, 116, 109)        # story 3
PAPER = (244, 241, 234)      # page background
CARD = (255, 255, 255)
CARD_EDGE = (221, 219, 210)
INK = (24, 28, 33)           # headline text
MUTED = (96, 102, 110)       # body text
LIGHT_GREY = (199, 208, 216)  # masthead subtitle
WHITE = (255, 255, 255)

STORIES = [
    {
        "num": "01", "tag": "TAIWAN", "accent": NAVY, "icon": "ballot",
        "headline": "Taiwan votes in local elections",
        "body": "Opposition retains Taipei as China sends warplanes around the island.",
    },
    {
        "num": "02", "tag": "ALBANIA", "accent": RED, "icon": "crowd",
        "headline": "Protests rock Tirana on Independence Day",
        "body": "Thousands demand PM Edi Rama resign in renewed anti-government marches.",
    },
    {
        "num": "03", "tag": "BRITAIN", "accent": TEAL, "icon": "shield",
        "headline": "Cyberattack hits UK welfare services",
        "body": "Benefits and pension services go offline after a DWP security incident.",
    },
    {
        "num": "04", "tag": "GAZA", "accent": RED, "icon": "cross",
        "headline": "MSF mourns staff killed in Gaza",
        "body": "Doctors Without Borders staff killed; Israel says two were at its clinic.",
    },
    {
        "num": "05", "tag": "USA", "accent": GOLD, "icon": "balloon",
        "headline": "Macy's 100th parade, two days late",
        "body": "Weather-delayed Thanksgiving parade returns with 100 balloons in New York.",
    },
    {
        "num": "06", "tag": "SCIENCE", "accent": NAVY, "icon": "asteroid",
        "headline": "Asteroid defence leaves stadium crater",
        "body": "ESA experiment reveals the huge impact of humanity's planetary defence test.",
    },
]

FOOTER_TEXT = (
    "ALSO: California M5.0 quake  \u2022  Black Friday online spend $13.1bn  "
    "\u2022  Ukraine: 162 drones  \u2022  Netanyahu offers unity deal"
)

# ---------------------------------------------------------------- fonts
# fonts.dat: magic b'MFNT1\\n', then per face (name, size, glyphs).
# Per glyph: codepoint, advance, bearing_x, bearing_y, width, height,
# then width*height grayscale bytes. bearing_x/bearing_y are the offset
# of the bitmap's top-left corner from the pen position on the baseline.


def load_fonts(path):
    data = Path(path).read_bytes()
    if data[:6] != b"MFNT1\n":
        raise ValueError("bad fonts.dat magic")
    pos = 6
    n_faces = data[pos]
    pos += 1
    faces = {}
    for _ in range(n_faces):
        nlen = data[pos]
        pos += 1
        name = data[pos:pos + nlen].decode()
        pos += nlen
        (size,) = struct.unpack_from("<H", data, pos)
        pos += 2
        (count,) = struct.unpack_from("<H", data, pos)
        pos += 2
        glyphs = {}
        ascent = 0
        for _ in range(count):
            cp, adv, bx, by, w, h = struct.unpack_from("<IhhhHH", data, pos)
            pos += 14
            px = data[pos:pos + w * h]
            pos += w * h
            glyphs[cp] = (adv, bx, by, w, h, px)
            if by < -ascent:
                ascent = -by
        faces[name] = {"size": size, "ascent": ascent, "glyphs": glyphs}
    if pos != len(data):
        raise ValueError("fonts.dat trailing bytes")
    return faces


FONTS = load_fonts(_HERE / "fonts.dat")


def face(name):
    return FONTS[name]


def cap_height(f):
    """Height of a capital letter (pixels at the face's base size)."""
    g = f["glyphs"].get(ord("H"))
    return -g[2] if g else f["ascent"]


def text_w(f, scale, text):
    total = 0
    for ch in text:
        g = f["glyphs"].get(ord(ch))
        if g is None:
            raise KeyError("glyph missing: %r" % ch)
        total += g[0]
    return total * scale


# ---------------------------------------------------------------- framebuffer

class Canvas:
    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.buf = bytearray(bytes(bg) * (w * h))

    def _idx(self, x, y):
        return (y * self.w + x) * 3

    def set(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = self._idx(x, y)
            self.buf[i:i + 3] = bytes(color)

    def blend(self, x, y, color, alpha):
        """Blend color over the pixel with coverage alpha (0-255)."""
        if alpha <= 0 or not (0 <= x < self.w and 0 <= y < self.h):
            return
        i = self._idx(x, y)
        if alpha >= 255:
            self.buf[i:i + 3] = bytes(color)
            return
        inv = 255 - alpha
        b = self.buf
        b[i] = (color[0] * alpha + b[i] * inv) // 255
        b[i + 1] = (color[1] * alpha + b[i + 1] * inv) // 255
        b[i + 2] = (color[2] * alpha + b[i + 2] * inv) // 255

    def fill_rect(self, x0, y0, x1, y1, color):
        x0 = max(0, x0)
        y0 = max(0, y0)
        x1 = min(self.w, x1)
        y1 = min(self.h, y1)
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(color) * (x1 - x0)
        for y in range(y0, y1):
            i = self._idx(x0, y)
            self.buf[i:i + len(row)] = row

    def line(self, x0, y0, x1, y1, color, width=1):
        """Bresenham line stamped with width x width squares."""
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        r = width // 2
        x, y = x0, y0
        while True:
            self.fill_rect(x - r, y - r, x - r + width, y - r + width, color)
            if x == x1 and y == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x += sx
            if e2 <= dx:
                err += dx
                y += sy

    def fill_ellipse(self, cx, cy, a, b, color):
        for dy in range(-b, b + 1):
            t = 1.0 - (dy * dy) / float(b * b)
            if t < 0:
                continue
            dx = int(a * math.sqrt(t))
            self.fill_rect(cx - dx, cy + dy, cx + dx + 1, cy + dy + 1, color)

    def fill_half_ellipse(self, cx, cy, a, b, color):
        """Bottom half (rows cy..cy+b) of an ellipse."""
        for dy in range(0, b + 1):
            t = 1.0 - (dy * dy) / float(b * b)
            if t < 0:
                continue
            dx = int(a * math.sqrt(t))
            self.fill_rect(cx - dx, cy + dy, cx + dx + 1, cy + dy + 1, color)

    def fill_polygon(self, points, color):
        if len(points) < 3:
            return
        ys = [p[1] for p in points]
        y0, y1 = min(ys), max(ys)
        n = len(points)
        for y in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x0, yy0 = points[i]
                x1, yy1 = points[(i + 1) % n]
                if (yy0 <= y < yy1) or (yy1 <= y < yy0):
                    if yy1 != yy0:
                        xs.append(x0 + (y - yy0) * (x1 - x0) / (yy1 - yy0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.fill_rect(int(math.ceil(xs[i])), y,
                               int(math.ceil(xs[i + 1])), y + 1, color)

    def arc(self, x0, y0, x1, y1, start_deg, end_deg, color, width=1):
        cx = (x0 + x1) / 2.0
        cy = (y0 + y1) / 2.0
        a = (x1 - x0) / 2.0
        b = (y1 - y0) / 2.0
        prev = None
        steps = 24
        for i in range(steps + 1):
            ang = math.radians(start_deg + (end_deg - start_deg) * i / steps)
            px = int(round(cx + a * math.cos(ang)))
            py = int(round(cy + b * math.sin(ang)))
            if prev is not None:
                self.line(prev[0], prev[1], px, py, color, width)
            prev = (px, py)

    def rounded_rect(self, x0, y0, x1, y1, radius, color):
        self.fill_rect(x0 + radius, y0, x1 - radius, y1, color)
        self.fill_rect(x0, y0 + radius, x1, y1 - radius, color)
        for cx, cy in ((x0 + radius, y0 + radius),
                       (x1 - radius, y0 + radius),
                       (x0 + radius, y1 - radius),
                       (x1 - radius, y1 - radius)):
            self.fill_ellipse(cx, cy, radius, radius, color)

    # -- text ------------------------------------------------------
    def draw_text(self, x, baseline_y, text, f, scale, color):
        """Draw text with its baseline at baseline_y; x is the left edge."""
        pen = float(x)
        for ch in text:
            g = f["glyphs"].get(ord(ch))
            if g is None:
                raise KeyError("glyph missing: %r" % ch)
            adv, bx, by, w, h, px = g
            if w and h:
                self._blit(pen + bx * scale, baseline_y + by * scale,
                           w, h, px, scale, color)
            pen += adv * scale

    def _blit(self, fx, fy, w, h, px, scale, color):
        ox = int(math.floor(fx))
        oy = int(math.floor(fy))
        if scale == 1:
            for sy in range(h):
                base = sy * w
                for sx in range(w):
                    c = px[base + sx]
                    if c:
                        self.blend(ox + sx, oy + sy, color, c)
        elif scale == 0.5:
            dw = (w + 1) // 2
            dh = (h + 1) // 2
            for dy in range(dh):
                for dx in range(dw):
                    s = 0
                    n = 0
                    for sy in (2 * dy, 2 * dy + 1):
                        if sy >= h:
                            continue
                        base = sy * w
                        for sx in (2 * dx, 2 * dx + 1):
                            if sx < w:
                                s += px[base + sx]
                                n += 1
                    if n and s:
                        self.blend(ox + dx, oy + dy, color, s // n)
        else:
            s = int(scale)
            for sy in range(h):
                base = sy * w
                for sx in range(w):
                    c = px[base + sx]
                    if not c:
                        continue
                    if c >= 255:
                        self.fill_rect(ox + sx * s, oy + sy * s,
                                       ox + sx * s + s, oy + sy * s + s,
                                       color)
                    else:
                        for dy in range(s):
                            for dx in range(s):
                                self.blend(ox + sx * s + dx,
                                           oy + sy * s + dy, color, c)

    def text_centered(self, cx, baseline_y, text, f, scale, color):
        w = text_w(f, scale, text)
        self.draw_text(cx - w / 2.0, baseline_y, text, f, scale, color)
        return w


# ---------------------------------------------------------------- text helpers

SERIF_BOLD = None
SANS_BOLD = None
SANS = None


def wrap(c, text, f, scale, max_w):
    """Greedy word wrap; returns a list of lines that fit max_w."""
    words = text.split()
    lines, cur = [], ""
    for word in words:
        trial = word if not cur else cur + " " + word
        if text_w(f, scale, trial) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


# ---------------------------------------------------------------- icons
# Each icon is drawn flat, in one accent colour, inside a 64x64 box
# whose top-left corner is (x, y).


def icon_ballot(c, x, y, col):
    c.fill_rect(x + 20, y + 2, x + 44, y + 26, WHITE)
    c.fill_rect(x + 20, y + 2, x + 44, y + 5, col)
    c.fill_rect(x + 20, y + 2, x + 23, y + 26, col)
    c.fill_rect(x + 41, y + 2, x + 44, y + 26, col)
    c.fill_rect(x + 20, y + 23, x + 44, y + 26, col)
    c.line(x + 25, y + 14, x + 30, y + 19, RED, 3)
    c.line(x + 30, y + 19, x + 39, y + 8, RED, 3)
    c.fill_rect(x + 6, y + 26, x + 58, y + 58, col)
    c.fill_rect(x + 10, y + 30, x + 54, y + 33, WHITE)


def icon_crowd(c, x, y, col):
    c.fill_ellipse(x + 12, y + 26, 8, 8, col)
    c.fill_ellipse(x + 52, y + 26, 8, 8, col)
    c.fill_ellipse(x + 32, y + 16, 8, 8, col)
    c.fill_half_ellipse(x + 13, y + 34, 13, 14, col)
    c.fill_half_ellipse(x + 51, y + 34, 13, 14, col)
    c.fill_half_ellipse(x + 32, y + 28, 13, 17, col)


def icon_shield(c, x, y, col):
    c.fill_polygon([(x + 32, y + 60), (x + 6, y + 46), (x + 6, y + 16),
                    (x + 32, y + 2), (x + 58, y + 16), (x + 58, y + 46)],
                   col)
    c.arc(x + 25, y + 22, x + 39, y + 36, 180, 360, WHITE, 3)
    c.fill_rect(x + 22, y + 34, x + 42, y + 48, WHITE)
    c.fill_ellipse(x + 32, y + 40, 2, 2, col)


def icon_cross(c, x, y, col):
    c.fill_ellipse(x + 32, y + 32, 28, 28, col)
    c.fill_rect(x + 26, y + 14, x + 38, y + 50, WHITE)
    c.fill_rect(x + 14, y + 26, x + 50, y + 38, WHITE)


def icon_balloon(c, x, y, col):
    c.fill_ellipse(x + 32, y + 21, 18, 19, col)
    c.fill_polygon([(x + 28, y + 40), (x + 36, y + 40), (x + 32, y + 47)],
                   col)
    c.line(x + 32, y + 47, x + 26, y + 53, col, 2)
    c.line(x + 26, y + 53, x + 38, y + 59, col, 2)
    c.line(x + 38, y + 59, x + 32, y + 62, col, 2)


def icon_asteroid(c, x, y, col):
    c.fill_polygon(
        [(x + 14, y + 12), (x + 34, y + 4), (x + 54, y + 14),
         (x + 60, y + 34), (x + 48, y + 52), (x + 26, y + 58),
         (x + 8, y + 44), (x + 6, y + 24)],
        col)
    c.fill_ellipse(x + 28, y + 26, 6, 6, (120, 128, 140))
    c.fill_ellipse(x + 43, y + 39, 5, 5, (120, 128, 140))
    c.fill_ellipse(x + 20, y + 44, 4, 4, (120, 128, 140))
    c.line(x + 2, y + 58, x + 14, y + 62, col, 3)
    c.line(x + 44, y + 58, x + 58, y + 62, col, 3)


ICONS = {
    "ballot": icon_ballot,
    "crowd": icon_crowd,
    "shield": icon_shield,
    "cross": icon_cross,
    "balloon": icon_balloon,
    "asteroid": icon_asteroid,
}


# ---------------------------------------------------------------- drawing


def draw_card(c, x, y, w, h, story):
    accent = story["accent"]
    # White card with a thin edge and a coloured top bar.
    c.fill_rect(x, y, x + w, y + h, CARD)
    c.fill_rect(x, y, x + w, y + 1, CARD_EDGE)
    c.fill_rect(x, y + h - 1, x + w, y + h, CARD_EDGE)
    c.fill_rect(x, y, x + 1, y + h, CARD_EDGE)
    c.fill_rect(x + w - 1, y, x + w, y + h, CARD_EDGE)
    c.fill_rect(x, y, x + w, y + 9, accent)

    pad = 22
    cx = x + pad
    content_w = w - 2 * pad
    row_y = y + 18

    # Large number (left) and flat pictogram icon (right).
    num_f = SERIF_BOLD
    c.draw_text(cx, row_y + num_f["ascent"], story["num"], num_f, 1, accent)
    ICONS[story["icon"]](c, x + w - pad - 60, row_y - 2, accent)

    # Coloured tag.
    tag_f = SANS_BOLD
    tag = story["tag"]
    tag_w = int(text_w(tag_f, 0.5, tag)) + 24
    tag_y = row_y + 58
    tag_text = WHITE if accent != GOLD else NAVY
    c.rounded_rect(cx, tag_y, cx + tag_w, tag_y + 24, 12, accent)
    c.draw_text(cx + 12, tag_y + 12 + cap_height(tag_f) * 0.5 / 2,
                tag, tag_f, 0.5, tag_text)

    # Bold headline, wrapped to at most two lines.
    head_f = SANS_BOLD
    head_lines = wrap(c, story["headline"], head_f, 1, content_w)[:2]
    hy = tag_y + 34 + cap_height(head_f)
    last_head_baseline = hy
    for line in head_lines:
        c.draw_text(cx, hy, line, head_f, 1, INK)
        last_head_baseline = hy
        hy += 38

    # Short body in muted grey, wrapped to at most three lines.
    body_f = SANS
    body_lines = wrap(c, story["body"], body_f, 0.5, content_w)[:3]
    by = last_head_baseline + 16 + cap_height(body_f) * 0.5
    for line in body_lines:
        c.draw_text(cx, by, line, body_f, 0.5, MUTED)
        by += 22


def draw():
    global SERIF_BOLD, SANS_BOLD, SANS
    SERIF_BOLD = face("serif-bold")
    SANS_BOLD = face("sans-bold")
    SANS = face("sans")

    c = Canvas(W, H, PAPER)

    # Masthead.
    c.fill_rect(0, 0, W, MASTHEAD_H, NAVY)
    title_f = SERIF_BOLD
    c.text_centered(W // 2, 16 + title_f["ascent"] * 2,
                    "WORLD NEWS", title_f, 2, WHITE)
    date_f = SANS_BOLD
    c.text_centered(W // 2, 102 + date_f["ascent"],
                    "SATURDAY \u2022 28 NOVEMBER 2026", date_f, 1, GOLD)
    c.text_centered(W // 2, 136 + SANS["ascent"] * 0.5,
                    "Six stories shaping the world today \u2014 in one picture",
                    SANS, 0.5, LIGHT_GREY)

    # Thin red rule under the masthead.
    c.fill_rect(0, MASTHEAD_H, W, MASTHEAD_H + RULE_H, RED)

    # 2 x 3 grid of story cards.
    grid_top = MASTHEAD_H + RULE_H + 8
    grid_bottom = H - FOOTER_H - 8
    margin, gap = 24, 20
    row_gap = 12
    card_w = (W - 2 * margin - gap) // 2
    card_h = (grid_bottom - grid_top - 2 * row_gap) // 3
    for i, story in enumerate(STORIES):
        row, col = divmod(i, 2)
        cx = margin + col * (card_w + gap)
        cy = grid_top + row * (card_h + row_gap)
        draw_card(c, cx, cy, card_w, card_h, story)

    # Dark footer strip with the extra headlines.
    c.fill_rect(0, H - FOOTER_H, W, H, NAVY)
    foot_f = SANS
    c.text_centered(W // 2,
                    H - FOOTER_H // 2 + cap_height(foot_f) * 0.5 / 2,
                    FOOTER_TEXT, foot_f, 0.5, WHITE)

    return c


# ---------------------------------------------------------------- PNG writing


def chunk(typ, data):
    out = struct.pack(">I", len(data)) + typ + data
    out += struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)
    return out


def write_png(canvas, path):
    w, h = canvas.w, canvas.h
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    raw = bytearray()
    stride = w * 3
    buf = canvas.buf
    for y in range(h):
        raw.append(0)
        raw += buf[y * stride:(y + 1) * stride]
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", ihdr)
           + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
           + chunk(b"IEND", b""))
    Path(path).write_bytes(png)


def main():
    c = draw()
    out_dir = Path("/output") if Path("/output").is_dir() else Path.cwd() / "output"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "entry.png"
    write_png(c, out_path)
    print(str(out_path))


if __name__ == "__main__":
    main()
