"""Striker's own CHR banks for the co-op hack: Blade's pose banks with black trousers.

Blade uses 3 sprite colours: 1 = outline, vest and hair; 2 = skin shading; 3 = skin highlight
AND trousers. To give Striker different trousers in Blade's own palette (sprite palette 1 is
the game's charge flash, hit sparks and stage 1 boss, so it can't be borrowed), every colour
2/3 pixel of the 10 pose banks ($40-$47, $58, $73) is labelled skin or trousers; in Striker's
copy trousers become colour 1 (black, like the vest) and skin keeps its colours.

Labels come from the 53 poses (bank 13 $9A22, see tools/bad-dudes/poses.py): in most poses
everything below the belt (the vest's bottom edge, BELT[pose]) is trousers, with boxes in
OVERRIDE for arms that hang below it and legs kicked above it. Three curled-up poses (RAYS)
are labelled per pixel instead: a colour 3 pixel is skin when at least 2 of 8 rays from it
leave its colour 3 area into colour 2 (shading sits next to skin highlights, never next to
the trousers), smoothed twice by a 3x3 majority. A pixel shared by several poses takes the
majority label. Pixels no pose shows (and colour 2/3 in tiles no pose uses) become skin.

usage (preview): python games/nes/bad-dudes/striker_chr.py "<rom>" out.png
"""
import sys
from collections import defaultdict

POSE_TABLE = 0x9A22  # bank 13: per pose tile list ptr, layout ptr
N_POSES = 53
PLAYER_BANKS = (0x40, 0x41, 0x42, 0x43, 0x44, 0x45, 0x46, 0x47, 0x58, 0x73)

# y of the belt (last vest row) per pose; trousers below. Default -24 (standing poses).
BELT = {11: -17, 12: -17, 13: -17, 14: -17, 15: -18, 16: -18, 17: -17, 18: -17, 19: -26,
        20: -24, 23: -22, 24: -26, 25: -26, 26: -24, 27: -25, 28: -24, 29: -26, 33: -25,
        34: -26, 35: -28, 36: -11, 37: -13, 39: -25, 40: -25, 41: -25, 42: -25, 43: 99, 48: -25}
_CROUCH = [(-10, -16, -1, -13, 'skin')]  # the back arm, below the belt
OVERRIDE = {
    11: _CROUCH, 12: _CROUCH, 13: _CROUCH, 14: _CROUCH, 17: _CROUCH, 18: _CROUCH,
    19: [(-14, -26, -9, -10, 'skin'), (0, -31, 22, -25, 'pants'), (3, -38, 22, -31, 'pants')],
    20: [(-15, -30, -9, -24, 'skin')],
    29: [(-13, -26, -8, -22, 'skin')],
    34: [(-26, -32, -6, -19, 'pants')],
    37: [(2, -18, 30, -13, 'pants')],
    43: [(-12, -12, 18, 0, 'pants')],   # lying down: legs on the left
}
RAYS = {21, 22, 38}

SKIN, PANTS = 0, 1


def _split(rom):
    prg_size = rom[4] * 0x4000
    return rom[16:16 + prg_size], rom[16 + prg_size:16 + prg_size + rom[5] * 0x2000]


def _b13(prg, a):
    return prg[13 * 0x2000 + (a - 0x8000)]


def poses(prg):
    """[(pose, chr bank, [(y, x, tile), ...])]"""
    out = []
    for n in range(1, N_POSES + 1):
        o = POSE_TABLE + (n - 1) * 4
        tl = _b13(prg, o) | _b13(prg, o + 1) << 8
        lay = _b13(prg, o + 2) | _b13(prg, o + 3) << 8
        sprites, i, j = [], 1, 1
        while _b13(prg, lay + i) != 0xFF:
            sprites.append((_b13(prg, lay + i), _b13(prg, lay + i + 1), _b13(prg, tl + j)))
            i += 2
            j += 1
        out.append((n, _b13(prg, tl), sprites))
    return out


def _tile_row(chr_, off, r):
    lo, hi = chr_[off + r], chr_[off + r + 8]
    return [((lo >> (7 - c)) & 1) | (((hi >> (7 - c)) & 1) << 1) for c in range(8)]


def compose(chr_, bank, sprites):
    """pose -> {(x, y): (colour, (chr bank, tile, row, col))}; R2 tiles only (R3 = items)."""
    pix = {}
    for y, x, t in sprites:
        idx = t & 0xFE
        if idx >= 0x40:
            continue
        sy = (y - 256 if y >= 0x80 else y) & ~1
        sx = (x - 256 if x >= 0x80 else x) & ~1
        for r in range(16):
            rr = 15 - r if y & 1 else r
            tile = idx + rr // 8
            row = _tile_row(chr_, bank * 1024 + tile * 16, rr % 8)
            for c in range(8):
                cc = 7 - c if x & 1 else c
                if row[cc]:
                    pix[(sx + c, sy + r)] = (row[cc], (bank, tile, rr % 8, cc))
    return pix


_D8 = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1))


def _rays(pix, p):
    n = 0
    for dx, dy in _D8:
        q = p
        while True:
            q = (q[0] + dx, q[1] + dy)
            c = pix.get(q, (0,))[0]
            if c != 3:
                break
        n += c == 2
    return n


def _smooth(lab):
    new = {}
    for p, l in lab.items():
        s = [lab[q] for q in ((p[0] + dx, p[1] + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1))
             if q in lab]
        a, b = s.count(SKIN), s.count(PANTS)
        new[p] = SKIN if a > b else PANTS if b > a else l
    return new


def labels(pose, pix):
    """{(x, y): SKIN/PANTS} for the colour 2/3 pixels of one pose."""
    if pose in RAYS:
        lab = {p: SKIN if _rays(pix, p) >= 2 else PANTS for p, (c, _) in pix.items() if c == 3}
        lab = _smooth(_smooth(lab))
        for p, (c, _) in pix.items():
            if c == 2:
                s = [lab.get((p[0] + dx, p[1] + dy)) for dx in (-1, 0, 1) for dy in (-1, 0, 1)]
                s = [v for v in s if v is not None]
                lab[p] = PANTS if s and s.count(PANTS) > s.count(SKIN) else SKIN
        return lab
    belt = BELT.get(pose, -24)
    lab = {p: PANTS if p[1] > belt else SKIN for p, (c, _) in pix.items() if c in (2, 3)}
    for x0, y0, x1, y1, cl in OVERRIDE.get(pose, ()):
        for p in lab:
            if x0 <= p[0] <= x1 and y0 <= p[1] <= y1:
                lab[p] = PANTS if cl == 'pants' else SKIN
    return lab


def pixel_labels(rom):
    prg, chr_ = _split(rom)
    votes = defaultdict(lambda: [0, 0])
    for n, bank, sprites in poses(prg):
        pix = compose(chr_, bank, sprites)
        for p, l in labels(n, pix).items():
            votes[pix[p][1]][l] += 1
    return {k: PANTS if v[PANTS] > v[SKIN] else SKIN for k, v in votes.items()}


def striker_banks(rom):
    """{bank: 1 KiB} Striker's recoloured copy of each player bank."""
    _, chr_ = _split(rom)
    lab = pixel_labels(rom)
    out = {}
    for bank in PLAYER_BANKS:
        data = bytearray(chr_[bank * 1024:(bank + 1) * 1024])
        for tile in range(64):
            off = tile * 16
            for r in range(8):
                lo = hi = 0
                row = _tile_row(chr_, bank * 1024 + off, r)
                for c in range(8):
                    col = row[c]
                    if col in (2, 3) and lab.get((bank, tile, r, c)) == PANTS:
                        col = 1
                    lo |= (col & 1) << (7 - c)
                    hi |= (col >> 1) << (7 - c)
                data[off + r], data[off + r + 8] = lo, hi
        out[bank] = bytes(data)
    return out


def preview(rom, path):
    """All poses, Blade's colours above Striker's (research)."""
    from PIL import Image
    prg, chr_ = _split(rom)
    new = striker_banks(rom)
    chr2 = bytearray(chr_)
    for b, d in new.items():
        chr2[b * 1024:(b + 1) * 1024] = d
    blade = [(0, 0, 0), (0, 0, 0), (248, 184, 0), (252, 252, 252)]       # 0F 28 20
    striker = blade
    cell = 72
    im = Image.new('RGB', (cell * 18, 80 * 6), (0, 0, 0x60))
    for k, (n, bank, sprites) in enumerate(poses(prg)):
        for half, (data, pal) in enumerate(((chr_, blade), (chr2, striker))):
            pix = compose(data, bank, sprites)
            ox, oy = (k % 9) * 2 * cell + half * cell + 36, (k // 9) * 80 + 74
            for (x, y), (c, _) in pix.items():
                if 0 <= ox + x < im.width and 0 <= oy + y < im.height:
                    im.putpixel((ox + x, oy + y), pal[c])
    im.resize((im.width * 2, im.height * 2), Image.NEAREST).save(path)


if __name__ == '__main__':
    preview(open(sys.argv[1], 'rb').read(), sys.argv[2])
