"""Speed-ups of the original game's code (imported by make_tmnt3_coop.py; the sprites are in sprites.py): same result, fewer cycles.

All game logic runs in the NMI. When it needs more than about 29780 cycles, the next NMI finds it busy ($24) and a whole frame is lost.
On the recorded play tests that was 1 frame in 62, in the worst second every other one; now it is 1 in 21000 (worst second: 57 of 60).
Cycles saved in the frames that took more than 27000 (average 29300, now 20200): sprites 4700, the enemies' loop 1950, their steps 1530,
the players' floor look-ups 320, level updates 300, pads 170, shadows 160.

Parts (names as in `places`, which has the addresses; what a part replaces must have the CRC given there)
- ELOOP, RARE, BIG0, BIG, SETUP, FAR, BLIST: the loop over the 8 enemies (21:$D9B1, 3E:$8478, $8582, $85AC, $95D0). The game took every enemy
  through four routines and saved, mapped and restored the banks for each. Now pair $22, which has most of their code, stays mapped; only
  the others are mapped for their own calls: states 0 ($20), types from $70 ($2C), from $C0 ($2A), $05D9 bit 5 ($24).
  ETAB, ETAB8, BTAB (3E:$8478): where each type's list of routines starts (from 21:$DEBE, $DF7A, $DF5C).
- SHADOW (21:$DCD1).
- SCROLL (21:$DAE6): moves the enemies with the screen; when it doesn't scroll there is nothing to add.
- PHYS, MOVE, MOVEW, HIT (23:$D00B, $D1C7, $D357, $D4AE): an enemy's step, in one go for one who is on the screen, whole and not over a hole.
  All others take the game's own code, moved to 1F:$D610 (SLOWT, SLOWT2). A place with plain floor is remembered (KX, KY, KS) and not
  looked up again before the enemy leaves its 8x8 cell; KCHK forgets them all when the camera's screen, the map or the terrain table changes.
- TERR (3E:$8641 -> 3F:$E701): the terrain look-up, four routines and their bank switches in one. Not from $E700: the last byte of a drum sample.
- PADS (3F:$F8E8): the game reads the pads twice, because a sample's memory fetches can spoil a read; now only while a sample plays.
- MAIN, SCRUP (3F:$FAD2, $FAC9): the level's new columns and rows are only asked for when there are some ($80-$83 bit 7).

For changes: the game knows the mapped pair from the byte at $A000, and a late NMI's sound tick puts back that pair (see SAVE and FIX in
sprites.py), so nothing else may be mapped while our code runs; and $E9 is written before $8000, because interrupts set $8000 from it.

Proof (`python tools/common/nesim.py tmnt3-nes <mode>`, a simulator of the console; the game's facts for it are in tools/tmnt3-nes/nesim.txt):
`lock` (all recorded frames, old and new version side by side), `fuzz` (the same with random enemies), `play` (the whole game, power-on to THE
END, by a bot) must say 0 differences, `lock` also that no frame got slower; `nest` (interrupts at random instructions) no other trouble than
for the old version; `bench` counts the lost frames of the recordings, `run` those of the bot's games. tools/tmnt3/fullrun.lua: the bot in BizHawk.
"""
import os
import zlib

from d6502 import OPS, SIZE
from sprites import link

# Our RAM. Zero page: a moving enemy's new fractions and depth (XS, YS, YL), the place of the map where he found plain floor (KX,X KY,X: 8x8 cell | 1 + carry,
# 0 = none; KS,X = the screen, as $0E), and the map that this is right for (LASTX...: $7C, $7E, $86, $8C ^ $8D). $58-$CF is cleared when a level starts.
RAM = dict(XS=0x9C, YS=0x9D, YL=0x9E, KX=0xC0, KY=0xC8, KS=0x03C4, LASTX=0x9F, LASTY=0xA6, LASTM=0x72, LASTC=0x73)

# --- 3E: the enemies' loop. $20/$21 is mapped when it is called and when it returns, in between pair $22 stays at hand.
ELOOP = """
el_2c:   STA $076C           ; types $70-$7E: pair $2C
         LDA #$2C
         JSR MAP
         JSR BLIST
         JSR M22
         JMP el_b
el_ko1:  JMP el_ko
el_odd1: JMP el_odd
el_big1: JMP el_big
el_hi:   CPY #$C0
         BCS el_big1
         CPY #$80
         LDA $0531,X
         BCS el_80
         BNE el_2c
el_sp:   STA $076C           ; state 0: it is set up, by code in bank $21
         JSR SETUP
         JMP el_b
el_s0:   CPY #5
         BCS el_sp
         JMP el_51
el_80:   STA $076C
         CLC
         ADC ETAB8-$80,Y
         ASL A
         TAY
         LDA $A1F1,Y
         STA $0A
         LDA $A1F2,Y
         JMP el_7
el_ice:  DEC $0689,X
         JMP el_t1
el_6:    LDA $A101,Y
         STA $0A
         LDA $A102,Y
         CLC
         BCC el_7

ELOOP:   LDA #$22
         JSR MAP
         LDX #7
el_1:    LDA $0629,X
         BEQ el_2
         DEC $0629,X
el_2:    DEC $05B1,X
         DEC $05B9,X
         LDA $05D9,X
         AND #$20
         BNE el_odd1
         LDY $0529,X
         BEQ el_t1
         CPY #$70
         BCS el_hi
         CPY #4
         BEQ el_3
         LDA $05D1,X
         AND #$40
         BNE el_ko1
el_3:    LDA $0531,X
         BEQ el_s0
         LDA $78
         BMI el_4
         LDA #0
         STA $0689,X
         BEQ el_5
el_4:    LDA $0689,X
         BNE el_ice
el_5:    LDA $0531,X
el_51:   STA $076C
         CLC                 ; the type's list of routines in bank $22, one for each state
         ADC ETAB,Y
         ASL A
         TAY
         BCS el_6
         LDA $A001,Y
         STA $0A
         LDA $A002,Y
el_7:    STA $0B
         JSR el_j
el_b:    LDA $076C           ; types 5-$7F that were in state 0, being set up, don't move yet
         BNE el_ph
         LDY $0529,X
         CPY #$80
         BCS el_ph
         CPY #5
         BCS el_sh
el_ph:   JSR PHYS
el_sh:   JSR SHADOW
el_t:    LDY $0529,X
el_t1:   LDA $0539,X
         BNE ta_off
         CPY #$50
         BCS ta_2
         LDA $0498,X
         CMP $04C6,X
         LDA $0541,X
         SBC #0
         BNE ta_far
ta_2:    LDA $05D1,X
         AND #$40
         BNE ta_ko
ta_3:    TYA
         BEQ ta_n
         CPY #$70
         BCS ta_n
         CPY #4
         BEQ ta_n
         LDA $0788
         ORA $0621,X
         BNE ta_n
         ASL $0609,X
         LSR $0609,X
         LDA $05C9,X
         AND #$EF
         STA $05C9,X
ta_n:    DEX
         BMI el_x
         JMP el_1
el_x:    LDA #$20
         JMP MAP
el_j:    JMP ($000A)
SLOWT2:  LDA #$1E
         JSR MAP
         JSR SLOW2
         JMP M22

ta_far:  JSR FAR
         JMP ta_2
ta_off:  CPY #$50
         BCS ta_o2
         JSR FAR
ta_o2:   LDA $05C9,X
         AND #$7F
         STA $05C9,X
         LDA #$80
         STA $0631,X
ta_h:    LDA $0402,X
         ORA #$80
         STA $0402,X
         BNE ta_3
ta_ko:   LDA $0498,X
         CMP $04B6,X
         LDA $0541,X
         SBC $0549,X
         BNE ta_h
         BEQ ta_3
"""

RARE = """
el_odd:  LDA #$24
         JSR MAP
         JSR $A001
         LDA #$20
         JSR MAP
         JSR $DE03
         JSR $DCD1
         JSR M22
         LDY $0529,X
         LDA $0539,X
         BNE el_o1
         JMP ta_2
el_o1:   JMP ta_o2
el_ko:   LDA $05D1,X
         AND #$BF
         STA $05D1,X
         LDY #4
         TYA
         STA $0529,X
         LDA #1
         STA $0531,X
         STA $05A9,X
         JMP el_3
SLOWT:   LDA #$1E
         JSR MAP
         JSR SLOW
         JMP M22
"""

BIG0 = """
el_big:  LDA $0531,X         ; types from $C0 on
         BNE el_b0
         JSR SETUP
el_tj:   JMP el_t
el_b0:   JMP el_b1
"""

BIG = """
el_b1:   LDA #$2A
         JSR MAP
         JSR $A001
         JSR M22
         JSR PHYSB
         JSR SHADOW
         LDA $0541,X
         ORA $0539,X
         BEQ el_b2
         LDA #$2A
         JSR MAP
         JSR $CEE1           ; gone from the screen?
         JSR M22
el_b2:   JMP el_t
"""

SETUP = """
SETUP:   LDA #$20
         JSR MAP
         JSR $DB99
M22:     LDA #$22
         JMP MAP
"""

FAR = """
FAR:     LDA $05E1,X
         AND #$10
         BNE fa_x
         LDA $05D1,X
         AND #$30
         CMP #$10
         BEQ fa_x
         LDA $05D1,X
         AND #$CF
         ORA #$20
         STA $05D1,X
fa_x:    RTS
"""

# 2D: calls the routine for the state of a type from $70 on, with Y as the game leaves it
BLIST = """
BLIST:   LDA $0529,X
         ASL A
         TAY
         LDA BTAB-$E0,Y
         STA $08
         LDA BTAB-$DF,Y
         STA $09
         LDA $0531,X
         ASL A
         TAY
         DEY
         LDA ($08),Y
         STA $0B
         DEY
         LDA ($08),Y
         STA $0A
         INY
         JMP ($000A)
"""

# an enemy's shadow goes with it, or is hidden (21:$DCD1)
SHADOW = """
SHADOW:  LDA $0529,X
         BEQ sh_2
         LDA $047A,X
         STA $048A,X
         LDA $0498,X
         STA $04A8,X
         LDA $0539,X
         ORA $0541,X
         ORA $0549,X
         BNE sh_2h
         LDA $05D1,X
         ASL A
         BMI sh_2h
         LDA $0412,X
         BCS sh_1
         LDY $05C1,X
         BPL sh_h
         EOR $0402,X         ; bit 6 is the enemy's
         AND #$BF
         EOR $0402,X
sh_1:    AND #$7F
sh_3:    TAY
         AND #$3B
         BNE sh_s
         TYA
sh_4:    STA $0412,X
         LDA $A3
         BMI sh_a3
         RTS
sh_2h:   LDA $0412,X
sh_h:    ORA #$80
         BNE sh_3
sh_2:    LDA $0412,X
         JMP sh_3
sh_s:    TYA
         STA $0412,X
         AND #$1B
         BNE sh_x
         TYA                 ; bit 5: hidden
         ORA #$80
         BNE sh_4
sh_x:    LDA #$20            ; a splash: the game's own code
         JSR MAP
         JSR $DD23
         LDA #$22
         JMP MAP
sh_a3:   LDA $0430,X
         BEQ sh_r
         LDA $04C6,X
         CMP #$20
         LDA #$0A
         BCS sh_p
         LDA #$5D
sh_p:    STA $0430,X
sh_r:    RTS
"""

# --- 21: moves the enemies with the screen ($DAE6); when it doesn't scroll there is nothing to add
SCROLL = """
ESTART:  JSR $C6FE           ; (its bank is mapped already)
         JSR SCROLL
         JSR kca
         JMP ELOOP
SCROLL:  LDX #7
         LDA $79
         ORA $7A
         BNE sg_
sn_1:    LDA $0529,X
         BEQ sn_n
         LDA $0531,X
         BEQ sn_n
         LDA $0541,X
         BMI sn_neg
sn_2:    ORA $0539,X
         BNE sn_off
         LDA $0402,X         ; bit 7 = bit 5
         ASL A
         ASL A
         EOR $0402,X
         BPL sn_n
         LDA $0402,X
         EOR #$80
         STA $0402,X
sn_n:    DEX
         BPL sn_1
         RTS
sn_neg:  CMP #$FE
         BNE sn_2
         LDA #$FF
         STA $0541,X
sn_off:  LDA $0402,X
         ORA #$80
         STA $0402,X
         BNE sn_n
sg_:     LDY #0              ; $08/$09 = -$79, $0A/$0B = -$7A
         LDA #0
         SEC
         SBC $79
         BPL sg_a
         DEY
sg_a:    STA $08
         STY $09
         LDY #0
         LDA #0
         SEC
         SBC $7A
         BPL sg_b
         DEY
sg_b:    STA $0A
         STY $0B
sg_1:    LDA $0529,X
         BEQ sg_n
         LDA $0531,X
         BEQ sg_n
         LDA $79
         BEQ sg_y
         LDA $047A,X
         CLC
         ADC $08
         STA $047A,X
         LDA $0539,X
         ADC $09
         STA $0539,X
         BPL sg_y
         CMP #$FE
         BNE sg_y
         LDA #$FF
         STA $0539,X
sg_y:    LDA $7A
         BEQ sg_y0
         LDA $0498,X
         CLC
         ADC $0A
         STA $0498,X
         LDA $0541,X
         ADC $0B
         STA $0541,X
         BPL sg_ok
         BMI sg_neg
sg_y0:   LDA $0541,X
         BMI sg_neg
sg_ok:   ORA $0539,X
         BNE sg_off
         LDA $0402,X
         ASL A
         ASL A
         EOR $0402,X
         AND #$80
         EOR $0402,X
         STA $0402,X
sg_n:    DEX
         BPL sg_1
         RTS
sg_neg:  CMP #$FE
         BNE sg_ok
         LDA #$FF
         STA $0541,X
sg_off:  LDA $0402,X
         ORA #$80
         STA $0402,X
         BNE sg_n
"""

# is it still the same map? If not: forget where there was plain floor
KCHK = """
KCN:     LDA $7C
         CMP LASTX
         BNE KCN_1
         LDA $7E
         CMP LASTY
         BNE KCN_1
         LDA $86
         CMP LASTM
         BNE KCN_1
         LDA $8C
         EOR $8D
         CMP LASTC
         BEQ KCN_x
KCN_1:   LDA $7C
         STA LASTX
         LDA $7E
         STA LASTY
         LDA $86
         STA LASTM
         LDA $8C
         EOR $8D
         STA LASTC
         LDA #0
         LDY #7
KCN_2:   STA KX,Y
         DEY
         BPL KCN_2
KCN_x:   RTS
"""
SCROLL += KCHK.replace('KCN', 'kca')

# --- 23: an enemy's step ($D00B, $D1C7-$D279, $D357-$D3A6, $D4AE-$D5DD)
PHYS = """
PHYSB:   JSR kcb             ; types from $C0 on: they may have changed the map
PHYS:    LDY $0529,X
         BEQ ph_x
         LDA $05C9,X
         AND #$1C
         BNE ph_1
         JSR $D09A
         JSR $9A65
         LDA $05C9,X
         LDY $0529,X
ph_1:    AND #$10
         BNE ph_3
         CPY #$70
         BCS ph_2
         LDA $D04B,Y
         BNE ph_2
         LDA $05C1,X         ; $DCB8: is his turtle doing a jump kick?
         LSR A
         LSR A
         AND #1
         TAY
         LDA $051B,Y
         AND #$8F
         CMP #2
         BNE ph_2
         JSR $DCC6
ph_2:    LDA $0402,X
         AND #$20
         BNE ph_3
         LDA $0621,X         ; is he hit?
         BEQ ph_h
         LDA $0619,X
         AND #$7F
         BNE ph_h
ph_3:    LDA $05D1,X
         AND #$30
         CMP #$10
         BEQ ph_x
         LDA $0569,X
         ORA $0571,X
         ORA $0579,X
         ORA $0581,X
         BEQ st_0
         JMP MOVE
ph_x:    RTS
ph_h:    JSR $D0E5
         JMP ph_3
mv_n:    LDA XS              ; not a whole pixel
         STA $0551,X
         LDA YS
         STA $0559,X
st_0:    LDA $0402,X         ; he stands
         AND #$FD
         STA $0402,X
         LDA $05C1,X
         BPL ph_x
         JSR $D43E
         JMP $D333
ms_1:    STA KY,X            ; another place: look there
ms_2:    STY KX,X
mv_m:    JSR TERR
         LDA $97
         BMI ms_h
         LDA $0E
         STA KS,X
         LDA $03C2
         BEQ ms_3
         LDA #0              ; not plain floor
         STA KX,X
ms_3:    JMP mv_ok
ms_h:    JMP mv_hit
"""

MOVE = """
MOVE:    LDA $05D1,X         ; $D4AE, $D548 for one who is on the screen, whole and not over a hole
         ASL A
         BMI mv_s
         LDA $0539,X
         ORA $0541,X
         ORA $0549,X
         BNE mv_s
         LDA $0571,X
         CLC
         ADC $0551,X
         STA XS
         LDA $0569,X
         BMI mv_1
         ADC $047A,X
         BCS mv_s
         SEC
         BCS mv_2
mv_1:    ADC $047A,X
         BCC mv_s
mv_2:    STA $00
         SBC $047A,X
         STA $08
         LDA $0581,X
         CLC
         ADC $0559,X
         STA YS
         LDA $0579,X
         BMI mv_3
         ADC $0498,X
         BCS mv_s
         SEC
         BCS mv_4
mv_3:    ADC $0498,X
         BCC mv_s
mv_4:    STA YL
         SBC $0498,X
         STA $09
         LDA YL
         SEC
         LDY $05C1,X         ; bit 7: in the air
         BMI mv_a
         SBC $04B6,X
         BCS mv_5
mv_s:    JMP SLOWT
mv_n1:   JMP mv_n
mv_l1:   JMP mv_l
mv_m1:   JMP mv_m
ms_1a:   JMP ms_1
ms_2a:   JMP ms_2
mv_a:    SBC $04C6,X
         BCC mv_s
mv_5:    STA $02
         CMP $AE
         BCS mv_l1
mv_6:    LDA $08             ; (carry clear)
         ORA $09
         BEQ mv_n1
         LDA $05E1,X
         BMI mv_ok
         LDA $95
         BPL mv_t
         LDA $02             ; a level without terrain
         CMP #$70
         BCS mv_ok
         BCC mv_m1
mv_t:    LDA $7B             ; the place that he knows?
         ADC $00
         AND #$F8
         ADC #1
         TAY
         LDA $7D
         ADC $02
         AND #$F8
         ADC #1
         CMP KY,X
         BNE ms_1a
         TYA
         CMP KX,X
         BNE ms_2a
         LDA KS,X
         STA $0E
mv_ok:   LDA XS
         STA $0551,X
         LDA $00
         STA $047A,X
         LDA YS
         STA $0559,X
         LDA YL
         STA $0498,X
         LDA $05C1,X
         BPL mv_v
         LDA $0591,X         ; $D43E: he flies or falls
         SEC
         SBC $05F1,X
         STA $0591,X
         LDA $0589,X
         SBC $05F9,X
         STA $0589,X
         LDA $0561,X
         CLC
         ADC $0591,X
         STA $0561,X
         LDA $04B6,X
         ADC $0589,X
         STA $04B6,X
         LDY $0589,X
         BMI gr_f
         BCC gr_c
         INC $0549,X
         BNE gr_no
gr_f:    BCS gr_c
         DEC $0549,X
         BNE gr_l
gr_c:    CMP $04C6,X
         BCS gr_no
gr_l:    LDA $04C6,X         ; down
         STA $04B6,X
         LDA $05C9,X
         ORA #$40
         BNE gr_s
gr_no:   LDA $05C9,X
         AND #$BF
gr_s:    STA $05C9,X
mv_v:    LDA $0402,X         ; bit 1 out, bit 7 = bit 5
         AND #$A2
         BEQ mv_r
         JMP mv_w
mv_r:    RTS
"""

MOVEW = """
mv_w:    LDA $0402,X
         AND #$7D
         STA $0402,X
         ASL A
         ASL A
         BPL mw_r
         LDA $0402,X
         ORA #$80
         STA $0402,X
mw_r:    RTS
"""

HIT = """
mv_hit:  LDA #0              ; an edge: the game's own code, with what it expects
         STA KX,X
         STA $0778
         STA $077B
         LDA XS
         STA $0776
         LDA $00
         STA $0777
         LDA YS
         STA $0779
         LDA YL
         STA $077A
         LDA $08
         STA $0783
         LDA $09
         STA $0784
         LDA $0402,X
         ORA #2
         STA $0402,X
         LDA $05C1,X
         BMI mh_a
         JMP $D27A
mh_a:    JSR $D43E
         JMP $D3A7
mv_l:    LDA $0579,X         ; at the limit only back
         BMI ml_1
         JMP SLOWT
ml_1:    CLC
         JMP mv_6
"""

# --- 3F: what stands at a point of the level ($8641): bank switches and small routines in one ($8EFD, $8DA9, $8E37, $8E17, $87EF)
TERR = """
te_0:    LDA $02             ; a level without terrain: a hole from depth $70 on
         CMP #$70
         LDA #0
         BCS te_01
         STA $98
         LDA #$80
te_01:   STA $97
         RTS
TERR:    LDA $95
         BMI te_0
         STX $15
         LDA $A000
         PHA
         LDA $59
         LDY #$47
         STY $E9
         STY $8000
         STA $8001
         DEY
         ORA #1
         STY $E9
         STY $8000
         STA $8001
         LDA #0
         STA $01
         STA $03
         LDA $7B
         CLC
         ADC $00
         STA $11
         LDA $7C
         ADC #0
         STA $12
         LDA $7D
         CLC
         ADC $02
         BCS te_1
         CMP #$F0
         BCC te_2
te_1:    ADC #$0F            ; (carry set) screens are $F0 high
         SEC
te_2:    STA $13
         LDA $7E
         ADC #0
         STA $14
         TAY
         BEQ te_4
         LDA #0
         SEC
te_3:    ADC $8E
         SEC
         DEY
         BNE te_3
te_4:    CLC
         ADC $12
         STA $0E
         ASL A
         TAY
         LDA ($86),Y
         STA $0A
         INY
         LDA ($86),Y
         STA $0B
         LDA $11
         LSR A
         LSR A
         LSR A
         STA $16
         AND #3
         STA $10
         LDA $13
         LSR A
         TAX
         AND #$0C
         ORA $10
         STA $10
         TXA
         LSR A
         AND #$38
         STA $0F
         LDA $16
         LSR A
         LSR A
         ORA $0F
         STA $0F
         TAY
         LDA ($0A),Y
         ASL A               ; * 16: the two halves change places
         ADC #$80
         ROL A
         ASL A
         ADC #$80
         ROL A
         TAX
         AND #$F0
         CLC
         ADC $88
         STA $06
         TXA
         AND #$0F
         ADC $89
         STA $07
         LDY $10
         LDA ($06),Y
         STA $03C1
         LSR A
         TAY
         LDA ($8C),Y
         BCS te_5
         LSR A
         LSR A
         LSR A
         LSR A
         BPL te_6
te_5:    AND #$0F
te_6:    STA $03C2
         TAY
         BNE te_sl
         STA $97             ; floor
te_7:    PLA
         LDY #$47
         STY $E9
         STY $8000
         STA $8001
         DEY
         ORA #1
         STY $E9
         STY $8000
         STA $8001
         LDX $15
         RTS
te_sl:   JSR $8810           ; an edge
         JMP te_7
"""

# --- 3F: the pads ($F8E8). The game reads them twice, because a sample's memory accesses can spoil a read; without a sample once will do
PADS = """
PADS:    LDA $4015           ; bit 4: a sample is playing
         AND #$10
         TAY
         LDX #0
         JSR pd_rd
         TYA
         BEQ pd_2
         LDX #2
         JSR pd_rd
pd_1:    DEX
         BMI pd_2
         LDA $08,X
         CMP $0A,X
         BEQ pd_1
         LDA #0              ; not the same: nothing is pressed
         STA $F8
         STA $F9
         STA $54
         STA $55
         RTS
pd_2:    LDX #1
pd_3:    LDA $08,X
         TAY
         EOR $FA,X
         AND $08,X
         STA $F8,X
         STA $54,X
         STY $FA,X
         STY $56,X
         DEX
         BPL pd_3
         RTS
pd_rd:   LDA #1
         STA $4016
         STA $09,X           ; its 1 falls out after 8 bits
         LSR A
         STA $4016
pd_4:    LDA $4016
         AND #3
         CMP #1
         ROL $08,X
         LDA $4017
         AND #3
         CMP #1
         ROL $09,X
         BCC pd_4
         RTS
"""

MAIN = """
SCRUP:   LDA $80             ; new columns or rows of the level? ($8BD9)
         AND $81
         AND $82
         AND $83
         BMI ma_x
         JMP $8BD9
ma_x:    RTS
MAIN:    LDA #$2E            ; $8626, $85A3
         JSR MAP
         JSR $A744
         LDA #$2C
         JSR MAP
         JSR $A769
         JSR $ADA7
         JMP $FD9D
"""


SLOW = 0xD610                                               # where the game's own step code goes in bank $1F


def crc(b): return zlib.crc32(b) & 0xFFFFFFFF


def move(prg, bank, lo, hi, *args):
    """the code of [lo, hi) for another place (last argument); the others: ranges of data in it"""
    *data, to = args; o = (bank & 31) * 0x2000 + (lo & 0x1FFF); c = bytearray(prg[o:o + hi - lo]); p = lo
    while p < hi:
        skip = [e for s, e in data if s <= p < e]
        if skip: p = skip[0]; continue
        mn, mode = OPS[c[p - lo]]; n = SIZE[mode]
        if n == 3:
            t = c[p - lo + 1] | c[p - lo + 2] << 8
            if lo <= t < hi: c[p - lo + 1:p - lo + 3] = (t + to - lo).to_bytes(2, 'little')
            else: assert not 0xA000 <= t < 0xE000, 'speedup: $%04X uses $%04X' % (p, t)
        elif mode == 'rel': t = p + 2 + c[p - lo + 1] - (c[p - lo + 1] >> 7 << 8); assert lo <= t < hi, 'speedup: $%04X branches to $%04X' % (p, t)
        p += n
    assert p == hi
    return bytes(c)


def apply(put, prg, assemble):
    """put(bank, addr, new, old=None): writes over free space, or over the bytes given; prg: the PRG so far."""
    at = lambda bank, addr: (bank & 31) * 0x2000 + (addr & 0x1FFF)

    def over(bank, addr, end, want, code):
        """code in the place of [addr, end), whose bytes must have this CRC"""
        o = at(bank, addr); old = bytes(prg[o:o + end - addr])
        if crc(old) != want: raise SystemExit('speedup: unexpected bytes at %02X:$%04X (CRC %08X)' % (bank, addr, crc(old)))
        if len(code) > len(old): raise SystemExit('speedup: %d bytes too long at %02X:$%04X' % (len(code) - len(old), bank, addr))
        put(bank, addr, code + b'\xFF' * (len(old) - len(code)), old)

    jsr, jmp = (lambda a: bytes([0x20, a & 0xFF, a >> 8])), (lambda a: bytes([0x4C, a & 0xFF, a >> 8]))
    word = lambda bank, addr: prg[at(bank, addr)] | prg[at(bank, addr) + 1] << 8

    # where each type's list of routines starts (21:$DEBE...), as places in the lists of bank $22, less one where state 1 is the first
    etab = bytearray(0x58); etab8 = bytearray(0x16)
    for t in [*range(1, 0x47), *range(0x50, 0x58)]:
        p = word(0x21, 0xDEBE + 2 * t if t < 0x50 else 0xDF4C + 2 * (t - 0x50)); i = p - 0xA001
        assert 0 <= i < 0x1F0 and i % 2 == 0
        etab[t] = i // 2 - (t > 4)
    for t in range(0x80, 0x96):
        i = word(0x21, 0xDF7A + 2 * (t - 0x80)) - 0xA1F1; assert 0 <= i < 0x100 and i % 2 == 0
        etab8[t - 0x80] = i // 2
    btab = bytes(prg[at(0x21, 0xDF5C):at(0x21, 0xDF5C) + 30])
    ETAB = 0x8478; BTAB = ETAB + len(etab) + len(etab8)

    # (bank, address, end, CRC of the game's bytes there or None: free space, source)
    places = dict(
        ELOOP=(0x3E, 0x95D0, 0x9731, 0x727494F0, ELOOP), RARE=(0x3E, 0x9FB8, 0xA000, None, RARE), BIG=(0x3E, 0x85AC, 0x85D5, 0x13538F78, BIG),
        SETUP=(0x3E, 0x8582, 0x8596, 0xA8B83DAF, SETUP), FAR=(0x3F, 0xFFA7, 0xFFC4, None, FAR), SHADOW=(0x3F, 0xFF28, 0xFFA7, None, SHADOW),
        BLIST=(0x2D, 0xDFC7, 0xE000, None, BLIST), SCROLL=(0x21, 0xD9B1, 0xDB99, 0xFDF63660, SCROLL), TERR=(0x3F, 0xE701, 0xE7F0, None, TERR), BIG0=(0x3F, 0xE7F0, 0xE800, None, BIG0),
        PADS=(0x3F, 0xF8E8, 0xF944, 0x3B24F081, PADS), MAIN=(0x3F, 0xFFC4, 0xFFEF, None, MAIN),
        KCHK=(0x23, 0xD00B, 0xD04B, 0x3E479D94, KCHK.replace('KCN', 'kcb')), PHYS=(0x23, 0xD1C7, 0xD27A, 0x39F1B4E1, PHYS), HIT=(0x23, 0xD357, 0xD3A7, 0x153638FE, HIT),
        MOVE=(0x23, 0xD4AE, 0xD5DE, 0x6B653D63, MOVE), MOVEW=(0x23, 0xDFDF, 0xE000, None, MOVEW))
    sym = dict(RAM, MAP=0x8705, ETAB=ETAB, ETAB8=ETAB + len(etab), BTAB=BTAB)
    # 23:$D1C6-$D5DD as it was, for all the other cases: in bank $1F, run at $C000 (behind the sprite builder; $1E is at $A000 meanwhile)
    slow = move(prg, 0x23, 0xD1C6, 0xD5DE, (0xD3EE, 0xD3F1), (0xD509, 0xD518), SLOW)
    sym.update(SLOW=SLOW + 0xD1E9 - 0xD1C6, SLOW2=SLOW + len(slow))
    slow += b''.join(op + (SLOW + a - 0xD1C6).to_bytes(2, 'little') for op, a in ((b'\x20', 0xD4AE), (b'\x20', 0xD548), (b'\x4C', 0xD30F)))    # $DFD6
    parts, lab = link(assemble, [(p[1], p[4]) for p in places.values()], sym)
    for (name, (bank, addr, end, want, _)), (_, code) in zip(places.items(), parts):
        if os.environ.get('SIZES'): print('%-6s %02X:$%04X %d of %d' % (name, bank, addr, len(code), end - addr))
        if len(code) > end - addr: raise SystemExit('speedup: %s is %d bytes too long' % (name, len(code) - (end - addr)))
        if want is None: put(bank, addr, code)
        else: over(bank, addr, end, want, code)
    over(0x3E, ETAB, 0x8505, 0x29C64434, etab + etab8 + btab)
    put(0x23, 0xDFD6, jmp(lab['SLOWT2']) + b'\xFF' * 6, bytes.fromhex('20 AE D4 20 48 D5 4C 0F D3'))
    put(0x3E, 0x8641, jmp(lab['TERR']), bytes.fromhex('A5 59 20'))
    put(0x3F, 0xFAC9, jsr(lab['SCRUP']), jsr(0x8BD9))
    put(0x3F, 0xFAD2, jmp(lab['MAIN']), jsr(0x8626))
    put(0x3F, 0xFE8F, b'\xA9\x20' + jsr(0x8705) + jsr(0xA001) + jsr(0xD922) + jmp(0xB793), jsr(0x8398) + b'\xA9\x20' + jsr(0x8705) + jsr(0xD922) + jmp(0x83B7))
    return [(0x1F, SLOW - 0x2000, slow)]                    # for the lower half of the ROM, where the sprites are
