"""Build the 'Stage Select' hack of Super C (USA).nes.

Usage: python make_superc_stageselect.py "<Super C (USA).nes>" [output.nes]

The title screen's PLAY SELECT menu gets an "AREA n" line above it:
  Up/Right   next area (8 wraps to 1)
  Down/Left  previous area (1 wraps to 8)
  Select     1 or 2 players (as before)
  Start      start the game in that area (as before)
Changing the area also restarts the menu's idle timer, so the demo doesn't kick in while
choosing. Leaving it at AREA 1 plays exactly like the original. The 10-lives code (Right, Left,
Down, Up, A, B, Start) still works: its directions add up to no change of area.

ROM: iNES, mapper 4 (MMC3), 128 KiB PRG (sixteen 8 KiB banks) + 128 KiB CHR. $C000-$FFFF is
fixed to banks 14-15; $8000-$BFFF is switched in pairs by $FD6F (A = first bank | $30). File
offset of a fixed-bank CPU address a = 0x10 + 0x1C000 + (a & 0x3FFF).

What the original does (fixed bank):
  $E3B9  main dispatch on $18 (0 = intro/title, 1 = demo, 2 = new game, 3/4 = play, 5 = sound
         menu) and, within each, a substate $19.
  $E3D3  title, $19 = 0: JSR $E50B (init; clears $38-$DF and $0700-$07DF), $19 = 1.
         This runs at power-on and every time the game comes back to the title (after the demo,
         a Game Over END or the ending).
  $E3E8  $19 = 1: SUPER C logo scrolls in; at its end (or on Start/Select) the PLAY SELECT menu
         is drawn, idle timer $3C/$3D = 256 frames ($E502), $19 = 2.
  $E40B  $19 = 2 (the menu), every frame: JSR $FEDF (10-lives code check in bank 1 $A29C,
         reading the pad $F1 and using $50 as its step counter), JSR $E4F1 (idle timer, 0 ->
         demo), Select ($F5 bit 5, newly pressed) toggles players $22, Start -> $19 = 3 (the
         chosen line blinks), then $18 = 2.
  $E4A3  $18 = 2: JSR $E5D0 (RAM clear), JSR $E582: LDA #$00 / STA $50 sets the area (level
         $50 = 0-7), then lives, continues, scores. (Game Genie PEETLIAA etc. patch $E583.)
  $977C  (bank 0) string drawer: appends to the PPU buffer $0300 at index $1E as
         [$01, addr hi, addr lo, tiles..., $FF]. Font: space $00, digits '0'-'9' $01-$0A,
         'A' $0B + n. String $0C, "AREA 2" at $224D, belongs to an unused level select at
         $A2C4 (bank 1), unreachable in the original.

RAM: $07FF is never read or written by the game's code (only data bytes look like references)
and is outside every RAM clear (reset clears $0000-$07DF; $E5D0 $38-$DF, $0300-$07DF), so it
keeps the chosen area. It is zeroed on every title-screen init, so power-on garbage never leaks.

Patches:
  $E3D7  20 0B E5 -> 20 TITLE_INIT: JSR $E50B as before, then area = 0 (AREA 1).
  $E40B  20 DF FE -> 20 MENU_HOOK: JSR $FEDF as before; then Up/Right (+1) and Down/Left (-1)
         on $F5 change $07FF mod 8 and restart the idle timer ($E502); each frame append
         "AREA n" at $222D (row 17, cols 13-18, the blank line above PLAY SELECT).
  $E582  A9 00 85 50 -> 20 NEW_AREA EA: $50 = $07FF & 7 instead of 0. (The unused level select
         JSRs $E584 with A = level; that entry now lands mid-instruction, but nothing calls it.)
  $FF52  FF... (unused filler $FF52-$FFEF) -> TITLE_INIT, MENU_HOOK, NEW_AREA and the text.

Notes:
The menu ignores presses for about 60 frames after Start skips the intro (matters for scripted input).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools', 'common'))
from asm6502 import assemble  # noqa: E402

PRG_SIZE = 0x20000
CHR_SIZE = 0x20000
ORG, END = 0xFF52, 0xFFF0
NT_ADDR = 0x222D  # row 17, column 13

SYMBOLS = {
    'AREA': 0x07FF, 'LEVEL': 0x50, 'PRESSED': 0xF5, 'BUF_IDX': 0x1E, 'PPUBUF': 0x0300,
    'TITLE_SETUP': 0xE50B, 'CHEAT_CHECK': 0xFEDF, 'IDLE_RESET': 0xE502,
}

CODE = f"""
TITLE_INIT:                 ; title screen init (was JSR TITLE_SETUP)
    JSR TITLE_SETUP
    LDA #0
    STA AREA
    RTS

MENU_HOOK:                  ; PLAY SELECT menu, every frame (was JSR CHEAT_CHECK)
    JSR CHEAT_CHECK
    LDX AREA
    LDA PRESSED
    AND #$0F                ; Up, Down, Left, Right
    BEQ mh_draw
    AND #$06                ; Down or Left: -2 +1 = -1
    BEQ mh_inc
    DEX
    DEX
mh_inc:
    INX
    TXA
    AND #7
    STA AREA
    JSR IDLE_RESET
mh_draw:                    ; "AREA n" into the PPU buffer
    LDX BUF_IDX
    LDY #0
mh_copy:
    LDA mh_text,Y
    STA PPUBUF,X
    INX
    INY
    CPY #10
    BNE mh_copy
    LDA AREA
    CLC
    ADC #$02                ; digit '1' ($02) + area
    STA PPUBUF-2,X
    STX BUF_IDX
    RTS
mh_text:
    .db $01, ${NT_ADDR >> 8:02X}, ${NT_ADDR & 0xFF:02X}
    .db $0B, $1C, $0F, $0B, $00, $02, $FF   ; AREA 1

NEW_AREA:                   ; new game (was LDA #$00 / STA $50)
    LDA AREA
    AND #7
    STA LEVEL
    RTS
"""

PATCHES = [  # (CPU address in the fixed bank, original bytes, new bytes or symbol for a JSR)
    (0xE3D7, bytes.fromhex('20 0B E5'), 'TITLE_INIT'),
    (0xE40B, bytes.fromhex('20 DF FE'), 'MENU_HOOK'),
    (0xE582, bytes.fromhex('A9 00 85 50'), 'NEW_AREA'),
]


def off(addr):
    return 0x10 + 0x1C000 + (addr & 0x3FFF)


def main():
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(
        os.path.dirname(src) or '.', 'Super C (Stage Select).nes')
    rom = bytearray(open(src, 'rb').read())
    if len(rom) != 0x10 + PRG_SIZE + CHR_SIZE or rom[:4] != b'NES\x1a' or rom[4:6] != b'\x08\x10' \
            or rom[6] & 0xF0 != 0x40:
        sys.exit('Expected the 262,160-byte Super C (USA) iNES ROM (mapper 4).')

    code, sym = assemble(CODE, ORG, SYMBOLS)
    if ORG + len(code) > END:
        sys.exit(f'code too big: {len(code)} bytes')

    edits = []
    for addr, old, new in PATCHES:
        if isinstance(new, str):
            new = bytes([0x20, sym[new] & 0xFF, sym[new] >> 8])
            new += b'\xEA' * (len(old) - len(new))  # NOP the rest
        edits.append((addr, old, new))
    edits.append((ORG, b'\xFF' * len(code), code))
    for addr, old, new in edits:
        o = off(addr)
        if rom[o:o + len(old)] != old:
            sys.exit(f'${addr:04X}: expected {old.hex(" ")}, found '
                     f'{rom[o:o + len(old)].hex(" ")} (wrong ROM revision?)')
        rom[o:o + len(new)] = new

    open(dst, 'wb').write(rom)
    print(f'{dst}: {len(code)} bytes of code at ${ORG:04X}')


if __name__ == '__main__':
    main()
