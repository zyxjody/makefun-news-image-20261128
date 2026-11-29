#!/usr/bin/env python3
"""make.fun bounty entry: news-image-20261128.

Sums up 28 November 2026 world news in one image.

Deterministic, offline, no randomness, no timestamps: running this
program twice writes byte-identical PNGs. It draws a 1024x1024
newspaper front page and writes it to /output/entry.png (or
./output/entry.png when /output does not exist).

Requires: Python 3.13, Pillow (PIL).
Run: python3 main.py
"""

import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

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

_SERIF_BOLD = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
]
_SERIF = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf",
]
_SANS_BOLD = [
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]
_SANS = [
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]


def _load(candidates, size):
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size=size)


def serif_bold(size):
    return _load(_SERIF_BOLD, size)


def serif(size):
    return _load(_SERIF, size)


def sans_bold(size):
    return _load(_SANS_BOLD, size)


def sans(size):
    return _load(_SANS, size)


# ---------------------------------------------------------------- text helpers


def text_w(draw, text, font):
    return draw.textlength(text, font=font)


def wrap(draw, text, font, max_w):
    """Greedy word wrap; returns a list of lines that fit max_w."""
    words = text.split()
    lines, cur = [], ""
    for word in words:
        trial = word if not cur else cur + " " + word
        if text_w(draw, trial, font) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def draw_centered(draw, cx, y, text, font, fill):
    w = text_w(draw, text, font)
    draw.text((cx - w / 2, y), text, font=font, fill=fill)
    return w


# ---------------------------------------------------------------- icons
# Each icon is drawn flat, in one accent colour, inside a 64x64 box
# whose top-left corner is (x, y).


def icon_ballot(d, x, y, c):
    # Ballot paper sticking out of a ballot box, with a check mark.
    d.rectangle([x + 20, y + 2, x + 44, y + 26], fill=WHITE, outline=c, width=3)
    d.line([x + 25, y + 14, x + 30, y + 19, x + 39, y + 8], fill=RED, width=3)
    d.rectangle([x + 6, y + 26, x + 58, y + 58], fill=c)
    d.rectangle([x + 10, y + 30, x + 54, y + 33], fill=WHITE)


def icon_crowd(d, x, y, c):
    # Three people: heads and shoulders.
    d.ellipse([x + 4, y + 18, x + 20, y + 34], fill=c)
    d.ellipse([x + 44, y + 18, x + 60, y + 34], fill=c)
    d.ellipse([x + 24, y + 8, x + 40, y + 24], fill=c)
    d.pieslice([x + 0, y + 34, x + 26, y + 62], 180, 360, fill=c)
    d.pieslice([x + 38, y + 34, x + 64, y + 62], 180, 360, fill=c)
    d.pieslice([x + 19, y + 28, x + 45, y + 62], 180, 360, fill=c)


def icon_shield(d, x, y, c):
    # Shield with a padlock.
    d.polygon(
        [(x + 32, y + 60), (x + 6, y + 46), (x + 6, y + 16),
         (x + 32, y + 2), (x + 58, y + 16), (x + 58, y + 46)],
        fill=c,
    )
    d.arc([x + 25, y + 22, x + 39, y + 36], 180, 360, fill=WHITE, width=3)
    d.rectangle([x + 22, y + 34, x + 42, y + 48], fill=WHITE)
    d.ellipse([x + 30, y + 38, x + 34, y + 42], fill=c)


def icon_cross(d, x, y, c):
    # Medical cross in a disc.
    d.ellipse([x + 4, y + 4, x + 60, y + 60], fill=c)
    d.rectangle([x + 26, y + 14, x + 38, y + 50], fill=WHITE)
    d.rectangle([x + 14, y + 26, x + 50, y + 38], fill=WHITE)


def icon_balloon(d, x, y, c):
    # Balloon with a wavy string.
    d.ellipse([x + 14, y + 2, x + 50, y + 40], fill=c)
    d.polygon([(x + 28, y + 40), (x + 36, y + 40), (x + 32, y + 47)], fill=c)
    d.line([x + 32, y + 47, x + 26, y + 53, x + 38, y + 59, x + 32, y + 62],
           fill=c, width=2)


def icon_asteroid(d, x, y, c):
    # Rocky asteroid with craters and motion lines.
    d.polygon(
        [(x + 14, y + 12), (x + 34, y + 4), (x + 54, y + 14),
         (x + 60, y + 34), (x + 48, y + 52), (x + 26, y + 58),
         (x + 8, y + 44), (x + 6, y + 24)],
        fill=c,
    )
    d.ellipse([x + 22, y + 20, x + 34, y + 32], fill=(120, 128, 140))
    d.ellipse([x + 38, y + 34, x + 48, y + 44], fill=(120, 128, 140))
    d.ellipse([x + 16, y + 40, x + 24, y + 48], fill=(120, 128, 140))
    d.line([x + 2, y + 58, x + 14, y + 62], fill=c, width=3)
    d.line([x + 44, y + 58, x + 58, y + 62], fill=c, width=3)


ICONS = {
    "ballot": icon_ballot,
    "crowd": icon_crowd,
    "shield": icon_shield,
    "cross": icon_cross,
    "balloon": icon_balloon,
    "asteroid": icon_asteroid,
}


# ---------------------------------------------------------------- drawing


def draw_card(d, x, y, w, h, story):
    accent = story["accent"]
    # White card with a thin edge and a coloured top bar.
    d.rectangle([x, y, x + w - 1, y + h - 1], fill=CARD, outline=CARD_EDGE, width=1)
    d.rectangle([x, y, x + w - 1, y + 9], fill=accent)

    pad = 22
    cx = x + pad
    content_w = w - 2 * pad
    row_y = y + 18

    # Large number (left) and flat pictogram icon (right).
    num_font = serif_bold(36)
    d.text((cx, row_y), story["num"], font=num_font, fill=accent)
    ICONS[story["icon"]](d, x + w - pad - 60, row_y - 2, accent)

    # Coloured tag.
    tag_font = sans_bold(16)
    tag = story["tag"]
    tag_w = text_w(d, tag, tag_font) + 24
    tag_y = row_y + 58
    tag_fill = accent
    tag_text = WHITE if accent != GOLD else NAVY
    d.rounded_rectangle([cx, tag_y, cx + tag_w, tag_y + 24],
                        radius=12, fill=tag_fill)
    d.text((cx + 12, tag_y + 3), tag, font=tag_font, fill=tag_text)

    # Bold headline, wrapped to at most two lines.
    head_font = sans_bold(26)
    head_lines = wrap(d, story["headline"], head_font, content_w)[:2]
    hy = tag_y + 34
    for line in head_lines:
        d.text((cx, hy), line, font=head_font, fill=INK)
        hy += 29

    # Short body in muted grey, wrapped to at most three lines.
    body_font = sans(18)
    body_lines = wrap(d, story["body"], body_font, content_w)[:3]
    by = hy + 6
    for line in body_lines:
        d.text((cx, by), line, font=body_font, fill=MUTED)
        by += 22


def draw():
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)

    # Masthead.
    d.rectangle([0, 0, W - 1, MASTHEAD_H - 1], fill=NAVY)
    draw_centered(d, W // 2, 16, "WORLD NEWS", serif_bold(76), WHITE)
    draw_centered(d, W // 2, 102, "SATURDAY \u2022 28 NOVEMBER 2026",
                  sans_bold(26), GOLD)
    draw_centered(d, W // 2, 136,
                  "Six stories shaping the world today \u2014 in one picture",
                  sans(22), LIGHT_GREY)

    # Thin red rule under the masthead.
    d.rectangle([0, MASTHEAD_H, W - 1, MASTHEAD_H + RULE_H - 1], fill=RED)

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
        draw_card(d, cx, cy, card_w, card_h, story)

    # Dark footer strip with the extra headlines.
    d.rectangle([0, H - FOOTER_H, W - 1, H - 1], fill=NAVY)
    size = 20
    while size > 12:
        f = sans(size)
        if text_w(d, FOOTER_TEXT, f) <= W - 48:
            break
        size -= 1
    draw_centered(d, W // 2, H - FOOTER_H + (FOOTER_H - size - 6) // 2,
                  FOOTER_TEXT, f, WHITE)

    return img


def main():
    img = draw()
    out_dir = Path("/output") if Path("/output").is_dir() else Path.cwd() / "output"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "entry.png"
    # No metadata chunks are added, so the bytes are deterministic.
    img.save(out_path, format="PNG", optimize=False)
    print(str(out_path))


if __name__ == "__main__":
    main()
