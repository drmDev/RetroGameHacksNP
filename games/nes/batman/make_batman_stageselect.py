"""Build the 'Stage Select' hack of Batman - The Video Game (USA).nes.

Usage: python make_batman_stageselect.py "<Batman - The Video Game (USA).nes>" [output.nes]

The PUSH START title screen gets a "STAGE s-a" line under PUSH START:
  Right      next area (5-3 wraps to 1-1)
  Left       previous area (1-1 wraps to 5-3)
  Up         first area of the next stage (5 wraps to 1)
  Down       first area of the previous stage (1 wraps to 5)
  Start      start the game in that area (as before)
The 18 areas, as the game's area index $88/2 runs through them:
  0-2 = 1-1..1-3, 3-6 = 2-1..2-4, 7-10 = 3-1..3-4, 11-14 = 4-1..4-4, 15-17 = 5-1..5-3.
Each stage's last area is its boss (table $E103 bit 7; 5-2 and 5-3 are both bosses). Starting in
an area that opens with a cutscene (2-1, 3-1, 4-1, 5-1, 5-3: table $E0F0) plays that cutscene
first. Leaving it at 1-1 plays exactly like the original.

ROM: iNES, mapper 4 (MMC3), 128 KiB PRG (sixteen 8 KiB banks) + 128 KiB CHR. $C000-$FFFF is
fixed to banks 14-15. File offset of a fixed-bank CPU address a = 0x10 + 0x1C000 + (a & 0x3FFF).

What the original does:
  $EF12  reset: clears $00-$FF and pages $02-$07, then JMP $DC42.
  $DC49  (also reached after a Game Over without continue, $DE1F, and after the ending, $DECF)
         $3D = $12 (title/cutscene mode: the NMI runs bank 2's $8100/$8103 and loads the CHR
         banks from $04FD/$04D8-$04DC), PRG banks 2/3 at $8000/$A000.
  $DC63  LDA #0 / JSR $8109: bank 2's cutscene dispatcher; A = 0 is the intro + title
         ($AAE4 in bank 3), which returns once Start is pressed and the Batmobile scene is over.
  $DC6C  new game: $DC73 STA $E8 (checkpoint, 0) / STA $88 (area x 2, 0); $DC7D clears pages
         $04-$05; lives $BE = 2, health $B7 = 8; $DC97 plays the area's cutscene ($E0F0);
         $DCD5 JSR $DF2E loads the area from $88 and $E8.
  $DE2C  continue after Game Over: $88 stays on a normal area, goes back one from a boss area
         (5-3 goes back to 5-1, $1E), and $E8 = $DF1C[$88/2]. Same table the hack uses.
  $DE83  area cleared: $88 += 2 ($20 -> $22 when $76 bit 7 is set: 5-2 skipped); $24 = ending.
  $AF1C  (bank 3) title screen setup; CHR: BG $64/$66, sprites $64/$65/$66/$67 ($04D9-$04DC).
         Title sprites (Batman's face) are OAM slots 0-14, tiles $87-$BC, set once.
  $AF3F  title loop: JSR $87D1 (wait for NMI) / LDA $F7 (held) / AND #$10 / BEQ $AF3F.
         Pads: $F5 = newly pressed, $F7 = held; bits A B Select Start Up Down Left Right.

Font: the title's CHR has letters but no digits (its "1989" tiles are whole pictures). The
sprite CHR bank $35 (the in-game HUD's, sprite tiles $40-$7F when in R3) has digits:
'1'-'5' = $47 $48 $56 $57 $58, '-' = $77. The title's letter tiles (banks $66/$67) are also
loaded as sprite banks R4/R5, so sprite tile n = BG tile n there: S $B6, T $B7, A $A8, G $9D,
E $AD. So the whole line is 8 sprites (the per-scanline limit) in OAM slots 56-63, row 15,
with R3 ($04DA, title value $65, unused by the title's own sprites) switched to $35 while the
menu runs.

RAM: $06FF is not written from the intro through the title, the Batmobile scene and play
(BizHawk `watch`); it is zeroed at every title entry, so it only has to survive title -> $DC73.

Patches:
  $DC63  20 09 81 -> 20 TITLE_ENTRY: area = 0 (1-1), then JMP $8109 (A = 0 as before).
  $AF3F  20 D1 87 (bank 3, file 0x6F4F) -> 20 MENU: JSR $87D1 as before; Right/Left/Up/Down on
         $F5 change $06FF (0-17); draw "STAGE s-a" in sprites, R3 = $35. When Start is held
         (the loop is about to end) hide the 8 sprites and set R3 back to $65.
  $DC73  85 E8 85 88 -> 20 NEW_GAME EA: $E8 = $DF1C[area], $88 = area x 2, A = 0 as before.
  $FD80  FF... (unused filler $F73B-$FEFF) -> TITLE_ENTRY, MENU, NEW_GAME and their tables.

Notes:
Also per area: $E0DE music. Data Crystal's RAM map is right (health $B7, lives $BE) but has no level byte.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools', 'common'))
from asm6502 import assemble  # noqa: E402

PRG_SIZE = 0x20000
CHR_SIZE = 0x20000
ORG, END = 0xFD80, 0xFF00
ROW, COL = 15, 16  # "STAGE 1-1" under PUSH START (row 13, cols 16-25)
PAL = 0  # sprite palette

SYMBOLS = {
    'AREA': 0x06FF, 'PRESSED': 0xF5, 'HELD': 0xF7, 'OAM': 0x02E0, 'SPR_BANK3': 0x04DA,
    'CUTSCENE': 0x8109, 'WAIT_FRAME': 0x87D1, 'CHECKPOINTS': 0xDF1C,
    'AREA_X2': 0x88, 'CHECKPOINT': 0xE8,
}

# Stage and area (0-based) of each of the 18 areas; first area of each stage.
STAGE_OF = [0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4]
FIRST = [STAGE_OF.index(s) for s in range(5)]
AREA_OF = [i - FIRST[s] for i, s in enumerate(STAGE_OF)]
DIGITS = [0x47, 0x48, 0x56, 0x57, 0x58]  # '1'-'5' in sprite bank $35
DASH = 0x77
LETTERS = [0xB6, 0xB7, 0xA8, 0x9D, 0xAD]  # S T A G E


def sprites():
    y = ROW * 8 - 1  # sprites show one line below their Y
    tiles = LETTERS + [DIGITS[0], DASH, DIGITS[0]]
    cols = [COL + i for i in range(5)] + [COL + 6, COL + 7, COL + 8]
    return ', '.join(f'${b:02X}' for t, c in zip(tiles, cols) for b in (y, t, PAL, c * 8))


def table(values):
    return ', '.join(f'${v:02X}' for v in values)


CODE = f"""
TITLE_ENTRY:                ; was JSR CUTSCENE with A = 0 (intro + title)
    LDA #0
    STA AREA
    JMP CUTSCENE

MENU:                       ; title loop, every frame (was JSR WAIT_FRAME)
    JSR WAIT_FRAME
    LDA HELD
    AND #$10                ; Start held: the loop ends after this
    BNE mn_leave
    LDX AREA
    LDA PRESSED
    LSR A                   ; Right
    BCC mn_left
    INX
    CPX #18
    BNE mn_set
    LDX #0
    BEQ mn_set
mn_left:
    LSR A
    BCC mn_down
    DEX
    BPL mn_set
    LDX #17
    BNE mn_set
mn_down:
    LSR A
    BCC mn_up
    LDY STAGE_OF,X
    DEY
    BPL mn_first
    LDY #4
    BNE mn_first
mn_up:
    LSR A
    BCC mn_draw
    LDY STAGE_OF,X
    INY
    CPY #5
    BNE mn_first
    LDY #0
mn_first:
    LDX FIRST,Y
mn_set:
    STX AREA
mn_draw:
    LDA #$35                ; HUD sprite bank (digits) in R3
    STA SPR_BANK3
    LDY #31
mn_copy:
    LDA mn_sprites,Y
    STA OAM,Y
    DEY
    BPL mn_copy
    LDX AREA
    LDY STAGE_OF,X
    LDA DIGITS,Y
    STA OAM+21              ; slot 5 tile
    LDY AREA_OF,X
    LDA DIGITS,Y
    STA OAM+29              ; slot 7 tile
    RTS
mn_leave:
    LDA #$65                ; title's own R3 bank
    STA SPR_BANK3
    LDA #$F4
    LDY #28
mn_hide:
    STA OAM,Y
    DEY
    DEY
    DEY
    DEY
    BPL mn_hide
    RTS

NEW_GAME:                   ; was STA $E8 / STA $88 with A = 0
    LDX AREA
    LDA CHECKPOINTS,X
    STA CHECKPOINT
    TXA
    ASL A
    STA AREA_X2
    LDA #0
    RTS

mn_sprites:
    .db {sprites()}
STAGE_OF:
    .db {table(STAGE_OF)}
AREA_OF:
    .db {table(AREA_OF)}
FIRST:
    .db {table(FIRST)}
DIGITS:
    .db {table(DIGITS)}
"""

FIXED = 'fixed'
BANK3 = 3  # 8 KiB PRG bank 3, mapped at $A000 during the title
PATCHES = [  # (bank, CPU address, original bytes, new bytes or symbol for a JSR)
    (FIXED, 0xDC63, bytes.fromhex('20 09 81'), 'TITLE_ENTRY'),
    (BANK3, 0xAF3F, bytes.fromhex('20 D1 87'), 'MENU'),
    (FIXED, 0xDC73, bytes.fromhex('85 E8 85 88'), 'NEW_GAME'),
]


def off(bank, addr):
    if bank == FIXED:
        return 0x10 + 0x1C000 + (addr & 0x3FFF)
    return 0x10 + bank * 0x2000 + (addr & 0x1FFF)


def main():
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(
        os.path.dirname(src) or '.', 'Batman (Stage Select).nes')
    rom = bytearray(open(src, 'rb').read())
    if len(rom) != 0x10 + PRG_SIZE + CHR_SIZE or rom[:4] != b'NES\x1a' or rom[4:6] != b'\x08\x10' \
            or rom[6] & 0xF0 != 0x40:
        sys.exit('Expected the 262,160-byte Batman - The Video Game (USA) iNES ROM (mapper 4).')

    code, sym = assemble(CODE, ORG, SYMBOLS)
    if ORG + len(code) > END:
        sys.exit(f'code too big: {len(code)} bytes')

    edits = []
    for bank, addr, old, new in PATCHES:
        if isinstance(new, str):
            new = bytes([0x20, sym[new] & 0xFF, sym[new] >> 8])
            new += b'\xEA' * (len(old) - len(new))  # NOP the rest
        edits.append((bank, addr, old, new))
    edits.append((FIXED, ORG, b'\xFF' * len(code), code))
    for bank, addr, old, new in edits:
        o = off(bank, addr)
        if rom[o:o + len(old)] != old:
            sys.exit(f'${addr:04X}: expected {old.hex(" ")}, found '
                     f'{rom[o:o + len(old)].hex(" ")} (wrong ROM revision?)')
        rom[o:o + len(new)] = new

    open(dst, 'wb').write(rom)
    print(f'{dst}: {len(code)} bytes of code at ${ORG:04X}')


if __name__ == '__main__':
    main()
