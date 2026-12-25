"""Build the 'Controller' hack of Hogan's Alley (World).nes: aim and shoot with a joypad.

Usage: python make_hogans_pad.py "<Hogan's Alley (World).nes>" [output.nes]

ROM: iNES, mapper 0 (NROM-128), 16 KiB PRG mirrored at $8000/$C000, 8 KiB CHR.
File offset of CPU address a = 0x10 + (a - 0xC000); CHR tile t (sprite table) = 0x4010 + 16*t.

How the original reads the Zapper (port 2, $4017: bit 4 = trigger, bit 3 = 0 when light is seen):
  $CF3E  trigger: LDA $4017 / AND #$10, debounced into $95-$98; called once per frame by every
         mode before the shot routine $CF6C.
  $CF6C  shot: clears the OAM buffer ($0200), blanks the screen, then for each live target slot
         ($0300/$0320/$0340, state $0301 == 5) draws white boxes (tile $EC, attr 0) over it with
         $D087 and polls the light sensor for one frame:
  $CFC7  first poll, with the display still off: light here means the gun points at a lamp
         (cheat) and the shot misses.
  $D017  next polls, sprites only. The display lags the buffer by a frame: while a slot's
         boxes are on screen, $D087 has already put the *next* slot's boxes in the buffer, and
         a light reading credits the slot on screen ($D039: $90 = 0/1/2 -> slot $20/$40/$00;
         tested middle, left, right). On the title screen ($24 != 0) the routine sets $90 = 3 and polls the background
         instead; light there starts the game, like pressing Start.
Joypad 1 is already read every NMI ($C282): the latest raw byte goes to $0436 (A B Sel St U D L R
from bit 7 down), the 5-frame-debounced copy to $16.

Patches (PRG):
  $CF3E  AD 17 40        -> 20 lo hi    JSR TRIGGER: A on pad 1 pulls the trigger (and marks the
                                        shot as a pad shot); a Zapper trigger still works and marks
                                        it as a Zapper shot.
  $CFC7  AD 17 40        -> 20 lo hi    JSR LIGHT_BLANK: pad shot -> no light (never a cheat).
  $D017  AD 17 40        -> 20 lo hi    JSR LIGHT_BOX: pad shot -> light when the crosshair point
                                        lies inside a box of the slot $90 credits, walked from the
                                        same shape table ($E380) $D087 draws from (or always, for
                                        the title screen's background poll).
  $C812  EA EA EA        -> 20 lo hi    JSR XHAIR0 } spare NOPs at the end of each mode's
  $D8B6  EA EA EA        -> 20 lo hi    JSR XHAIR0 } per-frame update, right after its sprites
  $D368  EA EA EA        -> 20 lo hi    JSR XHAIR4 } are built ($94 = next free OAM slot).
         The crosshair moves with the D-pad (4 px/frame, 8 with B held) and is a 16x16 reticle
         of 4 sprites drawn in the first 4 slots the mode builds (from slot 0, or slot 1 in the
         mode ($3F = 1) that keeps slot 0 for itself, see $C3F8), so the 8-sprites-per-line
         limit never hides it; the sprites that were there move to the first free slots. It is
         not drawn during the shot flash, nor after a Zapper shot until the D-pad or A is used.
  $F400  FF... (unused)  -> the routines above.
Zapper shots behave exactly as before: the light hooks read $4017 unless the last trigger
pull came from the pad.

Patches (CHR):
  tile $CF (sprite table, unused, all zero) -> one quarter of the reticle. Sprite palette 0 is xx 30 10 00 in
         every play-field palette set ($E695...): colour 1 white, colour 3 dark grey.

RAM (page $07 is never touched by the game): $07F0 crosshair X, $07F1 Y, $07F2 pad flag (pad is
the aiming device: last trigger came from A, or D-pad/A used since), $07F3 scratch (speed, copy
count), $07F4-$07F6 scratch for LIGHT_BOX, $07FF init marker ($A5).

Notes:
research/ holds Bayou Billy and Operation Wolf, games that support both inputs.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools', 'common'))
from asm6502 import assemble  # noqa: E402

PRG_SIZE = 0x4000
CHR_BASE = 0x10 + PRG_SIZE
CODE_ORG = 0xF400
CODE_END = 0xF700  # $F3A3-$F6FF is $FF filler; data resumes at $F700

XHAIR_TILE = 0xCF
XHAIR = [  # top-left quarter of a 16x16 reticle, drawn 4 times with H/V flips; white (1)
    "....3333",  # ring and centre inside dark grey (3) edges. Aim point: the reticle centre.
    "..331111",
    ".3113333",
    ".313....",
    "313.....",
    "313.....",
    "313...33",
    "313...31",
]

SYMBOLS = {
    'PAD': 0x0436, 'J2': 0x4017, 'OAM': 0x0200, 'NEXT': 0x94, 'CHKMODE': 0x90,
    'CX': 0x07F0, 'CY': 0x07F1, 'PADSHOT': 0x07F2, 'SPD': 0x07F3, 'BY': 0x07F4, 'BX': 0x07F5,
    'TMP': 0x07F6, 'MAGIC': 0x07FF, 'SHAPES': 0xE380,
    'TILE': XHAIR_TILE, 'XMIN': 8, 'XMAX': 248, 'YMIN': 16, 'YMAX': 216,
}

CODE = """
; ---- trigger: return A with bit 4 set while the trigger is pulled
TRIGGER:
    LDA PAD
    BPL zapper          ; bit 7 = A button
    LDA #$10
    STA PADSHOT
    RTS
zapper:
    LDA J2
    AND #$10
    BEQ trig_out
    LDA #$00
    STA PADSHOT
    LDA #$10
trig_out:
    RTS

; ---- first poll (display off): bit 3 clear would mean light seen
LIGHT_BLANK:
    LDA PADSHOT
    BEQ real_light
    LDA #$08            ; no light
    RTS
real_light:
    LDA J2
    RTS

; ---- target poll. The buffer already holds the boxes of the *next* slot to test; the screen
; shows the boxes of the slot that a light reading here credits ($D039: $90 = 0/1/2 -> slot
; $20/$40/$00). Walk that slot's box list the way $D087 draws it: (dy, dx) pairs ending in $AA,
; box rows dy+$0306 .. +7, columns dx+$0307 .. +7.
LIGHT_BOX:
    LDA PADSHOT
    BEQ real_light
    LDY CHKMODE
    CPY #$03            ; title screen: background poll, any shot counts
    BEQ lit
    LDA SLOTS,Y
    TAY
    LDA $0306,Y
    STA BY
    LDA $0307,Y
    STA BX
    LDA $0308,Y
    ASL A
    TAY
    LDA $10             ; borrow $D087's pointer, restored on exit
    PHA
    LDA $11
    PHA
    LDA SHAPES,Y
    STA $10
    LDA SHAPES+1,Y
    STA $11
    LDX #$08            ; result: no light
    LDY #$00
box_loop:
    LDA ($10),Y
    CMP #$AA
    BEQ box_done
    CLC
    ADC BY
    STA TMP
    LDA CY
    SEC
    SBC TMP
    INY
    CMP #$08
    BCS box_next
    LDA ($10),Y
    CLC
    ADC BX
    STA TMP
    LDA CX
    SEC
    SBC TMP
    CMP #$08
    BCC box_hit
box_next:
    INY
    BNE box_loop
box_hit:
    LDX #$00            ; light
box_done:
    PLA
    STA $11
    PLA
    STA $10
    TXA
    RTS
lit:
    LDA #$00
    RTS
SLOTS:
    .db $20, $40, $00

; ---- per-frame crosshair update; Y = OAM offset of the slot to draw it in
XHAIR0:
    LDY #$00
    BEQ xhair
XHAIR4:
    LDY #$04
xhair:
    LDA MAGIC
    CMP #$A5
    BEQ move
    LDA #$A5
    STA MAGIC
    LDA #$80
    STA CX
    LDA #$78
    STA CY
    STA PADSHOT         ; nonzero: the pad is the aiming device, show the reticle
move:
    LDA PAD
    AND #$8F            ; A or D-pad: switch to the pad
    BEQ no_pad
    STA PADSHOT
no_pad:
    LDA #$04
    STA SPD
    BIT PAD             ; V = bit 6 = B button
    BVC slow
    ASL SPD
slow:
    LDA PAD
    LSR A               ; Right
    BCC no_right
    PHA
    LDA CX
    CLC
    ADC SPD
    BCS clamp_right     ; past 255
    CMP #XMAX+1
    BCC set_right
clamp_right:
    LDA #XMAX
set_right:
    STA CX
    PLA
no_right:
    LSR A               ; Left
    BCC no_left
    PHA
    LDA CX
    SEC
    SBC SPD
    BCC clamp_left
    CMP #XMIN
    BCS set_left
clamp_left:
    LDA #XMIN
set_left:
    STA CX
    PLA
no_left:
    LSR A               ; Down
    BCC no_down
    PHA
    LDA CY
    CLC
    ADC SPD
    BCS clamp_down
    CMP #YMAX+1
    BCC set_down
clamp_down:
    LDA #YMAX
set_down:
    STA CY
    PLA
no_down:
    LSR A               ; Up
    BCC draw
    LDA CY
    SEC
    SBC SPD
    BCC clamp_up
    CMP #YMIN
    BCS set_up
clamp_up:
    LDA #YMIN
set_up:
    STA CY
draw:
    LDA PADSHOT         ; last used the Zapper: no reticle
    BNE show
    RTS
show:
    TYA
    PHA
    LDX NEXT            ; move the 4 sprites in our slots to the first free slots
    LDA #$10
    STA SPD
copy:
    CPX #$00            ; (no room left: overwrite them)
    BEQ put
    LDA OAM,Y
    STA OAM,X
    INX
    INY
    DEC SPD
    BNE copy
put:
    PLA
    TAY
    LDX #$00
quarter:
    LDA CY
    CLC
    ADC QDY,X
    STA OAM,Y
    LDA #TILE
    STA OAM+1,Y
    LDA QATTR,X         ; palette 0, in front of the background, flipped per quarter
    STA OAM+2,Y
    LDA CX
    CLC
    ADC QDX,X
    STA OAM+3,Y
    INY
    INY
    INY
    INY
    INX
    CPX #$04
    BNE quarter
    RTS
QDY:                    ; sprite Y is one line above its first row
    .db $F7, $F7, $FF, $FF
QDX:
    .db $F8, $00, $F8, $00
QATTR:
    .db $00, $40, $80, $C0
"""


def prg_off(addr):
    return 0x10 + (addr - 0xC000)


def tile_bytes(rows):
    def plane(bit):
        return bytes(sum(1 << (7 - x) for x, c in enumerate(r) if c != '.' and int(c) & bit)
                     for r in rows)
    return plane(1) + plane(2)


def main():
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(
        os.path.dirname(src) or '.', "Hogan's Alley (Controller).nes")
    rom = bytearray(open(src, 'rb').read())
    if len(rom) != 0x10 + 0x4000 + 0x2000 or rom[:4] != b'NES\x1a' or rom[4:6] != b'\x01\x01':
        sys.exit("Expected the 24,592-byte Hogan's Alley (World) iNES ROM.")

    code, sym = assemble(CODE, CODE_ORG, SYMBOLS)
    if CODE_ORG + len(code) > CODE_END:
        sys.exit(f'code too big: {len(code)} bytes')

    def jsr(name):
        return bytes([0x20, sym[name] & 0xFF, sym[name] >> 8])

    patches = [
        # (cpu addr, original, new)
        (0xCF3E, bytes.fromhex('AD1740'), jsr('TRIGGER')),
        (0xCFC7, bytes.fromhex('AD1740'), jsr('LIGHT_BLANK')),
        (0xD017, bytes.fromhex('AD1740'), jsr('LIGHT_BOX')),
        (0xC812, bytes.fromhex('EAEAEA'), jsr('XHAIR0')),
        (0xD8B6, bytes.fromhex('EAEAEA'), jsr('XHAIR0')),
        (0xD368, bytes.fromhex('EAEAEA'), jsr('XHAIR4')),
        (CODE_ORG, b'\xFF' * len(code), code),
    ]
    for addr, old, new in patches:
        o = prg_off(addr)
        if rom[o:o + len(old)] != old:
            sys.exit(f'${addr:04X}: expected {old.hex(" ")}, found {rom[o:o + len(old)].hex(" ")}'
                     ' (wrong ROM revision?)')
        rom[o:o + len(new)] = new

    t = CHR_BASE + 16 * XHAIR_TILE
    if any(rom[t:t + 16]):
        sys.exit(f'CHR tile ${XHAIR_TILE:02X} is not empty (wrong ROM revision?)')
    rom[t:t + 16] = tile_bytes(XHAIR)

    open(dst, 'wb').write(rom)
    print(f'{dst}: code {len(code)} bytes at ${CODE_ORG:04X}-${CODE_ORG + len(code) - 1:04X}')


if __name__ == '__main__':
    main()
