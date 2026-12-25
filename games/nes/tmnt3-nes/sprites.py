"""Compiled sprites (imported by make_tmnt3_coop.py): the sprite builder, same picture in less than half the time.

The game rebuilds all 64 sprites in every frame. An object's picture is a list of 8x16 pieces (dy, tile, attributes, dx); the game worked
through it byte by byte, 80-110 cycles a piece, and mapped and unmapped the lists' banks for every object: a quarter of the time of the
frames that came too late. Here every list is turned into code of its own that writes the whole picture, about 25 cycles a piece; they fill
the banks that the enlarged ROM leaves free (the sound driver needs $0F and $1A-$1D, the AI $1E).

Lists: 4 sets of 256 numbers, tables of pointers at SETS (bank pair at $A000/$C000), n, then n x (dy, tile, attributes, dx).
An object Y ($00-$0F sorted by depth, $10-$19 others, $1A-$1D in front): number $041E,Y (0 = none), $0400,Y bit 7 hidden, bit 6 -> tiles
+$40, set $045A,Y (bit 7: the pieces above the ground line are left out at heights below $10), attributes $043C,Y (EOR; bit 6 = mirrored),
X $0478,Y (enemies 2-9: + $0667,Y), depth $0496,Y, height $04B4,Y, all of them lowered by $078D. Object 1 (player 2) always has set 0 and
palette 1 in the place of 0; when it isn't mirrored its pieces with palette 2 or 3 are one pixel further right (a slip in the game: the
carry of its palette test).
Order: those in front, the sorted ones whose x has bit 6 as bit 0 of the frame counter, the rest of them, the others (odd and even ones in
turns). The 64th sprite ends it (another slip: among the others, the first piece of the object that didn't fit in is hidden).

A shape's code (at $C000; X = index in the sprite page, A = OY): enough sprites left? all of it inside the picture? Then Y, attributes,
tiles and X, equal values together, each reached from the last one with ADC or EOR. If not: its exit, which gives the list to CLIP, a loop
in the fixed bank that leaves out single pieces and counts.
BUILD (3E:$9300, in the place of the old loops): menus -> their own builder; $5D set (a sample plays from $C000) -> OLD, all in the fixed
bank; else FAST in bank SPRB, which holds the tables too. Its first byte is its number, as in every bank with shapes: a late NMI's sound
tick puts both back (3E:$9170 -> SAVE, 3E:$9190 -> FIX).

The sort: the game's bubble sort lets equal depths change places too, in every pass, so their order depends on the others. FAST has the
same result from inserting the objects one by one, from number 0 up: a new one goes behind those with the same depth, and each group of
equal ones that it passes turns by one place (its first goes to its end). All but the first of a group are marked with bit 7 meanwhile.
"""

import os
import re

SPRB = 0x1F                                                 # tables and FAST, at $A000; its first byte is its number
FREE = [b for b in range(0x20) if b not in (0x0F, 0x1A, 0x1B, 0x1C, 0x1D, 0x1E, SPRB)]     # shapes, at $C000
SETS = [(0x30, 0xA64B), (0x30, 0xBFD0), (0x32, 0x9FFF), (0x32, 0xA40F)]
TABLES = 0xA100                                             # for each set: low bytes, high bytes, banks
HIDEC, HIDET = 0xBE00, 0xBF00
FIXED_END = 0x95D0                                          # FIXED has 3E:$9300 to here; speedup.py uses the rest of the old loops' place

# Zero page: only what the game's own builder used as scratch.
# KIND: only right for set 0 (bit 7: player 2). GND: bit 6: the pieces above the ground line are left out (set on the way to CLIP);
# bit 7: the others ($10-$19). BANKC: the bank at $C000 during a late NMI's sound tick.
ZP = dict(ATTR=0x08, OY=0x09, OX=0x0A, ATTR0=0x0B, KIND=0x0C, GND=0x0D, PTR=0x10, BANKC=0x17, X0=0x18, END=0x19, CAMZ=0x1B, TILE=0x1D,
          RET=0x1E,
          ENT=0x1E, HOLE=0x18, FIRST=0x19, TIES=0x1A,                       # while sorting
          IDX=0x0B, MASK=0x17, PHASE=0x1A, OCNT=0x1B, COUNT=0x18)           # OLD

FIXED = """
BUILD:   LDA $2B
         BNE bu_m
         LDA $5D
         BNE bu_o
         LDA #SPRB
         JSR MAPB
         JMP FAST
bu_m:    JMP MENUS
bu_o:    JMP OLD
MAPB:    LDY #$47
         STY $E9
         STY $8000
         STA $8001
         DEY                 ; from here on a write to $8001 changes $C000
         STY $E9
         STY $8000
         RTS
; around a late NMI's sound tick: the banks
SAVE:    LDA $A000
         STA $F0
         CMP #SPRB
         BNE sa_x
         LDA $C000
         STA BANKC
sa_x:    RTS
FIX:     INX                 ; X = the one at $A000
         CPX #SPRB+1
         BNE fi_1
         LDX BANKC
fi_1:    DEY
         STY $E9
         RTS

; a shape's exit, Y/A = its list, X = sprite index: the pieces one by one
C32:     STA PTR             ; sets 2 and 3
         LDA #$32
         BNE cl_0
C30:     STA PTR             ; set 1
         LDA #$30
cl_0:    STY PTR+1
         LDY #0
         STY KIND
         BEQ cl_1
C0:      STA PTR             ; set 0
         STY PTR+1
         LDA #$30
cl_1:    JSR $8705
         BIT GND
         BVS cl_2
         STX X0
cl_2:    LDX X0              ; (with bit 6 it was put there before)
         LDY #0
         LDA (PTR),Y
         ASL A
         ASL A
         STA END
         BIT GND
         BVS cl_3
         BIT KIND
         BPL cl_4
cl_3:    JMP cg_1
cl_4:    CLC
         BIT ATTR
         BVS cm_1
cn_1:    INY                 ; not mirrored (carry clear)
         LDA (PTR),Y
         ADC OY
         CMP #$C0
         BCS cn_s
         STA $0200,X
         INY
         LDA (PTR),Y
         ORA TILE
         STA $0201,X
         INY
         LDA (PTR),Y
         EOR ATTR
         STA $0202,X
         INY
         LDA (PTR),Y
         BPL cn_p
         ADC OX
         BCC cn_n
cn_x:    STA $0203,X
         INX
         INX
         INX
         INX
         BEQ FULL
cn_n:    CPY END
         BNE cn_1
         BEQ cl_e
cn_p:    ADC OX
         BCC cn_x
         BCS cn_n
cn_s:    INY
         INY
         INY
         BNE cn_n
cm_1:    INY                 ; mirrored
         LDA (PTR),Y
         ADC OY
         CMP #$C0
         BCS cm_s
         STA $0200,X
         INY
         LDA (PTR),Y
         ORA TILE
         STA $0201,X
         INY
         LDA (PTR),Y
         EOR ATTR
         STA $0202,X
         INY
         LDA (PTR),Y
         EOR #$FF
         ADC #$F9
         CLC
         BPL cm_p
         ADC OX
         BCC cm_n
cm_x:    STA $0203,X
         INX
         INX
         INX
         INX
         BEQ FULL
cm_n:    CPY END
         BNE cm_1
cl_e:    LDA GND
         AND #$80
         STA GND
         LDA $5D
         BNE cl_o
         LDA #SPRB
         JSR MAPB
cl_o:    JMP (RET)
cm_p:    ADC OX
         BCC cm_x
         BCS cm_n
cm_s:    INY
         INY
         INY
         BNE cm_n
; the 64th sprite is used: that's all
FULL:    LDX X0
         BIT GND
         BPL fu_1
         LDA #$F4
         STA $0200,X
fu_1:    LDA $5D
         BNE fu_o
         LDA #SPRB           ; (OFFS goes on there)
         JMP MAPB
fu_o:    PLA                 ; (called by OLD)
         PLA
         RTS
; player 2, or above the ground line
cg_1:    INY
         LDA (PTR),Y
         CLC
         ADC OY
         CMP #$C0
         BCS cg_s
         STA $0200,X
         BIT GND
         BVC cg_2
         LDA (PTR),Y
         CMP #$F0
         BCS cg_s
cg_2:    INY
         LDA (PTR),Y
         ORA TILE
         STA $0201,X
         INY
         LDA (PTR),Y
         BIT KIND
         BPL cg_3
         LSR A
         LSR A
         LDA (PTR),Y
         BCS cg_3
         ORA #1
cg_3:    EOR ATTR
         STA $0202,X
         INY
         BIT ATTR
         LDA (PTR),Y
         BVC cg_4
         EOR #$FF
         CLC
         ADC #$F9
         CLC
cg_4:    BPL cg_p
         ADC OX
         BCC cg_n
cg_x:    STA $0203,X
         INX
         INX
         INX
         INX
         BEQ FULL
cg_n:    CPY END
         BNE cg_1
         JMP cl_e
cg_p:    ADC OX
         BCC cg_x
         BCS cg_n
cg_s:    INY
         INY
         INY
         BNE cg_n

; while a sample plays the bank at $C000 has to stay: the game's order of work
OLD:     JSR $9731           ; the objects, sorted: $B0..., COUNT
         LDA COUNT
         STA OCNT
         LDX #0
         STX GND
         LDA #<ol_x
         STA RET
         LDA #>ol_x
         STA RET+1
         LDY #$1D            ; those in front
ol_f:    STY IDX
         JSR OBJECT
         LDY IDX
         DEY
         CPY #$1A
         BCS ol_f
         LDA $23
         LSR A
         LDA #0
         ROR A
         LSR A
         STA PHASE
         LDA #$40            ; the sorted ones: first those whose x has this bit as PHASE, then the rest
ol_p:    STA MASK
         LDY #0
ol_s:    STY IDX
         CPY OCNT
         BCS ol_e
         LDA $00B0,Y
         BMI ol_n
         TAY
         LDA $0478,Y
         CPY #2
         BCC ol_1
         CPY #$0A
         BCS ol_1
         ADC $0667,Y
         STA OX
         ROR A
         EOR $0667,Y
         BMI ol_n            ; off the screen
         LDA OX
ol_1:    STA OX
         EOR PHASE
         AND MASK
         BNE ol_n
         LDY IDX
         LDA $00B0,Y
         ORA #$80
         STA $00B0,Y
         AND #$7F
         TAY
         JSR SETUP
ol_n:    LDY IDX
         INY
         BNE ol_s
ol_e:    LDA MASK
         BEQ ol_o
         LDA #0
         BEQ ol_p
ol_o:    LDA #$80            ; the others, every second one
         STA GND
         LDA $23
         LSR A
         LDA #$18
         ADC #0
         TAY
         EOR #1
         STA MASK
ol_t:    STY IDX
         JSR OBJECT
         LDY IDX
         DEY
         DEY
         CPY #$10
         BCS ol_t
         LDY MASK
         BEQ ol_h
         LDA #0
         STA MASK
         BEQ ol_t
ol_h:    LDA #$F4            ; the sprites left over
ol_c:    STA $0200,X
         INX
         INX
         INX
         INX
         BNE ol_c
ol_x:    RTS
; object Y (SETUP: x in OX)
OBJECT:  LDA $041E,Y
         BEQ ol_x
         LDA $0400,Y
         BMI ol_x
         LDA $0478,Y
         STA OX
SETUP:   STX X0
         LDA $0400,Y
         AND #$40
         STA TILE
         LDA $0496,Y
         SEC
         SBC $04B4,Y
         CLC
         ADC $078D
         STA OY
         LDA $043C,Y
         STA ATTR
         LDA #0
         STA KIND
         LDA $045A,Y
         BPL se_1
         LDA $04B4,Y
         SEC
         SBC $078D
         CMP #$10
         BCS se_1
         LDA GND
         ORA #$40
         STA GND
se_1:    LDA $045A,Y
         AND #$7F
         CMP #4
         BCC se_2
         LDA #0
se_2:    CPY #1
         BNE se_3
         LDA #$80
         STA KIND
         ASL A
se_3:    TAX                 ; the list's address
         LDA #0
         STA PTR+1
         LDA $041E,Y
         ASL A
         ROL PTR+1
         ADC SETL,X
         STA PTR
         LDA PTR+1
         ADC SETH,X
         STA PTR+1
         LDA SETB,X
         CPX #1
         BCS se_4
         BIT KIND
         BMI se_4
         JSR $8746           ; only the bank at $A000
         BNE se_5
se_4:    JSR $8705
se_5:    LDY #0
         LDA (PTR),Y
         TAX
         INY
         LDA (PTR),Y
         STX PTR
         STA PTR+1
         JMP cl_2
"""


def collect():
    """the sort: in_h: is the new one (X, depth A) nearer than the one before place h? Laid out so that every branch reaches"""
    s = ['FAST:    LDA $078D', 'STA CAMZ', 'LDX #0', 'STX GND', 'STX TIES', 'LDA #<in_f', 'STA ENT', 'LDA #>in_f', 'STA ENT+1',
         'co_1:    LDA $041E,X', 'BEQ co_n', 'LDA $0400,X', 'BMI co_n', 'LDA $0496,X', 'JMP (ENT)',
         'depc:    LDA ENT          ; (carry clear) the next one starts one place further on', 'SBC #STEP-1', 'STA ENT',
         'co_n:    INX', 'CPX #$10', 'BCC co_1', '''
         LDY ENT             ; how many
         LDX NTAB,Y
         CPX #$10
         BEQ co_2
         LDA #$FF            ; the end
         STA $B0,X
co_2:    LDA TIES
         BEQ co_4
         LDA #0              ; (23:$D6B4 reads it in the next frame; the game's builder leaves $00 or $40, which has the same effect)
         STA TIES
co_3:    DEX                 ; the marks out
         BMI co_4
         LDA $B0,X
         AND #$0F
         STA $B0,X
         BPL co_3
co_4:    LDA $0669           ; enemies with an offset in x are rare
         ORA $066A
         ORA $066B
         ORA $066C
         ORA $066D
         ORA $066E
         ORA $066F
         ORA $0670
         BNE OFFS
GO:      LDX #0
         LDA $0438
         ORA $0439
         ORA $043A
         ORA $043B
         BEQ go_1
         JMP FRONT
go_1:    LDA $23
         LSR A
         BCS go_2
         JMP v0_s
go_2:    JMP v1_s

OFFS:    LDX #0              ; those that are off the screen with it out of the list
         LDY #0
of_1:    LDA $B0,X
         BMI of_2
         STY HOLE
         TAY
         CPY #2
         BCC of_k
         CPY #$0A
         BCS of_k
         LDA $0478,Y
         ADC $0667,Y
         ROR A
         EOR $0667,Y
         BMI of_d
of_k:    TYA
         LDY HOLE
         STA $00B0,Y
         INY
         BNE of_n
of_d:    LDY HOLE
of_n:    INX
         CPX #$10
         BCC of_1
of_2:    CPY #$10
         BCS of_3
         LDA #$FF
         STA $00B0,Y
of_3:    LDX #7              ; x with the offset, as long as the pictures are made
of_4:    LDA $047A,X
         CLC
         ADC $0669,X
         STA $047A,X
         DEX
         BPL of_4
         JSR GO
         LDX #7
of_5:    LDA $047A,X
         SEC
         SBC $0669,X
         STA $047A,X
         DEX
         BPL of_5
         RTS

; the one before place A has the same depth as the new one (X), or it is the last of a group of equal ones
RARE:    STA HOLE
         TAY
         LDA $00AF,Y
         BMI ra_g
ra_t:    TXA                 ; the same: behind it, marked
         ORA #$80
         LDY HOLE
         STA $00B0,Y
         STA TIES
ra_e:    CLC
         JMP depc
ra_g:    DEY                 ; the first of the group
         LDA $00AF,Y
         BMI ra_g
         STY FIRST           ; (its place + 1)
         TAY
         LDA $0496,X
         CMP $0496,Y
         BCC ra_d
         BEQ ra_t
         TYA                 ; the new one is nearer: that one to the end of the group
         ORA #$80
         LDY HOLE
         STA $00B0,Y
         LDY FIRST
         LDA $00B0,Y
         AND #$7F
         STA $00B0,Y
         DEY                 ; and on from its place
         LDA INSL,Y
         STA PTR
         LDA #>in_f
         STA PTR+1
         LDA $0496,X
         JMP (PTR)
ra_d:    LDY HOLE
         STX $B0,Y
         BCC ra_e
''']
    def stubs(h): return ['de_%d: STX $%02X' % (h, 0xB0 + h), 'JMP depc', 'rr_%d: LDA #%d' % (h, h), 'JMP RARE']
    t = []
    for h in range(15, 8, -1): t += stubs(h)
    for h in range(15, 0, -1):
        t += ['in_%d: LDY $%02X' % (h, 0xAF + h), 'BMI rr_%d' % h, 'CMP $0496,Y', 'BCC de_%d' % h, 'BEQ rr_%d' % h, 'STY $%02X' % (0xB0 + h)]
    t += ['in_0: STX $B0', 'CLC', 'BCC in_x', 'in_f: STX $B0', 'LDA #<in_1', 'STA ENT', 'JMP co_n', 'in_x: JMP depc']
    for h in range(8, 0, -1): t += stubs(h)
    return '\n'.join(s), '\n'.join(t)


def slots(c):
    """the sorted objects whose x has bit 6 = c, 16 times the same for $B0-$BF. RET's high byte is set at the start and where it changes"""
    s = ['v%d_s: LDA #>v%d_0' % (c, c), 'STA RET+1']
    for i in range(16):
        s += ['v%d_%d: LDY $%02X' % (c, i, 0xB0 + i), 'BMI v%d_%s' % (c, 'm' if i < 12 else 'e'), 'LDA $0478,Y', 'STA OX', 'BIT OX',
              '%s v%d_%d' % ('BVC' if c else 'BVS', c, i + 1), 'LDA #<v%d_%d' % (c, i + 1), 'STA RET']
        if i >= 11: s += ['LDA #>v%d_%d' % (c, i + 1), 'STA RET+1']
        s += ['JMP DRAW']
        if i == 5: s += ['v%d_m: JMP v%d_e' % (c, c)]
    s += ['v%d_16:' % c, 'v%d_e: LDA $23' % c, 'LSR A', '%s v%d_x' % ('BCC' if c else 'BCS', c), 'JMP v%d_s' % (1 - c), 'v%d_x: JMP OTHERS' % c]
    return '\n'.join(s)


def fixed_slots(name, ids, end):
    """objects with a fixed place: ids in this order, then on to end"""
    s = []
    for i, y in enumerate(ids):
        nx = '%s_%d' % (name, i + 1) if i + 1 < len(ids) else end
        s += ['%s_%d: LDA $%04X' % (name, i, 0x41E + y), 'BEQ %s' % nx, 'LDA $%04X' % (0x400 + y), 'BMI %s' % nx, 'LDA $%04X' % (0x478 + y),
              'STA OX', 'LDY #%d' % y, 'LDA #<%s' % nx, 'STA RET', 'JMP DRAW']
    return '\n'.join(s)


FRONT = """
FRONT:   LDA #>fr_0
         STA RET+1
""" + fixed_slots('fr', range(0x1D, 0x19, -1), 'fr_e') + """
fr_e:    LDA $23
         LSR A
         BCS fr_2x
         JMP v0_s
fr_2x:   JMP v1_s
"""

OTHERS = """
OTHERS:  LDA #$80            ; odd or even ones first
         STA GND
         LDA #>oe_0
         STA RET+1
         LDA $23
         LSR A
         BCC oe_0
         JMP oo_0
""" + fixed_slots('oe', range(0x18, 0x0F, -2), 'oe_e') + """
oe_e:    LDA $23
         LSR A
         BCC oo_0
         JMP HIDE
""" + fixed_slots('oo', range(0x19, 0x10, -2), 'oo_e') + """
oo_e:    LDA $23
         LSR A
         BCC HIDE
         JMP oe_0
HIDE:    LDA HIDET,X         ; the sprites left over
         STA PTR
         LDA #>HIDEC
         STA PTR+1
         LDA #$F4
         JMP (PTR)
"""


def jump(s):
    """to the shape of number $041E,Y in set s"""
    return """
         LDA $041E,Y
         TAY
         LDA T{0}B,Y
         STA $8001
         LDA T{0}L,Y
         STA PTR
         LDA T{0}H,Y
         STA PTR+1
         LDA OY
         JMP (PTR)
""".format(s)


DRAW = """
DRAW:    LDA $043C,Y         ; object Y, x in OX
         STA ATTR
         LDA $0400,Y
         AND #$40
         STA TILE
         LDA $0496,Y
         SEC
         SBC $04B4,Y
         CLC
         ADC CAMZ
         STA OY
         LDA $045A,Y
         BEQ dr_0
         CMP #1
         BNE dr_x
dr_1:""" + jump(1) + """
dr_0:    CPY #1
         BEQ dr_p
         LDA ATTR
         STA ATTR0
         LDA #0
         STA KIND
dr_00:""" + jump(0) + """
dr_p:    LDA ATTR            ; player 2: palette 1 for 0
         EOR #1
         STA ATTR0
         LDA #$80
         STA KIND
         BNE dr_00
dr_x:    CMP #$80
         BCC dr_y
         LDA $04B4,Y         ; bit 7: at a height below $10 some pieces are left out
         SEC
         SBC CAMZ
         CMP #$10
         BCS dr_7
         LDA GND
         ORA #$40
         STA GND
         STX X0
         LDX #$FF            ; the shape will find that there aren't enough sprites left, and call CLIP
dr_7:    LDA $045A,Y
         AND #$7F
         BEQ dr_0
         CMP #1
         BEQ dr_1
dr_y:    CMP #2
         BEQ dr_2
         CMP #3
         BNE dr_0
""" + jump(3) + "dr_2:" + jump(2)


def signed(v): return v - 256 if v > 127 else v


class Lists:
    """the game's lists: shape(set, number) -> [(dy, tile, attributes, dx)] or None"""
    def __init__(self, prg): self.prg = prg

    def rd(self, pair, a): return self.prg[((pair if a < 0xC000 else pair + 1) & 31) * 0x2000 + (a & 0x1FFF)]

    def address(self, s, i):
        pair, t = SETS[s]; a = t + 2 * i
        if a < 0xA000: return None
        return pair, self.rd(pair, a) | self.rd(pair, a + 1) << 8

    def pieces(self, pair, p):
        if not 0xA000 <= p < 0xE000: return None
        n = self.rd(pair, p)
        if not 0 < n <= 48 or p + 4 * n >= 0xE000: return None
        return tuple(tuple(self.rd(pair, p + 1 + 4 * k + j) for j in range(4)) for k in range(n))


def shape(l, two, address, clip):
    """the code for one list (two: set 0, player 2 may use it); address, clip: for its exit; returns (code, offset of the entry)"""
    n = len(l); out = bytearray()
    def emit(*b): out.extend(b)
    def sta(k, j): emit(0x9D, 4 * k + j, 0x02)                         # STA $0200+4k+j,X
    def exit_to(at, op): emit(op, (at - len(out) - 2) & 0xFF); assert -128 <= at - len(out) <= 127
    def steps(vals, j, first):
        """vals: the distance from the lowest value for each piece, A = the lowest + first"""
        now = first
        for v in sorted(set(vals)):
            if v != now: emit(0x69, v - now); now = v                  # ADC # (carry clear: nothing goes over $FF)
            for k in range(n):
                if vals[k] == v: sta(k, j)
    emit(0xA9, address & 0xFF, 0xA0, address >> 8, 0x4C, clip & 0xFF, clip >> 8); entry = len(out)     # LDA #, LDY #, JMP CLIP
    emit(0xE0, 256 - 4 * n); exit_to(0, 0xB0)                          # CPX, BCS exit
    # heights: the picture is $C0 lines high, all sums are taken modulo 256
    ys = [signed(p[0]) for p in l]; lo, h = min(ys), max(ys) - min(ys); assert h < 0xC0
    if lo: emit(0x69, lo & 0xFF)
    emit(0xC9, 0xC0 - h); exit_to(0, 0xB0)                             # CMP, BCS exit
    steps([y - lo for y in ys], 0, 0)
    for zero in (False, True) if two else (None,):                     # attributes: in set 0 palette 0 has its own EOR value (player 2)
        now = None
        for a in sorted({p[2] for p in l if zero is None or (p[2] & 3 == 0) == zero}):
            v = ZP['ATTR0' if zero else 'ATTR']
            if now is None: emit(*((0xA5, v) if a == 0 else (0xA9, a, 0x45, v)))
            else: emit(0x49, now ^ a)
            now = a
            for k in range(n):
                if l[k][2] == a: sta(k, 2)
    now = None                                                         # tiles: bit 6 is added to those that don't have it
    for t in sorted({p[1] for p in l if not p[1] & 0x40}):
        emit(*((0xA9, t, 0x05, ZP['TILE']) if now is None else (0x49, now ^ t))); now = t
        for k in range(n):
            if l[k][1] == t: sta(k, 1)
    for t in sorted({p[1] for p in l if p[1] & 0x40}):
        emit(0xA9, t)
        for k in range(n):
            if l[k][1] == t: sta(k, 1)
    emit(0x24, ZP['ATTR'], 0x70, 0); br = len(out)                     # BIT, BVS mirrored
    def across(xs, back):
        lo, hi = min(xs + [0]), max(xs + [0])                          # (0 in the range: then one comparison finds both edges)
        emit(0xA5, ZP['OX'])
        if lo: emit(0x69, lo & 0xFF)
        if hi - lo: emit(0xC9, 256 - (hi - lo)); exit_to(back, 0xB0)
        steps([x - lo for x in xs], 3, 0)
        emit(0x8A, 0x69, 4 * n, 0xAA, 0x6C, ZP['RET'], 0)              # TXA, ADC #4n (carry clear), TAX, JMP (RET)
    def length(xs):
        lo, hi = min(xs + [0]), max(xs + [0])
        return 2 + (2 if lo else 0) + (4 if hi - lo else 0) + 3 * n + 2 * (len(set(xs)) - (1 if min(xs) == lo else 0)) + 7
    xs = [signed(p[3]) for p in l]; xf = [signed(((p[3] ^ 0xFF) + 0xF9) & 0xFF) for p in l]
    two = two and any(p[2] & 2 for p in l)
    if two: emit(0x24, ZP['KIND'], 0x10, 3, 0x4C, 0, 0); at2 = len(out) - 2    # BIT, BPL, JMP player 2
    mark = len(out); back = mark + length(xs)                          # between the two: the way back to the exit
    across(xs, back); assert len(out) == back
    emit(0x4C, 0, 0); at1 = back + 1                                   # JMP exit
    d = len(out) - br; assert d <= 127, d
    out[br - 1] = d
    across(xf, back)
    fix = [(at1, 0)]
    if two:
        fix.append((at2, len(out)))
        across([x + (p[2] >> 1 & 1) for x, p in zip(xs, l)], back)
    return bytes(out), entry, fix                                      # fix: (where, target), from the start of the code


def link(assemble, blocks, sym):
    """assembles blocks (address, source) that refer to each other -> [(address, code)], labels"""
    own = [set(re.findall(r'^\s*(\w+):', src, re.M)) for _, src in blocks]
    lab = {k: 0xBFFF for names in own for k in names}                  # (the first round finds the addresses)
    for _ in range(2):
        out = []
        for (org, src), names in zip(blocks, own):
            code, l = assemble(src, org, {**sym, **{k: v for k, v in lab.items() if k not in names}})
            out.append((org, code)); lab.update({k: l[k] for k in names})
    return out, lab


def build(prg, assemble):
    """-> [(bank, address, new bytes, old bytes or None)]"""
    out = []; coll, ins = collect()
    sym = dict(ZP, SPRB=SPRB, MENUS=0x92F8, FAST=0xAD00, STEP=13)
    fixed, lab = assemble(FIXED + 'SETL: .db %s\nSETH: .db %s\nSETB: .db %s\n' % tuple(','.join('$%02X' % f(p, t) for p, t in SETS) for f in (
        lambda p, t: t & 0xFF, lambda p, t: t >> 8, lambda p, t: p)), 0x9300, sym)
    if 0x9300 + len(fixed) > FIXED_END: raise SystemExit('sprites: FIXED is %d bytes too long' % (0x9300 + len(fixed) - FIXED_END))
    out.append((0x3E, 0x9300, fixed + b'\xFF' * (FIXED_END - 0x9300 - len(fixed)), None))
    call = lambda a: bytes([0x20, a & 0xFF, a >> 8])
    out.append((0x3E, 0x9170, call(lab['SAVE']) + b'\xEA\xEA', bytes.fromhex('AD 00 A0 85 F0')))
    out.append((0x3E, 0x9190, call(lab['FIX']) + b'\xEA', bytes.fromhex('E8 88 84 E9')))

    # the shapes, the longest first, into the free banks
    src = Lists(prg); first = {}; use = {}; none = []
    for s in range(4):
        for i in range(1, 256):
            a = src.address(s, i); l = a and src.pieces(*a)
            if l: use[s, i] = l, s == 0; first.setdefault((l, s == 0), (a[1], lab['C0' if s == 0 else 'C%02X' % a[0]]))
            else: none.append((s, i))
    code = {k: shape(k[0], k[1], *first[k]) for k in first}
    room = {b: bytearray([b]) for b in FREE}; where = {}
    room[FREE[0]] += bytes([0x6C, ZP['RET'], 0]); nothing = FREE[0], 0xC001     # JMP (RET): numbers beyond the ends of the tables
    for k in sorted(code, key=lambda k: (-len(code[k][0]), k)):
        for b in FREE:
            if len(room[b]) + len(code[k][0]) <= 0x2000: break
        else: raise SystemExit('sprites: no room left for the shapes')
        at = 0xC000 + len(room[b]); c, entry, fix = code[k]; c = bytearray(c); where[k] = b, at + entry
        for p, t in fix: c[p:p + 2] = (at + t).to_bytes(2, 'little')
        room[b] += c
    for b, d in room.items():
        out.append((b, 0xC000, bytes(d), None))

    # the builder's bank
    bank = bytearray(b'\xFF' * 0x2000); bank[0] = SPRB; used = bytearray(0x2000); used[0] = 1
    def place(a, d):
        o = a - 0xA000; assert not any(used[o:o + len(d)]) and o + len(d) <= 0x2000, '%04X' % a
        bank[o:o + len(d)] = d; used[o:o + len(d)] = b'\1' * len(d)
    for s in range(4):
        sym.update({'T%d%s' % (s, c): TABLES + 0x100 * (3 * s + k) for k, c in enumerate('LHB')})
    sym.update(HIDEC=HIDEC, HIDET=HIDET, NTAB=0xBD00, INSL=0xA0F0, **{k: lab[k] for k in ('C0', 'C30', 'C32')})
    blocks = [(0xA001, DRAW), (0xAD00, coll), (0xAF00 - 70, ins), (0xB030, FRONT), (0xB100 - 4, slots(1)), (0xB300 - 4, slots(0)), (0xB500 - 16, OTHERS)]
    parts, fl = link(assemble, blocks, sym)
    if os.environ.get('SIZES'): print('  ' + ' '.join('%04X-%04X' % (a, a + len(d) - 1) for a, d in parts))
    for a, d in parts: place(a, d)
    for k in (1, 15, 'f', 0): assert fl['in_%s' % k] >> 8 == 0xAF, k
    for c in (0, 1): assert {fl['v%d_%d' % (c, i)] >> 8 for i in range(12)} == {fl['v%d_0' % c] >> 8}
    assert {fl[k] >> 8 for k in ['oe_%d' % i for i in range(5)] + ['oo_%d' % i for i in range(5)] + ['oe_e', 'oo_e']} == {0xB5}
    assert {fl[k] >> 8 for k in ('fr_0', 'fr_1', 'fr_2', 'fr_3', 'fr_e')} == {0xB0}
    place(0xA0F0, bytes(fl['in_%d' % h] & 0xFF for h in range(16)))
    ntab = bytearray(b'\xFF' * 0x100)                                  # ENT's low byte -> objects in the list
    for h in range(1, 16): ntab[fl['in_%d' % h] & 0xFF] = h
    ntab[fl['in_f'] & 0xFF] = 0; ntab[(fl['in_15'] - 13) & 0xFF] = 16
    assert all(fl['in_%d' % h] - fl['in_%d' % (h + 1)] == 13 for h in range(1, 15))
    place(0xBD00, ntab)
    for s in range(4):
        rows = [bytearray(256) for _ in range(3)]
        for i in range(256):
            b, a = where[use[s, i]] if (s, i) in use else nothing
            for k, v in enumerate((a & 0xFF, a >> 8, b)): rows[k][i] = v
        for k in range(3): place(TABLES + 0x100 * (3 * s + k), rows[k])
    place(HIDEC, b''.join(bytes([0x8D, 4 * k, 0x02]) for k in range(64)) + b'\x60')
    for k in range(64): place(HIDET + 4 * k, bytes([3 * k]))
    out.append((SPRB, 0xA000, bytes(bank), None))
    total = sum(len(d) for d in room.values())
    print('sprites: %d shapes, %d bytes in %d banks (%d banks free), %d numbers without a list, fixed %d of %d, bank %02X %d bytes free' % (
        len(code), total, sum(1 for d in room.values() if len(d) > 9), sum(1 for d in room.values() if len(d) < 9), len(none), len(fixed), FIXED_END - 0x9300, SPRB, used.count(0)))
    build.info = dict(none=none, where=where, use=use, labels=fl, fixed=lab)
    return out
