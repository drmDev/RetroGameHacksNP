"""Build the 'Better Aiming' hack of Cabal (USA).nes.

Usage: python make_cabal_aim.py "<Cabal (USA).nes>" [output.nes]

The crosshair moves at a fixed speed from the first frame a direction is held and stops on the
frame it is released, for both players. Speeds (pixels per frame) are the constants below.

ROM: iNES, mapper 7 (AxROM), 128 KiB PRG in four 32 KiB banks switched whole at $8000, CHR RAM.
File offset of CPU address a in bank b = 0x10 + b * 0x8000 + (a - 0x8000). The players' code is
in bank 2. CRC32 of the original file: 4D5F2EB0.

RAM (X = player, 0/1): crosshair X $74,X (clamped to $10-$F8), Y $76,X ($20-$A8); crosshair
velocity X $81,X and Y $83,X (signed, 1/8 pixel per frame); speed limits $88,X (right/down) and
$8A,X (left/up); held buttons $2F,X (A B Select Start Up Down Left Right, bit 7 to 0); player X
$97,X; status $D4,X ($F2 = not playing).

What the original does (bank 2), once per frame and player:
  $9666  JSR $96C2 (update the velocity), then position += velocity >> 3, no fraction kept,
         with the clamps. The clamps catch steps of up to 7 pixels.
  $96C2  limits $18/$EC, or $28/$D9 with B held; $96D8-$971B repacks the buttons into $3B,X
         (left in Y; bit 7 = B, bit 0 = right, bit 1 = left).
  $971D  velocity X: Right +1 a frame (+4 with B), Left -2 (-4 with B), released: 8 a frame
         back to 0. So Right needs 8 frames to move the first pixel and 24 to reach 3
         pixels/frame, and turning round first has to use up the old speed.
  $9767  velocity Y: +2/-2 a frame (table $97A2), released: 6 a frame back to 0. Ends $97A1 RTS.

Patches:
  $971D  (file 0x1172D, 137 bytes: the code above and its table, used by nothing else) ->
         AIM: velocity = the fixed speed for the held direction, or 0, in half pixels.
  $9666  (file 0x11676, 86 bytes) -> the same move with those units and clamps that hold at any
         speed (the original's miss steps over 7 pixels: X would wrap round). Same edges.

Notes:
A faster crosshair also makes the AI partner (make_cabal_partner.py) stronger: retune it after a speed change.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools', 'common'))
from asm6502 import assemble  # noqa: E402
from cabal_rom import load, replace, save  # noqa: E402

# Pixels per frame, in steps of 0.5. The original's top speeds were 3, and 5 with B.
SPEED_X, SPEED_X_RUN = 6, 9
SPEED_Y, SPEED_Y_RUN = 4.5, 7.5

BANK, MOVE, AIM = 2, 0x9666, 0x971D
ORIGINAL = bytes.fromhex(
    '98 4A B0 1A 4A B0 2D B5 81 10 07 18 69 08 90 09 B0 05 38 E9 08 B0 02 A9 00 95 81 4C 67 97'
    '98 10 04 A9 04 D0 02 A9 01 18 75 81 30 1C D5 88 90 18 B5 88 D0 14'
    '98 10 04 A9 FC D0 02 A9 FE 18 75 81 10 06 D5 8A B0 02 B5 8A 95 81'
    'B5 2F 29 0F 4A 4A A8 B9 A2 97 D0 16 B5 83 F0 2A 10 07 18 69 06 90 21 B0 05 38 E9 06 B0 1A'
    'A9 00 F0 16 18 75 83 30 0B F0 0F D5 88 30 0B B5 88 4C 9F 97 D5 8A 10 02 B5 8A 95 83 60'
    '00 02 FE 00')

MOVE_ORIGINAL = bytes.fromhex(
    '20 C2 96 B5 81 30 12 4A 4A 4A 18 75 74 A8 29 F8 C9 F8 D0 14 A0 F8 4C 8E 96'
    '4A 4A 4A 09 E0 18 75 74 A8 29 F0 D0 02 A0 10 98 95 74'
    'B5 83 30 12 4A 4A 4A 18 75 76 A8 29 F8 C9 A8 D0 16 A0 A8 4C B8 96'
    '4A 4A 4A 09 E0 18 75 76 A8 29 F8 C9 18 D0 02 A0 20 98 95 76 60')


def move_axis(velocity, position, low, high):
    """position += velocity / 2 (odd halves: rounded up every other frame), kept in low..high"""
    return f"""
    LDA $4A             ; counts down once a frame
    LSR A
    LDA {velocity},X
    ADC #0
    CMP #$80
    ROR A
    BMI LESS{velocity[1:]}
    CLC
    ADC {position},X
    BCS HIGH{velocity[1:]}
    CMP #{high}
    BCC STORE{velocity[1:]}
HIGH{velocity[1:]}:
    LDA #{high}
    BNE STORE{velocity[1:]}
LESS{velocity[1:]}:
    CLC
    ADC {position},X
    BCC LOW{velocity[1:]}
    CMP #{low}
    BCS STORE{velocity[1:]}
LOW{velocity[1:]}:
    LDA #{low}
STORE{velocity[1:]}:
    STA {position},X
"""


MOVE_CODE = ' JSR $96C2\n' + move_axis('$81', '$74', 0x10, 0xF8) + move_axis('$83', '$76', 0x20, 0xA8) + ' RTS\n'

CODE = """
    LDY #0
    LDA $2F,X
    AND #$40            ; B
    BEQ AIM_X
    INY
AIM_X:
    LDA $2F,X
    LSR A
    BCS RIGHT           ; Right wins over Left, as before
    LSR A
    BCS LEFT
    LDA #0
    BEQ SET_X
RIGHT:
    LDA PLUS_X,Y
    BNE SET_X
LEFT:
    LDA MINUS_X,Y
SET_X:
    STA $81,X
    LDA $2F,X
    AND #$0C
    BEQ SET_Y
    CMP #$04
    BEQ DOWN
    CMP #$08
    BEQ UP
    LDA #0              ; Up+Down: no movement, as before
    BEQ SET_Y
DOWN:
    LDA PLUS_Y,Y
    BNE SET_Y
UP:
    LDA MINUS_Y,Y
SET_Y:
    STA $83,X
    RTS
"""


def patch(rom):
    tables = ''
    for axis, speeds in (('X', (SPEED_X, SPEED_X_RUN)), ('Y', (SPEED_Y, SPEED_Y_RUN))):
        slow, fast = (int(s * 2) for s in speeds)
        assert 0 < slow < 64 and 0 < fast < 64
        tables += f'PLUS_{axis}:\n .db {slow}, {fast}\nMINUS_{axis}:\n .db {256 - slow}, {256 - fast}\n'
    for addr, old, source in ((MOVE, MOVE_ORIGINAL, MOVE_CODE), (AIM, ORIGINAL, CODE + tables)):
        code, _ = assemble(source, addr, {})
        assert len(code) <= len(old)
        replace(rom, BANK, addr, old.hex(), (code + b'\xEA' * (len(old) - len(code))).hex())


if __name__ == '__main__':
    rom = load(sys.argv[1])
    patch(rom)
    save(sys.argv[2] if len(sys.argv) > 2 else os.path.join(
        os.path.dirname(sys.argv[1]) or '.', 'Cabal (Better Aiming).nes'), rom)
