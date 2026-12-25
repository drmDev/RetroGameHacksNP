"""The computer partner of the AI Co-op hack: what he does, his RAM, his numbers and the code of bank $1E, which also holds the title menu
and the turtle select. make_tmnt3_coop.py imports it; there are the engine map, the patches that lead here and the tests.

- His attacks, as the user wants them (FIGHT): the throw (Down+B) kills any ordinary enemy at once, so mostly that one. The small
  ones with 0 HP (mousers) get a normal hit.
  - The special costs 8 HP, so he saves it for tough enemies. With more than 3 points of health left only against bosses (BOSSL: who had
    9 HP or more in a boss scene) and heavy ones (HP 5-8: armoured soldiers with girders or guns), then always when it reaches them.
  - With 3 points or less left (WEAK): always when it reaches anybody. On the last point it is free, but only at
    somebody in reach: against shots too he spun on the spot for good in front of the gunmen (GUN).
  - Bosses: special after special. He is invulnerable during one ($0500 counts from $FF), and AGAIN lets him start the next at the first
    possible frame, 2-3 frames after the last. The game refuses the special of Raphael and Michelangelo towards the edge of the screen from
    right beside it (SPEDGE), where bosses like to stand: a normal hit there, with 3 points or less the special the other way.
    8 boss scenes x 4 turtles: damage 3073 -> 5780 against specials only when weak; without SPEDGE 5211. Turning round always: 5616.
  - Reach in depth (SPY0-3, measured, partner minus boss): Leonardo -16 to 16, Raphael -13 to 14, Michelangelo -14 to 15, Donatello
    -13 to 14. Bebop's fists: -13 to 15. So only Leonardo has a lane, 14-16 above a boss, where he hits and isn't hit (ABOVE); the
    others gained nothing from standing aside.
  - A boss at the edge of the screen (ATEDGE): he waits some steps towards the middle, up to 4 s, so that he comes out. 8 boss scenes:
    frames at the edge 2292 -> 1865, damage 1853 -> 1760. For ordinary enemies it only cost kills, so he does fight those there.
  - Krang (type $0B, level $0D): the upper half that flies about alone (state $15 and up) can't be hurt, so only the legs count (VALID).
    They run to and fro in one lane, 3 px a frame, and hit from 40 px: out of that lane, special from beside (ba_k). 12 scenes:
    damage 532 -> 684, health lost 818 -> 302.
  - Shells with two robots (EGG; type $72, state 2 falls, 3 lies, 4 opens after about 4 s, the robots land 36 px to each side): nothing
    hurts them, a hit knocks them 35 px on, a special 65. He knocks them to the middle from outside with normal hits.
  - Gunmen at the right edge (GUN; type $57, level 8): their bullets climb 1 px in 6 and pass over his head beyond about 90 px, but hit
    him in a jump. Between their lanes he walks up to them unhurt.
  - Mousers (MOUSE): never from above or below, they leap at him and hold on; from 26-31 px beside them, and early. Bites 22 -> 3.
  - Reach of the special per turtle (SPXT...): Leonardo 40 px all around, Raphael flies 112 px, Michelangelo 96 px and also high up,
    Donatello about 56 px but deeper lanes.
  - Jump kicks only to cover a long way (LEAP, holes) and at what flies, as the user wants it: up close he jumped past the enemy (a
    recorded stage 1: 15 of 17 hit nobody, while 11 of 14 throws did). Measured: a leap moves him about 105 px in 50 frames.
  - What flies: a jump kick from 8-40 px above it (ai_fly); not from right below, and off it while he rises, since touching it hurts.
- Staying alive (measured on a recorded play test: half of his actions were jump kicks, which cost him most of his health and killed
  almost nobody; his specials paid for themselves):
  - No jump kick that comes down next to an enemy (LANDING).
  - 0 HP is not dead: soldiers and bosses fight on until one more hit lands (VALID). Enemies at the very edge of the screen count too.
  - A soldier's kick (state 6) hits 14 frames after it starts, up to 36 px away; throws reach 31 px. In between: a step back (BACK).
  - Slash rolling in his shell (type 3, state $0A) and Leatherhead whirling (type 7, state 8): out of the way.
  - The truck on the highway hits everybody within 56 px at a depth below $BF: to the front of the road (ba_t). Its grenades fly over
    all lanes and come down about 130 px from it: near to it, else out of their lane.
  - Mines (ba_m): into a lane without any, else an early hit. Jumping over them was worse: he hardly changes lanes in the air.
- Barrels and bowling balls (BARREL; balls: types $20, $43, $81, attack $0F): straight up when one is near; no travelling jump kicks while they roll.
- Lasers (BARREL): over the low ones straight up, on the ground for the high ones, which would hit him in a jump. While they are about he
  only fights on the ground.
- The rooftop's electric sign (SIGN): he stays out of the lanes next to it.
- Krang's electric grid (GRID): PROBE treats it as a hole.
- The lift's ball (BARREL): he keeps away until it has burst.
- Three attacks in a row that hit nobody: closer in depth; eight: somebody else (MISS).
- A long way to go: jump kicks cover it (LEAP). A shot in his lane: a jump over it, without a kick (DODGE).
- Up/down together with left/right into the back wall stops a turtle completely (in the air too): GO then goes along the wall (WALL).
- An enemy he can't get at is left alone for two seconds (IGN, IGS), the others not.
- Holes (EDGE, AHEAD): over them with a jump kick if there is floor behind, else he waits and then joins player 1. A fall puts him back
  beside player 1 when that one stands. In the air he doesn't steer over an edge (VSAFE, HSAFE); being knocked off the lift still happens.
- A fall off an edge towards the back wall may never end ($07BF stays 1, seen on level 6's stairs), and player 1 can't scroll then:
  after FALL_T frames he joins player 1.
- No deliberate pauses anywhere (unlike TMNT II's partner): the special costs health here, so he doesn't dominate anyway.
- On the ground he decides every other frame; sprites.py and speedup.py save far more time than he takes.
"""

SYM = dict(
    # our RAM (page 1 below the stack; only cleared at power-on)
    HUM=0x01B0, SEL=0x01B1, WARP=0x01B2, JK=0x01B3, STK=0x01B4, LX=0x01B5, LY=0x01B6, TGT=0x01B7, BEST=0x01B8,
    ROOMT=0x01CF, FALL=0x01D0, BOSSL=0x01C7, AGAIN=0x01C8, IGN=0x01B9, OUT=0x01BA, HIT=0x01BB, CPU=0x01BC, LOST=0x01BD, WALK=0x01BE, WDY=0x01BF, MOVING=0x01C0, LVL=0x01C1,
    MISS=0x01C2, FF=0x01C3, LHP=0x01C4, EDGT=0x01C5, TX2=0x01C6,
    SIGN=0x01C9, EFLAG=0x01CA, WALL=0x01CB, IGS=0x01CC, FLY=0x01CD, ROLLF=0x01CE,
    GRID=0x01D1, NOGO=0x01D2,
    # scratch, free while the player code hasn't started
    ADX=0x00, SGX=0x01, ADY=0x02, SGY=0x03, TX=0x04, TY=0x05,
    # tuning
    LAST=8,             # HP below this = the last point of the bar: the special costs nothing any more: against shots too
    WEAK=24,            # HP below this (three points left): the special whenever somebody is in its reach
    TURN_HP=24,         # HP below this: next to the edge of the screen he flies the other way, else a normal hit
    HEAVY=5, HEAVY_TO=9,        # an enemy with this much HP (up to HEAVY_TO - 1): one special kills it, no other attack
    LASER=0x78, LAS_J=36, LAS_A=72,     # lasers: jumps when a low one is this near / no attack any more
    ROOM_E=48, ROOM_X=80, ROOM_T=120, ROOM_A=1,
    OFF_Y=14, OFF_TOP=0x98, OFF_DN=16, SPY0=17, SPY1=14, SPY2=15, SPY3=14,
    KRANG=0x0B, TORSO=0x15, LEGS_S=0x0C, LEGS_X=140, LEGS_Y=15, LEGS_X1=56,
    ROBOT=0x72, EGG_X=22, EGG_X0=5, EGG_L=0x60, EGG_R=0xA0, TURRET=0x57, GUN_Y=12, GUN_X2=112,
    FALL_T=75,
    BOWL=0x0F,          # what bowling balls do to whom they hit ($05E9), nothing else does
    ROLL=0x77, ROLL_X=44, ROLL_Y=18,    # barrels: jumps when one is this near
    TRUCKT=0xD3, TRUCK_Y=0xC2, TRUCK_X=72,  # the truck on the highway: hits everybody nearer to the back wall than depth $BF
    GRENADE=0x14, GREN_X=60, GREN_Y=16,     # what is thrown from it: walks out of its lane
    MINE=0x70, MINE_X=160, MINE_Y=13, MINE_S=18, MINE_H1=30, MINE_H2=50,    # the water stage's mines: leaves their lane when one is
    LANE_T=0x72, LANE_B=0xBC,   # this near, by this much; hits at it between H1 and H2
    SLASH=0x03, SHELL_Y=26,     # Slash: rolling in his shell (state $0A), out of his lane
    CLEAR_X=44, CLEAR_Y=20,     # no jump kick that would come down this near to an enemy
    EDGE_X=4, LEATHER=7, SPIN_S=8, SPIN_X=56,
    KICK_T1=5, KICK_T2=9, KICK_S=6, BACK_X=46,  # soldiers' kick: state 6, hits 14 frames later up to 36 px away: a step back
    RISE_X=34,          # on his way up he keeps this far from what flies
    GRIDT=0xE2,         # Krang's electric grid
    SIGNT=0xD5, SIGN_Y=0x89,    # the rooftop's electric sign: shocks anybody at a depth below $84, in the air too
    MO_X=26, MO_X1=16, MO_Y=28,     # mousers: how far he keeps to their side / hits anyway / depth at which he hits a leaping one
    MOUSER=0x71, BALL=0x73, BALL_X=48, BALL_Y=20,    # the lift's ball: keeps this far away until it bursts
    P_THROW=192,        # of 256, among what is left: throws (Down+B), else the normal attack (bosses: no throws)
                        # so 75% throw, 25% normal
    BOSS=0x3F,          # enemy tile bank $37 from here on: the game doesn't let a throw kill
    HIT_X=31, STOP_X=20, HIT_Y=9, GO_Y=4, HIGH=24, FLY_X=72, FLY_Y=20,
    KICK_X0=8, KICK_X=38, KICK_Y=9, KICK_Z0=8, KICK_Z=40,    # a jump kick hits what is this far ahead / to the side / below him
    WALLT=40,
    SHOT_X=44, SHOT_Y=11, LIVES=2, NEAR=0x20, FAR=0x38, NEAR_DY=6, FAR_DY=16,
    LEAP_X=120, LEAP_FAR=150,    # this far from where he wants to be: a jump kick / a long one
    LAND=72,            # how far a jump kick over a hole carries him
    LAND2=36, PAIR=0x1E,
    SOUND=0x919E, PUSHPAIR=0x86F9, POPPAIR=0x871C, ANIM=0x855C, TERRAIN=0x8641,
)

SRC = """
         .db PAIR            ; the game reads its bank number back from here
; ---------------------------------------------------------------- title
TINIT:   LDA #0
         STA SEL
         STA CPU
         STA HUM             ; the computer is player 2
         BEQ DRAW
TITLE:   LDA $F8
         LSR A
         BCS ti_r
         LSR A
         BCC ti_rts
         DEC SEL
         BPL ti_ch
         LDA #7
         BNE ti_set
ti_r:    LDX SEL
         INX
         TXA
         AND #7
ti_set:  STA SEL
ti_ch:   LDY #1              ; restart the wait for the demo
         JSR $819D
         LDA #$3B
         JSR SOUND
DRAW:    LDX $26             ; STAGE n
         LDY #0
dr_1:    LDA TEXT,Y
         STA $0300,X
         INX
         INY
         CPY #9
         BCC dr_1
         LDA SEL
         CLC
         ADC #$81
         STA $0300,X
         INX
         LDA #$FF
         STA $0300,X
         INX
         STX $26
ti_rts:  RTS
TEXT:    .db 1,$D6,$22,$A2,$A3,$90,$96,$94,0

; ---------------------------------------------------------------- SELECT YOUR TURTLE: player 1 picks for both
PICK:    LDA $28
         BEQ pk_x
         LDA $F9
         BEQ pk_1
         LDA #$FF            ; pad 2 is used: a human
         STA HUM
pk_1:    LDA HUM
         BNE pk_2
         LDA $42             ; bit 0 = player 1 still chooses, bit 1 = player 2
         CMP #2
         BNE pk_x
         LDA $F8
         STA $F9
         LDA #0
         STA $F8
pk_2:    LDA $69             ; the second cursor appears now: the game itself moves it right from Don (Mike, if player 1 has Don) to
         BPL pk_x            ; the first free turtle: Leo or Raph. This press counts for nothing else
         LDA $23             ; only in the frame in which the game moves it ($A131), or Don's place would be seen first
         AND #3
         CMP #3
         BNE pk_x
         LDY #3
         CPY $68
         BNE pk_3
         DEY
pk_3:    STY $69
         TSX                 ; returns to $A0F0 instead of $A0ED: without the flags' $A40F, which would show his flag at Don for a frame
         LDA $0103,X
         CMP #$EC
         BNE pk_4
         LDA #$EF
         STA $0103,X
pk_4:
         LDA #1
         STA $F9
pk_x:    LDA $3C
         STA FF
         JMP RESET

NEXT:    LDA $28
         BEQ nx_x
         LDA HUM
         BNE nx_x
         LDA $6B
         AND #$3F
         BNE nx_x
         LDA $0506
         CMP #2
         BCC nx_x
         LDA #LIVES
         STA $6B
         LDA #$7F
         STA $04F2
         LDA #0
         STA $0506
nx_x:    RTS

RESET:   LDA #0
         STA WARP
         STA JK
         STA STK
         STA IGN
         STA LOST
         STA WALK
         STA WDY
         STA MOVING
         STA LVL
         STA TGT
         STA WALL
         STA MISS
         STA SIGN
         STA GRID
         RTS

; ---------------------------------------------------------------- before both players move
PARTNER: LDA #0
         STA CPU
         LDA $27
         BNE pa_rts          ; a demo
         LDA $28
         BNE pa_0
         LDA #$FF            ; one player: somebody who joins with pad 2 is a human
         STA HUM
pa_rts:  RTS
pa_0:    LDA $40
         CMP #$0E
         BNE pa_rts
         LDA $F9
         AND #$10            ; pad 2 Start: computer <-> human
         BEQ pa_1
         LDA HUM
         EOR #$FF
         STA HUM
         JSR RESET
         LDA FF
         STA $3C
pa_1:    LDA HUM
         BNE pa_rts
         INC CPU
         STA $55
         STA $57
         STA $3C             ; the computer's hits never hurt player 1
         LDA $0505           ; player 1 is out...
         CMP #$0C
         BNE pa_2
         LDA $6B
         AND #$3F
         BEQ pa_2
         LDA #$80            ; ...he takes one of the partner's lives (the game's own rule, when he presses A)
         STA $54
         RTS
pa_2:    LDA $0505
         CMP #2
         BNE pa_3
         LDA $6A
         CMP #$80
         BNE pa_3
         STA $6B             ; no life to take: game over, the partner never plays on alone
         RTS
pa_3:    LDA $0506
         CMP #$0B            ; he picks his turtle after losing a life: the same one, at once
         BNE pa_4
         LDA $23
         AND #7
         BNE pa_x
         LDA #$80
         STA $55
pa_x:    RTS
pa_4:    LDA $F8
         AND #$20            ; pad 1 Select
         BEQ pa_5
         LDA #1
         STA WARP
pa_5:    LDA $6B
         CMP #$80
         BEQ pa_out
         LDA $0506
         CMP #$0C
         BNE pa_6
pa_out:  LDA WARP            ; he is out
         BEQ pa_x
         LDA #0
         STA WARP
         LDA #LIVES+1
         STA $6B
         LDA #$10
         STA $050C
         LDA #$0B            ; the game's own way back: he drops in
         STA $0506
         RTS
pa_6:    CMP #5              ; he falls into a hole: back to player 1 instead
         BEQ pa_f
         CMP #6
         BEQ pa_f
         CMP #8
         BNE pa_6b
pa_f:    JMP DOWARP
pa_6b:   LDA WARP
         BEQ pa_7
         JSR DOWARP
pa_7:    LDA $07BF           ; fallen off an edge towards the wall, and he never lands: player 1 couldn't scroll on
         BEQ pa_f0
         LDA $0506
         BNE pa_f0
         INC FALL
         LDA FALL
         CMP #FALL_T
         BCC pa_f1
         LDA #1
         STA WARP
pa_f0:   LDA #0
         STA FALL
pa_f1:   JSR DRAG
         JSR TIMERS
         LDA #0
         STA HIT
         LDA $04EA           ; on the ground he decides every other frame (saves time) and keeps walking in between
         LSR A
         BCS pa_8
         LDA $0506
         BNE pa_8
         LDA AGAIN           ; (at once after a special attack)
         BNE pa_8
         LDA $23
         LSR A
         BCS pa_9
pa_8:    LDA #0
         STA OUT
         JSR THINK
pa_9:
         LDA OUT
         ORA HIT
         STA $57
         LDA HIT
         STA $55
         RTS

; only player 1 scrolls the screen: the edges drag the partner along, so he never holds it up
DRAG:    LDA $0479
         CMP #$1A
         BCS dg_1
         LDA #$1A
         STA $0479
dg_1:    LDA $78
         AND #$7F
         BEQ dg_x
         CMP #3
         BCS dg_x
         TAY
         LDA $0497
         SEC
         SBC $04C5
         CPY #2
         BEQ dg_2
         CMP #$72            ; down and right: the upper edge
         BCS dg_x
         INC $0497
         INC $0497
dg_x:    RTS
dg_2:    CMP #$AE            ; up and right: the lower edge
         BCC dg_x
         DEC $0497
         DEC $0497
         RTS

dw_no:   RTS
DOWARP:  LDA $0505           ; player 1 has to stand, and the partner must not be held
         ORA $04E9
         BNE dw_no
         LDA $0506
         CMP #5
         BCS dw_1
         CMP #0
         BNE dw_no
dw_1:
         LDX #1
         LDA $0478
         LDY #$14            ; beside him
         CMP #$80
         BCC dw_2
         LDY #$EC
dw_2:    STY $00
         CLC
         ADC $00
         STA $0479
         STA $0489
         LDA $0496
         STA $0497
         STA $04A7
         LDA $04B4
         STA $04B5
         LDA $04C4
         STA $04C5
         LDA $0513
         STA $0514
         LDA $045A
         STA $045B
         LDA #0
         STA $04D4
         STA $04D6
         STA $04D8
         STA $0506
         STA $0508
         STA $04FE
         STA $0518
         STA $07BD
         STA $07BF
         STA $043D
         STA $050E
         STA $0516
         STA $0528
         LDA $0401
         AND #$7F
         STA $0401
         JSR SPAWN
         LDA #0
         STA $04EE
         STA $051A
         STA $04EA
         LDA $0410
         STA $0411
         LDA #$20            ; blinks for half a second
         STA $0500
         JMP RESET

; ---------------------------------------------------------------- what he does
THINK:   LDA $0506
         BEQ th_1
         CMP #1
         BEQ th_sh
         CMP #4
         BCS th_rts
         LDA #1
         STA AGAIN
         LDA WDY             ; the special attack: keep going
         AND #3
         STA OUT
         RTS
th_sh:   LDA $23             ; held or hit: shake it off
         LSR A
         BCC th_rts
         LDA #$C0
         STA HIT
         LDA $23
         AND #4
         BNE th_s2
         LDA #1
         BNE th_s3
th_s2:   LDA #2
th_s3:   STA OUT
th_rts:  RTS
th_1:    LDA $04EA
         LSR A
         BCC th_2
         JMP AIR
th_2:    LSR A
         BCS th_rts          ; in the middle of an attack
         LDA #0
         STA JK
         STA AGAIN
         JSR FIND
         JSR STUCK
         JSR BARREL
         BNE th_r2
         LDA SIGN            ; too near to the electric sign: away from it before anything else
         BEQ th_3
         LDA $0497
         CMP #SIGN_Y-2
         BCS th_3
         LDA #4
         STA OUT
         RTS
th_3:    LDA GRID            ; the same for Krang's electric grid
         BEQ th_4
         LDA #0
         TAY
         JSR PROBE
         LDA NOGO
         BEQ th_4
         LDA #6
         STA OUT
         RTS
th_4:
         JSR BACK
         BNE th_r2
         JSR DODGE
         BNE th_r2
         LDA TGT
         BEQ th_f
         JMP FIGHT
th_f:    JMP FOLLOW
th_r2:   RTS

; in the air: JK 1 = attack at once (the special attack), 2 = on the way down (jump kick), 3 = at the top (long jump kick)
AIR:     LDA WDY
         STA OUT
         JSR VSAFE
         LDA GRID
         BEQ ai_0
         JSR HSAFE
ai_0:    LDA JK
         BEQ ai_rts
         CMP #1
         BEQ ai_hit
         CMP #4
         BEQ ai_fly
ai_kick: LDA $050C           ; not while A then B would still be the special attack
         BNE ai_rts
         LDA $04E2
         BPL ai_rts
         LDY JK
         CPY #3
         BEQ ai_hit
         CMP #$FE
         BCS ai_rts
ai_hit:  LDA #0
         STA JK
         LDA #$40
         STA HIT
ai_rts:  RTS
ai_fly:  LDX TGT             ; at something that flies: towards it, and the kick when it is near and level
         BEQ ai_kick
         LDA $0528,X
         BEQ ai_kick
         DEX
         JSR DIST
         LDA #0
         LDY ADX
         CPY #KICK_X0+4
         BCC ai_f1
         LDA SGX
         STA WDY
         LDY $04E2           ; still going up and not above it yet: keeps off, it would hurt him
         BMI ai_f1
         LDY ADX
         CPY #RISE_X
         BCS ai_f1
         LDA $04B5
         SEC
         SBC $04B6,X
         BCC ai_f0
         CMP #KICK_Z0+4
         LDA SGX
         BCS ai_f1
ai_f0:   LDA SGX
         EOR #3
ai_f1:   LDY ADY
         CPY #4
         BCC ai_f2
         ORA SGY
ai_f2:   STA OUT
         JSR VSAFE
         JSR HSAFE
         LDX TGT             ; (the terrain routine uses the same scratch)
         DEX
         JSR DIST
         LDA $050C
         BNE ai_rts
         LDA ADX
         CMP #KICK_X0
         BCC ai_f3
         CMP #KICK_X+1
         BCS ai_f3
         LDA ADY
         CMP #KICK_Y+1
         BCS ai_f3
         LDA $04B5           ; the kick hits what is below him
         SEC
         SBC $04B6,X
         BCC ai_f3
         CMP #KICK_Z0
         BCC ai_f3
         CMP #KICK_Z+1
         BCS ai_f3
         JMP ai_hit
ai_f3:   LDA $04E2           ; on the way down and still far: kick anyway, that carries him on
         CMP #$FE
         BCS ai_frts
         CMP #$80
         BCC ai_frts
         LDA ADX
         CMP #KICK_X+10
         BCC ai_frts
         LDA #LAND           ; not off an edge
         JSR AHEAD
         BCS ai_frts
         JMP ai_hit
ai_frts: RTS

; takes the direction out of OUT that leads over an edge: up/down, left/right
VSAFE:   LDA OUT
         AND #$0C
         BEQ vs_x
         AND #8              ; up to the electric sign: like an edge
         BEQ vs_0
         LDA SIGN
         BEQ vs_0
         LDA $0497
         CMP #SIGN_Y
         BCC vs_no
vs_0:    LDA OUT
         LDY #6
         AND #4
         BNE vs_1
         LDY #$FA
vs_1:    LDA #0
         JSR PROBE
         BCC vs_x
vs_no:   LDA OUT
         AND #3
         STA OUT
         SEC
vs_x:    RTS
HSAFE:   LDA OUT
         AND #3
         BEQ vs_x
         LSR A
         LDA #8
         BCS hs_1
         LDA #$F8
hs_1:    LDY #0
         JSR PROBE
         BCC vs_x
         LDA OUT
         AND #$0C
         STA OUT
         RTS

TIMERS:  LDA WALL
         BEQ tm_1
         DEC WALL
tm_1:    LDA IGN
         BEQ tm_x
         DEC IGN
tm_x:    RTS

FIND:    LDA #0              ; TGT = slot + 1 of the nearest one
         STA TGT
         LDA #$FF
         STA BEST
         LDX #7
fi_1:    LDA IGN             ; the one he couldn't get at
         BEQ fi_1b
         CPX IGS
         BEQ fi_n
fi_1b:   JSR VALID
         BCS fi_n
         JSR DIST
         LDA ADY
         ASL A
         BCS fi_far
         ADC ADX
         BCC fi_1c
fi_far:  LDA #$FE            ; however far
fi_1c:   CMP BEST
         BCS fi_n
         STA BEST
         INX
         STX TGT
         DEX
fi_n:    DEX
         BPL fi_1
         RTS

va_n1:   SEC
         RTS
; X = enemy slot: carry clear = an enemy on the screen that can be hurt
VALID:   LDA $0529,X
         BEQ va_n1
         CMP #ROLL           ; barrels and lasers: he jumps over them
         BEQ va_n1
         CMP #LASER
         BEQ va_n1
         CMP #BALL
         BEQ va_n1
         CMP #MINE
         BEQ va_n1
         LDA $05E9,X         ; bowling balls (types $20, $43, $81): the same
         CMP #BOWL
         BEQ va_n1
         LDA $0402,X
         BMI va_n1
         LDA $0609,X
         BMI va_n1
         LDA $0621,X
         BNE va_1
         LDA $0529,X         ; 0 HP: still fights until one more hit (soldiers, bosses, mousers). Not the fallen (types 1-4 are also
         CMP #$C0            ; soldiers flying off or lying, but as bosses they are in state 4 or higher)
         BCS va_n1
         CMP #5
         BCS va_1
         LDA $37
         CMP #BOSS
         BCC va_n1
         LDA $0531,X
         CMP #4
         BCC va_n1
va_1:    LDA $37             ; bosses: anywhere
         CMP #BOSS
         BCC va_2
         LDA $0529,X         ; but not Krang's upper half while it flies about on its own: only his legs can be hurt then
         CMP #KRANG
         BNE va_yes
         LDA $0531,X
         CMP #TORSO
         BCS va_no
         BCC va_yes
va_2:
         LDA $0539,X         ; the others up to the very edge of the screen: they hit him from there
         BNE va_no
         LDA $047A,X
         CMP #EDGE_X
         BCC va_no
         CMP #$100-EDGE_X
         BCS va_no
va_yes:  LDA $0529,X         ; robots still in their shell: not once it is near the middle
         CMP #ROBOT
         BNE va_ok
         LDA $0531,X
         CMP #4
         BCS va_ok
         LDA $047A,X
         CMP #$24            ; nor so near to the edge that he can't get behind it
         BCC va_no
         CMP #$DD
         BCS va_no
         CMP #EGG_L
         BCC va_ok
         CMP #EGG_R
         BCC va_no
va_ok:   CLC
         RTS
va_no:   SEC
         RTS

; X = sprite slot from $047A: ADX/SGX and ADY/SGY = distance and direction (pad bits) from the partner
DIST:    LDA $047A,X
         SEC
         SBC $0479
         BCS di_r
         EOR #$FF
         ADC #1
         LDY #2
         BNE di_1
di_r:    LDY #1
di_1:    STA ADX
         STY SGX
         LDA $0498,X
         SEC
         SBC $0497
         BCS di_d
         EOR #$FF
         ADC #1
         LDY #8
         BNE di_2
di_d:    LDY #4
di_2:    STA ADY
         STY SGY
         RTS

; a barrel comes near: straight up, it rolls through below. The same for a low laser; ROLLF = 1 barrels or lasers about (no other
; jumps), 2 a low laser comes (no attack either). Z clear = he jumps
BARREL:  LDX #7
         LDA #0
         STA ROLLF
         STA SIGN
         STA GRID
ba_1:    LDA $0529,X
         CMP #SIGNT
         BNE ba_0
         STA SIGN
ba_0:    CMP #GRIDT
         BNE ba_00
         LDA $0539,X         ; (still to the right of the screen?)
         BNE ba_00
         LDA $047A,X
         STA GRID
ba_00:   LDA $0529,X
         CMP #MINE
         BNE ba_01
         JMP ba_m
ba_01:   CMP #TRUCKT
         BNE ba_02
         JMP ba_t
ba_02:   CMP #SLASH
         BNE ba_03
         JMP ba_s
ba_n0:   JMP ba_n
ba_03:   CMP #KRANG
         BNE ba_05
         JMP ba_k
ba_05:   CMP #ROLL
         BEQ ba_b
         CMP #0
         BEQ ba_n0
         LDY $05E9,X
         CPY #BOWL
         BEQ ba_b
         CMP #BALL
         BNE ba_04
         JMP ba_c
ba_04:   CMP #LASER
         BNE ba_n
         LDA ROLLF
         BNE ba_2
         INC ROLLF
ba_2:    LDA $04B6,X         ; a high one: stays on the ground
         CMP #$20
         BCS ba_n
         LDA $047A,X         ; it lies across all lanes, 1 px to the right for each px of depth: where it is in his lane
         CLC
         ADC $0497
         STA ADX
         LDA $0539,X
         ADC #0
         STA SGX
         LDA ADX
         SEC
         SBC $0498,X
         STA ADX
         BCS ba_3
         DEC SGX
         SEC
ba_3:    SBC $0479
         STA ADX
         LDA SGX
         SBC #0
         BNE ba_n            ; past him or far off
         LDA ADX
         CMP #LAS_A
         BCS ba_n
         LDY #2
         STY ROLLF
         CMP #LAS_J
         BCS ba_n
         BCC ba_j
ba_b:    LDA #1              ; (no jump kicks into them: LEAP)
         STA ROLLF
         LDA $0402,X
         ORA $0609,X         ; hidden or broken
         BMI ba_n
         JSR DIST
         LDA ADX
         CMP #ROLL_X
         BCS ba_n
         LDA ADY
         CMP #ROLL_Y
         BCS ba_n
ba_j:    LDA #0
         STA OUT
         STA WDY
         LDA #$80
         STA HIT
         RTS
ba_n:    DEX
         BMI ba_nn
         JMP ba_1
ba_nn:   LDX #5              ; grenades: out from under them
gr_1:    LDA $0691,X
         CMP #GRENADE
         BNE gr_n
         TXA
         PHA
         CLC
         ADC #8
         TAX
         JSR DIST
         PLA
         TAX
         LDA ADX
         CMP #GREN_X
         BCS gr_n
         LDA ADY
         CMP #GREN_Y
         BCS gr_n
         LDY #4              ; sideways it would follow him: out of its lane (and not up to the truck)
         LDA $0497
         CMP #TRUCK_Y+8
         BCC gr_2
         LDY #8
         CMP #$D8
         BCS gr_2
         LDA SGY
         EOR #$0C
         TAY
gr_2:    STY OUT
         JSR VSAFE
         LDA #1
         RTS
gr_n:    DEX
         BPL gr_1
         LDA #0
         RTS
ba_m:    LDA #1              ; mines: no travelling jump kicks. One comes along his lane (2-4 px a frame, from the right): into a
         STA ROLLF           ; lane without any, and if there is none, or no time, an early hit at it
         LDA $0609,X
         BMI ba_mn
         JSR DIST
         LDA SGX
         LSR A
         BCC ba_mn
         LDA ADY
         CMP #MINE_Y
         BCS ba_mn
         LDA ADX
         CMP #MINE_X
         BCS ba_mn
         CMP #MINE_H1
         BCC ba_mn
         CMP #MINE_H2
         BCS mi_0
mi_hit:  JSR FACE
         LDA #$40
         STA HIT
         RTS
ba_mn:   JMP ba_n
mi_0:    LDA SGY             ; away from it first, else past it
         EOR #$0C
         JSR LANE
         BCC mi_ok
         LDA SGY
         JSR LANE
         BCC mi_ok
         LDA #0              ; none: waits for it
         STA OUT
         LDA #1
         RTS
mi_ok:   LDA TX
         STA OUT
         STA WALK
         JSR VSAFE
         LDA #1
         RTS
; A = up or down: carry clear = the lane there is free of mines
LANE:    STA TX
         LDY #MINE_S
         AND #4
         BNE la_1
         LDY #$100-MINE_S
la_1:    TYA
         CLC
         ADC $0497
         STA TY
         SEC
         SBC $04C5
         CMP #LANE_T         ; the back and the front of the water
         BCC la_bad
         CMP #LANE_B
         BCS la_bad
         LDY #7
la_2:    LDA $0529,Y
         CMP #MINE
         BNE la_n
         LDA $0498,Y
         SEC
         SBC TY
         BCS la_3
         EOR #$FF
         ADC #1
la_3:    CMP #MINE_Y
         BCS la_n
         LDA $047A,Y
         ADC #14
         BCS la_bad2
         SEC
         SBC $0479
         BCC la_n
         CMP #MINE_X
         BCC la_bad
la_n:    DEY
         BPL la_2
         CLC
         RTS
la_bad2: LDA $0479           ; (right at the edge of the screen: far off unless he is there too)
         CMP #$90
         BCC la_n
la_bad:  SEC
         RTS
ba_xn:   JMP ba_n
ba_t:    LDA $0539,X         ; the truck: off its lanes, to the front of the road
         BMI ba_xn           ; (it is gone to the left)
         CMP #2
         BCS ba_xn
         LDA $0497
         CMP #TRUCK_Y
         BCC ba_t1
         LDA TGT             ; there: its grenades come down about 130 px from it, so near to it (if there is nobody to fight)
         BNE ba_xn
         LDA $0539,X
         BNE ba_xn
         JSR DIST
         LDY #0
         LDA ADX
         CMP #TRUCK_X
         BCC ba_t0
         LDY SGX
ba_t0:   STY OUT
         JSR HSAFE
         LDA #1
         RTS
ba_t1:   LDA #4
         STA OUT
         JSR VSAFE
         LDA #0              ; (a hole there: goes on as usual)
         BCS ba_t2
         LDA #1
ba_t2:   RTS
ba_k:    LDA $37             ; Krang's legs run to and fro in one lane, 3 px a frame: out of it
         CMP #BOSS
         BCC ba_xn
         LDA $0531,X
         CMP #LEGS_S
         BCC ba_xn
         CMP #LEGS_S+2
         BCS ba_xn
         JSR DIST
         LDA ADX
         CMP #LEGS_X
         BCS ba_xn
         LDA ADY
         CMP #LEGS_Y
         BCS ba_xn
         LDA $69             ; (Raphael and Michelangelo fly at them in time)
         LSR A
         EOR $69
         LSR A
         BCC ba_s3
         LDA ADX
         CMP #LEGS_X1
         BCS ba_xn
         BCC ba_s3
ba_s:    LDA $0531,X         ; Slash rolls about in his shell, slow to turn: out of his lane
         CMP #$0A
         BNE ba_xn
         JSR DIST
         LDY #0
         LDA ADY
         CMP #SHELL_Y
         BCS ba_s2
ba_s3:   LDY #4
         LDA $0497           ; (not into the back wall or off the front)
         CMP #$90
         BCC ba_s2
         LDY #8
         CMP #$C8
         BCS ba_s2
         LDA SGY
         EOR #$0C
         TAY
ba_s2:   STY OUT
         JSR VSAFE
         LDA #1
         RTS
ba_c:    LDA #1              ; the ball that drops onto the lift: can't be hurt, knocks him down and bursts into mousers
         STA ROLLF
         JSR DIST
         LDA ADX
         CMP #BALL_X
         BCS ba_cn
         LDA ADY
         CMP #BALL_Y
         BCS ba_cn
         LDA SGX
         EOR #3
         JSR GO
         LDA #1
         RTS
ba_cn:   JMP ba_n

; a soldier just out of his reach starts a kick, which reaches further than a throw: a step back. Z clear = yes
BACK:    LDX #7
bk_1:    LDA $0529,X
         CMP #KICK_T1
         BCC bk_n
         CMP #KICK_T2
         BCS bk_n
         LDA $0531,X
         CMP #KICK_S
         BEQ bk_2
         CMP #SPIN_S         ; Leatherhead whirls about for half a second: away from him, also from nearby
         BNE bk_n
         LDA $0529,X
         CMP #LEATHER
         BNE bk_n
         LDA $37
         CMP #BOSS
         BCC bk_n
         JSR DIST
         LDA ADX
         CMP #SPIN_X
         BCS bk_n
         LDA ADY
         CMP #14
         BCS bk_n
         LDA $0479
         JMP bk_3
bk_2:    JSR DIST
         LDA ADY
         CMP #14
         BCS bk_n
         LDA ADX
         CMP #HIT_X+1
         BCC bk_n
         CMP #BACK_X
         BCS bk_n
         LDA $0479           ; (no room at the edge of the screen)
bk_3:    CMP #$20
         BCC bk_n
         CMP #$DE
         BCS bk_n
         LDA SGX
         EOR #3
         STA OUT
         JSR HSAFE
         LDA #1
         RTS
bk_n:    DEX
         BPL bk_1
         LDA #0
         RTS

; a shot in his lane: a jump over it. Z clear = yes
DODGE:   LDA ROLLF
         BNE do_no
         LDY TGT             ; (under the gunmen's bullets, not over them: GUN)
         BEQ do_0
         LDA $0528,Y
         CMP #TURRET
         BEQ do_no
do_0:    LDA BEST            ; but not with an enemy in reach: then he fights
         CMP #40
         BCC do_no
         LDX #5
do_1:    LDA $0691,X
         BEQ do_n
         CMP #GRENADE
         BEQ do_n
         LDA $0721,X
         BMI do_n
         TXA
         PHA
         CLC
         ADC #8
         TAX
         JSR DIST
         PLA
         TAX
         LDA ADX
         CMP #SHOT_X
         BCS do_n
         LDA ADY
         CMP #SHOT_Y
         BCS do_n
         LDA $04BE,X         ; high above him: it passes
         SEC
         SBC $04B5
         BCC do_2
         CMP #$28
         BCS do_n
do_2:    LDA SGX
         STA WDY
         JSR LANDING
         BCS do_5
         LDA #LAND
         JSR AHEAD
         LDA WDY
         BCC do_3
do_5:    LDA #0              ; (somebody waits there, or a hole: straight up)
do_3:    STA OUT
         STA WDY
         LDA #0              ; (no kick)
do_4:    STA JK
         LDA #$80
         STA HIT
         RTS
do_n:    DEX
         BPL do_1
do_no:   LDA #0
         RTS

; he wanted to walk and didn't get anywhere
STUCK:   LDA WALK
         BEQ sk_0
         LDA $0479
         CMP LX
         BNE sk_0
         LDA $0497
         CMP LY
         BNE sk_0
         INC STK
         BNE sk_1
sk_0:    LDA #0
         STA STK
sk_1:    LDA $0479
         STA LX
         LDA $0497
         STA LY
         LDA #0
         STA WALK
         RTS

GO:      STA OUT             ; A = pad directions
         AND #3
         BEQ go_1
         LDY WALL            ; diagonally into the back wall he would not move at all: along it
         BNE go_2
         LDY STK
         CPY #2
         BCC go_1
         LDY #WALLT
         STY WALL
         BNE go_2
go_1:    LDA OUT
go_2:    STA OUT
         STA WALK
         STA WDY
         JSR EDGE
         JSR LEAP
         LDA STK
         CMP #12
         BCC go_rts
         LDA #0
         STA STK
         LDA ROLLF
         BNE go_rts
         LDA #$80            ; blocked: jump over it
         STA HIT
         INC LOST
         LDA LOST
         CMP #3
         BCC go_rts
         LDA #0
         STA LOST
         LDA TGT
         BEQ go_w
         TAX                 ; can't get at this one: leave it for a while
         DEX
         STX IGS
         LDA #120
         STA IGN
         RTS
go_w:    STA MOVING          ; (A = 0) near enough: he stays where he is
         LDA ADX
         CMP #FAR+8
         BCC go_rts
         LDA #1
         STA WARP
go_rts:  RTS

; a hole a step ahead ($8641 gives $97 bit 7 and $98 = $80 there): over it with a jump kick if there is floor where he
; comes down, else he waits at the edge (and joins player 1 after a second and a half)
EDGE:    LDA SGX
         STA TX2
         LDA ADX
         PHA
         LDA OUT
         AND #3
         BEQ ed_v
         LSR A
         LDA #8
         BCS ed_1
         LDA #$F8
ed_1:    LDY #0
         JSR PROBE
         BCC ed_v
         LDA OUT
         LSR A
         LDA $0479
         BCC ed_2
         CMP #$E4-LAND       ; beyond the screen: not yet
         BCS ed_no
         LDA #LAND
         BCC ed_3
ed_2:    CMP #$1C+LAND
         BCC ed_no
         LDA #$100-LAND
ed_3:    LDY #0
         JSR PROBE
         BCS ed_no
         LDA #2
         STA JK
         LDA #$80
         STA HIT
         BNE ed_x
ed_no:   LDA OUT
         AND #$0C
         STA OUT
         LDA #0
         STA WALK
         LDA GRID            ; (only the grid: no need to join player 1)
         BNE ed_w
         INC EDGT
         LDA EDGT
         CMP #90
         BCC ed_w
         LDA #1
         STA WARP
         BNE ed_v
ed_v:    LDA HIT
         BNE ed_x
         STA EDGT
ed_w:    CLC
         JSR VSAFE
         BCC ed_x
         LDA OUT             ; a slanted edge: sideways first
         BNE ed_s
         PLA
         PHA
         CMP #2
         BCC ed_s
         LDA TX2
         LSR A
         LDA #8
         BCS ed_5
         LDA #$F8
ed_5:    LDY #0
         JSR PROBE
         BCS ed_s
         LDA TX2
         STA OUT
ed_s:    LDA #0
         STA WALK
         LDA OUT
         BNE ed_x
         LDX TGT             ; it stands on the very edge, out of reach: somebody else for a second
         BEQ ed_x
         DEX
         STX IGS
         LDA #60
         STA IGN
ed_x:    PLA
         STA ADX
         RTS

; carry set = an enemy stands about where a jump kick in direction WDY would come down (it would run into his fists)
LANDING: LDA WDY
         LSR A
         LDA #LAND
         BCS ln_1
         LDA #$100-LAND
ln_1:    ADC $0479           ; (1 px more to the right)
         STA TX
         LDX #7
ln_2:    LDA $0529,X
         BEQ ln_n
         LDA $0402,X
         BMI ln_n
         LDA $0498,X
         SEC
         SBC $0497
         BCS ln_3
         EOR #$FF
         ADC #1
ln_3:    CMP #CLEAR_Y
         BCS ln_n
         LDA $047A,X
         SEC
         SBC TX
         BCS ln_4
         EOR #$FF
         ADC #1
ln_4:    CMP #CLEAR_X
         BCC ln_yes
ln_n:    DEX
         BPL ln_2
         CLC
         RTS
ln_yes:  SEC
         RTS

; a long way to go: a jump kick covers it much faster than walking. ADX = the distance he still has to go
LEAP:    LDA HIT
         ORA ROLLF
         BNE lp_x0
         LDA ADX
         CMP #LEAP_X
         BCC lp_x0
         JSR LANDING
         BCS lp_x0
         BCC lp_0
lp_x0:   RTS
lp_0:    LDA OUT
         LSR A
         LDA $0479
         BCC lp_l
         CMP #$E8-LAND
         BCS lp_x
         LDA #LAND
         BCC lp_1
lp_l:    LDA OUT
         AND #2
         BEQ lp_x
         LDA $0479
         CMP #$18+LAND
         BCC lp_x
         LDA #$100-LAND
lp_1:    LDY ADX             ; (the terrain routine uses the same scratch)
         STY TX2
         LDY #0
         JSR PROBE
         LDA TX2
         STA ADX
         BCS lp_x            ; not into a hole
         LDA #2
         LDY ADX
         CPY #LEAP_FAR
         BCC lp_2
         LDA #3              ; further still: the kick comes at the top of the jump
lp_2:    STA JK
         LDA #$80
         STA HIT
lp_x:    RTS

; carry set = a hole at A, Y pixels from where he stands
PROBE:   STY $09
         STA $08
         CLC
         ADC $0479
         STA $00
         TYA
         CLC
         ADC $0497
         STA $02
         LDA #0
         STA NOGO
         LDA GRID            ; the electric grid counts as a hole
         BEQ pr_t
         LDA $00
         SEC
         SBC GRID
         BCC pr_t
         CMP #$30
         BCS pr_t
         ADC #$62            ; its corner of the room: depth - $60 < X - its X (2 px more)
         CMP $02
         BCC pr_t
         INC NOGO
         SEC
         RTS
pr_t:    LDA $02
         SEC
         SBC $04C5
         STA $02
         JSR TERRAIN
         LDA $97
         BPL pr_no
         LDA $98
         CMP #$80
         BEQ pr_x
pr_no:   CLC
pr_x:    RTS

; ---------------------------------------------------------------- fighting
FIGHT:   LDX TGT
         DEX
         JSR DIST
         LDA $0529,X
         CMP #ROBOT
         BNE fg_eg
         LDA $0531,X
         CMP #4
         BCS fg_eg
         JMP EGG
fg_eg:   LDA $0529,X
         CMP #TURRET
         BNE fg_gu
         JSR GUN
         BCS fg_gu
         RTS
fg_gu:
         LDY #0              ; does it fly? (mousers only jump)
         LDA $0529,X
         CMP #MOUSER
         BEQ fg_f0
         CMP #SLASH          ; (jumps high, but only for a moment)
         BEQ fg_f0
         CMP #5              ; the same for soldiers in a jump attack
         BCC fg_f1
         CMP #9
         BCS fg_f1
         LDA $0531,X
         CMP #5
         BEQ fg_f0
fg_f1:
         LDA $04B6,X
         SEC
         SBC $04C6,X
         BMI fg_f0
         CMP #HIGH
         BCC fg_f0
         LDA $04B6,X         ; (Bebop stands on the road at $20, but his floor says 0)
         SEC
         SBC $04C5
         BCC fg_f0
         CMP #HIGH
         BCC fg_f0
         INY
fg_f0:   STY FLY
         LDA ROLLF           ; lasers: nothing that takes him off the ground
         BNE fg_s0x
         LDA $04F2           ; three points of health left: the special attack above all else, whoever it is...
         BMI fg_s1a
         CMP #WEAK
         BCC fg_s0
fg_s1a:  LDA $37             ; ...with more health only for the tough ones: bosses...
         CMP #BOSS
         LDA $0621,X
         BCC fg_s1b
         CMP #HEAVY_TO
         BCC fg_s1c
         STX BOSSL           ; (whoever had that much health once is the boss, to the end)
         BCS fg_s0
fg_s1c:  CPX BOSSL
         BEQ fg_s0
fg_s1b:  CMP #HEAVY          ; ...and the heavy ones, which no other attack kills at once
         BCC fg_s0x
         CMP #HEAVY_TO
         BCS fg_s0x
fg_s0:   LDA #ROOM_A
         BEQ fg_s0r
         JSR ATEDGE          ; (not even a special there)
         BCC fg_s0r
         JMP fg_walk
fg_s0r:  JSR SPREACH
         BCC fg_s0a
fg_s0x:  JMP fg_a
fg_s0a:  JSR FACE
         JSR SPEDGE
         BCC fg_s0b
         LDA $04F2
         CMP #TURN_HP
         BCC fg_s0t
         JMP fg_a0
fg_s0t:  LDA WDY             ; away from the edge then, he is invulnerable all the way
         EOR #3
         STA WDY
         STA OUT
fg_s0b:  JSR ABOVE            ; (a boss: from a lane above him)
         BCS fg_s0c
         BEQ fg_s0c
         JMP fg_walk
fg_s0c:  JSR SPAHEAD
         BCS fg_s0h
         JMP fg_spec
fg_s0h:  JMP fg_a0
; carry clear = Leonardo fights a boss: A = 8 = some steps up first, 0 = he is in the right lane. Up there his special still reaches the boss (depth
; -16 to 16), but Bebop's fists don't reach him (-13 to 15). The others' specials reach no further than the fists. X, ADY/SGY = the target
ABOVE:   LDA $69
         AND #3
         BNE ab_no
         CPX BOSSL
         BNE ab_no
         LDA $37
         CMP #BOSS
         BCC ab_no
         LDA $0498,X         ; (no room at the back wall)
         CMP #OFF_TOP
         BCC ab_no
         LDA $0497
         SEC
         SBC $0498,X
         BCC ab_1
         CMP #OFF_DN         ; below him: up through his lane only from nearby
         BCS ab_no
         BCC ab_up
ab_1:    CMP #$101-OFF_Y
         BCS ab_up
         CMP #$100-16
         BCC ab_no
         LDA #0
         CLC
         RTS
ab_up:   LDA #8
         CLC
         RTS
ab_no:   SEC
         RTS
; carry set = the boss (slot X) stands at the edge of the screen, and he hasn't waited for him for ROOM_T turns yet
ATEDGE:  CPX BOSSL
         BNE ae_no
         LDA $37
         CMP #BOSS
         BCC ae_no
         LDA $0539,X
         BNE ae_1
         LDA $047A,X
         CMP #ROOM_E
         BCC ae_1
         CMP #$100-ROOM_E
         BCS ae_1
         LDA #ROOM_T         ; he is out: the next wait may take that long again
         STA ROOMT
ae_no:   CLC
         RTS
ae_1:    LDA ROOMT
         BEQ ae_no
         DEC ROOMT
         SEC
         RTS
; carry set = the game refuses the special here: Raphael and Michelangelo can't fly towards the edge of the screen from right beside it
; (07:$D170, $D1BE: X >= $E0 or < $1C). He would only jump.
SPEDGE:  LDA $69
         AND #3
         BEQ se_no
         CMP #3
         BEQ se_no
         LDA WDY
         LSR A
         LDA $0479
         BCC se_l
         CMP #$DF
         RTS
se_l:    CMP #$1D
         LDA #0
         ROL A
         EOR #1
         LSR A
         RTS
se_no:   CLC
         RTS
; carry clear = in reach of his turtle's special
SPREACH: LDA $69             ; from as far as this turtle's special reaches
         AND #3
         TAY
         LDA FLY
         BEQ fg_s1
         CPY #2              ; (only Michelangelo's reaches what flies, and not close by)
         BNE sr_no
         LDA ADX
         CMP #32
         BCC sr_no
fg_s1:   LDA ADY
         CMP SPYT,Y
         BCS sr_x
         LDA ADX
         CMP SPXT,Y
sr_x:    RTS
sr_no:   SEC
         RTS
fg_a0:   LDX TGT             ; an edge: the other attacks
         DEX
         JSR DIST
fg_a:    LDA FLY
         BNE fg_a2
         JMP fg_g
fg_a2:
         LDA ADY             ; it flies: jumps at it from a distance, steers and kicks at its height (AIR)
         CMP #FLY_Y+1
         BCS fg_far
         LDA ADX
         CMP #FLY_X+1
         BCS fg_far
         CMP #RISE_X         ; right below it: some steps away first
         BCS fg_a1
         LDA $0479
         CMP #$30
         BCC fg_a1
         CMP #$D0
         BCS fg_a1
         LDA SGX
         EOR #3
         STA OUT
         JMP HSAFE
fg_a1:   JSR FACE
         LDA ROLLF
         BNE fg_frts
         LDA #LAND2          ; not off an edge
         JSR AHEAD
         BCS fg_frts
         LDA #4
         STA JK
         LDA #$80
         STA HIT
fg_frts: RTS
; the special attack, by turtle (Leonardo, Raphael, Michelangelo, Donatello): how near in X and in depth, how far it carries him
; (measured: tools/tmnt3/special.lua)
SPXT:    .db 36,112,104,48
SPYT:    .db SPY0,SPY1,SPY2,SPY3
SPLT:    .db 4,112,96,8
SPAHEAD: LDA $69
         AND #3
         TAY
         LDA SPLT,Y          ; and on to AHEAD
; carry set = a hole A pixels ahead of him (or at the screen's edge, if that is nearer: he can't go further)
AHEAD:   LDY WDY
         CPY #2
         BEQ ah_l
         CLC
         ADC $0479
         BCS ah_r
         CMP #$E8
         BCC ah_1
ah_r:    LDA #$E8
         BCS ah_1
ah_l:    STA TX2
         LDA $0479
         SEC
         SBC TX2
         BCC ah_l1
         CMP #$18
         BCS ah_1
ah_l1:   LDA #$18
ah_1:    SEC
         SBC $0479
         LDY #0
         JMP PROBE
fg_far:  JMP fg_walk
fg_g:    LDA $0529,X
         CMP #MOUSER
         BNE fg_gn
         JMP MOUSE
fg_gn:
         LDA $0621,X         ; on the ground: near enough?
         LDY #HIT_Y+1
         CMP LHP
         BEQ fg_m1
         STA LHP
         LDA #0
         STA MISS
fg_m1:   LDA MISS            ; three attacks without a hit: closer. Eight: somebody else
         CMP #3
         BCC fg_m2
         LDY #GO_Y+1
         CMP #8
         BCC fg_m2
         LDA #0
         STA MISS
         LDA $37
         CMP #BOSS
         BCS fg_m2
         STX IGS
         LDA #120
         STA IGN
fg_m2:   STY TY
         LDA ADY
         CMP TY
         BCS fg_far
         LDA ADX
         CMP #HIT_X+1
         BCS fg_far
         JSR FACE
         LDX TGT
         LDA ROLLF
         BEQ fg_g1
         LSR A
         BEQ fg_g2
         RTS                 ; a low laser comes: ready to jump
fg_g2:   LDA $0620,X
         BEQ fg_nr2
         LDX $37
         JMP fg_tn
fg_nr2:  JMP fg_nor
fg_g1:
         LDX TGT
         LDA $0620,X
         BEQ fg_nor          ; any hit kills it
         LDX $37             ; the throw kills any ordinary enemy at once: mostly that one, but not with a boss
fg_tn:   CPX #BOSS
         BCS fg_nor
         LDA $44
         CMP #P_THROW
         BCC fg_thr
fg_nor:
         INC MISS
         LDA #$40            ; the normal attack
         STA HIT
fg_x:    RTS
fg_spec:
         LDA #1              ; A, then B at once
         STA JK
         LDA #$80
         STA HIT
         RTS
fg_thr:  INC MISS
         LDA SGX             ; Down + B: throws a foot soldier over his head
         ORA #4
         STA OUT
         LDA #$40
         STA HIT
         RTS
fg_walk: LDA #0
         STA TY
         LDX TGT             ; a boss at the edge of the screen: not after him, some steps back, so that he comes out
         DEX
         JSR ATEDGE
         BCC rm_n
         LDA ADX
         CMP #ROOM_X
         BCS fg_1
         LDA SGX
         EOR #3
         STA TY
         BNE fg_1
rm_n:    LDA ADX
         CMP #STOP_X+1
         BCC fg_1
         LDA SGX
         STA TY
fg_1:    LDX TGT
         DEX
         JSR ABOVE
         BCS fg_1a
         ORA TY
         STA TY
         JMP fg_2
fg_1a:   LDA ADY
         CMP #GO_Y+1
         BCC fg_2
fg_1b:
         LDA SGY
         ORA TY
         STA TY
fg_2:    LDA TY
         JMP GO
; mousers leap (state 3, about 2.5 px a frame) and hold on to whom they touch, from up to 20 px away: he keeps to their side, just in
; reach of his own hit, and hits early, for his hit takes 6 frames
MOUSE:   LDA ADX
         CMP #HIT_X+1
         BCS mo_far
         CMP #MO_X
         BCS mo_2
         CMP #MO_X1          ; too near: hits if it is level, else aside
         BCC mo_1
         LDA ADY
         CMP #HIT_Y+1
         BCC mo_hit
mo_1:    LDA $0479
         CMP #$20            ; (no room)
         BCC mo_hit
         CMP #$E0
         BCS mo_hit
         LDA SGX
         EOR #3
         STA OUT
         JMP HSAFE
mo_2:    LDY #HIT_Y+1
         LDA $0531,X
         CMP #3
         BNE mo_3
         LDY #MO_Y
mo_3:    STY TY
         LDA ADY
         CMP TY
         BCS mo_far
mo_far:  JMP fg_walk
mo_hit:  JSR FACE
         JMP fg_nor
; gunmen who stay at the edge of the screen (type $57). Their bullets climb: from half the screen away they pass over his head, but hit him in
; a jump. So he walks up between their lanes, GUN_Y below one, from where the special reaches him. Carry set = he is there
GUN:     LDA $0498,X
         CLC
         ADC #GUN_Y
         SEC
         SBC $0497
         LDY #4
         BCS gu_1
         EOR #$FF
         ADC #1
         LDY #8
gu_1:    CMP #3
         BCS gu_2
         LDY #0
gu_2:    STY TY
         LDA $69
         AND #3
         TAY
         LDA ADX
         CMP GUNX,Y
         BCC gu_yes
         LDY TY
         BEQ gu_3
         CMP #GUN_X2         ; first the lane, then on
         BCC gu_4
gu_3:    LDA SGX
         ORA TY
         STA TY
gu_4:    LDA #0              ; (no leap)
         STA ADX
         LDA TY
         JSR GO
         CLC
         RTS
gu_yes:  SEC
         RTS
GUNX:    .db 36,60,60,36     ; (Raphael and Michelangelo fly at them)
; a shell with two robots in it (type $72, state 2 = falls, 3 = lies there). Nothing hurts it, but every hit knocks it 35 px away from who
; hits. So from the outside with normal hits (no special wasted) towards the middle, where the robots of all shells come out side by side
EGG:     LDA $047A,X
         BPL eg_l
         CLC
         ADC #EGG_X
         BCS eg_r1
         CMP #$E1
         BCC eg_r2
eg_r1:   LDA #$E1
eg_r2:   LDY #2
         BNE eg_1
eg_l:    SEC
         SBC #EGG_X
         BCC eg_l1
         CMP #$1F
         BCS eg_l2
eg_l1:   LDA #$1F
eg_l2:   LDY #1
eg_1:    STA TX              ; where he hits it from, and Y = the way to hit
         CPY SGX
         BNE eg_go
         LDA ADX
         CMP #EGG_X0         ; (right on top of it he doesn't hit it)
         BCC eg_go
         CMP #HIT_X+1
         BCS eg_go
         LDA ADY
         CMP #HIT_Y+1
         BCS eg_go
         LDA $0531,X
         CMP #3
         BNE eg_w
         LDA $04B6,X
         SEC
         SBC $04C6,X
         CMP #HIGH
         BCS eg_w
         JSR FACE
         LDA #$40
         STA HIT
eg_w:    RTS
eg_go:   LDY #1
         LDA TX
         SEC
         SBC $0479
         BCS eg_2
         EOR #$FF
         ADC #1
         INY
eg_2:    STA ADX
         CMP #4
         BCS eg_3
         LDY #0
eg_3:    STY TY
         LDA ADY
         CMP #GO_Y+1
         BCC eg_4
         LDA SGY
         ORA TY
         STA TY
eg_4:    LDA TY
         JMP GO
ISLAST:  LDA $04F2           ; carry clear = the last point of health
         BMI il_no
         CMP #LAST
         RTS
il_no:   SEC
         RTS
FACE:    LDA #0
         STA LOST
         LDA SGX
         STA WDY
         STA OUT
         RTS

; nobody to fight: stay near player 1, and stand still once there
FOLLOW:  JSR P1DIST
         LDA $04C4           ; on another level than player 1
         SEC
         SBC $04C5
         BPL fo_1
         EOR #$FF
fo_1:    CMP #8
         BCC fo_2
         LDA $0505
         ORA $04E9
         BNE fo_2
         INC LVL
         LDA LVL
         CMP #90
         BCC fo_3
         LDA #1              ; a second and a half: join him
         STA WARP
fo_2:    LDA #0
         STA LVL
fo_3:    LDA #0
         STA TY
         LDA ADX
         CMP #FAR
         BCS fo_x
         CMP #NEAR
         BCC fo_y
         LDA MOVING
         LSR A
         BCC fo_y
fo_x:    LDA SGX
         STA TY
fo_y:    LDA ADY
         CMP #FAR_DY
         BCS fo_v
         CMP #NEAR_DY
         BCC fo_go
         LDA MOVING
         AND #2
         BEQ fo_go
fo_v:    LDA SGY
         ORA TY
         STA TY
fo_go:   LDX #0
         LDA TY
         AND #3
         BEQ fo_g1
         INX
fo_g1:   LDA TY
         AND #$0C
         BEQ fo_g2
         INX
         INX
fo_g2:   STX MOVING
         LDA TY
         BNE fo_g3
         STA LOST
fo_g3:   JMP GO

P1DIST:  LDA $0478
         SEC
         SBC $0479
         BCS pd_r
         EOR #$FF
         ADC #1
         LDY #2
         BNE pd_1
pd_r:    LDY #1
pd_1:    STA ADX
         STY SGX
         LDA $0496
         SEC
         SBC $0497
         BCS pd_d
         EOR #$FF
         ADC #1
         LDY #8
         BNE pd_3
pd_d:    LDY #4
pd_3:    STA ADY
         STY SGY
         RTS
"""
