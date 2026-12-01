"""Tile the Phase 3 sweep screenshots into one contact sheet per width.

Usage: .venv\\Scripts\\python.exe scripts\\contact_sheet.py
Writes docs/screens/contact-sheet-1440.jpg and docs/screens/contact-sheet-390.jpg.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SWEEP = ROOT / "docs" / "screens" / "sweep"
BG = (11, 13, 16)          # --bg (dark)
SURFACE = (21, 26, 33)     # --surface
TEXT = (233, 238, 245)     # --text
TEXT2 = (138, 150, 168)    # --text-2

# width: (tile width, max tile height, columns)
LAYOUT = {1440: (360, 1000, 5), 390: (195, 1100, 10)}
LABEL_H, GAP, PAD = 34, 16, 24


def font(size: int):
    for name in ("seguisb.ttf", "segoeui.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def sheet(width: int) -> Path:
    tile_w, max_h, cols = LAYOUT[width]
    files = sorted((SWEEP / str(width)).glob("*.jpg"))
    tiles = []
    for f in files:
        im = Image.open(f).convert("RGB")
        scale = tile_w / im.width
        im = im.resize((tile_w, max(1, round(im.height * scale))), Image.LANCZOS)
        cropped = im.height > max_h
        tiles.append((f.stem, im.crop((0, 0, tile_w, min(im.height, max_h))), cropped))
    rows = -(-len(tiles) // cols)
    row_h = [max(t[1].height for t in tiles[r * cols:(r + 1) * cols]) + LABEL_H for r in range(rows)]
    title_h = 56
    W = PAD * 2 + cols * tile_w + (cols - 1) * GAP
    H = PAD * 2 + title_h + sum(row_h) + (rows - 1) * GAP
    out = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(out)
    d.text((PAD, PAD), f"AirLens: Phase 3 sweep at {width}px ({len(tiles)} pages, dark theme, reduced motion)", fill=TEXT, font=font(24))
    y = PAD + title_h
    for r in range(rows):
        x = PAD
        for name, im, cropped in tiles[r * cols:(r + 1) * cols]:
            d.rectangle((x, y, x + tile_w - 1, y + LABEL_H - 6), fill=SURFACE)
            d.text((x + 8, y + 6), name, fill=TEXT, font=font(15 if width == 1440 else 12))
            out.paste(im, (x, y + LABEL_H))
            if cropped:
                d.rectangle((x, y + LABEL_H + im.height - 22, x + tile_w - 1, y + LABEL_H + im.height), fill=SURFACE)
                d.text((x + 8, y + LABEL_H + im.height - 20), "continues below (full page in sweep/)", fill=TEXT2, font=font(11))
            x += tile_w + GAP
        y += row_h[r] + GAP
    dest = ROOT / "docs" / "screens" / f"contact-sheet-{width}.jpg"
    out.save(dest, quality=85, optimize=True)
    return dest


if __name__ == "__main__":
    for w in LAYOUT:
        p = sheet(w)
        with Image.open(p) as im:
            print(f"{p.relative_to(ROOT)}  {im.width}x{im.height}  {p.stat().st_size / 1e6:.1f} MB")
