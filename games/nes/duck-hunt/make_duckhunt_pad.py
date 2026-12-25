"""Build the 'Controller' hack of Duck Hunt (World).nes: aim and shoot with a joypad.

Usage: python make_duckhunt_pad.py "<Duck Hunt (World).nes>" [output.nes]

Same engine as Hogan's Alley (see ../hogans-alley/make_hogans_pad.py), different addresses.
ROM: iNES, mapper 0 (NROM-128), 16 KiB PRG mirrored at $8000/$C000, 8 KiB CHR.
File offset of CPU address a = 0x10 + (a - 0xC000).

How the original reads the Zapper (port 2, $4017: bit 4 = trigger, bit 3 = 0 when light is seen):
  $D131  trigger: LDA $4017 / AND #$10, debounced into $B5-$B8; called once per frame before
         the shot routine $D160 (title $C15D, Games A/B $C86E, Game C $D5D2).
  $D160  shot: clears the OAM buffer, blanks the screen and, for each shootable slot ($0300 and
         $0350, state $0301 == 3), draws white boxes over it with $D292/$C67C and polls:
  $D1D1  first poll, display still off: light means the gun points at a lamp; the shot misses.
  $D226  next polls, sprites only. As in Hogan's Alley the buffer is a slot ahead of the screen
         ($D211 already draws slot $50's boxes); a light reading credits the slot on screen,
         $B0 = 0 -> slot $00, 1 -> slot $50 ($D24C). On the title screen $B0 = 2 and light
         starts the game ($D22F).
  Boxes ($C67C): shape $030A,Y indexes the pointer table $EB30; (dy, dx) pairs ending in $AA;
         sprite Y = dy + $0302,Y (hidden when >= $A8, below the grass line), X = dx + $0303,Y,
         tile $56. A box covers lines Y+1 .. Y+8, columns X .. X+7.
Joypad 1 is read every NMI ($C284): latest raw byte at $0440 (A B Sel St U D L R from bit 7).
Sprites use pattern table $0000, and every one of its 256 tiles is used by the game (checked by
playing Games A, B and C with an emulated Zapper and logging OAM; only $FC/$FE, the 2000/3000
score pop-ups of round 11+, never showed). So the reticle reuses game tiles, no CHR change:
  tile $08 (an L-shaped bracket in colour 3) x4 with flips -> corner brackets of a 16x16 box;
  tile $F1 (a 3-pixel white-over-black dash) -> the centre mark.
Colour 3 of sprite palette 0 is black ($0F) in both play-field palettes ($E558, $E57C).

Patches (PRG):
  $D131  AD 17 40        -> 20 lo hi    JSR TRIGGER: A on pad 1 pulls the trigger (and makes the
                                        pad the aiming device); a Zapper trigger still works.
  $D1D1  AD 17 40        -> 20 lo hi    JSR LIGHT_BLANK: pad shot -> no light (never a cheat).
  $D226  AD 17 40        -> 20 lo hi    JSR LIGHT_BOX: pad shot -> light when the reticle centre
                                        lies inside a box of the slot $B0 credits (always, on
                                        the title screen).
  $C88C  EA EA EA        -> 20 lo hi    JSR XHAIR } spare NOPs at the end of the per-frame update
  $D5EA  EA EA EA        -> 20 lo hi    JSR XHAIR } of Games A/B and Game C, after the sprites.
         Moves the reticle with the D-pad (4 px/frame, 8 with B held) and draws it in OAM slots
         0-4, so the 8-sprites-per-line limit never hides it. The game splits OAM into fixed
         per-object regions ($36/$37, $D01B) that it redraws only when the object changes, and
         every slot is used at some point, so nothing can be moved for good: the hook saves
         slots 0-4, shows their visible sprites in currently hidden slots, draws the reticle,
         and NMI_RESTORE puts every byte back right after the DMA. Not drawn during the shot
         flash, nor after a Zapper shot until the D-pad or A is used.
  $C0A6  A0 01 84 22     -> 20 lo hi EA JSR NMI_RESTORE (ends with the replaced LDY #$01 / STY $22),
         at the end of the NMI, after the DMA and the VRAM updates.
  $EF80  FF... (unused)  -> the routines above.
Zapper shots behave exactly as before: the light hooks read $4017 unless the pad is in use.

RAM (page $07 is never touched by the game): $07C0 saved slots 0-4 (20 bytes), $07D4 saved
borrowed slots (20), $07E8 borrowed slot offsets (5), $07ED count, $07EE scratch, $07EF swap
pending, $07F0 reticle X, $07F1 Y, $07F2 pad flag, $07F3 speed, $07F4-$07F6 LIGHT_BOX scratch,
$07FF init marker ($A5).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools', 'common'))
from asm6502 import assemble  # noqa: E402

CODE_ORG = 0xEF80
CODE_END = 0xF300  # $EF5A-$F2FF is $FF filler

SYMBOLS = {
    'PAD': 0x0440, 'J2': 0x4017, 'OAM': 0x0200, 'CHKMODE': 0xB0,
    'CX': 0x07F0, 'CY': 0x07F1, 'PADSHOT': 0x07F2, 'SPD': 0x07F3, 'BY': 0x07F4, 'BX': 0x07F5,
    'TMP': 0x07F6, 'MAGIC': 0x07FF, 'SHAPES': 0xEB30,
    'SAVE0': 0x07C0, 'BSAV': 0x07D4, 'BIDX': 0x07E8, 'NB': 0x07ED, 'TSRC': 0x07EE,
    'SWAPPED': 0x07EF,
    'XMIN': 8, 'XMAX': 248, 'YMIN': 16, 'YMAX': 216,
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

; ---- target poll: walk the boxes of the slot on screen ($B0 = 0/1 -> slot $00/$50)
LIGHT_BOX:
    LDA PADSHOT
    BEQ real_light
    LDY CHKMODE
    CPY #$02            ; title screen: any shot counts
    BEQ lit
    LDA SLOTS,Y
    TAY
    LDA $0302,Y
    STA BY
    LDA $0303,Y
    STA BX
    LDA $030A,Y
    ASL A
    TAY
    LDA $10             ; borrow $C67C's pointer, restored on exit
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
    INY
    CMP #$A8            ; drawn hidden (below the grass): cannot be hit
    BCS box_next
    LDA CY
    CLC
    SBC TMP             ; box covers lines Y+1 .. Y+8: CY-Y-1 < 8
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
    .db $00, $50

; ---- per-frame reticle update
XHAIR:
    LDA MAGIC
    CMP #$A5
    BEQ move
    LDA #$A5
    STA MAGIC
    LDA #$80
    STA CX
    LDA #$64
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
    LDX #$13            ; keep the game's slots 0-4; NMI_RESTORE puts them back
save0:
    LDA OAM,X
    STA SAVE0,X
    DEX
    BPL save0
    LDA #$00
    STA NB
    LDX #$14            ; show their visible sprites in hidden slots meanwhile
    LDY #$00
reloc:
    LDA SAVE0,Y
    CMP #$EF
    BCS reloc_next      ; hidden: nothing to show
find:
    LDA OAM,X
    CMP #$EF
    BCS found
    INX
    INX
    INX
    INX
    BNE find
    BEQ put             ; no hidden slot left
found:
    STY TSRC
    LDY NB              ; remember the borrowed slot and its bytes
    TXA
    STA BIDX,Y
    TYA
    ASL A
    ASL A
    TAY
    LDA OAM,X
    STA BSAV,Y
    LDA OAM+1,X
    STA BSAV+1,Y
    LDA OAM+2,X
    STA BSAV+2,Y
    LDA OAM+3,X
    STA BSAV+3,Y
    INC NB
    LDY TSRC
    LDA SAVE0,Y
    STA OAM,X
    LDA SAVE0+1,Y
    STA OAM+1,X
    LDA SAVE0+2,Y
    STA OAM+2,X
    LDA SAVE0+3,Y
    STA OAM+3,X
    INX
    INX
    INX
    INX
    BEQ put
reloc_next:
    INY
    INY
    INY
    INY
    CPY #$14
    BNE reloc
put:
    LDY #$00
    LDX #$00
piece:
    LDA CY
    CLC
    ADC PDY,X
    STA OAM,Y
    LDA PTILE,X
    STA OAM+1,Y
    LDA PATTR,X
    STA OAM+2,Y
    LDA CX
    CLC
    ADC PDX,X
    STA OAM+3,Y
    INY
    INY
    INY
    INY
    INX
    CPX #$05
    BNE piece
    LDA #$01
    STA SWAPPED         ; last: an NMI in the middle of this restores nothing
    RTS

; ---- end of NMI (after OAM DMA and the VRAM updates): undo the swap, so the game's own
; sprite list is untouched outside the DMA. Replaces LDY #$01 / STY $22 at $C0A6.
NMI_RESTORE:
    LDA SWAPPED
    BEQ restored
    LDA #$00
    STA SWAPPED
    LDA NB
    BEQ slots0
borrowed:
    DEC NB
    LDY NB
    LDX BIDX,Y
    TYA
    ASL A
    ASL A
    TAY
    LDA BSAV,Y
    STA OAM,X
    LDA BSAV+1,Y
    STA OAM+1,X
    LDA BSAV+2,Y
    STA OAM+2,X
    LDA BSAV+3,Y
    STA OAM+3,X
    LDA NB
    BNE borrowed
slots0:
    LDX #$13
restore0:
    LDA SAVE0,X
    STA OAM,X
    DEX
    BPL restore0
restored:
    LDY #$01
    STY $22
    RTS
; centre dash (tile $F1: white row 3, cols 2-4) then the four brackets (tile $08: corner at
; its pixel 7,7; flipped so each corner points outwards). Sprite Y is one line above row 0.
PDY:
    .db $FC, $F7, $F7, $FF, $FF
PDX:
    .db $FD, $F8, $00, $F8, $00
PTILE:
    .db $F1, $08, $08, $08, $08
PATTR:
    .db $00, $C0, $80, $40, $00
"""


def prg_off(addr):
    return 0x10 + (addr - 0xC000)


def main():
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(
        os.path.dirname(src) or '.', 'Duck Hunt (Controller).nes')
    rom = bytearray(open(src, 'rb').read())
    if len(rom) != 0x10 + 0x4000 + 0x2000 or rom[:4] != b'NES\x1a' or rom[4:6] != b'\x01\x01':
        sys.exit('Expected the 24,592-byte Duck Hunt (World) iNES ROM.')

    code, sym = assemble(CODE, CODE_ORG, SYMBOLS)
    if CODE_ORG + len(code) > CODE_END:
        sys.exit(f'code too big: {len(code)} bytes')

    def jsr(name):
        return bytes([0x20, sym[name] & 0xFF, sym[name] >> 8])

    patches = [
        # (cpu addr, original, new)
        (0xD131, bytes.fromhex('AD1740'), jsr('TRIGGER')),
        (0xD1D1, bytes.fromhex('AD1740'), jsr('LIGHT_BLANK')),
        (0xD226, bytes.fromhex('AD1740'), jsr('LIGHT_BOX')),
        (0xC88C, bytes.fromhex('EAEAEA'), jsr('XHAIR')),
        (0xD5EA, bytes.fromhex('EAEAEA'), jsr('XHAIR')),
        (0xC0A6, bytes.fromhex('A0018422'), jsr('NMI_RESTORE') + b'\xEA'),
        (CODE_ORG, b'\xFF' * len(code), code),
    ]
    for addr, old, new in patches:
        o = prg_off(addr)
        if rom[o:o + len(old)] != old:
            sys.exit(f'${addr:04X}: expected {old.hex(" ")}, found {rom[o:o + len(old)].hex(" ")}'
                     ' (wrong ROM revision?)')
        rom[o:o + len(new)] = new

    open(dst, 'wb').write(rom)
    print(f'{dst}: code {len(code)} bytes at ${CODE_ORG:04X}-${CODE_ORG + len(code) - 1:04X}')


if __name__ == '__main__':
    main()
