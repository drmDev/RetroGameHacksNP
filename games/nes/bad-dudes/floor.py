"""Bad Dudes: walking and floor look-ups, rewritten (used by speedup.py).

What was slow: every step of a player asked six times what lies at a place of the level ($C04E -> $F766 -> bank 6 $A009), 750 cycles
each: two bank switches there and two back, a search through a list of floor heights, a list of screens counted through, and only then the
level's map. In the air or walking that was 6,000 cycles for each player.

Here (bank FLOOR at $A000, the level's bank at $8000):
- LOOK: the search through the heights is a table of 256 answers for each part of a level (BANDS: $FF = ask the map), the list of
  screens is one addition (DELTA). 70 cycles.
- MOVE takes the place of bank 13 $982C (one step of a player) with everything it called: $92CE-$98D7, $FC0D, $FC49, $F891. It maps the
  banks once. A place that it has already asked for isn't asked for again, and the two places at the corners only when the kind of floor
  needs them. What it leaves behind: position, $0260 (scroll request), $F2, $C5, $C7, $C8, $CC, $CD; the rest was scratch.
- FIND takes the place of the look-up for everybody else ($F766).
On the roof of the last stage ($04D5 != 0: the picture moves up and down) the game's own code runs: $982C, and a copy of $A009 for it.
One thing is different there. The roof's map is one screen wide, but the picture stands $60 further right, so for the right 96 pixels
the game takes its table's end for a screen at $00A2: high up in a jump (lines $40-$5F) it reads the scratch of the sound and of the sprite
builder at $E2-$F7 as floor, mostly 0 = none, but not always. GARBAGE: always none.

The look-up (all of it from bank 6 $BA89): input Y $0252/3, X $0254/5; stage $02C0, part of it $0241. Result: kind of floor $0251 (0 none,
1 solid, 2 and 4 in the lower/upper half..., 6, 8 water/road), $1F the same one row further down if Y is the last line of a row, $8D the
quarter of the 16x16 cell, $20 the quarter that the next line is in. $BC5C[stage * 4 + part + ($04D5 & 4)] -> pairs (height, kind) at
$BC7C from the ground up: the first pair whose height isn't below Y has the kind; $0F, or the line right above the next lower pair:
ask the map. $BD26 -> $BD2E: (first screen, its number in $BD54) for each part; $BD54: 16 x 15 cells; $BD16: kinds of the cells' numbers.
Past the level's end ($F7E8) X counts as a screen less (stage 1: half a screen).
"""

# LOOK and SETUP only use what the game's own look-up used as scratch, MOVE what $982C used.
ZP = dict(BAND=0x11, MP=0x1C, TYP=0xB2, LXH=0x1F, CELL=0x20, LIMH=0x8D, DELTA=0x04D0,
          NY=0xA2, NYH=0xA3, NX=0xA4, NXH=0xA5, FY=0xA6, FX=0xA7, Y0=0xA8, Y0H=0xA9, T0=0xAA, KIND=0xAB, HELD=0xAC, CHG=0xAD, TMP=0xAE,
          T15=0xF4, DIR=0xF1, DY=0xF2, DX=0xF3)

# tables and code of the bank; {..} are filled in below
CODE = """
    JMP MOVE
    JMP FIND

; Y = line, X = column (low), A = column (high) -> A = kind of floor. CELL and MP stay as they are for the row below.
LOOK:
    STA LXH
    LDA (BAND),Y
    BPL lk_e
    TYA
    AND #$F0
    ORA HI4,X
    STA CELL
    LDA LXH
    CMP LIMH
    BCS lk_far
lk_1:
    ADC DELTA
    TAX
    LDA SCRL,X
    STA MP
    LDA SCRH,X
    STA MP+1
    LDY CELL
    LDA (MP),Y
    TAY
    LDA (TYP),Y
lk_e:
    CMP #8
    BEQ lk_8
    RTS
lk_8:                       ; stage 1, from its third part on: the road is solid
    LDY $02C0
    CPY #1
    BNE lk_8e
    LDY $04D3
    CPY #3
    BCC lk_8e
    LDA #1
lk_8e:
    RTS
lk_far:                     ; past the end?
    LDY $02C0
    TXA
    CMP LIML,Y
    LDA LXH
    BCC lk_1
    CPY #1
    BEQ lk_half
    SBC #1
    CLC
    BCC lk_1
lk_half:
    LDA CELL                ; half a screen back
    EOR #$08
    STA CELL
    TXA
    ASL A
    LDA LXH
    SBC #0
    CLC
    BCC lk_1

; which stage and part: the tables for LOOK; the level's bank at $8000
SETUP:
    LDX $02C0
    TXA
    ASL A
    ASL A
    ADC $0241
    TAY
    LDA DELTAS,Y
    STA DELTA
    LDA BANDH,Y
    STA BAND+1
    LDA #0
    STA BAND
    LDA LIMHS,X
    STA LIMH
    LDA TYPL,X
    STA TYP
    LDA TYPH,X
    STA TYP+1
    LDY LEVB,X
    LDX #6
    STX $05C0
    SEI
    STX $8000
    STY $8001
    CLI
    NOP                     ; (BLOCKED in sprites.py)
    RTS

; the look-up for everybody but the players
FIND:
    LDA $04D5
    BNE fi_roof
    JSR SETUP
    LDY $0252
    LDX $0254
    LDA $0255
    JSR LOOK
    STA $0251
    LDA $0254
    AND #8
    BEQ fi_1
    LDA #1
fi_1:
    STA $8D                 ; (was LIMH)
    LDA $0252
    AND #8
    BEQ fi_2
    LDA #2
    ORA $8D
    STA $8D
fi_2:
    RTS
fi_roof:
    LDX $02C0
    LDY LEVB,X
    LDX #6
    JSR $F758
    LDY $02C0
    LDA $0254
    STA $04D0
    LDA $0255
    STA $04D1
    CMP LIMHS,Y
    BCC fi_3
    LDA $0254
    CMP LIML,Y
    BCC fi_3
    DEC $0255               ; (it is never stage 1 there)
fi_3:
    JSR $BA89
    LDA $04D0
    STA $0254
    LDA $04D1
    STA $0255
    RTS

; the cell Y of the screen ($11), for the copy of the game's look-up ($BBA9, $BBBB)
GARBAGE:
    LDA $12
    BNE ga_1
    CPY #$40
    BCC ga_1
    CPY #$5E
    BCS ga_1
    LDA #0
    BEQ ga_2
ga_1:
    LDA ($11),Y
ga_2:
    STA $B2
    RTS
GARBAGE2:                   ; the one below it
    LDA $B2
    PHA
    JSR GARBAGE
    STA $B3
    PLA
    STA $B2
    RTS

; one step of the player in the main record: DIR bit 7 up, bit 6 left; DY, DX: how far
MOVE:
    JSR SETUP
    SEC
    LDA $02A4
    SBC #1
    STA Y0
    LDA $02A5
    SBC #0
    STA Y0H
    LDA #0
    STA CHG
; where to: the line, between $02B2 and $02B3
    BIT DIR
    BMI mv_up
    CLC
    LDA Y0
    ADC DY
    TAY
    LDA Y0H
    ADC #0
    CPY $02B3
    BCC mv_y
mv_yb:
    LDY $02B3
    LDA #0
    BEQ mv_y
mv_up:
    LDA Y0
    SEC
    SBC DY
    TAY
    LDA Y0H
    SBC #0
    BNE mv_yb
    CPY $02B2
    BCC mv_yb
mv_y:
    STY NY
    STA NYH
; the column, between the level's borders $02B4/5 and $02B6/7 with their margins
    BIT DIR
    BVS mv_left
    CLC
    LDA $02A6
    ADC DX
    STA NX
    LDA $02A7
    ADC #0
    STA NXH
    CLC
    LDA NX
    ADC $02B1
    TAX
    LDA NXH
    ADC #0
    CPX $02B6
    SBC $02B7
    BMI mv_x
    SEC
    LDA $02B6
    SBC $02B1
    STA NX
    LDA $02B7
    SBC #0
    STA NXH
    JMP mv_x
mv_left:
    SEC
    LDA $02A6
    SBC DX
    STA NX
    LDA $02A7
    SBC #0
    STA NXH
    CLC
    LDA $02B4
    ADC $02B0
    TAX
    LDA $02B5
    ADC #0
    STA TMP
    STX HELD
    LDA NX
    CMP HELD
    LDA NXH
    SBC TMP
    BPL mv_x
    STX NX
    LDA TMP
    STA NXH
mv_x:
; the floor here and there
    LDY Y0
    LDX $02A6
    LDA $02A7
    JSR LOOK
    STA T0
    LDY NY
    LDX NX
    LDA NXH
    JSR LOOK
    STA KIND
; a row further down (0), the same (1), further up (2)
    LDA NY
    EOR Y0
    AND #$F0
    BNE mv_fy
    LDA NYH
    CMP Y0H
    BNE mv_fy
    LDA #1
    BNE mv_fy1
mv_fy:
    LDX NY
    LDY NYH
    LDA HI4,X
    ORA SH4,Y
    STA TMP
    LDX Y0
    LDY Y0H
    LDA HI4,X
    ORA SH4,Y
    CMP TMP
    BEQ mv_fy2
    LDA #0
    ROL A
    ASL A
    BCC mv_fy1
mv_fy2:
    LDA #1
mv_fy1:
    STA FY
; a column to the right (0), the same (1), to the left (2)
    LDA NX
    EOR $02A6
    AND #$F0
    BNE mv_fx
    LDA NXH
    CMP $02A7
    BNE mv_fx
    LDA #1
    BNE mv_fx1
mv_fx:
    LDX NX
    LDY NXH
    LDA HI4,X
    ORA SH4,Y
    STA TMP
    LDX $02A6
    LDY $02A7
    LDA HI4,X
    ORA SH4,Y
    CMP TMP
    BEQ mv_fx2
    LDA #0
    ROL A
    ASL A
    BCC mv_fx1
mv_fx2:
    LDA #1
mv_fx1:
    STA FX

; $93AC: kinds 4 and 6 within the same cell
    LDA KIND
    BEQ mv_t0               ; (most often)
    CMP #4
    BEQ mv_k4
    CMP #6
    BNE mv_t0
    LDA FY
    AND FX
    LSR A
    BCC mv_t0
    LDA NY
    AND NX
    AND #8
    BEQ mv_dj
    LDA Y0
    AND #$0F
    CMP #7
    BCS mv_dj
    LDA $02A6
    AND #8
    BEQ mv_dj
    BNE mv_y7
mv_k4:
    LDA FY
    AND FX
    LSR A
    BCC mv_t0
    LDA NY
    AND #8
    BEQ mv_dj
    LDA Y0
    AND #8
    BNE mv_dj
mv_y7:                      ; to line 7 of his row
    LDA Y0
    AND #$F0
    ORA #7
mv_ys:
    STA NY
    LDA Y0H
    STA NYH
    INC CHG
mv_dj:
    JMP DONE

; $9588: the kind he stands in
mv_t0:
    LDA T0
    CMP #6
    BNE mv_t4
    LDA FY
    BNE mv_kinds
    LDA Y0
    AND #8
    BNE mv_kinds
    LDA $02A6
    AND #8
    BEQ mv_kinds
    LDA Y0
    AND #7
    CMP #7
    BNE mv_y7
    LDA $02A9
    AND #$7F
    CMP #$18
    BEQ mv_dj
    BNE mv_y7
mv_t4:
    CMP #4
    BNE mv_kinds
    LDA Y0
    AND #8
    BNE mv_kinds
    LDA FY
    BEQ mv_y7
    CMP #2
    BEQ mv_kinds
    LDA NY
    AND #8
    BNE mv_y7

; $95F7: the kind he comes to
mv_kinds:
    LDA KIND
    AND #$0F
    CMP #$0A
    BCS mv_dj
    TAX
    LDA KINDL,X
    STA TMP
    LDA KINDH,X
    STA TMP+1
    LDA #0
    STA HELD
    JMP (TMP)

K_1:                        ; solid
    JSR DOWN
    JSR UP
    JSR RIGHT
    JSR LEFT
    JMP DONE

K_2:
    LDX FY
    LDA RIDE,X
    STA $C7
    CPX #0
    BNE K_0
    LDA Y0
    AND #$0F
    CMP #$0F
    BNE K_3
    LDA $02A9
    AND #$7F
    CMP #$18
    BNE K_3
    LDA #$FF
    STA $C7
    BNE K_0
K_3:
    JSR DOWN
K_0:
    JMP DONE

K_4:
    LDA FY
    CMP #2
    BEQ K_0
    TAX
    LDA NY
    AND #8
    BEQ K_0
    CPX #0
    BEQ k4_dn
    LDA Y0
    AND #8
    BNE K_0
    JMP mv_y7
k6_0:
    JMP DONE
k4_dn:
    LDA Y0
    ORA #$0F
    CLC
    ADC #8
    STA NY
    LDA Y0H
    ADC #0
    STA NYH
    INC CHG
    JMP DONE

K_6:
    LDA FY
    BNE k6_0
    LDA NY
    AND #8
    BNE k6_1
    LDA NX
    AND #8
    BNE k6_0
k6_1:
    LDA $02A9
    AND #$7F
    CMP #$18
    BNE k6_2
    LDA $02A6
    AND #8
    BNE k6_2
    LDA Y0
    AND #$0F
    CMP #$0F
    BEQ k6_0
k6_2:
    LDA NY                  ; (DOWN changes it)
    AND NX
    AND #8
    STA TMP
    JSR DOWN
    LDA TMP
    BEQ k6_0
    CLC
    LDA NY
    ADC #8
    STA NY
    BCC k6_3
    INC NYH
k6_3:
    INC CHG
    JMP DONE

; $947E: down into the next row: stop on the last line of this one
DOWN:
    LDA FY
    BNE dn_x
    LDA T0
    CMP #6
    BEQ dn_stay
    JSR WALLY
    BCC dn_x
    LDA Y0
    ORA #$0F
dn_s:
    STA NY
    LDA Y0H
    STA NYH
    INC CHG
dn_x:
    RTS
dn_stay:
    LDA Y0
    JMP dn_s
; $94C9: up into the next row: stop on the first line of this one
UP:
    LDA FY
    CMP #2
    BNE dn_x
    JSR WALLY
    BCC dn_x
    LDA Y0
    AND #$F0
    JMP dn_s

; kinds 1 and 2: only stop if there is something straight above/below him too (C = 1: stop)
WALLY:
    LDA KIND
    CMP #1
    BEQ wy_1
    CMP #2
    BNE wy_stop
wy_1:
    LDA FX
    CMP #1
    BEQ wy_stop
    INC CHG
    LDY NY
    LDX $02A6
    LDA $02A7
    JSR LOOK
    LDX FY
    BNE wy_up
    CMP #1
    BEQ wy_stop
    CMP #2
    BEQ wy_stop
    CMP #3
    BEQ wy_stop
    BNE wy_go
wy_up:
    CMP #1
    BEQ wy_stop
    CMP #4
    BEQ wy_stop
    CMP #6
    BEQ wy_stop
wy_go:
    LDA #2
    STA HELD                ; the column will stop him instead
    CLC
    RTS
wy_stop:
    SEC
    RTS

; $950B: to the right into the next column: stop on the last one of this
RIGHT:
    LDA FX
    BNE dn_x
    JSR WALLX
    BCC rt_x
    LDA $02A6
    ORA #$0F
rt_s:
    STA NX
    LDA $02A7
    STA NXH
    INC CHG
rt_x:
    RTS
; $9547
LEFT:
    LDA FX
    CMP #2
    BNE rt_x
    LDA T0
    CMP #6
    BEQ lf_stay
    JSR WALLX
    BCC rt_x
    LDA $02A6
    AND #$F0
    JMP rt_s
lf_stay:
    LDA $02A6
    JMP rt_s

WALLX:
    LDA KIND
    CMP #1
    BEQ wx_1
    CMP #2
    BNE wy_stop
wx_1:
    LDA FY
    CMP #1
    BEQ wy_stop
    LDA HELD
    BNE wy_stop
    INC CHG
    LDY Y0
    LDX NX
    LDA NXH
    JSR LOOK
    CMP #1
    BEQ wy_stop
    CLC
    RTS

; $97F5: how far the picture has to scroll for him
DONE:
    LDA $90
    BNE dn_no
    LDA $02A3
    BMI dn_left
    LDA $02B1
    EOR #$FF
    CLC
    ADC $0202
    TAX
    LDA $0203
    ADC #0
    CPX NX
    SBC NXH
    BPL dn_no
    TXA
    SEC
    SBC NX
    EOR #$FF
    CLC
    ADC #1
    AND #$7F
    JMP dn_sc
dn_left:
    CLC
    LDA $0202
    ADC $02B0
    STA TMP
    LDA $0203
    ADC #0
    STA HELD
    LDA NX
    SEC
    SBC TMP
    TAX
    LDA NXH
    SBC HELD
    BPL dn_no
    TXA
    EOR #$FF
    CLC
    ADC #1
    ORA #$80
    BNE dn_sc
dn_no:
    LDA #0
dn_sc:
    STA $0260
    LDA NX
    STA $02A6
    LDA NXH
    STA $02A7
    CLC
    LDA NY
    ADC #1
    STA $02A4
    LDA NYH
    ADC #0
    STA $02A5
; $9788: what he stands on now
    LDA CHG
    BEQ dn_same
    LDY NY
    LDX NX
    LDA NXH
    JSR LOOK
    STA KIND
dn_same:
    LDA KIND
    AND #$0F
    STA $CC
    LDY NY
    LDA (BAND),Y
    BMI dn_map
    LDA #0                  ; not from the map: nothing below
    BEQ dn_15
dn_map:
    TYA
    AND #$0F
    CMP #$0F
    BNE dn_row
    CLC
    LDA CELL
    ADC #$10
    TAY
    LDA (MP),Y
    TAY
    LDA (TYP),Y
    CMP #8
    BNE dn_15
    JSR lk_8
    JMP dn_15
dn_row:
    LDA KIND
dn_15:
    LDY $02C0
    CPY #4
    BNE dn_n4
    LDY NY                  ; train stage: the ground
    CPY #$BF
    BNE dn_n4
    LDA #8
dn_n4:
    STA T15
    LDY FY
    CPY #2
    BEQ dn_f0               ; on his way up: he doesn't land
    CMP #0
    BEQ dn_f0
    CMP #1
    BEQ dn_f8
    CMP #8
    BEQ dn_f8
    CMP #9
    BEQ dn_f8
    TAY
    LDA NY
    AND #$0F
    CPY #2
    BEQ dn_l15
    CPY #3
    BEQ dn_l15
    CPY #4
    BEQ dn_l7
    CPY #6
    BNE dn_f0
    CMP #7
    BNE dn_l6
    LDA NX
    AND #8
    BNE dn_f8
    BEQ dn_f0
dn_l6:
    CMP #$0F
    BNE dn_f0
    LDA NX
    AND #8
    BEQ dn_f8
    BNE dn_f0
dn_l7:
    CMP #7
    BEQ dn_f8
    BNE dn_f0
dn_l15:
    CMP #$0F
    BEQ dn_f8
dn_f0:
    LDA #0
    BEQ dn_f
dn_f8:
    LDA #$80
dn_f:
    ORA T15
    STA DY
    LDA NX
    AND #8
    ASL A
    ORA DY
    STA DY
    LDA $02A4               ; (his line + 1)
    AND #8
    ASL A
    ASL A
    ORA DY
    STA DY
    LDA $02C0               ; $985E
    CMP #4
    BNE dn_e
    LDA DY
    AND #$8F
    CMP #$83
    BNE dn_e
    LDA $02A4
    CMP #$61
    BCC dn_e
    LDA DY
    AND #$7F
    STA DY
dn_e:
    LDA DY
    AND #$0F
    STA $CD
    LDA #0
    STA $C5
    LDA $C7
    STA $C8
    LDX #6
    LDY #13
    STX $05C0
    SEI
    STX $8000
    STY $8001
    CLI
    NOP                     ; (BLOCKED in sprites.py)
    RTS

RIDE:
    .db 1, 2, 0
KINDL:
    .db <K_0, <K_1, <K_2, <K_3, <K_4, <K_0, <K_6, <K_0, <K_1, <K_1
KINDH:
    .db >K_0, >K_1, >K_2, >K_3, >K_4, >K_0, >K_6, >K_0, >K_1, >K_1
"""


def bands(b6, conf):
    """The answers for all 256 lines in one part of a stage (conf = stage * 4 + part): kind, or $FF = the map."""
    out = bytearray()
    t = lambda a: b6[(a - 0xA000) & 0x1FFF]
    for y in range(256):
        x, last = t(0xBC5C + conf) * 2, conf
        while t(0xBC7C + x) > y:
            last = t(0xBC7C + x)
            x += 2
        kind = t(0xBC7C + x + 1)
        out.append(0xFF if (last - 1) & 0xFF == y or kind == 0x0F else kind)
        assert out[-1] == 0xFF or kind < 0x80
    return bytes(out)


def tables(rom_bank, stage_banks, limits):
    """bank 6 -> (name -> bytes), all for SETUP and LOOK."""
    b6 = rom_bank(6)
    w = lambda a: b6[a - 0xA000] | b6[a - 0x9FFF] << 8
    pages, bandh, delta = [], [], []
    for conf in range(32):
        p = bands(b6, conf)
        if p not in pages:
            pages.append(p)
        bandh.append(pages.index(p))
        stage, part = conf >> 2, conf & 3
        i = b6[0xBD26 - 0xA000 + stage] + (0 if stage == 1 else part)
        first, base = b6[0xBD2E - 0xA000 + 2 * i], b6[0xBD2F - 0xA000 + 2 * i]
        delta.append((base - first) & 0xFF)
    scr = [w(0xBD54 + 2 * (i & 0x7F)) for i in range(256)]
    typ = [w(0xBD16 + 2 * s) for s in range(8)]
    return dict(pages=pages, BANDH=bandh, DELTAS=bytes(delta), SCRL=bytes(s & 0xFF for s in scr), SCRH=bytes(s >> 8 for s in scr),
                TYPL=bytes(t & 0xFF for t in typ), TYPH=bytes(t >> 8 for t in typ), LEVB=bytes(stage_banks[:8]),
                LIML=bytes(limits[0:16:2]), LIMHS=bytes(limits[1:16:2]),
                HI4=bytes(i >> 4 for i in range(256)), SH4=bytes(i << 4 & 0xF0 for i in range(256)))


def build(rom_bank, assemble, number):
    """The whole bank (8 KB), and its symbols. rom_bank(n) = one of the original banks (14, 15: the fixed ones)."""
    b15, b14, b6 = rom_bank(15), rom_bank(14), rom_bank(6)
    t = tables(rom_bank, b14[0x8F6:0x8FE], b15[0x17E8:0x17F8])
    bank = bytearray(b'\xFF' * 0x2000)
    copy = (0xBA89, 0xBE16)                                 # the game's own look-up with its tables, for the roof
    bank[copy[0] - 0xA000:copy[1] - 0xA000] = b6[copy[0] - 0xA000:copy[1] - 0xA000]
    pos = copy[0] & 0xFF00
    syms = dict(ZP)
    for i, p in enumerate(t['pages']):                      # pages from the end down
        pos -= 0x100
        bank[pos - 0xA000:pos - 0x9F00] = p
    first = pos
    n = len(t['pages'])
    t['BANDH'] = bytes((first >> 8) + n - 1 - i for i in t['BANDH'])
    for name in ('HI4', 'SH4', 'SCRL', 'SCRH'):
        pos -= 0x100
        bank[pos - 0xA000:pos - 0x9F00] = t[name]
        syms[name] = pos
    top = pos
    pos = copy[1]
    for name in ('BANDH', 'DELTAS', 'TYPL', 'TYPH', 'LEVB', 'LIML', 'LIMHS'):
        bank[pos - 0xA000:pos - 0xA000 + len(t[name])] = t[name]
        syms[name] = pos
        pos += len(t[name])
    assert pos < 0xBFFF
    code, syms = assemble(CODE, 0xA000, syms)
    assert 0xA000 + len(code) <= top, f'floor code: {len(code)} bytes, room for {top - 0xA000}'
    bank[:len(code)] = code
    for addr, var, name in ((0xBBA9, 0xB2, 'GARBAGE'), (0xBBBB, 0xB3, 'GARBAGE2')):
        o = addr - 0xA000
        assert bank[o:o + 4] == bytes([0xB1, 0x11, 0x85, var])
        bank[o:o + 4] = bytes([0x20, syms[name] & 0xFF, syms[name] >> 8, 0xEA])
    bank[0x1FFF] = number
    return bytes(bank), syms, (len(code), top - 0xA000)
