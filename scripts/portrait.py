"""Halftone 'editor' portrait for The Karma Times.

Reads data/editor-src.jpg (square crop of the photo) and writes:
  assets/times/editor-day.svg, assets/times/editor-night.svg  (animated dot screen)
  assets/avatar.png                                           (460x460 avatar to upload)
Run: python scripts/portrait.py   (needs Pillow)
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "editor-src.jpg"
OUT = ROOT / "assets" / "times"

PALETTES = {
    "day": {"paper": "#F3EEE3", "ink": "#16130F", "red": "#B3261E", "muted": "#5A5247"},
    "night": {"paper": "#111010", "ink": "#ECE5D8", "red": "#E25A4C", "muted": "#A39A8B"},
}

COLS = 64          # dots across
SIZE = 320         # svg plate size (px)
RMAX = 0.62        # max dot radius as share of pitch


def tone_grid(cols: int) -> list[list[float]]:
    """Return darkness 0..1 per cell, with the busy background faded toward paper."""
    im = Image.open(SRC).convert("L")
    im = ImageOps.equalize(ImageOps.autocontrast(im, cutoff=1)).filter(ImageFilter.SMOOTH)
    rows = cols
    small = im.resize((cols, rows), Image.LANCZOS)
    px = small.load()
    grid = []
    for y in range(rows):
        row = []
        for x in range(cols):
            dark = (1 - px[x, y] / 255) ** 1.7  # lift mid-tones so the face keeps detail
            # radial vignette: keep the face and shirt, fade the busy wall to paper
            dx = (x + 0.5) / cols - 0.48
            dy = (y + 0.5) / rows - 0.52
            d = math.hypot(dx * 1.1, dy * 0.8)
            keep = max(0.0, min(1.0, 1.7 - d * 3.4))
            row.append(dark * keep)
        grid.append(row)
    return grid


def night_grid(cols: int) -> list[list[float]]:
    """Brightness grid for the night edition: same vignette, tone inverted."""
    im = Image.open(SRC).convert("L")
    im = ImageOps.equalize(ImageOps.autocontrast(im, cutoff=1)).filter(ImageFilter.SMOOTH)
    px = im.resize((cols, cols), Image.LANCZOS).load()
    out = []
    for y in range(cols):
        row = []
        for x in range(cols):
            light = (px[x, y] / 255) ** 1.3
            dx = (x + 0.5) / cols - 0.48
            dy = (y + 0.5) / cols - 0.52
            keep = max(0.0, min(1.0, 1.7 - math.hypot(dx * 1.1, dy * 0.8) * 3.4))
            row.append(light * keep)
        out.append(row)
    return out


def svg(grid: list[list[float]], pal: dict, night: bool) -> str:
    n = len(grid)
    pitch = SIZE / n
    dots = []
    for y, row in enumerate(grid):
        for x, v in enumerate(row):
            r = RMAX * pitch * math.sqrt(v)
            if r < 0.35:
                continue
            cx = (x + 0.5 + (0.5 if y % 2 else 0)) * pitch
            cy = (y + 0.5) * pitch
            if cx > SIZE:
                continue
            # ink spreads out from the face: delay by distance from centre
            ring = int(math.hypot(x - n * 0.47, y - n * 0.45) / 4)
            dots.append((ring, f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.2f}"/>'))
    groups = {}
    for ring, c in dots:
        groups.setdefault(ring, []).append(c)
    body = "".join(
        f'<g class="d" style="animation-delay:{ring * 0.09:.2f}s">{"".join(cs)}</g>'
        for ring, cs in sorted(groups.items())
    )
    label = "Halftone portrait of the editor, Tuhin Bhattacharya, printed in dots from a photo"
    w, h = SIZE + 24, SIZE + 58
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{label}">'
        "<style>"
        ".d{opacity:0;animation:ink .5s ease-out forwards}"
        "@keyframes ink{from{opacity:0}to{opacity:1}}"
        "@media (prefers-reduced-motion:reduce){*{animation:none!important;opacity:1!important}}"
        f".m{{font:500 10px 'IBM Plex Mono',Consolas,monospace;letter-spacing:1px;fill:{pal['muted']}}}"
        f".c{{font:italic 13px Georgia,'Times New Roman',serif;fill:{pal['ink']}}}"
        "</style>"
        f'<rect width="{w}" height="{h}" fill="{pal["paper"]}"/>'
        f'<rect x="6.5" y="6.5" width="{w - 13}" height="{h - 13}" fill="none" stroke="{pal["ink"]}" stroke-width="1"/>'
        f'<g transform="translate(12,12)" fill="{pal["ink"]}">{body}</g>'
        f'<circle cx="{w - 22}" cy="22" r="5" fill="{pal["red"]}"/>'
        f'<text class="m" x="14" y="{SIZE + 30}">PHOTO · {n}×{n} DOT SCREEN · SCRIPTS/PORTRAIT.PY</text>'
        f'<text class="c" x="14" y="{SIZE + 48}">The Editor, Tuhin Bhattacharya.</text>'
        "</svg>"
    )


def avatar(grid: list[list[float]]) -> None:
    """460x460 PNG avatar: day palette dots, drawn 4x then downsampled for smooth edges."""
    s = 4
    size = 460 * s
    n = len(grid)
    pitch = size / n
    im = Image.new("RGB", (size, size), PALETTES["day"]["paper"])
    dr = ImageDraw.Draw(im)
    for y, row in enumerate(grid):
        for x, v in enumerate(row):
            r = RMAX * pitch * math.sqrt(v)
            if r < 0.35 * s:
                continue
            cx = (x + 0.5 + (0.5 if y % 2 else 0)) * pitch
            cy = (y + 0.5) * pitch
            dr.ellipse((cx - r, cy - r, cx + r, cy + r), fill=PALETTES["day"]["ink"])
    rr = 16 * s
    dr.ellipse((size - 56 * s - rr, 40 * s - rr, size - 56 * s + rr, 40 * s + rr), fill=PALETTES["day"]["red"])
    im.resize((460, 460), Image.LANCZOS).save(ROOT / "assets" / "avatar.png", optimize=True)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    grid = tone_grid(COLS)
    for name, pal in PALETTES.items():
        # Night: light ink on dark paper, so the dot size follows brightness, not darkness.
        g = grid if name == "day" else night_grid(COLS)
        (OUT / f"editor-{name}.svg").write_text(svg(g, pal, name == "night"), encoding="utf-8")
    avatar(tone_grid(72))
    print("[OK] editor-day.svg, editor-night.svg, avatar.png")


if __name__ == "__main__":
    main()
