"""Speed-ups of Silk Worm's own code (imported by make_silkworm_partner.py; python speedup.py builds the original + speed-ups only,
for tests). The rewrites give the same result as the original code; tools/silkworm/perf/check.py proves it on RAM snapshots.

* NMI $C15B-$C226: the score bar at the top is a scroll split, made by an idle loop of 5900 cycles ($C211), a fifth of every frame.
  Pads, random numbers and sound now run during that time, and the split (by the sound code's loops or after it) follows sprite 0: one dot (tile $94, behind the background)
  on the bottom line of the first digit of "WAVE 0n", scanline 31. If the dot is not seen the wait ends by itself a little later.
  Without the score bar ($3F = 0: bosses, title) nothing changes.
* Late frames ran the 1280-cycle idle loop $C21C on top: gone (the hack counts late frames there).
* Sprite copy $0300 -> $0200 ($F232, two sprites at a time in bank 6; the old one still serves the fades, $D0E1).
* Enemy drawing, bank 6 $864C/$875A. An enemy that starts off the screen is moved until it shows, all in one frame, drawing at
  every step (up to 300 times: the worst frames of the game); one that can't be visible is now skipped at once.
* Player shots against enemies ($8B4E) and enemy shots ($E9A4): lists of the shots that exist, made once a frame.
"""
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'tools', 'common'))
from asm6502 import assemble  # noqa: E402

RAM = {'NSH': 0x174, 'SHL': 0x175, 'NES': 0x17F, 'ESL': 0x180, 'BARP': 0x188}     # number + list: player shots, enemy shots; split: 0 done, 1 waiting for the
#   end of the blank, 2 waiting for the dot
DOT = 0x94          # sprite tile of the dot: a filler tile in all stages' sprite banks
STAGE_CHR = (0, 2, 4, 6, 9, 0xB, 0xD, 0xF)
DOT_X, DOT_Y = 123, 30

NMI = '''
        LDA $42
        BNE LATE
        JSR $C2FF
        LDA $38
        STA $2001
        LDA $3F
        BEQ NOBAR
        JSR BAR
        JSR WORK
        JSR SPLIT
        JMP END
NOBAR:  JSR IDLE
        JSR WORK
END:    LDA $37
        ORA #$80
        STA $37
        STA $2000
        PLA
        TAY
        PLA
        TAX
        PLA
        RTI
LATE:   LDA $20
        BEQ END
        CMP #4
        BEQ END
        LDA $3F
        BEQ L2
        JSR BAR
        JSR SPLIT
        JMP L3
L2:     JSR IDLE
L3:     JSR ONLATE
        JMP END
WORK:   JSR PADS
        JSR $F8DF
        DEC $4D
        DEC $4E
        DEC $AE
        LDA #0
        STA $41
        LDA $36
        STA $B2
        LDA #4
        STA $36
        JSR $F2ED
        JSR $8100
        LDA $B2
        STA $36
        JMP $F2ED
SPLIT:  LDA BARP            ; not done by POLL yet: wait for the dot
        BEQ SPRET
        LSR A
        BCC SP0
SPW:    BIT $2002
        BVS SPW
SP0:    LDX #0
        LDY #$FD            ; at most 8400 cycles
SP1:    BIT $2002
        BVS SP2
        INX
        BNE SP1
        INY
        BNE SP1
SP2:    LDX #6              ; to the end of the line
SP3:    DEX
        BNE SP3
        STX BARP
        LDA $37
        STA $2000
SCROLL: LDA $2002
        LDA $39
        STA $2005
        LDA $3A
        STA $2005
SPRET:  RTS
IDLE:   LDA $37
        STA $2000
        JSR SCROLL
        LDX #6
ID1:    LDY #$C5
ID2:    DEY
        BNE ID2
        DEX
        BNE ID1
        JMP SCROLL
'''
POLL = '''
POLLA:  JSR POLL            ; the sound code's loops: over its 8 voices and 4 channels
        CLC
        LDA #$10
        RTS
POLL:   LDA BARP
        BEQ PL9
        BIT $2002
        LSR A
        BCC PL2
        BVS PL9
        INC BARP            ; the last picture's dot is gone
PL9:    RTS
PL2:    BVC PL9
        LDX #6
PL3:    DEX
        BNE PL3
        STX BARP
        LDA $37
        STA $2000
PL4:    LDA $2002
        LDA $39
        STA $2005
        LDA $3A
        STA $2005
        RTS
'''
BARS = '''
BAR:    LDA $37             ; the score bar: left half of the first screen
        AND #$FE
        STA $2000
        LDA #0
        STA $2005
        STA $2005
        LDA #1
        STA BARP
        RTS
'''
SHOTS = '''
        LDY #0              ; the enemy shots that can be shot down
        LDX #$38
ES1:    LDA $05C0,X
        CMP #3
        BCC ES2
        TXA
        STA ESL,Y
        INY
ES2:    TXA
        SEC
        SBC #8
        TAX
        BPL ES1
        STY NES
        TYA
        BNE ES0
        RTS
ES0:    LDY #0
ES3:    LDA $0428,Y
        BMI ES9
        TYA
        ASL A
        TAX
        LDA $0400,X
        CMP #$F0
        BEQ ES9
        CLC
        ADC #4
        STA $00
        LDA $0401,X         ; C is clear
        ADC #4
        STA $01
        TYA
        PHA
        LDY NES
ES4:    LDX ESL-1,Y
        LDA $05C0,X
        BEQ ES8
        LDA $05C2,X
        CLC
        CLV
        ADC #$FE
        BVC ES5
        LDA #0
ES5:    CMP $01
        BEQ ES6
        BCS ES8
ES6:    LDA $05C2,X
        CLC
        ADC #10
        BCC ES7
        LDA #$FF
ES7:    CMP $01
        BCC ES8
        BEQ ES8
        LDA $05C4,X
        CLC
        ADC #$FE
        CMP $00
        BEQ ES7B
        BCS ES8
ES7B:   LDA $05C4,X
        CLC
        ADC #10
        CMP $00
        BCC ES8
        BEQ ES8
        LDA #0
        STA $05C0,X
        LDA #$1A
        STA $0700
        PLA
        TAY
        LDA $0428,Y
        ORA #$80
        STA $0428,Y
        BMI ES9
ES8:    DEY
        BNE ES4
        PLA
        TAY
ES9:    INY
        CPY #10
        BEQ ES10
        JMP ES3
ES10:   RTS
'''
# bank 6 $8008
B6 = '''
COPY:   LDY #0              ; $0300.. -> $0200.., first to last or last to first by turns
        LDA $3F
        BEQ CP1
        LDA #DOTY
        STA $0200
        LDA #DOT
        STA $0201
        LDA #$20
        STA $0202
        LDA #DOTX
        STA $0203
        LDY #4
        LDA $40
        BNE CP1
        LDA #$FC
        STA $40
CP1:    LDA $40
        AND #4
        LDX $48
        BNE BACK
        CMP #0
        BEQ FW1
        JSR $F25C
        LDX #4
        CPX $40
        BNE FW1
        JMP HIDE
FW1:    LDA $0300,X
        STA $0200,Y
        LDA $0301,X
        STA $0201,Y
        LDA $0302,X
        STA $0202,Y
        LDA $0303,X
        STA $0203,Y
        LDA $0304,X
        STA $0204,Y
        LDA $0305,X
        STA $0205,Y
        LDA $0306,X
        STA $0206,Y
        LDA $0307,X
        STA $0207,Y
        TYA
        CLC
        ADC #8
        TAY
        TXA
        CLC
        ADC #8
        TAX
        CPX $40
        BNE FW1
        BEQ HIDE
BACK:   LDX $40
        CMP #0
        BEQ BK1
        DEX
        DEX
        DEX
        DEX
        JSR $F25C
        TXA
        BEQ HIDE
BK1:    TXA
        SEC
        SBC #8
        TAX
        LDA $0304,X
        STA $0200,Y
        LDA $0305,X
        STA $0201,Y
        LDA $0306,X
        STA $0202,Y
        LDA $0307,X
        STA $0203,Y
        LDA $0300,X
        STA $0204,Y
        LDA $0301,X
        STA $0205,Y
        LDA $0302,X
        STA $0206,Y
        LDA $0303,X
        STA $0207,Y
        TYA
        CLC
        ADC #8
        TAY
        TXA
        BNE BK1
HIDE:   TYA                 ; the unused ones go below the screen
        BEQ HI9
HI1:    LDA #$F0
        STA $0200,Y
        INY
        INY
        INY
        INY
        BNE HI1
HI9:    STY $40
        RTS
'''
DRAW = '''
DRAW:   LDA $D8             ; all of it on the screen's page: the quick loop
        ORA $DA
        BNE DS0
        LDX $40
        TAY
        CLC
        LDA ($D0),Y
DR1:    INY
        ADC $D7
        BCS DR3
        CMP #$20
        BCC DR3
        STA $0300,X
        LDA ($D0),Y
        INY
        STA $0301,X
        LDA ($D0),Y
        INY
        STA $0302,X
        LDA ($D0),Y
        INY
        CLC
        ADC $D9
        BCS DR2
        STA $0303,X
        INX
        INX
        INX
        INX
        LDA ($D0),Y
        BPL DR1
        BMI DREND
DR3:    INY
        INY
        INY
DR2:    CLC
        LDA ($D0),Y
        BPL DR1
DREND:  TXA
        SEC
        SBC $40
        STA $D6
        STX $40
        RTS
DS0:    LDX $40             ; partly on it
        LDY #0
DS1:    LDA ($D0),Y
        CMP #$FF
        BEQ DREND
        CLC
        ADC $D7
        STA $DB
        LDA $D8
        ADC #0
        BNE DS3
        LDA $DB
        CMP #$20
        BCC DS3
        INY
        INY
        INY
        LDA ($D0),Y
        CLC
        ADC $D9
        STA $DD
        LDA $DA
        ADC #0
        BNE DS4
        LDA $DB
        STA $0300,X
        LDA $DD
        STA $0303,X
        DEY
        LDA ($D0),Y
        STA $0302,X
        DEY
        LDA ($D0),Y
        STA $0301,X
        INX
        INX
        INX
        INX
        JMP DS5
DS3:    INY
DS5:    INY
        INY
DS4:    INY
        BNE DS1
'''
POS = '''
        LDA $0607,X         ; $D8.$D7 = Y, $DA.$D9 = X of its corner, 0 = the screen's edge
        ASL A
        LDA $0608,X
        ROL A
        TAY
        LDA #0
        ROL A
        STA $D8
        TYA
        SEC
        SBC #$80
        STA $D7
        BCS PO1
        DEC $D8
PO1:    LDA $0605,X
        ASL A
        LDA $0606,X
        ROL A
        TAY
        LDA #0
        ROL A
        STA $DA
        TYA
        SEC
        SBC #$80
        STA $D9
        BCS PO2
        DEC $DA
PO2:    JMP POS2
'''
POSB = '''
POS2:   LDA $DA
        BEQ PQ2
        BPL PQNO            ; right of the screen
        LDA $D9
        CLC
        ADC #MAXX
        BCC PQNO            ; left of it, even its rightmost sprite
PQ2:    LDY $060A,X
        LDA $D8
        BMI PQ3
        BNE PQNO            ; below
        LDA $D7
        CLC
        ADC YTAB,Y
        BCS PQ4
        CMP #$20
        BCC PQNO            ; above
        BCS PQ4
PQ3:    LDA $D7
        CLC
        ADC YTAB,Y
        BCC PQNO
        CMP #$20
        BCC PQNO
PQ4:    TYA
        ASL A
        TAY
        LDA $8C97,Y
        STA $D0
        LDA $8C98,Y
        STA $D1
        JSR DRAW
        LDX $E2
        LDA $D6
        RTS
PQNO:   LDA #0
        STA $D6
        RTS
'''
HIT = '''
HIT:    LDA $03             ; a box that reaches the place of unused shots: the original loop
        CMP #$F1
        BCS HITOLD
        LDX NSH
        BEQ HI3
HT1:    LDY SHL-1,X
        LDA $0401,Y
        CMP $00
        BCC HT2
        CMP $01
        BCS HT2
        LDA $0400,Y
        CMP $02
        BCC HT2
        CMP $03
        BCS HT2
        STX $04
        TYA
        LSR A
        TAX
        LDA $0428,X
        BPL HT3
        LDX $04
HT2:    DEX
        BNE HT1
HI3:    LDY #$14
        LDX $E2
        LDA #0
        RTS
HT3:    ORA #$80
        STA $0428,X
        LDA #0
        CPY #8
        ROL A
        STA $10
        LDX $E2
        LDA #$FF
        RTS
HITOLD: LDY #0
        LDX #$FF
        JMP $8B52
'''
LISTS = '''
LISTS:  LDX #0              ; before the enemies' update: the player shots in flight
        LDY #$12
LI1:    LDA $0400,Y
        CMP #$F0
        BEQ LI2
        TYA
        STA SHL,X
        INX
LI2:    DEY
        DEY
        BPL LI1
        STX NSH
        JMP $8100
'''
CALL = '''
FCOPY:  LDA $36
        PHA
        LDA #6
        STA $36
        JSR $F2ED
        JSR COPY
        PLA
        STA $36
        JMP $F2ED
'''


def extents(prg):
    """Largest Y offset of a sprite in each of the enemies' pictures, and largest X offset in all (table $8C97)."""
    b = prg[0x18000:0x1C000]
    word = lambda a: b[a - 0x8000] | b[a - 0x7FFF] << 8
    ids, first = [], 0xC000
    while 0x8C97 + 2 * len(ids) < first:
        p = word(0x8C97 + 2 * len(ids))
        first = min(first, p)
        ids.append(p)
    my, mx = [], 0
    for p in ids:
        my.append(0)
        while b[p - 0x8000] < 0x80:
            my[-1], mx = max(my[-1], b[p - 0x8000]), max(mx, b[p - 0x7FFD])
            p += 4
        assert b[p - 0x8000] == 0xFF, hex(p)
    return my, mx


def apply(prg, chrrom, pads=0xC276, onlate=None):
    """onlate: routine called at the end of a late NMI (None: nothing)."""
    my, mx = extents(prg)
    fx = lambda a: 0x1C000 + a - 0xC000
    b6 = lambda a: 0x18000 + a - 0x8000
    syms = dict(RAM, PADS=pads, ONLATE=onlate or 0xC2D6, DOT=DOT, DOTX=DOT_X, DOTY=DOT_Y, MAXX=mx)
    for b in STAGE_CHR:
        o = b * 4096 + DOT * 16
        if chrrom[o:o + 16] != b'\xff' * 8 + bytes(8):
            raise SystemExit(f'CHR bank {b:X} tile {DOT:X}: not a filler tile')
        chrrom[o:o + 16] = b'\x80' + bytes(15)
    gap = b'\xff'
    parts = [   # source, address, end, free space or first bytes of the code it replaces
        ('copy', B6, 0x8008, 0x8100, gap),
        ('lists', LISTS, None, 0x8100, gap),
        ('hit', HIT, 0xBE38, 0xBF00, gap),
        ('ytab', 'YTAB: .db ' + ','.join(map(str, my)), None, 0xBF00, gap),
        ('draw', DRAW, 0x864C, 0x8749, bytes([0xAD, 0xD2, 0x00, 0x38, 0xE9, 0x80])),
        ('pos2', POSB, None, 0x8749, None),
        ('pos', POS, 0x875A, 0x8797, bytes([0xBD, 0x0A, 0x06, 0x0A, 0xA8])),
        ('poll', POLL, 0x4008, 0x4100, gap),
        ('bars', BARS, 0xC0C4, 0xC0E0, gap),
        ('nmi', NMI, 0xC15B, 0xC227, bytes([0xA5, 0x42, 0xD0, 0x44, 0x20, 0xFF, 0xC2])),
        ('shots', SHOTS, 0xE9A4, 0xEA49, bytes([0xA0, 0x00, 0x20, 0xE5, 0xEF])),
        ('call', CALL, 0xC0E0, 0xC100, gap)]
    for final in (0, 1, 2):
        end = 0
        for name, src, at, stop, old in parts:
            at = at or end
            known = dict(syms)
            if not final:
                known |= {l.split(':')[0].strip(): 0x9999 for p in parts for l in p[1].splitlines() if ':' in l.split(';')[0]}
            local = {l.split(':')[0].strip() for l in src.splitlines() if ':' in l.split(';')[0]}
            b4 = at < 0x8000
            at += 0x4000 * b4
            code, labels = assemble(src, at, {k: v for k, v in known.items() if k not in local})
            syms |= {k: labels[k] for k in local}
            end = at + len(code)
            if final == 2:
                o = fx(at) if at >= 0xC000 else at - 0x8000 + 0x10000 if b4 else b6(at)
                stop += 0x4000 * b4
                if end > stop:
                    raise SystemExit(f'speed-up {name}: {end - stop} bytes too long')
                if old == gap and set(prg[o:o + len(code)]) != {0xFF} or old not in (gap, None) and prg[o:o + len(old)] != old:
                    raise SystemExit(f'speed-up {name}: wrong original bytes at {at:04X}')
                prg[o:o + len(code)] = code
                print(f'speed-up {name}: ${at:04X}, {stop - end} bytes free')

    def patch(o, old, new):
        if prg[o:o + len(old)] != bytes(old):
            raise SystemExit(f'wrong original bytes at {o:#x}: {prg[o:o + len(old)].hex()}')
        prg[o:o + len(new)] = bytes(new)
    w = lambda n: [syms[n] & 0xFF, syms[n] >> 8]
    patch(fx(0xCA05), [0x20, 0x32, 0xF2], [0x20] + w('FCOPY'))
    patch(fx(0xCA66), [0x20, 0x32, 0xF2], [0x20] + w('FCOPY'))
    patch(fx(0xCAA8), [0x20, 0x00, 0x81], [0x20] + w('LISTS'))
    for a in (0x8184, 0x81C4):                                     # CLC, LDA #$10
        patch(a - 0x8000 + 0x10000, [0x18, 0xA9, 0x10], [0x20] + w('POLLA'))
    patch(b6(0x8B4E), [0xA0, 0x00, 0xA2, 0xFF], [0x4C] + w('HIT') + [0xEA])
    print('SPL=%04X SCR=%04X POL=%04X BAR=%04X' % tuple(syms[n] for n in ('SPLIT', 'SCROLL', 'PL4', 'BAR')))
    return syms


if __name__ == '__main__':
    rom = open(sys.argv[1], 'rb').read()
    prg, ch = bytearray(rom[16:16 + 0x20000]), bytearray(rom[16 + 0x20000:])
    apply(prg, ch)
    open(sys.argv[2], 'wb').write(rom[:16] + prg + ch)
