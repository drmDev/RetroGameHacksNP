"""Astyanax (USA, NES): decode the hero's animation frames from the ROM.

How the hero is drawn (all offsets below are CPU addresses; file offsets add
the 16-byte iNES header):
- He is 8x16 sprites from the $1000 pattern table. Each animation frame is a
  1 KiB CHR bank (MMC3 register R2, shadowed in RAM $04) swapped in under
  fixed sprite tile numbers, so every frame has its own tiles in CHR ROM.
- The animation code at $8625 (PRG bank 0) takes A = first frame entry and
  Y = CHR bank, adds $78 & 3, and copies the 4-byte entry at $864A + 4*entry
  (frame pointer, $83, $7B). Its callers ($84AD, $84C5, $8564, $8582, $858C,
  $85AB, $85D1, $8604) pair entries with CHR banks $2D-$32.
- A frame is a layout id, then one sprite tile per layout slot ($FE = empty).
- Layout id n points via the word table at $EADD (fixed bank) to: a count,
  then one (dx, dy) signed pixel offset per slot, from the hero's feet.
- Frames are drawn facing right; the game mirrors the same tiles to face left.
- Sprite palette: 0 = transparent, 1 = dark outline, 2 = armour, 3 = skin.
"""
HDR = 16
CHR_BASE = HDR + 0x20000
FRAME_TABLE = HDR + 0x064A      # $864A in PRG bank 0
LAYOUT_TABLE = HDR + 0x1EADD    # $EADD in the fixed bank ($C000-$FFFF = last 16 KiB of PRG)
ORIG_CRC32 = 0x2FDFBC79         # Astyanax (USA), with iNES header

# On-screen colours of sprite palette 0 in stage 1 (sampled from BizHawk).
PALETTE = [(12, 73, 0), (59, 0, 164), (147, 144, 254), (235, 159, 35)]
COLOUR_NAMES = ["transparent", "outline", "armour", "skin"]

# Every (frame entry, CHR bank) pair the game draws. Pairs that draw the
# same tiles as one listed here are left out: ($02,$2D) = ($00,$2D),
# ($0F,$32) = ($0E,$32), ($11,$32) = ($0D,$32).
# Names with '?' are guesses from the pictures.
FRAMES = [
    (0x00, 0x2D, "standing"),
    (0x01, 0x2D, "walk 1"),
    (0x03, 0x2D, "walk 2"),
    (0x04, 0x2E, "attack: wind-up"),
    (0x05, 0x2E, "attack: overhead"),
    (0x06, 0x2E, "attack: swing"),
    (0x07, 0x2F, "crouch"),
    (0x08, 0x2F, "crouch attack 1"),
    (0x09, 0x2F, "crouch attack 2"),
    (0x0A, 0x30, "jump 1"),
    (0x0B, 0x30, "jump 2"),
    (0x0C, 0x30, "jump 3"),
    (0x0D, 0x32, "hurt? 1"),
    (0x0E, 0x32, "hurt? 2"),
    (0x10, 0x32, "spell cast"),
    (0x11, 0x31, "death? stagger"),
    (0x12, 0x31, "death? kneel"),
    (0x13, 0x31, "death? lying"),
]


def signed(v):
    return v - 256 if v > 127 else v


def layout(rom, lid):
    """[(dx, dy)] slot offsets of layout id lid."""
    lo, hi = rom[LAYOUT_TABLE + 2 * lid], rom[LAYOUT_TABLE + 2 * lid + 1]
    p = HDR + 0x1C000 + lo + (hi << 8) - 0xC000
    return [(signed(rom[p + 1 + 2 * i]), signed(rom[p + 2 + 2 * i])) for i in range(rom[p])]


def frame_slots(rom, entry):
    """[(sprite tile, dx, dy)] of a frame's 8x16 sprites, empty slots skipped."""
    a = FRAME_TABLE + 4 * entry
    ptr = HDR + rom[a] + (rom[a + 1] << 8) - 0x8000
    slots = layout(rom, rom[ptr])
    tiles = rom[ptr + 1: ptr + 1 + len(slots)]
    return [(t, dx, dy) for t, (dx, dy) in zip(tiles, slots) if t != 0xFE]


def frame_tiles(rom, entry, bank):
    """[(chr tile, sprite tile, dx, dy)] of a frame's 8x8 tiles (two per 8x16 sprite).

    chr tile = 8x8 tile number counted from the start of CHR ROM."""
    out = []
    for t, dx, dy in frame_slots(rom, entry):
        for half in range(2):
            out.append((bank * 64 + (t & 0xFE) + half, t, dx, dy + 8 * half))
    return out


def tile_offset(chr_tile):
    """File offset of an 8x8 CHR tile's 16 bytes (8 low-plane rows, then 8 high-plane rows)."""
    return CHR_BASE + chr_tile * 16


def decode_tile(b):
    return [[((b[y] >> (7 - x)) & 1) | (((b[y + 8] >> (7 - x)) & 1) << 1) for x in range(8)] for y in range(8)]


def encode_tile(px):
    out = bytearray(16)
    for y in range(8):
        for x in range(8):
            out[y] |= (px[y][x] & 1) << (7 - x)
            out[y + 8] |= ((px[y][x] >> 1) & 1) << (7 - x)
    return bytes(out)


def tile_users(rom):
    """{chr tile: [frame names]} over all FRAMES."""
    users = {}
    for entry, bank, name in FRAMES:
        for t, *_ in frame_tiles(rom, entry, bank):
            users.setdefault(t, []).append(name)
    return users
