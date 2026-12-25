"""Build the 'AI Partner' hack of Cabal (USA).nes.

Usage: python make_cabal_partner.py "<Cabal (USA).nes>" [output.nes]

Select on controller 1 during play brings in player 2, driven by the CPU; Select again sends him
away. Out of lives, he comes back with the next Select. Start on controller 2 hands him to a human
(and still joins the game by itself, as in the original). No second controller is needed.

Independent of make_cabal_aim.py: the two change different bytes ($971D-$97A5 of bank 2 there) and
the ROM has no checksum, so their patches can be applied in either order, or alone. The AI plays
through player 2's held-buttons byte and steers by where the crosshair is, so it works with both
ways of aiming.

ROM: iNES, mapper 7 (AxROM), four 32 KiB PRG banks switched whole at $8000, CHR RAM. CRC32 of the
original file: 4D5F2EB0. File offset of CPU address a in bank b = 0x10 + b * 0x8000 + (a - 0x8000).

How the original calls between banks: LDX #function / LDY #bank / BRK (or JSR $FFA2). $FFA2 (the
same code in every bank) switches, jumps through the pointer table at $8000 of the bank ($CF2B in
bank 0) and switches back; $03 = current bank (bits 0-3) and nametable (bit 4). Bank numbers are
written over a table 00-13 at $FFCA (bus conflicts), so banks 4-7 already work. The NMI of banks
1-3 selects bank 0 with $03 AND #$FC.

Frame: the NMI (bank 0 $A55C) reads both pads ($A7BB) and, during play ($31/$32 set), ends in
$A889: LDX #$0C / LDY #$02 / JMP $FFA2, bank 2 function 12 ($9581), which turns the held buttons
$2F,X into $3B,X and moves the crosshairs. Then the main code runs the frame ($93E2: player states
at bank 2 $9019, player 2's Start at $968E, drawing at $944D: bank 2 function 0) with the NMI off,
and has to be done before $9462 waits for the sprite 0 hit at the HUD. During the LEVEL banner of a
stage only the frame routine runs, so Select is tested there, like Start.

RAM (X = player 0/1): held buttons $2F,X (A B Select Start Up Down Left Right, bit 7 to 0); frames
A has been held $35,X; crosshair $74,X/$76,X; player X $97,X (body centre +8); state routine
$99/$9A (player 1), $9B/$9C (player 2), 0 high byte = free to act, $91 rolling, $92+ dying, out or
between stages; state timer $9D,X; invincible $9F,X; lives $D4,X ($F2 = out, $F7 = 5); grenades,
two digits $D6-$D7, $D8-$D9 ($F2 = 0); score digits $DA-$DF, $E0-$E5; continues $60,X (counted down
while out); enemies left $CF; stage $D2-$D3.
  Letting go of A within 12 frames throws a grenade at the crosshair. Down+B+Left/Right rolls,
  and nothing hits a player whose state routine is set ($9500).
  Enemies, 10 slots sorted by Y every frame: X $075A, Y $0764 ($FF none), $0778 kind (high nibble)
  and object they are behind (low), $0782 state (0 none, 3 or bits 5-6 = can't be hit), $07AA
  armour (high nibble). A shot hits if X-8 <= ex < X+8 and Y-12 <= ey < Y-12+height ($AF33; height
  by kind, tables $CF2D and $A1BD).
  Objects, 15 slots, in 8-pixel tiles: x $0700 to $071E, y $070F to $072D, hit points $073C.
  Buildings, bosses, and the walls the players hide behind (they reach below row 22).
  Enemy bullets, 6 slots: X $07E8, Y $07EE ($FF none). They hit a player from Y $A0 within 4
  pixels of his centre, unless an object with hit points left stops them.
  Grenades in the air, 3 slots: $01A5 frames left, $01C2 owner ($FF enemy), X $01B6, Y $01B9.
  Explosions, 2 slots: $01C9 frames left, X $01C5, Y $01C7.
The AI's variables: $0180-$018F and $03B4-$03BC. The game's code doesn't refer to them, and nothing
writes them from the title through stages, bosses, map screens, stage wins and game over
(tools/cabal/freeram.lua). $03C0 and up looks free during play but is the background map, which
collapsing buildings are drawn into. AI_ON is $A5 while the CPU plays.

Patches:
  PRG grown to 256 KiB (cabal_rom.py); bank 4 = the code below.
  $A889  (bank 0, file 0x02899) A2 0C A0 02 -> A2 00 A0 04: function 0 of bank 4 (the AI writes
         player 2's buttons, then bank 2 function 12) instead of function 12 of bank 2.
  $944D  (bank 0, file 0x0145D) A0 02 A2 00 -> A0 04 A2 01: function 1 of bank 4 (Select, then
         bank 2 function 0) instead of function 0 of bank 2.
  $893E  (bank 0, file 0x0094E, 13 bytes) A9 F2 85 D4 85 D5 A9 00 85 60 85 61 60 -> A2 02 A0 04
         4C A2 FF + NOPs: function 2 of bank 4 (the same new-game reset, plus the AI's variables).

Notes:
User's choices: the AI helps without dominating (BURST_LEN, BURST_GAP, REACT) and never plays on alone.
The boss of stage 3-4 (blue cab leaving its trailers behind on the right) looks glitchy in the original too.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools', 'common'))
from asm6502 import assemble  # noqa: E402
from cabal_rom import load, offset, put_code, replace, save  # noqa: E402

CALL = 0xFFA2

SYMBOLS = {name: 0x0180 + i for i, name in enumerate(  # all cleared when he comes in (START_AI)
    'AI_ON SEL_PREV TICK RND GOAL RELOCATE COVERED DODGE_T DODGE_PAD TX TY TARGET ENGAGED ARMOUR '
    'GRENADE_T GRENADE_WAIT'.split())}
SYMBOLS |= {name: 0x03B4 + i for i, name in enumerate(  # all cleared at a new game only
    'IN_GAME IN_GAME2 WAS_AI STAGE NO_GIFT HIS_LIVES OPEN PAUSE BURST'.split())}
SYMBOLS |= {'CALL': CALL, 'PAD1': 0x2F, 'PAD2': 0x30, 'A_HELD2': 0x36, 'PX1': 0x97, 'PX2': 0x98,
            'CX': 0x75, 'CY': 0x77, 'P1CX': 0x74, 'STATE1': 0x9A, 'STATE2': 0x9C, 'LIVES1': 0xD4, 'LIVES2': 0xD5,
            'CONT1': 0x60, 'CONT2': 0x61, 'BEST': 0xF8, 'DIST': 0xF9, 'TMPX': 0xFA, 'TMPY': 0xFB,
            'SIDE': 0xFC, 'COUNT': 0xFD, 'OLDX': 0xFC}

# How good he is, in frames: longest burst, pause after it, shortest reaction to a new target (+0-15)
BURST_LEN, BURST_GAP, REACT = 30, 85, 40

# PLAY runs at the end of the NMI, while the main code waits for it ($A493), and FRAME between two
# bank calls of the frame routine: the game's scratch bytes $F8-$FD are free in both.
CODE = """
    .db <PLAY, >PLAY            ; function 0
    .db <FRAME, >FRAME          ; function 1
    .db <NEW_GAME, >NEW_GAME    ; function 2
PLAY:
    JSR BRAIN
    LDX #12
    LDY #2
    JMP CALL                    ; what $A889 called

NEW_GAME:                       ; replaces $893E
    LDA #$F2
    STA LIVES1
    STA LIVES2
    LDA #0
    STA CONT1
    STA CONT2
    LDX #15
CLEAR_ALL:
    STA AI_ON,X
    CPX #9
    BCS CLEAR_NEXT
    STA IN_GAME,X
CLEAR_NEXT:
    DEX
    BPL CLEAR_ALL
    RTS

FRAME:
    JSR RULES
    LDA PAD1
    AND #$20                    ; Select
    CMP SEL_PREV
    BEQ NO_SELECT
    STA SEL_PREV
    TAX
    BEQ NO_SELECT
    JSR SELECT
NO_SELECT:
    LDX #0
    LDY #2
    JMP CALL                    ; what $944D called

; lives: who comes back, and when
RULES:
    LDA $D2
    ASL A
    ASL A
    ASL A
    ORA $D3
    CMP STAGE
    BEQ SAME_STAGE
    STA STAGE                   ; new stage: whoever was out is back with 3 lives
    LDA #0
    STA NO_GIFT
    LDA HIS_LIVES
    CMP #$F2
    BNE NEW_STAGE1
    LDA #$F5
    STA HIS_LIVES
NEW_STAGE1:
    LDX #1
NEW_STAGE_LOOP:
    LDA IN_GAME,X
    BEQ NEW_STAGE_NEXT
    LDA LIVES1,X
    CMP #$F2
    BNE NEW_STAGE_NEXT
    LDA #$F5
    JSR ENTER
    CPX #0
    BEQ NEW_STAGE_NEXT
    LDA WAS_AI
    CMP #$A5
    BNE NEW_STAGE_NEXT
    JSR START_AI
    LDX #1
NEW_STAGE_NEXT:
    DEX
    BPL NEW_STAGE_LOOP
SAME_STAGE:
    LDA LIVES1
    CMP #$F2
    BNE PLAYER1_IN
    LDA AI_ON                   ; player 1 is out: he takes one of the partner's lives
    CMP #$A5
    BNE CHECK2
    LDA LIVES2
    CMP #$F2
    BEQ CHECK2
    LDA NO_GIFT
    BNE HE_LEAVES
    DEC LIVES2
    LDA #$F3
    LDX #0
    JSR ENTER
    LDA LIVES2
    CMP #$F2
    BNE CHECK2
HE_LEAVES:
    LDA #$F2                    ; that was his last one, or he has none to give
    STA LIVES2
    JSR LEAVE
    LDA #1
    STA IN_GAME2
    RTS
PLAYER1_IN:
    LDA #1
    STA IN_GAME
CHECK2:
    LDA LIVES2
    CMP #$F2
    BEQ PLAYER2_OUT
    LDA #1
    STA IN_GAME2
    LDA AI_ON
    STA WAS_AI
    RTS
PLAYER2_OUT:
    LDA AI_ON
    CMP #$A5
    BNE RULES_RTS
    LDA #0
    STA AI_ON
    LDA #$F2
    STA HIS_LIVES
RULES_RTS:
    RTS

; player X comes (back) into play with A lives ($F2 + n); as $9292-$929A after a death
ENTER:
    STA LIVES1,X
    LDA #$C0
    STA $9F,X
    LDA #0
    STA $9D,X
    STA $A1,X
    CPX #0
    BNE ENTER2
    STA STATE1
    STA $78
    BEQ ENTER_RTS
ENTER2:
    STA STATE2
    STA $7A
ENTER_RTS:
    LDA #4
    STA $7F,X
    RTS

BRAIN:
    LDA AI_ON
    CMP #$A5
    BNE BRAIN_RTS
    LDA LIVES2
    CMP #$F2
    BEQ BRAIN_RTS
    LDA PAD2
    AND #$10                    ; Start on controller 2: a human takes over
    BEQ THINK
    LDA $37                     ; and that press doesn't pause the game
    STA $3A
    LDA #0
    STA $38
AI_OFF:
    LDA #0
    STA AI_ON
BRAIN_RTS:
    RTS

THINK:
    LDA #0
    STA PAD2
    LDA $CF
    BEQ BRAIN_RTS               ; stage won
    LDA STATE2
    BNE BRAIN_RTS               ; rolling, dying, walking off
    INC TICK
    LDA TICK
    AND #3
    BNE NO_TIMERS
    JSR TIMERS
NO_TIMERS:
    JSR DANGER
    LDA DODGE_T
    BEQ NO_DODGE
    DEC DODGE_T
    LDA DODGE_PAD
    STA PAD2
    RTS
NO_DODGE:
    LDA GRENADE_T
    BEQ NO_GRENADE
    DEC GRENADE_T               ; let go of A, press it for a moment, let go: throw
    BEQ BRAIN_RTS
    CMP #8
    BCS BRAIN_RTS
    LDA #$80
    STA PAD2
    RTS
NO_GRENADE:
    LDA RELOCATE
    BNE HAVE_GOAL
    JSR NEW_GOAL
HAVE_GOAL:
    LDA GOAL
    SEC
    SBC PX2
    BCS GOAL_RIGHT
    EOR #$FF
    ADC #1
    LDX #$02
    BNE GOAL_DIST
GOAL_RIGHT:
    LDX #$01
GOAL_DIST:
    CMP #4
    BCC AT_GOAL
    LDY A_HELD2                 ; not a grenade tap: finish a short burst first
    BEQ WALK
    CPY #13
    BCC AT_GOAL
WALK:
    CMP #28
    TXA
    BCC WALK_SET
    ORA #$40                    ; far: run
WALK_SET:
    STA PAD2
    RTS

AT_GOAL:
    LDA TICK
    AND #3
    CMP #2
    BNE AIM
    JSR PICK
AIM:
    LDA TARGET
    BPL AIM_LIVE
    RTS
AIM_LIVE:
    LDA A_HELD2                 ; pauses wait until letting go doesn't throw a grenade
    BEQ AIM_PAUSE
    CMP #13
    BCC AIM_GO
AIM_PAUSE:
    LDA $6E                     ; no slacking against a boss
    BNE AIM_GO
    LDA PAUSE
    BEQ AIM_GO
    DEC PAUSE
    LDA #0
    STA BURST
    RTS
AIM_GO:
    INC BURST
    LDA BURST
    CMP #BURST_LEN
    BCC AIM_FIRE
    LDA #BURST_GAP
    STA PAUSE
AIM_FIRE:
    LDY #$80                    ; fire all the time while aiming
    LDA TX
    SEC
    SBC CX
    BCC AIM_LEFT
    CMP #4
    BCC AIM_Y
    INY
    BNE AIM_Y
AIM_LEFT:
    CMP #$FD
    BCS AIM_Y
    INY
    INY
AIM_Y:
    STY PAD2
    LDA TY
    SEC
    SBC CY
    BCC AIM_UP
    CMP #3
    BCC AIM_DONE
    LDA #$04
    BNE AIM_OR
AIM_UP:
    CMP #$FE
    BCS AIM_DONE
    LDA #$08
AIM_OR:
    ORA PAD2
    STA PAD2
    RTS
AIM_DONE:
    LDA ARMOUR                  ; vehicle in the sights: a grenade now and then
    BEQ AIM_RTS
    LDA GRENADE_WAIT
    BNE AIM_RTS
    LDA PAD2
    AND #$03
    BNE AIM_RTS
    LDA $D8
    CMP #$F2
    BNE THROW
    LDA $D9
    CMP #$F2
    BEQ AIM_RTS
THROW:
    LDA #10
    STA GRENADE_T
    LDA #40
    STA GRENADE_WAIT
AIM_RTS:
    RTS

; every 4th frame: timers, and whether a wall protects him
TIMERS:
    LDA RELOCATE
    BEQ TIMER2
    DEC RELOCATE
TIMER2:
    LDA GRENADE_WAIT
    BEQ TIMER3
    DEC GRENADE_WAIT
TIMER3:
    LDA PX2
    CLC
    ADC #8
    LSR A
    LSR A
    LSR A
    STA TMPX
    LDY #14
COVER_LOOP:
    JSR IS_WALL
    BCC COVER_NEXT
    LDA TMPX
    CMP $0700,Y
    BCC COVER_NEXT
    CMP $071E,Y
    BCC COVER_YES
COVER_NEXT:
    DEY
    BPL COVER_LOOP
    LDA OPEN                    ; his wall is gone: move on soon
    BNE COVER_NO
    LDA RELOCATE
    CMP #16
    BCC COVER_NO
    LDA #16
    STA RELOCATE
COVER_NO:
    LDA #0
    STA COVERED
    RTS
COVER_YES:
    LDA #1
    STA COVERED
    RTS

; C = 1 if object Y is a standing wall in front of the players
IS_WALL:
    LDA $073C,Y
    BEQ IS_WALL_NO
    LDA $070F,Y
    CMP #18
    BCC IS_WALL_RTS
    LDA $072D,Y
    CMP #22
    RTS
IS_WALL_NO:
    CLC
IS_WALL_RTS:
    RTS

; a wall to run to (not player 1's, not this one), else any spot
NEW_GOAL:
    JSR RANDOM
    AND #$3F
    CLC
    ADC #40
    STA RELOCATE                ; 2.7 to 6.9 seconds
    LDA #0
    STA OPEN
    JSR RANDOM
    AND #$0F
    TAY
    LDA #15
    STA COUNT
GOAL_LOOP:
    TYA                         ; every 7th of the 15 objects: neighbours are far apart
    SEC
    SBC #7
    BCS GOAL_TEST
    ADC #15
GOAL_TEST:
    TAY
    JSR IS_WALL
    BCC GOAL_NEXT
    LDA $0700,Y
    CLC
    ADC $071E,Y
    ASL A                       ; (x0 + x1) * 4 = centre; tiles are 0-32, so up to 252
    ASL A
    SEC
    SBC #8
    JSR GOAL_CLAMP
    SEC
    SBC PX2
    JSR ABS
    CMP #12
    BCC GOAL_NEXT
    LDA LIVES1
    CMP #$F2
    BEQ GOAL_RTS
    LDA GOAL
    SEC
    SBC PX1
    JSR ABS
    CMP #24
    BCS GOAL_RTS
GOAL_NEXT:
    DEC COUNT
    BNE GOAL_LOOP
    LDA COVERED                 ; nowhere better
    BEQ GOAL_RANDOM
    LDA PX2
    STA GOAL
    RTS
GOAL_RANDOM:
    INC OPEN
    JSR RANDOM
    AND #$7F
    CLC
    ADC #$38
GOAL_CLAMP:
    CMP #$10
    BCS GOAL_LOW
    LDA #$10
GOAL_LOW:
    CMP #$DC
    BCC GOAL_STORE
    LDA #$DC
GOAL_STORE:
    STA GOAL
GOAL_RTS:
    RTS

; after SEC / SBC: A = |difference|
ABS:
    BCS ABS_RTS
    EOR #$FF
    ADC #1
ABS_RTS:
    RTS

RANDOM:
    LDA RND
    ASL A
    ASL A
    CLC
    ADC RND
    ADC $4A
    ADC CX
    STA RND
    LSR A
    LSR A
    EOR RND
    RTS

; sets DODGE_T / DODGE_PAD when something is about to hit
DANGER:
    LDY #2
GREN_LOOP:
    LDA $01A5,Y
    BEQ GREN_NEXT
    LDA $01C2,Y
    CMP #$FF
    BNE GREN_NEXT
    LDA $01B9,Y
    CMP #$78
    BCC GREN_NEXT
    LDA $01B6,Y
    JSR FROM_ME
    CMP #26
    BCC ROLL
GREN_NEXT:
    DEY
    BPL GREN_LOOP
    LDY #1
BOOM_LOOP:
    LDA $01C9,Y
    BEQ BOOM_NEXT
    LDA $01C7,Y
    CMP #$98
    BCC BOOM_NEXT
    LDA $01C5,Y
    JSR FROM_ME
    CMP #20
    BCC ROLL
BOOM_NEXT:
    DEY
    BPL BOOM_LOOP
    LDA DODGE_T
    BNE DANGER_RTS
    LDY #5
BULLET_LOOP:
    LDA $07EE,Y
    CMP #$88
    BCC BULLET_NEXT
    CMP #$C0
    BCS BULLET_NEXT
    CMP #$A0
    BCS BULLET_NEAR             ; past the walls' top edge: this one can hit
    LDX COVERED
    BNE BULLET_NEXT
BULLET_NEAR:
    LDA $07E8,Y
    JSR FROM_ME
    CMP #11
    BCS BULLET_NEXT
    CMP #7
    BCS SIDESTEP
    LDA $07EE,Y                 ; about to hit: rolling, nothing can touch him
    CMP #$94
    BCC SIDESTEP
    BCS ROLL
BULLET_NEXT:
    DEY
    BPL BULLET_LOOP
DANGER_RTS:
    RTS
ROLL:
    JSR AWAY
    ORA #$44                    ; Down + B
    STA DODGE_PAD
    LDA #2
    STA DODGE_T
    RTS
SIDESTEP:
    JSR AWAY
    ORA #$40                    ; B
    STA DODGE_PAD
    LDA #5
    STA DODGE_T
    RTS

; A = |A - body centre|, SIDE = 0 if it is on the left
FROM_ME:
    SEC
    SBC #8
    BCS FROM_ME2
    LDA #0
FROM_ME2:
    LDX #0
    SEC
    SBC PX2
    BCC FROM_ME3
    INX
FROM_ME3:
    STX SIDE
    CPX #1                      ; carry of the subtraction
    JMP ABS

; A = Left or Right: away from SIDE, but not into the edge of the screen
AWAY:
    LDA PX2
    CMP #$28
    BCC AWAY_RIGHT
    CMP #$C8
    BCS AWAY_LEFT
    LDA SIDE
    BNE AWAY_LEFT
AWAY_RIGHT:
    LDA #$01
    RTS
AWAY_LEFT:
    LDA #$02
    RTS

; choose what to shoot: the enemy nearest to the crosshair (the farthest one after 2.7 seconds on
; the same job), else the nearest building or boss part
PICK:
    LDA TX
    STA OLDX
    LDA #$FF
    STA TARGET
    STA BEST
    LDA #0
    STA ARMOUR
    INC ENGAGED
    LDA ENGAGED
    CMP #41
    BCC PICK_GO
    LDA #0
    STA ENGAGED
PICK_GO:
    LDA $6E                     ; a boss fight: the boss first (old enemies linger in the slots)
    BEQ PICK_ENEMY
    JSR PICK_OBJECT
    LDA TARGET
    BPL PICK_DONE
    JSR PICK_ENEMIES
    JMP PICK_DONE
PICK_ENEMY:
    JSR PICK_ENEMIES
    LDA TARGET
    BPL PICK_DONE
    JSR PICK_OBJECT
PICK_DONE:
    LDA TX                      ; a new target: a moment to react
    SEC
    SBC OLDX
    JSR ABS
    CMP #24
    BCC PICK_SAME
    LDA PAUSE
    BNE PICK_SAME
    JSR RANDOM
    AND #$0F
    CLC
    ADC #REACT
    STA PAUSE
PICK_SAME:
    LDA TY                      ; never into our own walls
    CMP #$9A
    BCC PICK_LOW
    LDA #$9A
PICK_LOW:
    CMP #$20
    BCS PICK_HIGH
    LDA #$20
PICK_HIGH:
    STA TY
    LDA TX
    CMP #$10
    BCS PICK_X
    LDA #$10
PICK_X:
    CMP #$F8
    BCC PICK_X2
    LDA #$F8
PICK_X2:
    STA TX
    RTS

PICK_ENEMIES:
    LDY #9
ENEMY_LOOP:
    LDA $0782,Y
    AND #$7F
    BEQ ENEMY_NEXT
    CMP #3
    BEQ ENEMY_NEXT
    AND #$60
    BNE ENEMY_NEXT
    LDA $0764,Y
    CMP #$C0
    BCS ENEMY_NEXT
    LDA $0778,Y
    LSR A
    LSR A
    LSR A
    LSR A
    TAX
    CPX #$0F
    BNE ENEMY_AIM
    LDA $0782,Y                 ; plane: worth one hit, it drops something
    AND #$7F
    CMP #1
    BNE ENEMY_NEXT
ENEMY_AIM:
    LDA $0764,Y
    CLC
    ADC AIM_DY,X
    STA TMPY
    LDA $075A,Y
    STA TMPX
    JSR RATE
    BCC ENEMY_NEXT
    LDA $07AA,Y
    AND #$F0
    STA ARMOUR
ENEMY_NEXT:
    DEY
    BPL ENEMY_LOOP
    RTS

PICK_OBJECT:
    LDY #14
OBJECT_LOOP:
    LDA $073C,Y
    BEQ OBJECT_NEXT
    LDA $072D,Y
    BEQ OBJECT_NEXT             ; boss part not on the field
    CMP #22
    BCS OBJECT_NEXT             ; not our walls
    CLC
    ADC $070F,Y
    ASL A
    ASL A
    STA TMPY
    LDA $0700,Y
    CLC
    ADC $071E,Y
    ASL A
    ASL A
    STA TMPX
    JSR RATE
OBJECT_NEXT:
    DEY
    BPL OBJECT_LOOP
    RTS

; if TMPX/TMPY is a better target than the best so far: take it, C = 1
RATE:
    LDA TMPX
    SEC
    SBC CX
    JSR ABS
    STA DIST
    LDA TMPY
    SEC
    SBC CY
    JSR ABS
    CLC
    ADC DIST
    BCC RATE_FIT
    LDA #$FE
RATE_FIT:
    STA DIST                    ; leave player 1 the ones he is aiming at
    LDA LIVES1
    CMP #$F2
    BEQ RATE_FREE
    LDA TMPX
    SEC
    SBC P1CX
    JSR ABS
    CMP #40
    LDA DIST
    BCS RATE_ENGAGED
    ADC #80
    BCC RATE_ENGAGED
    LDA #$FE
    BNE RATE_ENGAGED
RATE_FREE:
    LDA DIST
RATE_ENGAGED:
    LDX ENGAGED
    BNE RATE_CMP
    EOR #$FF
RATE_CMP:
    CMP BEST
    BCS RATE_NO
    STA BEST
    LDA TMPX
    STA TX
    LDA TMPY
    STA TY
    STY TARGET
    SEC
    RTS
RATE_NO:
    CLC
    RTS

SELECT:
    LDA LIVES2
    CMP #$F2
    BEQ JOIN
    LDA AI_ON                   ; a human player 2 stays
    CMP #$A5
    BNE SELECT_RTS
    LDA STATE2
    BNE SELECT_RTS
LEAVE:
    LDA LIVES2
    STA HIS_LIVES
    LDX #0
    STX IN_GAME2
    STX AI_ON
    STX PAD2
    STX CONT2
    STX $A2
    STX $7A
    LDA #3                      ; the "out" state ($92B5), its countdown over
    STA $9E
    LDA #5
    STA $7B
    LDA #$F2
    STA LIVES2
    LDA #$B5
    STA $9B
    LDA #$92
    STA STATE2
SELECT_RTS:
    RTS

JOIN:                           ; as $96A0-$96B4 does for Start
    LDA LIVES1
    CMP #$F2
    BEQ SELECT_RTS
    LDA STATE1                  ; walking off after a won stage
    CMP #$93
    BCS SELECT_RTS
    LDX #5
    LDA #$F2
JOIN_SCORE:
    STA $E0,X
    DEX
    BPL JOIN_SCORE
    LDA HIS_LIVES
    BEQ JOIN_FRESH
    CMP #$F2
    BNE JOIN_LIVES
    LDA #1                      ; he had run out: 3 more, but not to give away
    STA NO_GIFT
    LDA #$F5
    BNE JOIN_LIVES
JOIN_FRESH:
    LDA #$F7
JOIN_LIVES:
    LDX #1
    JSR ENTER
START_AI:
    LDX #15
    LDA #0
JOIN_CLEAR:
    CPX #1                      ; keep SEL_PREV
    BEQ JOIN_KEEP
    STA AI_ON,X
JOIN_KEEP:
    DEX
    BPL JOIN_CLEAR
    STX TARGET
    STA PAUSE
    STA BURST
    LDA $4A
    STA RND
    LDA #$A5
    STA AI_ON
    RTS
"""


def patch(rom):
    def prg(bank, addr, n):
        o = offset(bank, addr)
        return bytes(rom[o:o + n])

    # aim point = enemy Y + 12 - height / 2, by kind
    size = prg(0, 0xCF2D, 17)
    heights = prg(0, 0xA1BD, 8)
    dy = [12 - heights[(size[k if k < 15 else 16] >> 3 & 6) + 1] // 2 for k in range(16)]
    tables = 'AIM_DY:\n .db ' + ', '.join(str(v & 0xFF) for v in dy) + '\n'
    code, _ = assemble(CODE + tables, 0x8000, SYMBOLS | {
        'BURST_LEN': BURST_LEN, 'BURST_GAP': BURST_GAP, 'REACT': REACT})
    put_code(rom, 4, code)
    replace(rom, 0, 0xA889, 'A2 0C A0 02 4C A2 FF', 'A2 00 A0 04 4C A2 FF')
    replace(rom, 0, 0x893E, 'A9 F2 85 D4 85 D5 A9 00 85 60 85 61 60', 'A2 02 A0 04 4C A2 FF' + ' EA' * 6)
    replace(rom, 0, 0x944D, 'A0 02 A2 00 00', 'A0 04 A2 01 00')


if __name__ == '__main__':
    rom = load(sys.argv[1])
    patch(rom)
    save(sys.argv[2] if len(sys.argv) > 2 else os.path.join(
        os.path.dirname(sys.argv[1]) or '.', 'Cabal (AI Partner).nes'), rom)
