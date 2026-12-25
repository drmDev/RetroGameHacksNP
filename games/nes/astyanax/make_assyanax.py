"""Build the 'Assyanax' hack of Astyanax (U).nes.

Usage: python make_assyanax.py "<path to Astyanax (U).nes>" [output.nes]

1. Text: the game's font encodes 0-9 as 0x00-0x09 and A-Z as 0x0A-0x23,
   so ASTYANAX = 0A 1C 1D 22 0A 17 0A 21. We change the T (0x1D) to S (0x1C).
2. Title logo: the big logo is unique CHR tiles. We assemble the tiles around
   the "S" and "T" into one pixel canvas, copy the "S" artwork (squeezed to the
   narrower width of the "T" slot) over the "T", then split it back into tiles.
3. Hero sprite edits (v1.1): hero_edits.json, next to this script, lists
   every edited 8x8 CHR tile of the hero: its tile number, file offset, the
   original 16 bytes (checked before patching) and the new pixels. Make and
   change it with the pixel editor, tools/astyanax/sprite_editor.py; how the
   hero's frames are put together is in tools/astyanax/hero.py.

Notes:
Hero frames: table $864A, layout table $EADD, MMC3 R2 shadow in RAM $04.
"""
import json
import sys
import zlib
from pathlib import Path

ORIG_CRC32 = 0x2FDFBC79  # Astyanax (USA), with iNES header
HDR = 16
PRG_SIZE = 0x20000
CHR_BASE = HDR + PRG_SIZE

TEXT_OLD = bytes([0x0A, 0x1C, 0x1D, 0x22, 0x0A, 0x17, 0x0A, 0x21])  # ASTYANAX
TEXT_NEW = bytes([0x0A, 0x1C, 0x1C, 0x22, 0x0A, 0x17, 0x0A, 0x21])  # ASSYANAX

# Title-logo tiles (CHR tile numbers, 16 bytes each from CHR start).
# Rows = screen tile rows 6..11, columns = screen tile columns 5..11.
# The title screen is scrolled 4px, so canvas x = screen x - 44, canvas y = screen y - 48.
LOGO_TILES = [
    [0x115, 0x116, 0x117, 0x108, 0x109, 0x10A, 0x10B],
    [0x125, 0x126, 0x127, 0x118, 0x119, 0x11A, 0x11B],
    [0x135, 0x136, 0x137, 0x128, 0x129, 0x12A, 0x12B],
    [0x145, 0x146, 0x147, 0x138, 0x139, 0x13A, 0x13B],
    [0x155, 0x156, 0x157, 0x148, 0x149, 0x14A, 0x14B],
    [0x165, 0x166, 0x167, 0x158, 0x159, 0x15A, 0x15B],
]
SCREEN_X0, SCREEN_Y0 = 44, 48
SRC_X = (47, 71)   # screen columns of the "S" (inclusive)
DST_X = (72, 90)   # screen columns of the "T" slot (inclusive)
ROWS = (48, 92)    # screen rows to copy (inclusive), inside the logo border


HERO_EDITS = Path(__file__).with_name("hero_edits.json")
PIXELS = ".#op"  # hero_edits.json pixel letters for colours 0-3


def encode_tile(rows):
    out = bytearray(16)
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            v = PIXELS.index(ch)
            out[y] |= (v & 1) << (7 - x)
            out[y + 8] |= (v >> 1) << (7 - x)
    return bytes(out)


def patch_hero(rom, path=HERO_EDITS):
    if not path.exists():
        return 0
    tiles = json.loads(path.read_text(encoding="utf-8"))["tiles"]
    for t in tiles:
        off = int(t["rom_offset"], 16)
        if CHR_BASE + int(t["tile"], 16) * 16 != off:
            sys.exit(f"{path.name}: tile {t['tile']} does not sit at {t['rom_offset']}")
        if rom[off:off + 16] != bytes.fromhex(t["original"]):
            sys.exit(f"{path.name}: tile {t['tile']} at {t['rom_offset']} is not the original (wrong ROM?)")
        rom[off:off + 16] = encode_tile(t["pixels"])
    return len(tiles)


def get_tile(rom, t):
    b = rom[CHR_BASE + t * 16: CHR_BASE + t * 16 + 16]
    return [[((b[y] >> (7 - x)) & 1) | (((b[y + 8] >> (7 - x)) & 1) << 1) for x in range(8)] for y in range(8)]


def put_tile(rom, t, px):
    off = CHR_BASE + t * 16
    for y in range(8):
        lo = hi = 0
        for x in range(8):
            lo |= (px[y][x] & 1) << (7 - x)
            hi |= ((px[y][x] >> 1) & 1) << (7 - x)
        rom[off + y] = lo
        rom[off + y + 8] = hi


def patch_text(rom):
    n = 0
    i = rom.find(TEXT_OLD, HDR, CHR_BASE)
    while i != -1:
        rom[i:i + len(TEXT_NEW)] = TEXT_NEW
        n += 1
        i = rom.find(TEXT_OLD, i + 1, CHR_BASE)
    return n


def patch_logo(rom):
    h, w = len(LOGO_TILES) * 8, len(LOGO_TILES[0]) * 8
    canvas = [[0] * w for _ in range(h)]
    for r, row in enumerate(LOGO_TILES):
        for c, t in enumerate(row):
            px = get_tile(rom, t)
            for y in range(8):
                canvas[r * 8 + y][c * 8:c * 8 + 8] = px[y]

    src_w = SRC_X[1] - SRC_X[0] + 1
    dst_w = DST_X[1] - DST_X[0] + 1
    for sy in range(ROWS[0], ROWS[1] + 1):
        y = sy - SCREEN_Y0
        src = [canvas[y][SRC_X[0] - SCREEN_X0 + i] for i in range(src_w)]
        for i in range(dst_w):
            canvas[y][DST_X[0] - SCREEN_X0 + i] = src[i * src_w // dst_w]

    for r, row in enumerate(LOGO_TILES):
        for c, t in enumerate(row):
            put_tile(rom, t, [canvas[r * 8 + y][c * 8:c * 8 + 8] for y in range(8)])


def build(rom, hero_edits=HERO_EDITS):
    """Apply every patch to a bytearray of the original ROM. Returns a summary."""
    if zlib.crc32(rom) != ORIG_CRC32:
        raise ValueError(f"CRC32 {zlib.crc32(rom):08X}, expected {ORIG_CRC32:08X} (Astyanax (USA) with iNES header)")
    n = patch_text(rom)
    patch_logo(rom)
    h = patch_hero(rom, hero_edits)
    return f"Replaced {n} text occurrences, patched title logo, {h} hero tiles"


def main():
    src = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else "Assyanax.nes"
    rom = bytearray(open(src, "rb").read())
    try:
        summary = build(rom)
    except ValueError as e:
        sys.exit(f"{src}: {e}")
    open(out, "wb").write(rom)
    print(f"{summary} -> {out}")


if __name__ == "__main__":
    main()
