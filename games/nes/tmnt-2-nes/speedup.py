"""Speed-ups of the original game's code (imported by make_tmnt2_coop.py): same output, fewer cycles.

The game slows down when its frame (all of it runs in the NMI) needs more than 29780 cycles; busy screens took 30000-37000.
- $CF5F-$D043 (fixed bank): the sprite builder's loop, 26-39% of a busy frame. It asked for every 8x16 piece which object it
  belongs to, whether it is flipped, on which page it is and how its tiles and palette change; now that is settled once per
  object, and one add and compare does the clipping. Objects with nothing special
  (most) take a shorter loop, $FF82. About 150 -> 92 cycles a piece.
- $D0A4 (fixed bank): the depth sort made every pass over the whole list although each pass settles its last entry:
  DEC $14 -> DEC $13, the counter that is also the end of the pass.
Proof: tools/tmnt2/perf (RAM snapshots from BizHawk; both versions run in py65 and must give the same sprite list and RAM).
"""
DRAW_ORG, DRAW_END = 0xCF5F, 0xD044
FLIP_ORG, FLIP_END = 0xCF08, 0xCF15
FAST_ORG, FAST_END = 0xFF82, 0xFFC8      # free space
PAL_ORG, PAL_END = 0xFFC8, 0xFFF0        # free space
# $01/$02 = object's Y/X, $03 pieces, $04 index in $0200, $06 page, $07 flips, $08 -> pieces (Y, tile, attributes, X), $0C palette;
# $0B object, $0E/$12/$13 kind of object. New: $14 tile offset ($15: also for tiles from $80), $16 X base, $17 palette kept,
# $0D/$0E clipping
DRAW = """
         STA $09
         LDY #0
         LDA ($08),Y
         BNE d_1
         RTS
d_1:     ASL A
         ASL A
         STA $03             ; end of the list
         LDA #0
         STA $14
         STA $15
         CMP $0C
         ROR A
         STA $17             ; bit 7: no palette of its own
         LDA #$40
         LDY $4C
         BMI d_clip
         LDY $12
         BNE d_14
         LDY $13
         BEQ d_2
         LDY $42
         CPY #7
         BEQ d_clip
         BNE d_15
d_2:     LDY $0E
         BEQ d_clip
         LDY $0B
         CPY #$0A
         BCC d_clip
         CPY #$0D
         BCS d_clip
d_15:    STA $15
d_14:    STA $14
d_clip:  LDX #0              ; shown when X + $0D >= $0E
         TAY
         LDA $06
         BEQ d_3
         LDY #$C0
         LSR A
         BCS d_5
         LDX #$C3
         BCC d_5
d_3:     LDA $02
         BMI d_5
         LDX #$43
d_5:     STX $0D
         STY $0E
         LDA $02
         BIT $07
         BVC d_6
         SEC
         SBC #7
d_6:     STA $16
         LDX $04
         LDY #0
         LDA $07             ; nothing special (most objects): the short loop
         BMI d_loop
         LDA $14
         BNE d_loop
         LDA $17
         BMI d_plain
d_loop:  INY
         LDA ($08),Y
         BIT $07
         BPL d_y
         JMP FLIP
d_y:     CLC
         ADC $01
         STA $0200,X
         INY
         LDA $14
         BEQ d_p
         LDA ($08),Y
         BPL d_8
         BIT $15
         BVC d_t
d_8:     CLC
         ADC #$40
         .db $2C             ; BIT $08B1: skips the next instruction
d_p:     LDA ($08),Y
d_t:     STA $0201,X
         INY
         LDA ($08),Y
         EOR $07
         BIT $17
         BMI d_a
         JMP PAL
d_a:     STA $0202,X
         INY
         LDA ($08),Y
         BIT $07
         BVC d_7
         EOR #$FF
d_7:     CLC
         ADC $16
         STA $0203,X
         CLC
         ADC $0D
         CMP $0E
         BCC d_hide
d_next:  INX
         INX
         INX
         INX
         BEQ d_full
         CPY $03
         BNE d_loop
         STX $04
         RTS
d_plain: JMP FAST
d_full:  INC $0F
         RTS
d_hide:  LDA #$F4
         STA $0200,X
         LDA #0
         STA $0201,X
         STA $0202,X
         STA $0203,X
         BEQ d_next
"""
FLIP = """
         EOR #$FF
         SEC
         SBC #$0F
         JMP d_y
"""

PAL = """
         STA $00
         LDA $12
         ORA $13
         BEQ d_9
         LDA ($08),Y
         AND #3
         EOR #2
         BEQ d_b
d_9:     LDA $00
         AND #$FC
         ORA $0C
         JMP d_a
d_b:     LDA $00
         JMP d_a
"""
FAST = """
         CLC
f_loop:  INY                 ; carry clear: from CPY
         LDA ($08),Y
         ADC $01
         STA $0200,X
         INY
         LDA ($08),Y
         STA $0201,X
         INY
         LDA ($08),Y
         EOR $07
         STA $0202,X
         INY
         LDA ($08),Y
         BIT $07
         BVC f_1
         EOR #$FF
f_1:     CLC
         ADC $16
         STA $0203,X
         CLC
         ADC $0D
         CMP $0E
         BCC f_hide
         INX
         INX
         INX
         INX
         BEQ f_full
         CPY $03
         BNE f_loop
         STX $04
         RTS
f_full:  JMP d_full
f_hide:  JMP d_hide          ; (goes on in the long loop, which does the same)
"""


def apply(rom, assemble):
    """rom: bytearray with header; patches the fixed bank (file offset 16 + $3C000)."""
    def put(addr, code, end):
        if addr + len(code) > end:
            raise SystemExit('speedup: %d bytes too long at $%04X' % (addr + len(code) - end, addr))
        o = 16 + 0x3C000 + addr - 0xC000
        rom[o:o + len(code)] = code
    code, labels = assemble(DRAW, DRAW_ORG, dict(FLIP=FLIP_ORG, PAL=PAL_ORG, FAST=FAST_ORG))
    put(DRAW_ORG, code, DRAW_END)
    put(FLIP_ORG, assemble(FLIP, FLIP_ORG, labels)[0], FLIP_END)
    o = 16 + 0x3C000 + FAST_ORG - 0xC000
    if set(rom[o:o + PAL_END - FAST_ORG]) != {0xFF}:
        raise SystemExit('speedup: $%04X is not free' % FAST_ORG)
    put(FAST_ORG, assemble(FAST, FAST_ORG, labels)[0], FAST_END)
    put(PAL_ORG, assemble(PAL, PAL_ORG, labels)[0], PAL_END)
    o = 16 + 0x3C000 + 0x10A4
    if bytes(rom[o:o + 2]) != b'\xC6\x14':
        raise SystemExit('speedup: unexpected bytes at $D0A4')
    rom[o + 1] = 0x13
