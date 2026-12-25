"""Speed-ups of Jackal (USA) game code, applied by make_jackal_wingman.py.

Same results as the original code (OAM, RAM, registers), in fewer CPU cycles. Checked against
the original by running both on RAM snapshots of real play (tools/jackal/perf/check.py).
All game logic runs in the NMI: a frame whose logic doesn't finish before the next NMI is a
lag frame, and in the laggy stages most of those frames were only 0-3000 cycles over.

SPRITE BUILDER (bank 1 $8008, called by the NMI at $C2D7 every frame; ~6000 cycles a gameplay
frame). For each object slot $1F..0 with a sprite ($0500,X != 0, $0520,X bit 7 clear) it reads
the sprite list ($81F7/$8B5C table by $0500,X*2: count, then dy, tile, attr, dx per sprite)
and writes OAM entries from $04, stepping by $C4 (the start $23 moves by $44 a frame: flicker
rotation), 64 at most ($17). Then the score/lives sprites ($806C, gameplay only) and $8164
hides the unused entries (Y = $F4).
- The per-sprite loop ($8177) tested both flip bits ($10 bit 7: dy = -dy-16, bit 6: dx = -dx-8)
  for every sprite (~113 cycles). BUILD picks one of four copies of the loop per object (FLIP
  variants, generated below), keeps the carry known instead of CLC/JMP, counts sprites by
  comparing Y with the list end, and is inlined in the slot loop (no JSR per object); empty
  slots are skipped with X kept in a register. ~85 cycles per sprite.
- The hide loop ($8164) advanced X with TXA/CLC/ADC/TAX and counted $17 (23 cycles per unused
  entry, ~40 unused in a typical frame). BUILD now hides all 64 first (64 STAs, 260 cycles)
  and the build overwrites the used ones; FILL only hides the entry at X (it may hold a sprite
  whose X was off screen: Y, tile and attributes written) and leaves A/X/$17/flags as the
  original's last round.
Scratch and flags kept exactly as the original leaves them ($00-$05, $08-$09, $10, $17; on 64 sprites the
original returns from inside the loop with PLA/PLA: ABORT rebuilds $03 and A). X and Y at the
end are the original's too (the state handlers get them through $CA96).
$8008 -> JMP BUILD, $8164 -> JMP FILL; BUILD/FILL in bank 1's free $FF space ($BC1C-).

TERRAIN LOOKUP (fixed bank $E323-$E365, ~13 calls a frame from $E366, $E2DB, $E2E8): reads
the 2-bit terrain value of a point from the map at $0300/$0400. The column (x >> 5) took 5
LSRs and the 2-bit field was picked by a DEY/BMI chain and up to 6 LSRs. COL keeps every
output (A, X = $0F, Y = $FF or 0, C = 0, V and Z, $00-$02) and dispatches on the field
directly; the $E366 entry (which sets $17 = 0) skips the CLC/ADC $17. ~20 cycles a call.

DIVIDE BY 4 ($F411, from banks 6 and 7): Y = ((A + 1) & $1F) / 4 by a subtraction loop, up to
8 rounds. Now shifts, with the same A ($FC | remainder), C = 0, V = 0, N/Z. ~45 cycles a call.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools', 'common'))
from asm6502 import assemble  # noqa: E402

B1_ORG, B1_END = 0xBC20, 0xC000      # bank 1 free: $FF from $BC1C
FIXED_ORG, FIXED_END = 0xFF90, 0xFFFA  # fixed bank: after the Wingman code (its FIXED_END)


def flip_loop(p, vflip, hflip):
    """One copy of the per-sprite loop. Enters with C = 0, X = OAM index, Y = 1."""
    vf = """
    EOR #$FF                ; -dy - 16, as the original computes it
    SEC
    SBC #$0F""" if vflip else ''
    hf = """
    EOR #$FF                ; -dx - 8
    SEC
    SBC #$07""" if hflip else ''
    return f"""
{p}loop:
    LDA ($08),Y             ; dy{vf}
    BMI {p}yneg
    {'CLC' if vflip else ''}
    ADC $01                 ; 0 <= y + dy < 256?
    BCS {p}skipy
{p}yok:
    STA $0200,X
    INY
    LDA ($08),Y             ; tile
    STA $0201,X
    INY
    LDA ($08),Y             ; attributes
    EOR $10
    ORA $00
    STA $0202,X
    INY
    LDA ($08),Y             ; dx{hf}
    BMI {p}xneg
    {'CLC' if hflip else ''}
    ADC $02
    BCS {p}skipx
    STA $0203,X
    DEC $17
    BEQ {p}abort
    TXA
    ADC #$C4                ; C = 0
    TAX
{p}skipx:
    INY
    CPY $03                 ; Y < end: C = 0 for the next round
    BNE {p}loop
    JMP OBJ_END
{p}abort:
    JMP ABORT
{p}xneg:
    CLC
    ADC $02
    BCC {p}skipx
    STA $0203,X
    DEC $17
    BEQ {p}abort
    TXA
    ADC #$C3                ; C = 1: + $C4
    TAX
    JMP {p}skipx
{p}yneg:
    CLC
    ADC $01
    BCC {p}skipy
    CLC
    BCC {p}yok
{p}skipy:
    INY
    INY
    INY
    JMP {p}skipx
"""


BANK1 = """
BUILD:
    LDA #$F4                ; hide all 64 entries (Y = $F4); the build overwrites the used ones
HIDE_ALL
    LDA #$40
    STA $17                 ; OAM entries left
    LDA #$1F
    STA $05
    LDA $23
    CLC
    ADC #$44
    STA $23                 ; first entry, moves every frame
    STA $04
    LDX #$1F
sl_top:
    LDA $0500,X
    BNE sl_act
sl_next:
    DEX
    BPL sl_top
    STX $05                 ; $FF, as DEC $05 leaves it
    JMP $805B               ; score/lives sprites (gameplay), then FILL
sl_act:
    LDA $0520,X
    BMI sl_next
    STX $05
    LDA $6A,X
    STA $10                 ; flips (bits 7, 6) and attribute EOR
    LDA $0540,X
    STA $00                 ; attribute OR
    LDA $0560,X
    STA $01                 ; Y
    LDA $05A0,X
    STA $02                 ; X
    LDA $0500,X
    ASL A
    TAY
    BCC sl_lo
    LDA $8B5C,Y
    STA $08
    LDA $8B5D,Y
    JMP sl_ptr
sl_lo:
    LDA $81F7,Y
    STA $08
    LDA $81F8,Y
sl_ptr:
    STA $09
    LDY #$00
    LDA ($08),Y             ; sprite count (< 64 in every list)
    BEQ sl_next
    ASL A
    ASL A
    ORA #$01
    STA $03                 ; end of the list: 4 * count + 1 (C = 0)
    INY
    LDX $04
    BIT $10
    BMI sl_v
    BVS sl_h
    JMP F0loop
sl_h:
    JMP F1loop
sl_v:
    BVS sl_vh
    JMP F2loop
sl_vh:
    JMP F3loop

OBJ_END:
    STX $04
    LDA #$00
    STA $03                 ; the original counted $03 down to 0
    LDX $05
    JMP sl_next

ABORT:                      ; 64 entries written: the original's PLA/PLA/RTS from $81E7
    PHP                     ; C and V of the last ADC
    TYA                     ; $03 = sprites left including this one = (end - Y + 3) / 4
    EOR #$FF
    CLC
    ADC $03
    CLC
    ADC #$04
    LSR A
    LSR A
    STA $03
    PLP
    LDA #$80                ; the second PLA's byte (return address $8056 high)
    RTS

FILL:                       ; $8164: X = next entry, the rest of the cycle up to $23 is unused
    LDA #$F4                ; BUILD hid them all first; this one may hold a sprite whose X
    STA $0200,X             ; was off screen (Y, tile, attributes written)
    LDA #$01
    STA $17
    LDA $23                 ; the original's last step: A = X = $23 by ADC #$C4 (C, V)
    SEC
    SBC #$C4
    CLC
    ADC #$C4
    TAX
    DEC $17                 ; $17 = 0 (N, Z)
    RTS
""".replace('HIDE_ALL', '\n'.join('    STA $%04X' % (0x200 + 4 * i) for i in range(64))) + ''.join(flip_loop(f'F{i}', i & 2, i & 1) for i in range(4))

FIXED = """
COL:                        ; $E323: A = y
    SEC
    SBC $0A
    CLC
    ADC $17
    AND #$F8
    JMP col_y
COL366:                     ; $E366 path: $17 = 0, so no CLC/ADC $17 (C is cleared below)
    SEC
    SBC $0A
    AND #$F8
col_y:
    CLC
    ADC $4F
    CLC
    ADC #$08
    STA $01                 ; map row
    LDA $00
    ASL A
    ROL A
    ROL A
    ROL A
    AND #$07                ; x >> 5
    CLC
    ADC $01                 ; (V as the original)
    TAY
    LDA ($08),Y
    STA $02
    LDX $0F
    LDY #$FF
    LDA $00
    AND #$18                ; 2-bit field (x >> 3) & 3, from the top
    BEQ col0
    CMP #$10
    BCC col1
    BEQ col2
    INY                     ; field 3: Y = 0
    CLC
    LDA $02
    AND #$03
    RTS
col1:
    LDA $02
    AND #$30
    BCC col_s4              ; C = 0 here
col2:
    LDA $02
    AND #$0C
    BCS col_s2              ; C = 1 here
col0:
    LDA $02
    AND #$C0
    LSR A
    LSR A
col_s4:
    LSR A
    LSR A
col_s2:
    LSR A                   ; masked first: the last bit out is 0, C = 0
    LSR A
    RTS
"""

DIV4 = """
    CLC
    ADC #$01
    AND #$1F
    PHA
    LSR A
    LSR A
    TAY                     ; Y = v / 4
    PLA
    ORA #$FC                ; A = (v & 3) - 4, as the loop leaves it
    CLC
    CLV
    RTS
"""


def off(bank, addr):
    if addr >= 0xC000:
        bank = 7
    return 0x10 + bank * 0x4000 + (addr & 0x3FFF)


def write(rom, bank, addr, old, new):
    o = off(bank, addr)
    if rom[o:o + len(old)] != old:
        sys.exit(f'speedup: bank {bank} ${addr:04X}: expected {old.hex(" ")}, found '
                 f'{rom[o:o + len(old)].hex(" ")} (wrong ROM revision?)')
    rom[o:o + len(new)] = new


def jmp(t):
    return bytes([0x4C, t & 0xFF, t >> 8])


def apply(rom):
    """Patch rom (bytearray, original game) in place; returns (bank 1 bytes, fixed bytes)."""
    b1, s1 = assemble(BANK1, B1_ORG)
    if B1_ORG + len(b1) > B1_END:
        sys.exit(f'speedup: bank 1 code too big: {len(b1)} bytes')
    write(rom, 1, B1_ORG, b'\xFF' * len(b1), b1)
    write(rom, 1, 0x8008, bytes.fromhex('A9 40 85'), jmp(s1['BUILD']))
    write(rom, 1, 0x8164, bytes.fromhex('A9 F4 9D'), jmp(s1['FILL']))

    fx, sf = assemble(FIXED, FIXED_ORG)
    if FIXED_ORG + len(fx) > FIXED_END:
        sys.exit(f'speedup: fixed-bank code too big: {len(fx)} bytes')
    write(rom, 7, FIXED_ORG, b'\xFF' * len(fx), fx)
    write(rom, 7, 0xE323, bytes.fromhex('38 E5 0A'), jmp(sf['COL']))
    write(rom, 7, 0xE38A, bytes.fromhex('4C 23 E3'), jmp(sf['COL366']))

    div, _ = assemble(DIV4, 0xF411)
    old = bytes.fromhex('A0 00 18 69 01 29 1F 38 E9 04 90 04 C8 4C 18 F4 60')
    write(rom, 7, 0xF411, old, div + b'\xEA' * (len(old) - len(div)))
    return len(b1), len(fx)


if __name__ == '__main__':
    # speedup only, on the original game (for tools/jackal/perf/check.py)
    import zlib
    src, dst = sys.argv[1], sys.argv[2]
    rom = bytearray(open(src, 'rb').read())
    if zlib.crc32(rom) != 0xB9950F4D:
        sys.exit('Expected Jackal (USA).nes')
    n1, nf = apply(rom)
    open(dst, 'wb').write(rom)
    print(f'{dst}: {n1} bytes in bank 1 at ${B1_ORG:04X}, {nf} bytes at ${FIXED_ORG:04X}')
