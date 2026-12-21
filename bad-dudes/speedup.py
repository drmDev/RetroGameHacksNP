"""Speed-ups of Bad Dudes (USA) game code, applied by make_baddudes_twiceasbad.py.

Same output as the original code, in fewer CPU cycles. Checked against the original by running
both on RAM snapshots of real play (tools/bad-dudes/perf/check.py): identical OAM buffer,
CHR requests and every RAM byte that is read later.

ENEMY DRAW (bank 12, mapped at $A000; $FDE5 -> $A000 -> $A003 per enemy). The setup ($A003-
$A104: on-screen test, frame tables, CHR bank request, flip bits $0507, palette/mode $0508, base
Y $0505 and X $0503/$0504) is kept. The per-sprite loop ($A105-$A208) took ~245 cycles per
sprite: it re-tested both flip bits, negated the offsets as 16-bit values and pushed flags
for every sprite. Now the setup turns each axis into a window once per enemy: a sprite piece
with offset byte b is drawn iff (b & $FE) ^ c - LO < WID (c = $80, or $7F when flipped: this
is b's offset biased by 128, negated when flipped), and its screen position is then that
difference + ADD. That is exactly the original test "0 <= base + offset < limit" (Y limit $D1,
X 256) for the offsets in the game's tables (-80..72; the one offset where they would differ,
$80/$81, doesn't occur). ~140 cycles per sprite.
Zero page used: $E0-$E4, $F6, $F7, $F9-$FF (written only inside the sprite build; nothing
reads them after it before writing them, and the NMI/IRQ never touch them).

PLAYER DRAW (bank 13 $98D8-$9A21, the whole routine): see PLAYER_SRC. ~180 -> ~130 cycles per
sprite.

COLLISION HELPERS (bank 8): slot offset $921D by table, hit box edges $92E8/$92FC/$9306
without the pushes (see SLOT_SRC, EDGE_SRC). ~600 cycles a frame in a co-op fight.

Check: tools/bad-dudes/perf/snaps.lua takes RAM snapshots in BizHawk (at $C8A9 for the
sprite build, SNAP_PC=C402 for the collision pass), check.py runs both ROMs on them (py65).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools', 'common'))
from asm6502 import assemble  # noqa: E402

ZP = {
    'YMASK': 0xE0, 'YLO': 0xE1, 'YWID': 0xE2, 'YADD': 0xE3,
    'XMASK': 0xE4, 'XLO': 0xF6, 'XWID': 0xF7, 'XADD': 0xF9,
    'ABASE': 0xFA, 'MODE': 0xFB, 'XEND': 0xFC, 'XSTEP': 0xFD, 'SLOT': 0xFE, 'ATMP': 0xFF,
    'YB': 0xF4, 'XB': 0xF5, 'TIDX': 0xC3, 'PIDX': 0xC4, 'TILES': 0xF0, 'POS': 0xF2,
}

# --- enemy draw, bank 12 ---------------------------------------------------------------------
# State at $A105 (both paths of $A0E6 arrive with Y = 0): X = enemy slot, $0505 base Y, $0503/
# $0504 base X (16-bit, already -8 when flipped), $0507 attr (bit 7 V flip, bit 6 H flip,
# palette ORed in mode 1), $0508 = 1: tile bytes as they are, 0: tile | $80 and palette 2/3 by
# the tile's bit 7. $C3 = 4 (tile list index). ($F2),1.. = (dy, dx) pairs ending in $FF.
ENEMY_ORG, ENEMY_END = 0xA105, 0xA209
ENEMY_SRC = """
    JMP ESETUP
DIRSET:
    LDX XSTEP           ; OAM index
    LDA $0502           ; direction: 0 forward (+4, full after $FC), 1 backward
    BNE bw
    LDA #$FC
    LDY #4
    BNE fw
bw: LDA #0
    LDY #$FC
fw: STA XEND
    STY XSTEP
    LDY #1
    JMP LOOP
full:
    LDX #$FF
done:
    STX $0501
NONE:
    LDX SLOT
    RTS
LOOP:
    LDA (POS),Y
    CMP #$FF
    BEQ done
    STA YB
    AND #$FE
    EOR YMASK
    SEC
    SBC YLO
    CMP YWID
    BCS skipy
    ADC YADD
    STA $0700,X
    INY
    LDA (POS),Y
    STA XB
    AND #$FE
    EOR XMASK
    SEC
    SBC XLO
    CMP XWID
    BCS skipx
    ADC XADD
    STA $0703,X
    INY
    STY PIDX
    LDA YB
    LSR A
    LDA ABASE
    BCC a1
    EOR #$80
a1: LSR XB
    BCC a2
    EOR #$40
a2: LDY TIDX
    BIT MODE
    BPL mode0
    STA $0702,X
    LDA (TILES),Y
    STA $0701,X
next:
    INC TIDX
    LDY PIDX
    CPX XEND
    BEQ full
    TXA
    CLC
    ADC XSTEP
    TAX
    JMP LOOP
mode0:                  ; palette 2 or 3 by the tile's bit 7, tile | $80
    AND #$FC
    STA ATMP
    LDA (TILES),Y
    BMI t3
    ORA #$80
    STA $0701,X
    LDA ATMP
    ORA #2
    STA $0702,X
    JMP next
t3: STA $0701,X
    LDA ATMP
    ORA #3
    STA $0702,X
    JMP next
skipy:
    INY
skipx:
    INY
    INC TIDX
    JMP LOOP
"""

# window setup, in free space at the end of bank 12
ESETUP_ORG, ESETUP_END = 0xBF51, 0xBFFF
ESETUP_SRC = """
    STX SLOT
    LDY $0501
    CPY #$FF
    BNE ok
    RTS                 ; OAM buffer full ($0501 stays $FF)
ok:
    STY XSTEP           ; (temp) OAM index
; attr base, mode
    LDA $0507
    STA ABASE
    LDA $0508
    LSR A
    ROR MODE            ; bit 7: tiles as they are
; ---- Y window: base $0505 (0-255); valid iff 0 <= base + dy < $D1
    LDX #$80
    LDA ABASE
    BPL ny
    DEX                 ; V flip: $7F
ny: STX YMASK
    TXA
    SEC
    SBC $0505           ; t = c - base
    BCS ypos
    ; t < 0: LO = 0, WID = t + $D1 (none if < 0), ADD = -t
    TAX
    CLC
    ADC #$D1
    BCS yh
    JMP NONE
yh: STA YWID
    LDA #0
    STA YLO
    TXA
    EOR #$FF
    ADC #0              ; C = 1 here: -t
    STA YADD
    JMP yok
ypos:                   ; t >= 0: LO = t, WID = min($D1, 256 - t), ADD = 0
    STA YLO
    EOR #$FF
    ADC #0              ; 256 - t (C = 1); t = 0 gives 0
    BEQ yd1
    CMP #$D1
    BCC yw
yd1:LDA #$D1
yw: STA YWID
    LDA #0
    STA YADD
yok:
; ---- X window: base $0503/$0504 (signed 16-bit); valid iff 0 <= base + dx < 256
    LDX #$80
    BIT ABASE
    BVC nx
    DEX                 ; H flip: $7F
nx: STX XMASK
    TXA
    SEC
    SBC $0503
    TAX                 ; t low
    LDA #0
    SBC $0504           ; t high
    BMI xneg
    BEQ xp
    JMP NONE            ; t >= 256
xp:
    STX XLO             ; LO = t, WID = 256 - t (255 for t = 0), ADD = 0
    TXA
    EOR #$FF
    CLC
    ADC #1
    BNE xw
    LDA #$FF
xw: STA XWID
    LDA #0
    STA XADD
    JMP xok
xneg:
    CMP #$FF
    BEQ xn
    JMP NONE            ; t < -256
xn:
    STX XWID            ; LO = 0, WID = 256 + t, ADD = -t
    LDA #0
    STA XLO
    TXA
    EOR #$FF
    CLC
    ADC #1
    STA XADD
xok:
    JMP DIRSET
"""

# --- player draw, bank 13 $98D8 ($8003 -> here; the whole routine, $98D8-$9A21) ------------------
# Original: pose $02B9 -> 4-byte entry at $9A22 (tile list: R2 bank, tiles from index 1; position
# list: (dy, dx) pairs from index 1, ending in $FF; [0] = V-flip height). $0507 = $02B8 & $C0
# (+1: palette 1 when $02B8 bit 5), $0503 = $02A6 - $0202 (-8 when H flipped), $0505 = $02A4 -
# $0200 (V flip: -$10 + height). Per sprite (~180 cycles): Y = base + dy mod 256, drawn if < $D1;
# X = base + dx, drawn if 0 <= base + dx < 256 (signed dx); attr toggles from the low bits of dy
# and dx; on stage 3 ($02C0 = 2) pieces at Y >= $A1 go behind the background (bit 5).
# Now ~120 cycles: Y is ((dy & $FE) ^ c) + (base - c) mod 256 (exact), X uses the enemy draw's
# window (exact for the table's dx -28..36).
PLAYER_ORG, PLAYER_END = 0x98D8, 0x9A22
PLAYER_SRC = """
    LDA $0501
    CMP #$FF
    BNE p_go
    RTS
p_go:
    LDY $02B9
    DEY
    TYA
    ASL A
    ASL A
    TAY
    LDA $9A22,Y
    STA TILES
    LDA $9A23,Y
    STA TILES+1
    LDA $9A24,Y
    STA POS
    LDA $9A25,Y
    STA POS+1
    LDY #0
    LDA (TILES),Y
    ORA #$80
    STA $0111
    LDA $02B8
    AND #$C0
    STA ABASE
    LDA $02B8
    AND #$20
    BEQ p_pal
    INC ABASE           ; palette 1
p_pal:
    LDA ABASE
    STA $0507
; X: base, window (base 0-255 unsigned)
    LDX #$80
    LDA $02A6
    SEC
    SBC $0202
    BIT ABASE
    BVC p_nh
    DEX                 ; H flip: c = $7F, base - 8
    SEC
    SBC #8
p_nh:
    STA $0503
    STX XMASK
    STA XB
    TXA
    SEC
    SBC XB              ; t = c - base
    BCC p_xneg
    STA XLO             ; t >= 0: LO = t, WID = 256 - t (t = 0: 255), ADD = 0
    EOR #$FF
    ADC #0
    BNE p_xw
    LDA #$FF
p_xw:
    STA XWID
    LDA #0
    STA XADD
    BEQ p_xok
p_xneg:                 ; t < 0: LO = 0, WID = 256 + t, ADD = -t
    STA XWID
    EOR #$FF
    ADC #1              ; C = 0
    STA XADD
    LDA #0
    STA XLO
p_xok:
; Y: base, ADD = base - c
    LDX #$80
    LDA $02A4
    SEC
    SBC $0200
    BIT ABASE
    BPL p_nv
    DEX
    SEC
    SBC #$10
    CLC
    LDY #0
    ADC (POS),Y
p_nv:
    STA $0505
    STX YMASK
    SEC
    SBC YMASK
    STA YADD
; stage 3: priority by height
    LDA #0
    LDY $02C0
    CPY #2
    BNE p_np
    LDA #$80
p_np:
    STA MODE            ; bit 7: stage 3
    LDX $0501
    LDA $0502
    BNE p_bw
    LDA #$FC
    LDY #4
    BNE p_fw
p_bw:
    LDA #0
    LDY #$FC
p_fw:
    STA XEND
    STY XSTEP
    LDY #1
    STY TIDX
    JMP P_LOOP
p_full:
    LDX #$FF
p_done:
    STX $0501
    RTS
P_LOOP:
    LDA (POS),Y
    CMP #$FF
    BEQ p_done
    STA YB
    AND #$FE
    EOR YMASK
    CLC
    ADC YADD
    CMP #$D1
    BCS p_skipy
    STA $0700,X
    INY
    LDA (POS),Y
    STA XB
    AND #$FE
    EOR XMASK
    SEC
    SBC XLO
    CMP XWID
    BCS p_skipx
    ADC XADD
    STA $0703,X
    INY
    STY PIDX
    LDA YB
    LSR A
    LDA ABASE
    BCC p_a1
    EOR #$80
p_a1:
    LSR XB
    BCC p_a2
    EOR #$40
p_a2:
    BIT MODE
    BMI p_st3
p_a3:
    STA $0702,X
    LDY TIDX
    LDA (TILES),Y
    STA $0701,X
    INC TIDX
    LDY PIDX
    CPX XEND
    BEQ p_full
    TXA
    CLC
    ADC XSTEP
    TAX
    JMP P_LOOP
p_st3:
    LDY $0700,X
    CPY #$A1
    BCC p_lo
    ORA #$20
p_lo:
    JMP p_a3
p_skipy:
    INY
p_skipx:
    INY
    INC TIDX
    JMP P_LOOP
"""

# --- collision helpers, bank 8 (collision pass $90E1, run once per player) -----------------------
# $921D: X = slot ($03E3) * 21 by shifts and adds (~35 cycles), A = status -> a table (~17).
# $92E8/$92FC/$9306: hit box edge = base ($0503 X / $0505 Y) + signed box byte (negated for
# $92E8), clamped to 0..255; they pushed A and the flags and read the byte twice (~38 cycles):
# now ~20. Entry points and results unchanged ($F2 = the negated byte, as before).
SLOT_ORG, SLOT_END = 0x921D, 0x9232
SLOT_SRC = """
    LDX $03E3
    LDA mul21,X
    TAX
    LDA $0327,X
    RTS
mul21:
    .db 0, 21, 42, 63, 84, 105, 126, 147, 168
"""
EDGE_ORG, EDGE_END = 0x92E8, 0x9324
EDGE_SRC = """
    LDA ($F0),Y         ; $92E8: base X - byte
    EOR #$FF
    CLC
    ADC #1
    STA $F2
    BMI n503
p503:
    CLC
    ADC $0503
    BCC r1
    LDA #$FF
r1: RTS
    INY                 ; $92FC: base X + next byte
    LDA ($F0),Y
    BMI n503
    BPL p503
    NOP
    NOP
    NOP
    LDA ($F0),Y         ; $9306: base Y + byte
    BMI n505
    CLC
    ADC $0505
    BCC r3
    LDA #$FF
r3: RTS
n505:
    CLC
    ADC $0505
ntail:
    BCS r4
    LDA #0
r4: RTS
n503:
    CLC
    ADC $0503
    JMP ntail
"""


def write(rom, off, old, new):
    if rom[off:off + len(old)] != old:
        raise SystemExit(f'offset ${off:05X}: expected {old.hex(" ")}, found {rom[off:off + len(old)].hex(" ")}')
    rom[off:off + len(new)] = new


def prg_off(bank, addr):
    return 0x10 + bank * 0x2000 + (addr & 0x1FFF)


def apply(rom):
    """Patch rom (bytearray, original PRG layout) in place; returns {name: (bytes used, room)}."""
    sizes = {}
    _, syms = assemble(ENEMY_SRC, ENEMY_ORG, dict(ZP, ESETUP=ESETUP_ORG))
    setup, _ = assemble(ESETUP_SRC, ESETUP_ORG, dict(ZP, LOOP=syms['LOOP'], NONE=syms['NONE'], DIRSET=syms['DIRSET']))
    if ESETUP_ORG + len(setup) > ESETUP_END:
        raise SystemExit(f'enemy draw setup: {len(setup)} bytes, room for {ESETUP_END - ESETUP_ORG}')
    o = prg_off(12, ESETUP_ORG)
    write(rom, o, b'\xFF' * len(setup), setup)
    sizes['enemy setup'] = (len(setup), ESETUP_END - ESETUP_ORG)
    code, _ = assemble(ENEMY_SRC, ENEMY_ORG, dict(ZP, ESETUP=ESETUP_ORG))
    room = ENEMY_END - ENEMY_ORG
    if len(code) > room:
        raise SystemExit(f'enemy draw: {len(code)} bytes, room for {room}')
    o = prg_off(12, ENEMY_ORG)
    old = bytes(rom[o:o + room])
    assert old[:4] == bytes.fromhex('C8 84 C4 8A'), old[:4].hex()   # INY / STY $C4 / TXA
    write(rom, o, old, code + b'\xFF' * (room - len(code)))
    sizes['enemy draw'] = (len(code), room)

    code, _ = assemble(PLAYER_SRC, PLAYER_ORG, ZP)
    room = PLAYER_END - PLAYER_ORG
    if len(code) > room:
        raise SystemExit(f'player draw: {len(code)} bytes, room for {room}')
    o = prg_off(13, PLAYER_ORG)
    old = bytes(rom[o:o + room])
    assert old[:6] == bytes.fromhex('AD 01 05 C9 FF D0'), old[:6].hex()
    write(rom, o, old, code + b'\xFF' * (room - len(code)))
    sizes['player draw'] = (len(code), room)

    for name, src, org, end, head, entries in (
            ('slot offset', SLOT_SRC, SLOT_ORG, SLOT_END, 'AD E3 03 0A 0A', {}),
            ('box edges', EDGE_SRC, EDGE_ORG, EDGE_END, 'B1 F0 49 FF', {'p503': None})):
        code, syms = assemble(src, org, ZP)
        room = end - org
        if len(code) > room:
            raise SystemExit(f'{name}: {len(code)} bytes, room for {room}')
        o = prg_off(8, org)
        old = bytes(rom[o:o + room])
        assert old.startswith(bytes.fromhex(head)), (name, old[:5].hex())
        write(rom, o, old, code + b'\xEA' * (room - len(code)))
        sizes[name] = (len(code), room)
    # the box-edge entry points must not move
    code, _ = assemble(EDGE_SRC, EDGE_ORG, ZP)
    assert code[0x92FC - EDGE_ORG] == 0xC8 and code[0x9306 - EDGE_ORG] == 0xB1, 'box edge entries moved'
    return sizes


if __name__ == '__main__':
    rom = bytearray(open(sys.argv[1], 'rb').read())
    print(apply(rom))
    open(sys.argv[2], 'wb').write(rom)
