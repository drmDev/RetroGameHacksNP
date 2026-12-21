"""Bad Dudes player poses: decode and render (research for the co-op P2 recolour).

usage: python tools/bad-dudes/poses.py <rom.nes> <out.png>
Pose n (1-53, $02B9): bank 13 $9A22 + (n-1)*4 = tile list ptr, layout ptr. Tile list: CHR
bank (1 KiB, R2), then one 8x16 tile number per sprite. Layout: byte 0 (vertical-flip
adjust), then per sprite Y, X (bit 0 of each = flip flag), $FF ends.
"""
import sys
from PIL import Image

PAL = [(0, 0, 60), (40, 40, 40), (230, 150, 110), (255, 255, 255)]


def load(path):
    rom = open(path, 'rb').read()
    return rom[16:16 + 0x20000], rom[16 + 0x20000:]


def b13(prg, a):
    return prg[13 * 0x2000 + (a - 0x8000)]


def tile8(chr_, bank, t):
    o = bank * 1024 + (t & 0x3F) * 16 if t < 0x40 else None
    return o


def pixel_rows(chr_, off):
    d = chr_[off:off + 16]
    return [[((d[r] >> (7 - c)) & 1) | (((d[r + 8] >> (7 - c)) & 1) << 1) for c in range(8)]
            for r in range(8)]


def poses(prg):
    out = []
    for n in range(1, 54):
        o = 0x9A22 + (n - 1) * 4
        tl = b13(prg, o) | b13(prg, o + 1) << 8
        lay = b13(prg, o + 2) | b13(prg, o + 3) << 8
        bank = b13(prg, tl)
        sprites = []
        i = 1
        j = 1
        while b13(prg, lay + i) != 0xFF:
            y = b13(prg, lay + i)
            x = b13(prg, lay + i + 1)
            t = b13(prg, tl + j)
            sprites.append((y, x, t))
            i += 2
            j += 1
        out.append((n, bank, sprites))
    return out


def sprite_pixels(chr_, bank, t, r3bank=0x3C):
    """8x16 sprite tile t (odd: $1000 table) -> 16 rows of 8 colour indices, and
    the (chr bank, tile index) of each half."""
    idx = t & 0xFE
    if idx < 0x40:
        b, base = bank, idx
    else:
        b, base = r3bank, idx - 0x40
    rows = []
    src = []
    for h in range(2):
        off = b * 1024 + (base + h) * 16
        rows += pixel_rows(chr_, off)
        src.append((b, base + h))
    return rows, src


def compose(chr_, bank, sprites):
    """pose -> dict (x, y) -> (colour, (chr bank, tile, row, col))"""
    pix = {}
    for y, x, t in sprites:
        sy = y - 256 if y >= 0x80 else y
        sx = x - 256 if x >= 0x80 else x
        sy &= ~1
        sx &= ~1
        rows, src = sprite_pixels(chr_, bank, t)
        vf, hf = y & 1, x & 1
        for r in range(16):
            for c in range(8):
                rr = 15 - r if vf else r
                cc = 7 - c if hf else c
                col = rows[rr][cc]
                if col:
                    h = rr // 8
                    pix[(sx + c, sy + r)] = (col, (src[h][0], src[h][1], rr % 8, cc))
    return pix


def render(path, out):
    prg, chr_ = load(path)
    ps = poses(prg)
    cell = 64
    im = Image.new('RGB', (cell * 9, cell * 6), (0, 0, 60))
    for k, (n, bank, sprites) in enumerate(ps):
        pix = compose(chr_, bank, sprites)
        ox, oy = (k % 9) * cell + 32, (k // 9) * cell + 56
        for (x, y), (col, _) in pix.items():
            if 0 <= ox + x < im.width and 0 <= oy + y < im.height:
                im.putpixel((ox + x, oy + y), PAL[col])
    im.resize((im.width * 2, im.height * 2), Image.NEAREST).save(out)


if __name__ == '__main__':
    render(sys.argv[1], sys.argv[2])
