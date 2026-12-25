"""Silkworm - AI Partner: python make_silkworm_partner.py "<Silk Worm (USA).nes>" [output]

Silk Worm (USA), MMC1, 8 x 16 KiB PRG (bank 7 fixed at $C000), 16 x 8 KiB CHR, CRC32 8AF9B095.
* 2 PLAYERS leads to the game's own HELI / JEEP menu: the choice is player 1's vehicle.
* The other vehicle is driven by the computer. Pad 2 Start: computer <-> human. Pad 1 Select: swap vehicles with the computer.
* Computer out of lives: back next stage with 3. Player 1 out: takes one of the computer's; none to spare = CONTINUE.
* Holding B fires as fast as tapping it.
* Left/Right on the title: stage 1-9.
* Less slowdown: speedup.py.

THE COMPUTER'S RULES (kept few on purpose), one decision every 4 frames:
  1. Goal: its own power-up, else (heli) the height of the target nearest to its height, else home. Within NEAR px: stay.
  2. Make the move toward the goal if nothing would hit it on the way; else the least dangerous of all moves (heli: stay, left,
     right, up, down; jeep: stay, left, right, jump), staying put when that is safe.
  3. After a move it keeps that direction or stays, for CALM decisions, unless that is more dangerous.
  4. Fire in bursts when a target is in line (jeep: turn the gun toward the nearest).
  The shield is left to player 1. A frame that ran late is followed by one without thinking.

GAME MAP (found by disassembly, tools/silkworm/rd.py)
  $20 program state (0 title, 1 new game, 2 game, 3 last stages' interlude, 4 ending); $23 state inside the game:
  0 stage start, 1 play, 8 end of stage 8, 2/3 boss, 4 bonus count, 5 CONTINUE ($CCD5); $21 stage; $22/$39 scroll.
  $3D mode: 0 heli, 1 jeep, 2 two players. $3E NMI upload flags (bit 7 heli HUD, bit 5 jeep HUD). $4F pause. $47 frame counter.
  Pads (NMI, $C276): $43/$44 pad 1 now/before = heli, $45/$46 pad 2 = jeep; bits A B Select Start Up Down Left Right = 01..80.
  Vehicle records, heli / jeep: state $51/$62 ($80 normal, $1x just back, $2x shield, $0x exploding, $08 out), X $53/$64,
  Y $54/$65, continues $56/$67, lives $57/$68, fire timer $61/$74, weapon $58/$6A (bit 7 double shot, bit 6 speed-up),
  jeep gun angle $63 (0 ahead .. 2 up .. 4 back), jump phase $69 + timer $73. "Said no to CONTINUE" $AC/$AD.
  Enemies $0600 + $20*n (8): on, type, phase (1 alive, 2 dying), X = ([6].[5] - $40) * 2, Y = ([8].[7] - $40) * 2; types
  $1B-$1D power-ups for the heli, $1E-$20 for the jeep. Hit boxes bank 6 $8BCB.
  Scenery objects $0540 + $10*n (6): on, type (4 = shield), phase, Y, X; boxes $D55C. Enemy shots $05C0 + 8*n (8): type,
  -, X, -, Y, direction (16ths, bit 7 = not aimed yet); velocities $ECB9 (Y) / $ECC1 (X), 8.8. Player shots $0400 (Y, X), $F0 = free.
  Boss (state 3, bank 3): $0600 page is the boss's own; scroll $0608/$060A, kind $0604, gun $820B/$8214,
  laser $0640-$0642. Hit test through ($0630),
  X/Y in boss space -> 1 armour, 2 weak spot; kinds 0 2 5 6 8 show theirs only while $0616 is not 0. HP $0611. OAM is built at $0300 with index $40.
  Free: page 1 below $0174 (stack never gets there, never cleared), and the padding of the PRG banks used below.

Notes:
User's choices: the AI is simple and calm, no up/down or left/right wobble (aitest.sh prints quick turns/min,
near 0 now; a goal needs a dead band wider than one 8 px step). It never plays on alone and helps without
dominating.
"""
import os
import re
import sys
import zlib
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'tools', 'common'))
sys.path.insert(0, HERE)
from asm6502 import assemble  # noqa: E402
import speedup  # noqa: E402

CRC = 0x8AF9B095
BRANCH = re.compile(r'B(PL|MI|VC|VS|CC|CS|NE|EQ) ')
# --- tuning -----------------------------------------------------------------------------------------------------
HOLD_DELAY = 5      # frames between shots with B held, minus 1 (was $14); 10 shots a second = rapid tapping
BURST_ON, BURST_MASK = 0x0A, 0x0F   # the computer fires for BURST_ON of every BURST_MASK+1 decisions (15 a second)
CALM = 8            # decisions (about half a second) before the computer changes direction, unless it is dodging
NEAR = 5            # px from its goal at which it stays put; one decision moves it 8, so less than 5 makes it wobble
MARGIN = 6          # px the computer keeps from the edge of a hit box

RAM = {n: 0x110 + i for i, n in enumerate(
    'PREV1 PREV2 NEW1 NEW2 MENU2 DRV AION MTMR AIPAD NT GX GY PICK TX0 TY0 BEST BT VEH AIMED TMPX STAGE PHASE LATE'.split())}
RAM.update(LASTD=0x172, CALMT=0x173, COST=0x128, OX=0x132, OY=0x13A, TX=0x142, TY=0x14A, TVX=0x152, TVY=0x15A, TW=0x162, TH=0x16A)

FIXED = '''
PADS:   JSR $C276           ; read both pads
        LDA $3D
        CMP #2
        BNE PRE0
        LDA $20
        BNE PGO
PRE0:   RTS                 ; title or one player
PGO:
        LDX $43             ; buttons just pressed, for SWITCH
        TXA
        EOR PREV1
        AND $43
        STA NEW1
        STX PREV1
        LDX $45
        TXA
        EOR PREV2
        AND $45
        STA NEW2
        STX PREV2
PMAP:   LDX PREV1
        LDY PREV2
        LDA AION
        BEQ PM1
        LDY #0
PM1:    LDA DRV
        BEQ PM2
        STY $43
        STX $45
        BNE PM3
PM2:    STX $43
        STY $45
PM3:    LDA $23
        CMP #5
        BEQ PRET            ; CONTINUE: each answers with all his buttons
        LDA #$F7            ; pause is always player 1's Start
        AND $45
        STA $45
        LDA PREV1
        AND #$08
        STA TMPX
        LDA $43
        AND #$F7
        ORA TMPX
        STA $43
PRET:   RTS

LIVESH: LDX #0              ; a vehicle's explosion is over. C set = it plays on; else A = 8 (out)
        BEQ LV
LIVESJ: LDX #$11
LV:     LDA $57,X
        BNE ALIVE
        LDA $3D
        CMP #2
        BNE OUT
        LDA AION
        BEQ OUT
        LDA DRV
        BEQ LV1
        LDA #$11
LV1:    STA TMPX
        CPX TMPX
        BEQ MINE
        INC $56,X           ; the computer's: costs no continue
        BNE OUT
MINE:   TXA
        EOR #$11
        TAY
        LDA $0051,Y
        CMP #8
        BEQ OUT
        LDA $0057,Y
        CMP #2
        BCC KILL
        SBC #1              ; take one of the computer's lives
        STA $0057,Y
        INC $57,X
        LDA $3E
        ORA #$A0
        STA $3E
ALIVE:  SEC
        RTS
KILL:   LDA #8              ; none to spare: both out = CONTINUE
        STA $0051,Y
        LDA #0
        STA $0057,Y
OUT:    LDA #8
        CLC
        RTS
'''
HOOK = '''
AIHOOK: LDA $3D
        CMP #2
        BNE AHGO
        LDA $36
        PHA
        LDA #2
        STA $36
        JSR $F2A4
        JSR SWITCH
        JSR AI
        PLA
        STA $36
        JSR $F2A4
AHGO:   JMP $E19E
LATEFR: INC LATE
        RTS
NEWST:  LDA STAGE           ; new game: the stage picked on the title
        STA $21
        CMP #8
        BNE NS1
        LDA #$80            ; stage 9 starts with the scene after stage 8
        STA $51
        STA $62
        INC $20
NS1:    RTS
'''
CONT = '''
; every game frame with two players: the computer's on/off button and the vehicle swap
SWITCH: LDA NEW2
        AND #$08            ; Start on pad 2: computer <-> human
        BEQ SWSEL
        LDA AION
        BNE SWTOG
        LDX #0
        LDA DRV
        BEQ SWCHK
        LDX #$11
SWCHK:  LDA $51,X
        CMP #8
        BEQ SWSEL           ; player 1 is out: the computer never plays on alone
SWTOG:  LDA AION
        EOR #1
        STA AION
        JSR SND
SWSEL:  LDA NEW1
        AND #$04            ; Select on pad 1: swap vehicles with the computer
        BEQ SWRET
        LDA AION
        BEQ SWRET
        LDA $51             ; both must be flying / driving
        AND #$F0
        BEQ SWRET
        LDA $62
        AND #$F0
        BEQ SWRET
        LDA DRV
        EOR #1
        STA DRV
        LDA #0
        STA AIPAD
        LDA #120
        STA MTMR
SND:    LDA #$0F
        STA $0700
SWRET:  RTS

CONT:   LDA $3D
        CMP #2
        BNE CORG
        LDA AION
        BNE CAI
CORG:   LDA $51             ; the original code
        CMP #8
        BNE CORG2
        JMP $CCE7
CORG2:  JMP $CCF6
CAI:    LDX #0
        LDA DRV
        BEQ C1
        LDX #$11
C1:     LDA $51,X
        CMP #8
        BNE C3
        LDA DRV             ; ask only player 1 (or show his GAME OVER when he has no continue left)
        ASL A
        ASL A
        ASL A
        ASL A
        LDY $56,X
        BNE C2
        ORA #1
C2:     JSR $B500
        LDX DRV
        LDA $AC,X
        BEQ C3
        JMP $C22E           ; no: game over
C3:     LDA DRV
        EOR #1
        TAX
        LDA #0
        STA $AC,X
        CPX #0
        BEQ C4
        LDX #$11
C4:     LDA $56,X           ; the computer always comes back
        BNE C5
        LDA #3
        STA $56,X
C5:     JMP $CD14
'''
MENU = '''
MENU1:  LDA $ED             ; 1 PLAYER / 2 PLAYERS chosen; the HELI / JEEP menu follows for both
        STA MENU2
        RTS
MENU2S: LDA $ED
        AND #1
        LDY MENU2
        BEQ MS1
        STA DRV
        LDA #0
        STA AIPAD
        STA NT
        LDA #$FF
        STA PREV1
        STA PREV2
        LDA #1
        STA AION
        LDA #180
        STA MTMR
        LDA #2
MS1:    STA $3D
        RTS
; every title frame, A = buttons just pressed
STSEL:  STA $EE
        LDA $9D
        CMP #2
        BCS ST1
        LDA #0              ; the title is being set up: stage 1
        STA STAGE
        BEQ ST9
ST1:    CMP #3              ; 1/2 PLAYERS and HELI / JEEP menus only
        BEQ ST2
        CMP #5
        BNE ST9
ST2:    LDX STAGE
        LDA $EE
        BPL ST4             ; Right
        INX
        CPX #9
        BCC ST5
        LDX #0
        BEQ ST5
ST4:    AND #$40            ; Left
        BEQ ST9
        DEX
        BPL ST5
        LDX #8
ST5:    STX STAGE
        LDA #$F0            ; restart the title's timer
        STA $9E
ST9:    LDA $9D
        RTS
; NMI upload of the menu cursor: also "STAGE n"
STTXT:  LDA $EB
        BNE SX1
        PLA
        PLA
        RTS
SX1:    LDA #$22
        STA $2006
        LDA #$28
        STA $2006
        LDX #0
SX2:    LDA STR,X
        STA $2007
        INX
        CPX #6
        BNE SX2
        LDA STAGE
        CLC
        ADC #$31
        STA $2007
        RTS
STR:    .db $53,$54,$41,$47,$45,0
'''
# zero page scratch: 0/1 centre X/Y, 2/3 velocity (px per 4 frames), 4/5 half width/height, 6/7 the vehicle's hit point,
# 8/9 the vehicle's X/Y, A-F and 10-12 EVAL
AI_A = '''
AI:     LDA MTMR            ; an arrow over player 1's vehicle at the start and after a swap
        BEQ AI1
        DEC MTMR
        AND #8
        BNE AI1
        LDY #0
        LDA DRV
        BEQ AM1
        LDY #$11
AM1:    LDX $40
        CPX #$F8
        BCS AI1
        LDA $0054,Y
        SBC #11             ; C clear: -12
        STA $0300,X
        LDA $0053,Y
        ADC #11
        STA $0303,X
        LDY $34
        LDA ARROW,Y
        STA $0301,X
        LDA #ARROWPAL
        STA $0302,X
        INX
        INX
        INX
        INX
        STX $40
AI1:    LDA AION
        BNE AI2
        RTS
AI2:    LDX #0
        LDA DRV
        EOR #1
        STA VEH
        BEQ AI3
        LDX #$11
AI3:    LDA $53,X
        STA $08
        LDA $54,X
        STA $09
        LDY VEH             ; the point of the vehicle that gets hit
        LDA $08
        CLC
        ADC HPX,Y
        STA $06
        LDA $09
        CLC
        ADC HPY,Y
        STA $07
        LDA $51,X
        AND #$F0
        BNE AI4
        STA AIPAD           ; exploding or out
        RTS
AI4:    LDA LATE            ; the last frame ran late: rest
        BEQ AI4B
        LDA #0
        STA LATE
        JMP AIOUT
AI4B:   INC PHASE           ; one decision takes 4 frames
        LDX PHASE
        BPL AIPH
        JMP AIOUT           ; resting
AIPH:   DEX
        BEQ AIP1
        DEX
        BEQ AIP2
        DEX
        BEQ AIP3
        LDA #0
        STA PHASE
        JSR SCAN            ; look
        JMP AIOUT
AIP1:   JSR PREFER          ; try the move that leads to the goal
        LDX TMPX
        LDY TMPX
        INY
        JSR EVAL
        LDX TMPX
        LDY CIX,X
        LDA COST,Y
        CMP #16
        BCS AIOUT
        LDX TMPX            ; no danger: take it, and rest for two frames
        LDY TMPX
        INY
        JSR DECIDE
        LDA #$FD
        STA PHASE
        BNE AIOUT
AIP2:   LDX #0              ; else try them all
        BEQ AIPE
AIP3:   LDX #1
AIPE:   LDA VEH
        BEQ AIPF
        INX
        INX
AIPF:   LDY EVE,X
        LDA EVS,X
        TAX
        JSR EVAL
        LDA PHASE
        CMP #3
        BNE AIOUT
        LDX #0
        LDY #5
        LDA VEH
        BEQ AIPG
        LDX #5
        LDY #9
AIPG:   JSR DECIDE
AIOUT:  LDA VEH
        ASL A
        TAX
        LDA $43,X           ; keep player 1's Start in the heli's pad (pause)
        AND #$08
        ORA AIPAD
        STA $43,X
        RTS

;---
; press the least dangerous of the moves X..Y-1 (the first of equals), aim and fire
DECIDE: STY $0A
        LDA #$FF
        STA $0B
DE2:    LDY CIX,X
        LDA COST,Y
        CMP $0B
        BCS DE3
        STA $0B
        LDA CPAD,X
        STA AIPAD
DE3:    INX
        CPX $0A
        BNE DE2
        INC BT
        LDA CALMT
        BEQ DE5
        DEC CALMT
DE5:    LDA AIPAD           ; remember the way it goes: no other way for a while
        AND #$F0
        BEQ DE6
        STA LASTD
        LDA #CALM
        STA CALMT
DE6:    LDA TX0
        BNE DE4
        RTS                 ; no target
DE4:    LDA VEH
        BEQ DEFIRE
        LDA TX0             ; jeep: turn the gun toward the target
        SEC
        SBC $06
        ROR A               ; bit 7 = target ahead
        STA $0C
        BMI DEJ1
        SEC
        LDA $06
        SBC TX0
        SEC
        BCS DEJ2
DEJ1:   LDA TX0
        SEC
        SBC $06
DEJ2:   STA $0D             ; |dx|
        LDA $07
        SBC TY0
        BCS DEJ3
        LDA #0
DEJ3:   STA $0E             ; height above
        LDY #0
        CMP #20
        BCC DEJ5            ; level
        LSR A
        CMP $0D
        INY
        INY
        BCS DEJ6            ; steep: straight up
        DEY                 ; diagonal
        LDA $0D
        LSR A
        CMP $0E
        BCC DEJ5
        DEY                 ; far and low: ahead
DEJ5:   LDA $0C
        BMI DEJ6
        STY $0D             ; mirror for a target behind
        LDA #4
        SEC
        SBC $0D
        TAY
DEJ6:   STY $0D
        LDA #0
        STA AIMED
        LDA $63
        CMP $0D
        BEQ DEJ8
        LDX #$10
        BCC DEJ7
        LDX #$20
DEJ7:   LDA BT              ; tap: a new press turns it at once
        AND #1
        BEQ DERET
        TXA
        ORA AIPAD
        STA AIPAD
        RTS
DEJ8:   INC AIMED
DEFIRE: LDA AIMED
        BEQ DERET
        LDA BT
        AND #BURSTMASK
        CMP #BURSTON
        BCS DERET
        LDA AIPAD
        ORA #$02
        STA AIPAD
DERET:  RTS
'''
AI_B = '''
; score the moves X..Y-1: the danger along each
EVAL:   STY $0F
        STX $0E
EV1:    LDX $0E
        JSR TURNS
        LDY CIX,X
        STA COST,Y
        LDA CDX,X           ; at the edge of the screen the move does nothing
        BEQ EV3
        BMI EV2
        LDA $08
        CMP #$A0
        BCC EV3
        BCS EVBAD
EV2:    LDA $08
        CMP #$14
        BCC EVBAD
EV3:    LDA CYT,X
        CMP #UPT
        BEQ EVU
        CMP #DNT
        BEQ EVD
        CMP #JMPT
        BNE EV4
        LDA $69             ; jeep in the air: it can't jump again
        BNE EVBAD
        BEQ EV4
EVU:    LDA $09
        CMP #$2C
        BCS EV4
EVBAD:  LDA #$F0
        STA COST,Y
        JMP EVNEXT
EVD:    LDA $09
        CMP #$A4
        BCS EVBAD
EV4:    LDX NT
        BNE EV5
        JMP EVGOAL
EV5:    DEX
        LDY $0E
        LDA TVX,X
        SEC
        SBC CDX,Y
        STA $0C             ; relative X step
        LDA TX,X
        CLC
        ADC TW,X
        STA $0A             ; inside = below 2 * half width
        LDA TW,X
        ASL A
        STA $10
        CMP $0A
        BEQ EV5A
        BCS EV5B
EV5A:   LDA TX,X            ; beside it and not closing in: no danger
        EOR $0C
        BPL EV7
EV5B:   LDA TY,X
        CLC
        ADC TH,X
        STA $0B
        LDA TH,X
        ASL A
        STA $12
        LDA CYT,Y
        CMP #JMPT
        BEQ EVJMP
        LDY VEH
        BEQ EV6
        LDY $69
        BEQ EV6
        LDA GY              ; jeep in the air: the rest of its jump
EVJMP:  JMP EVAIR
EV6:    TAY                 ; the same Y step all along
        LDA TVY,X
        SEC
        SBC YSTEP,Y
        STA $11
        LDA $0B
        CMP $12
        BCC EV6B
        LDA TY,X
        EOR $11
        BPL EV7
EV6B:   LDY $0E
        LDA CLEN,Y
        TAY
EVSTEP: LDA $0B
        CLC
        ADC $11
        STA $0B
        LDA $0A
        CLC
        ADC $0C
        STA $0A
        CMP $10
        BCS EVMISS
        LDA $0B
        CMP $12
        BCC EVHIT0
EVMISS: DEY
        BNE EVSTEP
EV7:    TXA
        BEQ EV8
        JMP EV5
EV8:    JMP EVGOAL
EVHIT0: STY $0D
EVHIT:  LDY $0E             ; the sooner the worse: 16 + 8 per step left
        LDA $0D
        ASL A
        ASL A
        ASL A
        ADC #16
        STA $0D
        LDA CIX,Y
        TAY
        LDA COST,Y
        CLC
        ADC $0D
        BCC EVH1
        LDA #$E0
EVH1:   CMP #$E0
        BCC EVH2
        LDA #$E0
EVH2:   STA COST,Y
        JMP EV7
;---
EVAIR:  LDY $0E             ; Y step changes: YSTEP from A on
        PHA
        LDA CLEN,Y
        STA $0D
        PLA
        TAY
EVA1:   LDA $0B
        CLC
        ADC TVY,X
        SEC
        SBC YSTEP,Y
        STA $0B
        LDA $0A
        CLC
        ADC $0C
        STA $0A
        CMP $10
        BCS EVA2
        LDA $0B
        CMP $12
        BCC EVA3
EVA2:   INY
        DEC $0D
        BNE EVA1
        JMP EV7
EVA3:   JMP EVHIT
;---
EVGOAL:
EVNEXT: INC $0E
        LDA $0E
        CMP $0F
        BEQ EVRET
        JMP EV1
EVRET:  RTS
'''
SCAN = '''
SCAN:   LDA #0
        STA NT
        STA TX0
        STA PICK
        STA AIMED
        LDA #$FF
        STA BEST
        LDA #$30            ; home position
        STA GX
        LDA #$58
        STA GY
        LDA #MARGB          ; enemy shots
        STA $04
        STA $05
        LDX #$38
SB1:    LDA $05C0,X
        BEQ SB3
        LDA $05C2,X
        CLC
        ADC #4
        STA $00
        LDA $05C4,X
        CLC
        ADC #4
        STA $01
        LDA $05C5,X
        BPL SB2
        LDA #0
        STA $02
        STA $03
        BEQ SB2B
SB2:    AND #$0F
        TAY
        LDA VTX,Y
        STA $02
        LDA VTY,Y
        STA $03
SB2B:   JSR ADDT
SB3:    TXA
        SEC
        SBC #8
        TAX
        BPL SB1
        LDA VEH
        BEQ SC0
        LDA #JMPT
        STA GY
        LDA $69             ; jeep: where it is in its jump, in 4-frame steps
        BEQ SC0
        LDY #JMPT
        CMP #3
        BCC SJ9
        BNE SJ1
        LDA #22
        SBC $73
        LSR A
        LSR A
        CLC
        ADC #JMPT
        TAY
        BNE SJ9
SJ1:    LDY #JMPT5
        CMP #4
        BEQ SJ9
        LDA #$14
        SEC
        SBC $73
        LSR A
        LSR A
        CLC
        ADC #JMPT6
        TAY
SJ9:    STY GY
SC0:    LDA $23
        CMP #3
        BNE SE0
        JMP SBOSS
SE0:    LDX #0              ; enemies
        STX $0A
SE1:    LDA $0600,X
        BNE SE2
SEX:    LDY $0A
        LDA #0
        STA OX,Y
        JMP SENEXT
SE2:    LDA $0602,X
        BEQ SEX
        BMI SEX
        CMP #2
        BEQ SEX
        LDA $0605,X
        ASL A
        LDA $0606,X
        JSR CONV
        STA $00
        LDA $0607,X
        ASL A
        LDA $0608,X
        JSR CONV
        STA $01
        LDY $0A
        LDA $00             ; velocity from its last place, 4 frames ago
        SEC
        SBC OX,Y
        JSR VEL
        STA $02
        LDA $01
        SEC
        SBC OY,Y
        JSR VEL
        STA $03
        LDA OX,Y
        BNE SE3
        STA $02
        STA $03
SE3:    LDA $00
        STA OX,Y
        LDA $01
        STA OY,Y
        LDY $0601,X
        CPY #$28
        BCS SENEXT
        CPY #$1B
        BCC SE5
        CPY #$21
        BCS SE5
        LDA #0              ; power-ups: only this vehicle's own
        CPY #$1E
        ROL A
        CMP VEH
        BNE SENEXT
        LDA $00
        SEC
        SBC #$0E
        BCC SENEXT
        STA GX
        LDA #1
        STA PICK
        LDA VEH
        BNE SE4
        LDA $01
        SBC #2
        STA GY
        JMP SENEXT
SE4:    LDA $01             ; jeep: jump for it when it is overhead
        CMP #$B8
        BCS SENEXT
        CMP #$90
        BCC SENEXT
        LDA GX
        SBC $08
        CLC
        ADC #20
        CMP #60
        BCS SENEXT
        INC PICK
        BNE SENEXT
SE5:    LDA EBOX,Y          ; high nibble half width / 2, low half height / 2
        PHA
        LSR A
        LSR A
        LSR A
        AND #$1E
        STA $04
        CLC
        ADC $00
        BCS SE6
        STA $00
SE6:    PLA
        AND #$0F
        ASL A
        STA $05
        CLC
        ADC $01
        STA $01
        JSR TARGET
        LDA $00             ; enemies hit a point further ahead than shots do
        LDY VEH
        SEC
        SBC EADJ,Y
        BCC SENEXT
        STA $00
        JSR GROW
        JSR ADDT
SENEXT: INC $0A
        TXA
        CLC
        ADC #$20
        TAX
        BEQ SO00
        JMP SE1
SO00:   JMP SO0
;---
SO0:    LDX #$50            ; scenery objects
SO1:    LDA $0540,X
        BEQ SONEXT
        LDA $0542,X
        BEQ SONEXT
        LDY $0541,X
        CPY #5
        BCS SO2
        CMP #1
        BNE SONEXT
SO2:    LDA $0544,X
        BEQ SONEXT
        CPY #4
        BEQ SONEXT          ; the shield is player 1's
        CLC
        ADC OCX,Y
        BCS SONEXT
        STA $00
        LDA $0543,X
        CLC
        ADC OCY,Y
        STA $01
        JSR TARGET
        LDA OHX,Y
        STA $04
        LDA OHY,Y
        STA $05
        JSR GROW
        LDA #0
        STA $03
        LDY $3F
        BEQ SO3
        LDA #$FE
SO3:    STA $02
        JSR ADDT
SONEXT: TXA
        SEC
        SBC #$10
        TAX
        BPL SO1
        RTS
;---
SBOSS:  LDY $0604           ; boss: its weak spot
        CPY #9
        BCS SBL
        LDA BGX,Y
        SEC
        SBC $0608
        STA $00
        LDA BGY,Y
        SEC
        SBC $060A
        STA $01
        JSR TARGET
        LDA VEH
        BEQ SBL
        LDA $07             ; jeep: height of the spot above it
        SEC
        SBC $01
        CMP #14
        BCC SBL
        CMP #45
        BCS SBH
        LDA #2              ; low: jump and shoot ahead
        STA PICK
        BNE SBL
SBH:    STA $02             ; high: stand where the diagonal shot meets it
        LDA $00
        SEC
        SBC $02
        BCC SBL
        SBC #12
        BCC SBL
        CMP #$80
        BCS SBL
        STA GX
SBL:    LDA $0640           ; its laser
        BEQ SBRET
        LDA $0641
        SEC
        SBC #$18
        BCC SBRET
        STA $00
        LDA $0642
        CLC
        ADC #4
        STA $01
        LDA #$E0
        STA $02
        LDA #0
        STA $03
        LDA #$22
        STA $04
        LDA #12
        STA $05
        JSR ADDT
SBRET:  RTS
'''
SUBS = '''
; A = where it is, minus the goal: X = 0 there, 1 goal is less, 2 goal is more
SIDE:   LDX #0
        BCC SI1
        CMP #NEAR
        BCC SI9
        INX
        RTS
SI1:    CMP #256-NEAR
        BCS SI9
        LDX #2
SI9:    RTS
;---
; move X: A = 8 if it changes direction too soon, else 0
TURNS:  LDA CALMT
        BEQ TU9
        LDA CPAD,X
        AND #$F0
        BEQ TU9
        EOR LASTD
        BEQ TU9
        LDA #8
        RTS
TU9:    LDA #0
        RTS
;---
; C.A = 9-bit half position + $40: A = position on the screen, 0 if off its left / top
CONV:   ROL A               ; doubled, C = old bit 7
        BCC CV1             ; below $40+: only $40-$BF are on the screen
        SBC #$80
        BCC CV2
CV0:    LDA #0
        RTS
CV1:    SEC
        SBC #$80
        BCC CV0
        RTS
CV2:    RTS
;---
; TMPX = the move toward the goal: heli up/down first, then left/right; jeep left/right, or a jump
PREFER: LDA VEH
        BNE PF1
        LDA $09
        SEC
        SBC GY
        JSR SIDE
        TXA
        BEQ PF1
        CLC
        ADC #2
        BNE PF3
PF1:    LDA $08
        SEC
        SBC GX
        JSR SIDE
        TXA
        LDY VEH
        BEQ PF3
        CLC
        ADC #5
        LDY PICK
        CPY #2
        BNE PF3
        LDA #8
PF3:    TAX
        JSR TURNS
        BEQ PF4
        LDX #0              ; not yet: stay
        LDA VEH
        BEQ PF4
        LDX #5
PF4:    STX TMPX
        RTS
;---
; px in 4 frames, 0 if it jumped
VEL:    CMP #$E8
        BCS VE1
        CMP #$19
        BCC VE1
        LDA #0
VE1:    RTS
;---
GROW:   LDA $04
        CLC
        ADC #MARGIN
        STA $04
        LDA $05
        CLC
        ADC #MARGIN
        STA $05
        RTS
;---
; keep the best target: heli = ahead and level, jeep = nearest. Keeps X, Y
TARGET: LDA VEH
        BNE TG2
        LDA $00
        CMP #$F0
        BCS TGRET
        SEC
        SBC $08
        BCC TGRET
        CMP #$24
        BCC TGRET
        LDA $01
        SEC
        SBC $09
        SBC #4              ; shots leave 4 px below the heli's top
        BPL TG1
        EOR #$FF
TG1:    CMP BEST
        BCS TGRET
        STA BEST
        CMP #13
        LDA #0
        ROL A
        EOR #1
        STA AIMED
        LDA PICK
        BNE TG3
        LDA $01
        SEC
        SBC #4
        CMP #$A4
        BCC TG1B
        LDA #$A4
TG1B:   STA GY
        JMP TG3
TG2:    LDA $00
        CMP #$F0
        BCS TGRET
        SEC
        SBC $06
        BCS TG2B
        EOR #$FF
TG2B:   CMP BEST
        BCS TGRET
        STA BEST
TG3:    LDA $00
        STA TX0
        LDA $01
        STA TY0
TGRET:  RTS
;---
; add the threat (0,1) moving (2,3) of half size (4,5) if it is near the hit point
ADDT:   LDY NT
        CPY #6
        BCS ADRET
        LDA $00
        SEC
        SBC $06
        BCS AD1
        CMP #$A8
        BCC ADRET
        BCS AD2
AD1:    CMP #$58
        BCS ADRET
AD2:    STA TX,Y
        LDA $01
        SEC
        SBC $07
        BCS AD3
        CMP #$B0
        BCC ADRET
        BCS AD4
AD3:    CMP #$50
        BCS ADRET
AD4:    STA TY,Y
        LDA $02
        STA TVX,Y
        LDA $03
        STA TVY,Y
        LDA $04
        STA TW,Y
        LDA $05
        STA TH,Y
        INC NT
ADRET:  RTS
'''


def patch(prg, off, old, new):
    old, new = bytes(old), bytes(new)
    assert len(old) == len(new), hex(off)
    if prg[off:off + len(old)] != old:
        raise SystemExit(f'wrong original bytes at {off:#x}: {prg[off:off + len(old)].hex()}')
    prg[off:off + len(old)] = new


def labels_of(src, org, known):
    """Addresses of a piece's labels. Branches are not checked: other pieces have no address yet."""
    pc, out = org, {}
    for line in src.splitlines():
        line = line.split(';')[0].strip()
        while ':' in line:
            name, line = (t.strip() for t in line.split(':', 1))
            out[name] = pc
        if line:
            pc += line.count(',') + 1 if line.startswith('.db') else 2 if BRANCH.match(line) else len(assemble(line, pc, known)[0])
    return out | {'': pc}


def assemble_loose(src, known, org=0x9000):
    return bytes(labels_of(src, org, known)[''] - org)


def tables(prg, chrrom):
    """Data tables of the AI: labels and .db lines (built from the game's own tables where they exist)."""
    s8 = lambda v: v - 256 if v > 127 else v
    vel = lambda a, d: s8(prg[0x1C000 + a - 0xC000 + 2 * d + 1]) * 256 + prg[0x1C000 + a - 0xC000 + 2 * d]
    row = lambda name, vals: f'{name}: .db ' + ','.join(str(v & 0xFF) for v in vals) + '\n'
    t = row('VTY', [round(vel(0xECB9, d) * 4 / 256) for d in range(16)])
    t += row('VTX', [round(vel(0xECB9, (d + 4) % 16) * 4 / 256) for d in range(16)])
    box = [prg[0x18000 + 0xBCB + 4 * i:][:4] for i in range(0x28)]
    t += row('EBOX', [max(1, (b[2]) // 4) << 4 | max(1, b[3] // 4) for b in box])
    t += row('OCX', [8, 16, 8, 8, 8, 8, 8, 8, 8, 32]) + row('OCY', [8, 8, 8, 252, 8, 16, 16, 16, 16, 8])
    t += row('OHX', [8, 16, 8, 8, 8, 8, 8, 8, 8, 32]) + row('OHY', [8, 8, 8, 5, 8, 16, 16, 16, 16, 8])
    t += row('BGX', [196, 168, 196, 168, 220, 156, 136, 136, 196]) + row('BGY', [168, 112, 168, 112, 164, 120, 112, 112, 112])
    t += row('HPX', [0x12, 0x0C]) + row('HPY', [9, 10]) + row('EADJ', [4, 10])
    # moves: 0-4 heli (stay, left, right, up, down), 5-8 jeep (stay, left, right, jump)
    dx = [0, -8, 8, 0, 0, 0, -8, 8, 0]
    t += row('CDX', dx)
    ys = [0] * 10 + [-10] * 5 + [10] * 5
    jump = [-2, -8, -8, -8, -8, -2, 8, 8, 8, 8, 4] + [0] * 10
    sym = {'STILL': 0, 'UPT': 10, 'DNT': 15, 'JMPT': 20, 'JMPT5': 25, 'JMPT6': 26}
    t += row('YSTEP', ys + jump)
    t += row('CYT', [0, 0, 0, 10, 15, 0, 0, 0, 20])
    t += row('CLEN', [5] * 5 + [8] * 3 + [10])
    t += row('EVS', [0, 3, 5, 8]) + row('EVE', [3, 5, 8, 9])
    t += row('CIX', [0, 1, 2, 3, 4, 0, 1, 2, 3])
    p = lambda d: 0x40 if d < 0 else 0x80 if d > 0 else 0
    t += row('CPAD', [p(d) for d in dx[:3]] + [0x10, 0x20] + [p(d) for d in dx[5:8]] + [1])
    # the arrow (white, black edge; palette 2 has both in every stage) goes into a filler tile that is free both in the
    # stage's sprite CHR bank (= $34) and in its boss's (7, final boss $1D)
    glyph = ['..3333..', '..3223..', '..3223..', '33322333', '32222223', '.322223.', '..3223..', '...33...']
    planes = bytes(sum((int(c in on) << (7 - x) for x, c in enumerate(l)), 0) for on in ('13', '23') for l in glyph)
    arrow = [0] * 0x12
    for b, tile in [(b, 0xB3) for b in (0, 2, 4, 6, 7, 9, 0xD, 0xF, 0x1D)] + [(0xB, 0xB5), (7, 0xB5)]:
        off = b * 4096 + tile * 16
        if chrrom[off:off + 16] != b'\xff' * 8 + bytes(8):
            raise SystemExit(f'CHR bank {b:X} tile {tile:X}: not a filler tile')
        chrrom[off:off + 16] = planes
        if b < 0x12 and (b, tile) != (7, 0xB5):
            arrow[b] = tile
    return t + row('ARROW', arrow), sym


def build(rom):
    if zlib.crc32(rom) != CRC:
        raise SystemExit(f'wrong ROM: CRC32 {zlib.crc32(rom):08X}, need Silk Worm (USA) {CRC:08X}')
    prg, chrrom = bytearray(rom[16:16 + 0x20000]), bytearray(rom[16 + 0x20000:])
    fx = lambda a: 0x1C000 + a - 0xC000
    tab, sym = tables(prg, chrrom)
    sym |= RAM | {'MARGIN': MARGIN, 'CALM': CALM, 'NEAR': NEAR, 'MARGB': 4 + MARGIN, 'BURSTON': BURST_ON, 'BURSTMASK': BURST_MASK, 'ARROWPAL': 2}

    # The computer player goes into bank 2 (maps of stages 7-9), in the $FF padding between its page-aligned tables.
    # Its source is cut at the ";---" lines into pieces that never fall through, packed into the gaps largest first.
    gaps = [(0x93AF, 0x9600), (0xA8BB, 0xAB00), (0xA184, 0xA2B0), (0x919D, 0x9280), (0xB424, 0xB500),
            (0x8FD3, 0x9080), (0xA2C0, 0xA380), (0xA4C8, 0xA580), (0xA6BB, 0xA780)]
    pieces = [q for src in (AI_A, AI_B, SCAN, SUBS) for q in src.split(';---\n')] + tab.splitlines(True)
    known = dict(sym)
    own = [{l.split(':')[0].strip() for l in q.splitlines() if ':' in l.split(';')[0]} for q in pieces]
    known |= {d: 0x9999 for o in own for d in o}
    pos = [g[0] for g in gaps]
    size = [len(assemble_loose(q, known)) for q in pieces]
    at = {}
    for k in sorted(range(len(pieces)), key=lambda k: -size[k]):
        room = [(gaps[g][1] - pos[g] - size[k], g) for g in range(len(gaps)) if gaps[g][1] - pos[g] >= size[k]]
        if not room:
            raise SystemExit(f'bank 2 is full: {size[k]} bytes left over')
        g = min(room)[1]
        at[k], pos[g] = pos[g], pos[g] + size[k]
    for final in (False, True):
        for k, q in enumerate(pieces):
            code, labels = (assemble_loose(q, known, at[k]), None) if not final else assemble(q, at[k], known)
            if not final:
                known |= {n: a for n, a in labels_of(q, at[k], known).items() if n in own[k]}
                continue
            assert len(code) == size[k]
            off = 0x8000 + at[k] - 0x8000
            if prg[off:off + size[k]] != b'\xff' * size[k]:
                raise SystemExit(f'bank 2 ${at[k]:04X}: not free')
            prg[off:off + size[k]] = code
    print('bank 2 gaps, bytes free:', [g[1] - p for g, p in zip(gaps, pos)])

    def put(src, bank, org, end, name):
        code, labels = assemble(src, org, known)
        off = bank * 0x4000 + (org & 0x3FFF)
        if org + len(code) > end or len(set(prg[off:off + len(code)])) != 1:
            raise SystemExit(f'{name}: {len(code)} bytes do not fit at {org:04X}')
        prg[off:off + len(code)] = code
        known.update(labels)
        print(f'{name}: {end - org - len(code)} bytes free')
    put(CONT, 2, 0x8008, 0x8100, 'bank 2')
    put(HOOK, 7, 0xFFC0, 0xFFFA, 'hook')
    put(FIXED, 7, 0xC008, 0xC100, 'fixed bank')
    put(MENU, 5, 0x8008, 0x8100, 'bank 5')
    w = lambda n: [known[n] & 0xFF, known[n] >> 8]

    speedup.apply(prg, chrrom, known['PADS'], known['LATEFR'])   # the NMI's pads go to the vehicles' drivers; it notes late frames
    patch(prg, fx(0xCAB1), [0x20, 0x9E, 0xE1], [0x20] + w('AIHOOK'))                # play: before the vehicles' update
    patch(prg, fx(0xCBBE), [0x20, 0x9E, 0xE1], [0x20] + w('AIHOOK'))                # boss: same
    patch(prg, fx(0xE304), [0xA5, 0x57, 0xD0, 0x0E, 0xA9, 0x08], [0x20] + w('LIVESH') + [0xB0, 0x0D, 0xEA])  # heli's last life lost
    patch(prg, fx(0xE693), [0xA5, 0x68, 0xD0, 0x0E, 0xA9, 0x08], [0x20] + w('LIVESJ') + [0xB0, 0x0D, 0xEA])  # jeep's
    patch(prg, fx(0xCCE1), [0xA5, 0x51, 0xC9, 0x08, 0xD0, 0x0F], [0x4C] + w('CONT') + [0xEA] * 3)            # CONTINUE screen
    patch(prg, fx(0xE202), [0xA2, 0x14], [0xA2, HOLD_DELAY])                        # B held: frames to the next shot, heli
    patch(prg, fx(0xE56D), [0xA2, 0x14], [0xA2, HOLD_DELAY])                        # jeep
    b5 = 5 * 0x4000
    patch(prg, b5 + 0x5E9, [0xA5, 0xED, 0xF0, 0x11, 0xA9, 0x02, 0x85, 0x3D],
          [0x20] + w('MENU1') + [0x4C, 0xFE, 0x85, 0xEA, 0xEA])                     # 2 PLAYERS also opens HELI / JEEP
    patch(prg, b5 + 0x62A, [0xA5, 0xED, 0x29, 0x01, 0x85, 0x3D], [0x20] + w('MENU2S') + [0xEA] * 3)
    patch(prg, b5 + 0x538, [0x85, 0xEE, 0xA5, 0x9D], [0x20] + w('STSEL') + [0xEA])  # Left/Right: stage
    patch(prg, b5 + 0x63D, [0xA5, 0xEB, 0xD0, 0x01, 0x60], [0x20] + w('STTXT') + [0xEA] * 2)
    patch(prg, fx(0xC827), [0xA9, 0x00, 0x85, 0x21], [0x20] + w('NEWST') + [0xEA])  # new game: stage
    return rom[:16] + bytes(prg) + bytes(chrrom), known


if __name__ == '__main__':
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'Silk Worm (USA).nes')
    dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, 'Silkworm - AI Partner.nes')
    out, _ = build(open(src, 'rb').read())
    open(dst, 'wb').write(out)
    print(f'{dst}: CRC32 {zlib.crc32(out):08X}')
