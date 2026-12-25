"""Build the 'Stage Select' hack of Cabal (USA).nes.

Usage: python make_cabal_stageselect.py "<Cabal (USA).nes>" [output.nes]

Left/Right on the title screen (controller 1) choose the stage a new game starts at, 1-1 to 5-4,
shown as "STAGE 1-1" under the logo. Independent of the other Cabal patches (see cabal_rom.py).

ROM: iNES, mapper 7, CRC32 4D5F2EB0; map of the engine in make_cabal_partner.py. All in bank 0:
  $80E2  a new game: $8A52 sets level $D2 and stage $D3 to 1, then $8998 shows the title and the
         high scores in turn until someone presses Start, then the level map and stage $D2-$D3.
         So the title only has to change $D2/$D3; every game over goes through $8A52 again.
  $89DD  the title: draws it with the screen off ($A32E: bank 1 function 4, then the logo's sprites,
         OAM $0220-$02BF, 8x16), then loops at $89F3 for 255 frames ($4A, counted down by the NMI)
         calling $8A32, which looks for Start in the newly pressed buttons $37/$38.
  Tiles $52-$67 of the sprite pattern table and OAM $02C0-$02DF are unused on the title; every
  later screen loads its own.

Patches:
  PRG grown to 256 KiB (cabal_rom.py); bank 5 = the code below.
  $A32E  (file 0x0233E) A0 01 A2 04 -> A0 05 A2 01: function 1 of bank 5 (function 4 of bank 1, then
         our letters) instead of function 4 of bank 1.
  $89F3  (file 0x00A03) A9 FF 85 6D -> AA A0 05 00: TAX (0 after $A48A) / LDY #5 / BRK: function 0
         of bank 5 (it also sets $6D, which runs the flames).
  $89FF  (file 0x00A0F) F3 -> F0: the loop now starts at $89F0, JSR $A48A: once per frame, just after the
         NMI. An NMI must not come while a bank other than 0 is in ($A5D0 would switch banks).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools', 'common'))
from asm6502 import assemble  # noqa: E402
from cabal_rom import load, put_code, replace, save  # noqa: E402

LEVELS, STAGES = 5, 4
X, Y, PALETTE = 92, 215, 1
TILE = 0x52  # first of 11 8x16 sprites (upper half only)

# The game's own font, as it is in video memory (two bit planes)
GLYPHS = {
    'S': '7ceee07c0eee7c000422200402220400', 'T': 'fe383838383838000208080808080800',
    'A': '7ceeeefeeeeeee000422220222222200', 'G': '7ceee0e0feee7e000422202022220200',
    'E': 'fee0e0fee0e0fe000200220200220200', '-': '00000000fe0000000000000002000000',
    '1': '3878383838387c000808080808080400', '2': '7ceeee1e7cf0fe000422220204100200',
    '3': '7cee0e3c0eee7c000422020402220400', '4': 'dcdcdcdcdcfe1c004444444444020400',
    '5': 'fee0e0fc0e0efc000220200402020400'}
ORDER = 'STAGE-12345'
TEXT = 'STAGE 1-1'

CODE = """
    .db <TITLE, >TITLE          ; function 0
    .db <LETTERS, >LETTERS      ; function 1

TITLE:
    LDA #$FF
    STA $6D
    LDA $37
    LSR A
    BCS RIGHT
    LSR A
    BCC DRAW
    DEC $D3                     ; Left
    BNE CHANGED
    LDA #STAGES
    STA $D3
    DEC $D2
    BNE CHANGED
    LDA #LEVELS
    STA $D2
    BNE CHANGED
RIGHT:
    LDA $D3
    INC $D3
    CMP #STAGES
    BCC CHANGED
    LDA #1
    STA $D3
    LDA $D2
    INC $D2
    CMP #LEVELS
    BCC CHANGED
    LDA #1
    STA $D2
CHANGED:
    LDA #$FF                    ; keep the title up
    STA $4A
DRAW:
    LDX #31
COPY:
    LDA SPRITES,X
    STA $02C0,X
    DEX
    BPL COPY
    LDA $D2
    JSR DIGIT
    STA $02D5
    LDA $D3
    JSR DIGIT
    STA $02DD
    RTS

DIGIT:                          ; 1-5 -> sprite tile
    ASL A
    CLC
    ADC #DIGIT0
    RTS

LETTERS:
    LDX #4
    LDY #1
    JSR $FFA2
    LDA $2002
    LDA #TILE_HI
    STA $2006
    LDA #TILE_LO
    STA $2006
    LDX #0
UPLOAD:
    LDA FONT,X
    STA $2007
    INX
    TXA
    AND #$0F
    BNE UPLOAD
    LDY #16                     ; lower half of the 8x16 sprite
UPLOAD0:
    STA $2007
    DEY
    BNE UPLOAD0
    CPX #FONT_LEN
    BNE UPLOAD
    RTS
"""


def patch(rom):
    def tile(ch):
        return TILE + 2 * ORDER.index(ch) | 1  # bit 0: pattern table $1000

    sprites = [v for i, ch in enumerate(TEXT) if ch != ' ' for v in (Y, tile(ch), PALETTE, X + 8 * i)]
    font = bytes.fromhex(''.join(GLYPHS[ch] for ch in ORDER))
    vram = 0x1000 + TILE * 16
    code, _ = assemble(
        CODE + 'SPRITES:\n .db ' + ', '.join(map(str, sprites)) + '\nFONT:\n .db ' + ', '.join(map(str, font)) + '\n',
        0x8000, {'STAGES': STAGES, 'LEVELS': LEVELS, 'DIGIT0': tile('1') - 2,
                 'TILE_HI': vram >> 8, 'TILE_LO': vram & 0xFF, 'FONT_LEN': len(font)})
    put_code(rom, 5, code)
    replace(rom, 0, 0xA32E, 'A0 01 A2 04 00', 'A0 05 A2 01 00')
    replace(rom, 0, 0x89F0, '20 8A A4 A9 FF 85 6D 20 32 8A F0 04 A5 4A D0 F3',
            '20 8A A4 AA A0 05 00 20 32 8A F0 04 A5 4A D0 F0')


if __name__ == '__main__':
    rom = load(sys.argv[1])
    patch(rom)
    save(sys.argv[2] if len(sys.argv) > 2 else os.path.join(
        os.path.dirname(sys.argv[1]) or '.', 'Cabal (Stage Select).nes'), rom)
