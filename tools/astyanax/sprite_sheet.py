"""Sprite sheet of the hero frames the Assyanax hack changes: original vs modified.

  python tools/astyanax/sprite_sheet.py [original rom] [modified rom] [out.png]
  defaults: games/nes/astyanax/Astyanax (U).nes, games/nes/astyanax/Assyanax.nes, games/nes/astyanax/sprite_changes.png
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
import hero  # noqa: E402

GAME = Path(__file__).resolve().parents[2] / "games" / "nes" / "astyanax"
SCALE, PAD, LABEL, PER_ROW = 6, 12, 22, 3


def render(rom, entry, bank):
    tiles = hero.frame_tiles(rom, entry, bank)
    px = {}
    for n, _spr, dx, dy in tiles:
        off = hero.tile_offset(n)
        for r, row in enumerate(hero.decode_tile(rom[off:off + 16])):
            for c, v in enumerate(row):
                px[(dx + c, dy + r)] = v
    return px


def main():
    a = sys.argv[1:]
    orig = Path(a[0] if a else GAME / "Astyanax (U).nes").read_bytes()
    mod = Path(a[1] if len(a) > 1 else GAME / "Assyanax.nes").read_bytes()
    out = Path(a[2] if len(a) > 2 else GAME / "sprite_changes.png")
    pairs = []
    for entry, bank, name in hero.FRAMES:
        p0, p1 = render(orig, entry, bank), render(mod, entry, bank)
        if p0 != p1:
            pairs.append((name, p0, p1))
    if not pairs:
        sys.exit("no hero frame differs")
    xs = [x for _, p, _ in pairs for x, _ in p]
    ys = [y for _, p, _ in pairs for _, y in p]
    x0, y0 = min(xs) - 1, min(ys) - 1
    w, h = (max(xs) - x0 + 2) * SCALE, (max(ys) - y0 + 2) * SCALE
    cell_w, cell_h = 2 * w + 3 * PAD, h + 2 * LABEL + 2 * PAD
    rows = -(-len(pairs) // PER_ROW)
    sheet = Image.new("RGB", (cell_w * min(len(pairs), PER_ROW) + PAD, cell_h * rows), (30, 30, 30))
    d = ImageDraw.Draw(sheet)
    for i, (name, p0, p1) in enumerate(pairs):
        X, Y = PAD + (i % PER_ROW) * cell_w, (i // PER_ROW) * cell_h
        d.text((X, Y + 6), name, fill=(255, 255, 255))
        for j, (label, px) in enumerate((("original", p0), ("modified", p1))):
            im = Image.new("RGB", (w // SCALE, h // SCALE), hero.PALETTE[0])
            for (x, y), v in px.items():
                if v:
                    im.putpixel((x - x0, y - y0), hero.PALETTE[v])
            sx = X + j * (w + PAD)
            sheet.paste(im.resize((w, h), Image.NEAREST), (sx, Y + LABEL + PAD))
            d.text((sx, Y + LABEL + PAD + h + 4), label, fill=(200, 200, 200))
    sheet.save(out)
    print(f"{len(pairs)} changed frames -> {out}")


if __name__ == "__main__":
    main()
