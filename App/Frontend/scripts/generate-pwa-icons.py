#!/usr/bin/env python3
"""Regenerates the admin PWA icon set in public/ (AT-286). Reproducible, Pillow only.

    python3 scripts/generate-pwa-icons.py     (needs: pip install pillow)

The M/S monogram is our OWN geometric drawing (same paths as public/favicon.svg),
NOT the CI logo - the Vault CI source is not in this repo. Colours are the
Mint-Warm tokens: primary #223A52 (tile), #F4FAF8 (glyph), accent #5FD8CC (dot).
Keep them in sync with src/shared/styles/tokens/colors.ts.

Outputs (committed):
  icon-192.png / icon-512.png                  purpose "any": rounded tile, transparent corners
  icon-maskable-192.png / icon-maskable-512.png purpose "maskable": full-bleed square, glyph
                                                inside the central 80% safe zone
  apple-touch-icon.png                          180px, opaque full-bleed (iOS rounds it itself)
  favicon.ico                                   16/32/48, rounded tile
"""
import math
from pathlib import Path

from PIL import Image, ImageDraw

PUBLIC = Path(__file__).resolve().parent.parent / "public"
TILE, GLYPH, ACCENT = "#223A52", "#F4FAF8", "#5FD8CC"
SS = 8  # supersampling factor
STROKE = 5.5
# Glyph geometry in the 64x64 favicon.svg coordinate system.
M_PATH = [(8.5, 46), (8.5, 18), (18.5, 34), (28.5, 18), (28.5, 46)]
S_BEZIERS = [
    ((55.5, 22), (55.5, 17.5), (51, 16.5), (47, 16.5)),
    ((47, 16.5), (41.5, 16.5), (38.5, 19.5), (38.5, 24)),
    ((38.5, 24), (38.5, 28.5), (42, 30), (47, 32)),
    ((47, 32), (52, 34), (55.5, 35.5), (55.5, 40)),
    ((55.5, 40), (55.5, 44.5), (52, 47.5), (46.5, 47.5)),
    ((46.5, 47.5), (42, 47.5), (38.5, 46), (37.5, 41.5)),
]
DOT, DOT_R = (33, 53), 3
# Bounding box of the whole drawing incl. stroke width, and its centre.
BBOX = (5.75, 13.75, 58.25, 56.0)
CENTER = ((BBOX[0] + BBOX[2]) / 2, (BBOX[1] + BBOX[3]) / 2)
HALF_DIAG = math.hypot(BBOX[2] - BBOX[0], BBOX[3] - BBOX[1]) / 2


def bezier(p0, p1, p2, p3, steps=200):
    for i in range(steps + 1):
        t = i / steps
        u = 1 - t
        yield tuple(u**3 * a + 3 * u * u * t * b + 3 * u * t * t * c + t**3 * d
                    for a, b, c, d in zip(p0, p1, p2, p3))


def polyline(points, step=0.1):
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        n = max(1, int(math.hypot(x1 - x0, y1 - y0) / step))
        for i in range(n + 1):
            yield (x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n)


def render(size, scale, rounded):
    """Draws the glyph scaled by `scale` (1 = favicon proportions) on a size x size tile."""
    big = size * SS
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if rounded:
        d.rounded_rectangle((0, 0, big - 1, big - 1), radius=big * 14 / 64, fill=TILE)
    else:
        d.rectangle((0, 0, big, big), fill=TILE)
    k = big / 64 * scale
    ox, oy = big / 2 - CENTER[0] * k, big / 2 - CENTER[1] * k

    def px(p):
        return (ox + p[0] * k, oy + p[1] * k)

    r = STROKE / 2 * k
    pts = list(polyline(M_PATH))
    for seg in S_BEZIERS:
        pts += list(bezier(*seg))
    for p in pts:
        x, y = px(p)
        d.ellipse((x - r, y - r, x + r, y + r), fill=GLYPH)
    x, y = px(DOT)
    dr = DOT_R * k
    d.ellipse((x - dr, y - dr, x + dr, y + dr), fill=ACCENT)
    return img.resize((size, size), Image.LANCZOS)


# Maskable safe zone: everything inside a circle of radius 40% of the icon.
MASKABLE_SCALE = 0.4 * 64 / HALF_DIAG * 0.98


def main():
    for s in (192, 512):
        render(s, 1.0, True).save(PUBLIC / f"icon-{s}.png", optimize=True)
        render(s, MASKABLE_SCALE, False).convert("RGB").save(
            PUBLIC / f"icon-maskable-{s}.png", optimize=True)
    render(180, 0.85, False).convert("RGB").save(PUBLIC / "apple-touch-icon.png", optimize=True)
    render(256, 1.0, True).save(PUBLIC / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])


if __name__ == "__main__":
    main()
