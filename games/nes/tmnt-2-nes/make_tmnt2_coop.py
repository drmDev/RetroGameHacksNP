"""Build the 'AI Co-op' hack of Teenage Mutant Ninja Turtles II - The Arcade Game (USA).nes.

2 TURTLES starts with the computer as player 2; the title screen has a stage select.

ROM: CRC32 C9FFBBDB with header, A9217EA2 without. MMC3, 32 x 8 KiB PRG. The file doesn't grow (IPS patch).

What it does
- Title: Left/Right pick STAGE 1-10 (one or two players). Turtle select: player 1 picks his turtle, then the
  partner's; using pad 2 there hands the partner to a human.
- Pad 2 Start in play: computer / human. Pad 1 Select: the partner comes to player 1, or is revived with 2 lives.
- Only player 1 scrolls the screen while the computer plays; the partner is dragged along at the edges.
- Player 1 out of lives takes one of the partner's (the game's own rule for two players); with none to take it is
  game over, so the computer never plays on alone. A partner who is out is back at the next stage with 2 lives.
- The partner's main attack is the strong one (A, then B the next frame: 4 damage, no HP cost); dive kicks (3) for what
  flies; nothing else, as the user wants it. With no enemy
  near he jump kicks over shots (DODGE), and he follows player 1 when there is nothing to fight.
- One brake on him: after each enemy he sees beaten he waits REACT frames (+ 0 to REACT_R) before he goes for the next foot
  soldier (types below $10; never with bosses or machines) (FIND, PAUSE). The user tried a second rule, leaving him those
  near player 1, and dropped it: he stood around too much. To tune: REACT.
- Kept simple on purpose: an odd hit is fine, standing there getting hit again and again isn't. So:
  - ROLL: stage 1's balls (type $81, 8 damage): on past a slow one or one well behind him, else a step back.
  - GATES: stage 3's sewer gates (trap type 3): he waits beside one until the bars are up, then walks through.
  - Flying bosses (stage 3 type $55, Baxter $57): the strong attack when low and close, else a jump kick.
  - The helicopters (type $36, shots $38, missiles $39/$3A) fire along their own line: he never walks in that line, he
    comes jumping; the strong attack only from beside one (right under it, it misses).
  - SPIKES: stage 9's spikes (type $A1, 6 damage) come up where somebody walks over a
    trigger (type $A0): he jump kicks over each one.
  - TIGER: stage 9's tiger (type $3B): he waits beside its lane and lets its leap go past; when it runs at him he hits it
    with the regular attack (B), walks after it as it is thrown back, and hits it again when it comes back.
  - Stage 10: jump kicks at the wall guns (type $92, lasers $95), over the ice nozzles ($96) and out of the column of the
    wall laser ($99, hits every depth; BEAM).
- speedup.py: the sprite builder rewritten with the same output, for fewer dropped frames.

Patches (8 KiB PRG bank:address, original bytes in HOOKS; file offset = 16 + bank * $2000 + (address & $1FFF))
- 30:$CAEB  title set up       -> T_INIT: stage 1, computer partner, draw "STAGE n"
- 30:$CB36  title menu frame   -> T_TITLE: Left/Right (also restarts the wait for the demo)
- 30:$CBEE  new game           -> T_NEW: chosen stage into $42
- 30:$CC03  turtle select      -> PICK: player 1 picks for both
- 30:$D2D9  scroll             -> T_CAM: PRECAM / POSTCAM around the scroll routine, player 1 only
- 30:$D36C  next stage         -> T_NEXT: a partner who was out returns
- 28:$81F9  players, per frame -> PLAYERS: PARTNER rules, then the AI writes pad 2
- 29:$A000  (empty bank)       our code; bank 31:$FF35 (free) the stubs that map it

Engine map
- All game logic runs in the NMI. $DB11 maps the 16 KiB pair with the even id A ($20 | bank) at $8000; player code is
  pair $3C (banks 28/29). $DB07/$DB0F save/restore the pair, $DB52 plays sound A. IRQ goes through RAM $0050.
- $18 state (1 title, 2 demo, 3 new game, 4 turtle select, 5 game), $3C sub state (1 intro, 2 set up, 3 play, 4/5 stage
  end, 7 game over, 8 ending), $42 area 0-11 (stage 1 = areas 0-1, stage n = area n; 11 = Krang and Shredder),
  $1B frame counter, $1F demo, $21 menu cursor, $47 two players, $3D pause, $25 cheats (bit 7: the game's own hidden
  stage select, $D8CE).
- Pads: $38/$39 pressed, $3A/$3B held (A $80, B $40, Select $20, Start $10, U8 D4 L2 R1).
- Players X = 0/2, Y = 0/1: lives $4D,Y (negative = out), turtle $33,Y, HP $0568,X (max $3C), state $0412,X (bit 0 in
  the air, 1 attack, 2 hit, 3 strong attack, 4 blinking), action $057A,X, step $85,Y, X $047E,X, depth $04A2,X,
  height $04C6,X (negative = up), facing $0436,X bit 6 = left, vertical speed $0532,X. Speeds 8.8: X $04EA/$04FC,X,
  depth $050E/$0520,X. The dying animation ends only
  with HP 0: a test that refills HP then freezes the player.
- Traps on the floor: type $0670,X (X = 0-3; 3 = gate), X $0678, depth $0680, id $0688; animation slots $0694,Y (9 for
  id $1C, else $0A), counter $0698,Y (3 frames a step, 0-$1D; the bars hurt in $0A-$13).
- Enemies: odd slots 7-17 of the same arrays, type $0424,X, HP $0568,X ($FF can't be hurt), $0556,X & 3 = X page
  (not 0 = off the screen). Attacks: normal 2, dive kick 3, strong 4 (B within 4 frames of A).
- Scroll X $B1/$B4; scroll routines $8001 of pairs $26/$2E, chosen by $E1DB.
- PPU buffer $0300, index $1E: 01 lo hi tiles FF. Font: '0' = $01, 'A' = $0B.
- Score (one point a kill) $03F0/$03F1 player 1, $03F3/$03F4 player 2, BCD, low byte first.
- Free RAM $01B5-$01DF ($01B8, $01BA and $01DA-$01DF unused). $01B4 looks free but the sound driver counts it down.

Tests: tools/tmnt2/start.lua (any stage from power-on), aitest.lua (partner statistics), rules.lua (PASS/FAIL),
perf/snaps.lua + perf/check.py (sprite builder: old and new must give the same sprites).

Notes:
User's choices: hazards get simple rules; an odd hit is fine, standing there to be hit again and again is not
("jump kick, it covers a lot of ground"). The strong attack is his main move, but he must not outscore the user:
the pause after each kill (REACT, not with bosses) is the only brake. Leaving him only the enemies near player 1
was tried and dropped: too much standing around.
Testing: don't refill a dying player's HP; the dying animation then never ends and looks like a hang.
"""
import os
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'tools', 'common'))
from asm6502 import assemble  # noqa: E402
sys.path.insert(0, HERE)
import speedup  # noqa: E402

ROM_CRC = 0xC9FFBBDB
NAME = 'Teenage Mutant Ninja Turtles II - AI Co-op.nes'

SYM = dict(
    # our RAM: $01B5-$01DF ($01B4 is the sound driver's last byte; the stack stays above); only cleared at power-on
    HUM=0x01B5, SEL=0x01B6, WARP=0x01B7, JK=0x01B9, STK=0x01BB, LX=0x01BC,
    LY=0x01BD, TGT=0x01BE, BEST=0x01BF, IGN=0x01C0, OUT=0x01C1, HIT=0x01C2, SV0=0x01C3, SV1=0x01C4,
    SV2=0x01C5, CAMF=0x01C6, LOST=0x01C7, WALK=0x01C8, WDY=0x01C9, MOVING=0x01CA, LVL=0x01CB, RDIR=0x01CC, RBLK=0x01CD, WAY=0x01CF-7,
    PAUSE=0x01CE,      # WAY: $01CF-$01D9
    # scratch, free while the player code hasn't started
    ADX=0x00, SGX=0x01, ADY=0x02, SGY=0x03, TX=0x04, TY=0x05,
    # tuning
    HIT_X=34, STOP_X=20, SHOT_X=52, SHOT_Y=11, HIGH=0xD8, HIT_Y=11, GO_Y=4, LIVES=2,
    GATE_W=34, GATE_C=14, GATE_M=12, GATE_L=0x100-12, GATE_H=58, FLY=0xBC, FLY_X=30, FLY_K=60, FLY_Y=20,
    SOLDIER=0x10, REACT=60, REACT_R=31, BEAM=0x99, BEAM_F=34, BEAM_N=16, GUN=0x92, LAS_X=88, LAS_Y=15, ICE=0x96, ICE_F=64, ICE_Y=18, TIG_P=62, TIG_N=72, TIG_H=13, TIG_L=13, TIG_B=16, TIG_R=0xD0, TIG_LE=0x30, TIG_W=40, TIG_ML=0x40, TIG_MR=0xC0, SPIKE_F=44, SPIKE_N=32, HELI=0x36, HELISHOT=0x38, HELI_K=76, HELI_U=14, HELI_Y=24, GUNSHOT=0x95, BALL=0x81, ROLL_L=0x100-32, ROLL_LM=0x100-48, ROLL_F=60, ROLL_S=28, SLOW=0xB0, ROLL_R=112, ROLL_RM=144, ROLL_Y=14,
    NEAR=0x20, FAR=0x38, NEAR_DY=6, FAR_DY=16,
    BANKS=0xDB11, SOUND=0xDB52,
)

FIXED_ORG, FIXED_END = 0xFF35, 0xFFF0
FIXED = """
T_INIT:  JSR $CC2B           ; the title is set up
         LDA #$3C
         JSR BANKS
         JMP TINIT
T_TITLE: LDA #$3C            ; each frame of the title menu
         JSR BANKS
         JSR TITLE
         LDX #0
         TXA
         RTS
T_NEW:   LDA $21             ; a new game: the chosen stage
         STA $20
         LDA #$3C
         JSR BANKS
         JMP NEWGAME
T_CAM:   JSR PRECAM          ; the scroll routine ($3C is mapped here)
         JSR $E1DB
         JSR $8001
         LDA #$3C
         JSR BANKS
         JSR POSTCAM
         JMP $E1DB
T_NEXT:  INC $42             ; next stage: a partner who was out is back
         LDA $47
         BEQ tn_rts
         LDA HUM
         BNE tn_rts
         LDA $4E
         BPL tn_rts
         LDA #LIVES
         STA $4E
tn_rts:  LDA #1
         RTS
"""

# (8 KiB bank, address, original, new)
HOOKS = [
    (30, 0xCAEB, '20 2B CC', ('JSR', 'T_INIT'), 0),
    (30, 0xCB36, 'A2 00 8A', ('JSR', 'T_TITLE'), 0),
    (30, 0xCBEE, 'A5 21 85 20', ('JSR', 'T_NEW'), 1),
    (30, 0xCC03, '20 95 92', ('JSR', 'PICK'), 0),
    (30, 0xD2D9, '20 DB E1 20 01 80', ('JSR', 'T_CAM'), 3),
    (30, 0xD36C, 'E6 42 A9 01', ('JSR', 'T_NEXT'), 1),         # T_NEXT ends with LDA #1
    (28, 0x81F9, 'AD 0C 06', ('JSR', 'PLAYERS'), 0),
]

SRC = """
; ---------------------------------------------------------------- title
TINIT:   LDA #0
         STA SEL
         STA HUM             ; the computer is player 2
         BEQ DRAW
TITLE:   LDA $38
         LSR A
         BCS ti_r
         LSR A
         BCC ti_rts
         DEC SEL
         BPL ti_ch
         LDA #9
         BNE ti_set
ti_r:    LDX SEL
         INX
         TXA
         CMP #10
         BCC ti_set
         LDA #0
ti_set:  STA SEL
ti_ch:   JSR $CC2B           ; restart the wait for the demo
         LDA #$56
         JSR SOUND
DRAW:    LDX $1E             ; STAGE nn at $234C
         LDY #0
dr_1:    LDA TEXT,Y
         STA $0300,X
         INX
         INY
         CPY #9
         BCC dr_1
         LDY SEL
         INY
         TYA
         CMP #10
         BCC dr_2
         LDA #2              ; 10
         STA $0300,X
         INX
         LDA #0
dr_2:    CLC
         ADC #1
         STA $0300,X
         INX
         CPY #10
         BCS dr_3
         LDA #0
         STA $0300,X
         INX
dr_3:    LDA #$FF
         STA $0300,X
         INX
         STX $1E
ti_rts:  RTS
TEXT:    .db $01,$4C,$23,$1D,$1E,$0B,$11,$0F,$00
STAGES:  .db 0,2,3,4,5,6,7,8,9,10

NEWGAME: LDX SEL
         LDA STAGES,X
         STA $42
         JMP RESET

; ---------------------------------------------------------------- SELECT YOUR TURTLE
PICK:    LDA $47
         BEQ pk_go
         LDA $0615
         CMP #4
         BNE pk_go
         LDA $39
         BEQ pk_1
         LDA #$FF            ; pad 2 is used: a human
         STA HUM
pk_1:    LDA HUM
         BNE pk_go
         LDA $0701           ; bit 1 = player 1 has chosen, bit 0 = player 2
         AND #3
         CMP #2
         BNE pk_go
         LDA $38             ; now player 1 chooses the partner
         STA $39
         LDA #0
         STA $38
pk_go:   JMP $9295

; ---------------------------------------------------------------- the scroll routine
PRECAM:  LDA #0
         STA CAMF
         JSR ACTIVE
         BNE pc_rts
         INC CAMF
         STA $44             ; only player 1 scrolls the screen...
         LDA $0480
         STA SV0
         LDA $046E
         STA SV1
         LDA $61
         STA SV2
         LDA #0
         STA $61
         LDA #$80            ; ...and the partner never holds it up
         STA $0480
         STA $046E
pc_rts:  RTS
POSTCAM: LDA CAMF
         BEQ pc_rts
         LDA SV1
         STA $046E
         LDA SV2
         STA $61
         LDA SV0
         CMP #$14
         BCS po_1
         LDA #$14            ; the left edge drags him along
po_1:    STA $0480
         LDA $0601
         BPL pc_rts
         LDA $04A4
         CMP #$60
         BCS pc_rts
         LDA #$60            ; the diagonal street: the upper edge too
         STA $04A4
         RTS

; Z set (A = 0): a two player game with the computer driving a player 2 in play, player 1 in play
ACTIVE:  LDA $47
         EOR #1
         ORA HUM
         ORA $1F
         BNE ac_rts
         LDA $4D
         ORA $4E
         AND #$80
ac_rts:  RTS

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
         STA PAUSE
         STA TGT
         RTS

; ---------------------------------------------------------------- before both players move
PLAYERS: JSR PARTNER
         LDA $060C
         RTS
PARTNER: LDA $47
         BEQ pa_rts
         LDA $1F
         BNE pa_rts
         LDA $39
         AND #$10            ; pad 2 Start: computer <-> human
         BEQ pa_1
         LDA HUM
         EOR #$FF
         STA HUM
         JSR RESET
         LDA #0
         STA $39
pa_1:    LDA HUM
         BNE pa_rts
         STA $39
         STA $3B
         LDA $4D
         BPL pa_2
         LDA $4E             ; player 1 is out: he takes one of the partner's lives...
         BEQ pa_over
         BMI pa_over
         LDA #$80            ; (the game's own rule, when he presses A)
         STA $38
pa_rts:  RTS
pa_over: LDA #$FF            ; ...or the game is over: the partner never plays on alone
         STA $4E
         LDA #7
         STA $3C
         LDA #0
         STA $4B
         RTS
pa_2:    LDA $38
         AND #$20            ; pad 1 Select
         BEQ pa_3
         LDA #1
         STA WARP
         LDA $4E
         BPL pa_3
         JSR REVIVE
pa_3:    LDA $4E
         BMI pa_rts
         LDA $060C           ; stage 7 is over
         CMP #3
         BCS pa_rts
         LDA WARP
         BEQ pa_4
         JSR DOWARP
pa_4:    LDA #0
         STA OUT
         STA HIT
         JSR TIMERS
         JSR ROLL
         JSR GATES
         JSR THINK
         LDA RDIR
         BNE pa_6
         LDA RBLK            ; never into the way of a ball or under a falling gate
         AND OUT
         BEQ pa_6
         EOR OUT
         STA OUT
         LDA #0              ; waiting isn't being stuck
         STA WALK
pa_6:    LDA OUT
         ORA HIT
         STA $3B
         LDA HIT
         STA $39
         RTS

; ---------------------------------------------------------------- back to player 1
REVIVE:  LDA #LIVES
         STA $4E
         LDA #$3C
         STA $056A
         LDX #2
         LDY #1
         STY $08
         JSR $8145           ; the game's own way of putting player 2 into play
         LDA #1
         JSR $DCC3           ; his part of the status bar
         LDX #2
         JSR $DCAD
         LDA #$50
         STA $94
         LDA $0414
         ORA #$10
         STA $0414
         RTS

dw_no:   RTS
DOWARP:  LDA $0412           ; player 1 has to stand
         AND #$0F
         ORA $057A
         BNE dw_no
         LDA $056A
         BEQ dw_no
         LDA $057C
         CMP #5              ; dying
         BEQ dw_no
         LDA $0414
         AND #4
         BEQ dw_1
         LDA $057C
         CMP #5
         BCS dw_1
         LDY $05D6           ; an enemy holds him: it lets go
         LDA #1
         STA $058C,Y
dw_1:    LDX #2
         LDY #1
         STY $08
         JSR $91E5
         JSR $920B
         LDA #0
         STA $61
         STA $A1
         STA $92
         STA $0414
         STA $04DA
         STA $057C
         LDA $047E
         LDY #$14            ; beside him
         CMP #$80
         BCC dw_2
         LDY #$EC
dw_2:    STY $00
         CLC
         ADC $00
         STA $0480
         STA $0481
         LDA $04A2
         STA $04A4
         STA $04A5
         LDA $04C6
         STA $04C8
         STA $04C9
         LDA #$80
         JSR $9627
         LDX #3
         LDA #0
         JSR $9627
         LDA $0414
         ORA #$10
         STA $0414
         LDA #$20            ; blinks for half a second
         STA $94
         JMP RESET

; ---------------------------------------------------------------- what he does
THINK:   LDA $0414
         AND #4
         BEQ th_1
         LDA $1B             ; held or hit: shake it off
         LSR A
         BCC th_rts
         LDA #$40
         STA HIT
th_rts:  RTS
th_1:    LDA $0414
         LSR A
         BCC th_2
         JMP AIR
th_2:    LSR A
         BCS th_rts          ; in the middle of an attack
         LDA #0
         STA JK
         JSR FIND
         JSR STUCK
         LDA RDIR            ; a ball: out of its way before anything else
         BEQ th_3
         STA OUT
         STA WALK
         STA WDY
         RTS
th_3:    JSR TIGER
         BNE th_tg
         JSR DODGE
         BNE th_sp
         LDA TGT
         BEQ th_f
         JSR FIGHT
         JMP SPIKES
th_f:    JSR FOLLOW
th_sp:   JMP SPIKES
th_tg:   RTS

; stage 9's tiger (type $3B) waits off the screen, then charges straight across it in one lane, twice as fast as he
; walks. Its leap (state 3) hurts whoever is within 13 lines of its lane, always before he can hit it: beside the lane then.
; Running at him (state 2) it walks into the regular attack (B), out before it gets there. The hit throws it back (state 4)
; and it runs again: he walks after it and hits it again, and so on, until it leaps or runs into him. The user's way, and
; better than the strong attack. Z clear = there is a tiger
TIGER:   LDX #7
tg_1:    LDA $0424,X
         CMP #$3B
         BEQ tg_2
         INX
         INX
         CPX #18
         BCC tg_1
         LDA #0
         RTS
tg_2:    LDA #0
         STA $06
         JSR DIST
         LDA $04EA,X         ; which way it runs: 1 = right, 2 = left
         ORA $04FC,X
         BEQ tg_m
         LDA $0412,X         ; thrown back: after it
         AND #7
         CMP #4
         BEQ tg_ch
         LDY #1
         LDA $04EA,X
         BPL tg_3
         INY
tg_3:    STY $07
         LDA $0556,X
         AND #3
         BEQ tg_4
         CMP $07             ; off the screen: page 1 = on the right, 2 = on the left
         BNE tg_fr
tg_m:    JMP tg_mid
tg_fr:   JMP tg_far
tg_4:    LDA SGX
         CMP $07
         BEQ tg_m            ; it runs away from him
         JSR tg_leap
         BEQ tg_5
         LDA ADX
         CMP #TIG_N
         BCS tg_far
         LDY ADY
         CPY #TIG_L
         BCC tg_6a
         CMP #TIG_W          ; beside its lane: into it if there is time, before walking on
         BCS tg_in
         JMP tg_out
tg_6a:   CMP #TIG_P
         BCS tg_ch
         LDA SGX             ; the regular attack
         STA OUT
         STA WDY
         LDA #$40
         STA HIT
         RTS
tg_5:    LDA ADX
         CMP #TIG_N
         BCS tg_far
         LDA ADY             ; it leaps past him
         CMP #TIG_H+3
         BCS tg_c5
         JMP tg_out
tg_ch:   LDA ADY             ; into its lane
         CMP #4
         BCC tg_c1
         LDA SGY
         STA $06
tg_c1:   LDA $0556,X         ; and towards it, not to the edge of the screen
         AND #3
         BNE tg_c2
         LDA SGX
tg_c2:   LDY $0480
         LSR A
         BCC tg_c3
         CPY #TIG_R
         BCS tg_c5
         LDA #1
         BNE tg_c4
tg_c3:   CPY #TIG_LE
         BCC tg_c5
         LDA #2
tg_c4:   ORA $06
         STA $06
tg_c5:   JMP tg_go
tg_in:   LDA SGY
         STA $06
         BNE tg_go
tg_leap: LDA $0412,X
         AND #7
         CMP #3
         RTS
tg_far:  LDA ADY             ; beside its lane
         CMP #TIG_B+4
         BCS tg_in
         CMP #TIG_B
         BCS tg_go
         LDA SGY             ; the side with room
         CMP #4
         BNE tg_9
         LDA $04A4           ; the lane is below him: up, if he can
         CMP #$A2
         BCC tg_in
         BCS tg_out
tg_9:    LDA $04A4
         CMP #$D8
         BCS tg_in
tg_out:  LDA SGY
         EOR #$0C
         STA $06
         BNE tg_go
tg_mid:  LDA $0556,X         ; to the side of the screen it is not on: its leap ends in the middle, then it runs
         AND #3
         BNE tg_6
         LDA $07
tg_6:    LDY #TIG_ML
         LSR A
         BCS tg_7            ; it is on the right (or going there)
         LDY #TIG_MR
tg_7:    TYA
         SEC
         SBC $0480
         LDY #1
         BCS tg_a
         EOR #$FF
         ADC #1
         INY
tg_a:    CMP #8
         BCC tg_go
         STY $06
tg_go:   LDA $06
         STA OUT
         STA WDY
         LDA #1
         RTS

; stage 9's spikes (type $A1): whoever comes within 8 pixels of an object of type $A0 (nothing to see) sets off three of
; them on a slanted line through his own place, X - 16 to X + 32 (one set at a time, bank 0 $935A). So: a jump kick over it
SPIKES:  LDX #7              ; stage 10's wall laser (type $99) hits its whole column, any depth: never stop there
bm_1:    LDA $0424,X
         CMP #BEAM
         BNE bm_n
         LDA $0556,X
         AND #3
         BNE bm_n
         JSR DIST
         LDA ADX
         CMP #BEAM_F
         BCS bm_n
         CMP #BEAM_N
         BCC bm_in
         LDA OUT
         AND SGX
         BEQ bm_n
         JMP sp_go
bm_in:   LDA OUT
         AND #3
         BNE bm_go
         LDA SGX
         EOR #3
bm_go:   JMP sp_go
bm_n:    INX
         CPX #18
         BCC bm_1
         LDA HIT
         BNE sp_x            ; he is attacking
         LDX #7
sp_1:    LDA $0424,X
         CMP #$A0
         BEQ sp_2
         CMP #ICE
         BEQ sp_ice
sp_n:    INX
         CPX #18
         BCC sp_1
sp_x:    RTS
sp_2:    LDA $0556,X
         AND #3
         BNE sp_n
         JSR DIST
         LDA ADX
         CMP #SPIKE_F
         BCS sp_n
         LDA OUT
         AND SGX
         BNE sp_go           ; he is about to cross it
         LDA ADX
         CMP #SPIKE_N
         BCS sp_n
         LDY #7              ; he is beside it: away when they are up
sp_7:    LDA $0424,Y
         CMP #$A1
         BEQ sp_8
         INY
         CPY #18
         BCC sp_7
         RTS
sp_8:    LDA SGX
         EOR #3
; stage 10's ice nozzles come up in somebody's lane and spray to the left: a jump kick over them too
sp_ice:  LDA $0556,X
         AND #3
         BNE sp_n
         JSR DIST
         LDA ADX
         CMP #ICE_F
         BCS sp_n
         LDA OUT
         AND SGX
         BNE sp_go           ; he is about to pass it
         LDA $0400,X         ; (0 = still in the floor)
         BEQ sp_n
         LDA SGX
         LSR A
         BCC sp_n            ; he is behind it: safe
         LDA ADY
         CMP #ICE_Y
         BCS sp_n
         LDA #1
sp_go:   STA OUT
         STA WDY
         LDA #2
         STA JK
         LDA #$80
         STA HIT
         RTS

; in the air: JK 1 = attack at once (the strong attack), 2 = on the way down (dive kick)
AIR:     LDA RDIR
         BEQ ai_1
         STA WDY
ai_1:    LDA WDY
         STA OUT
         LDA JK
         BEQ ai_rts
         CMP #1
         BEQ ai_hit
         LDA $0534
         BPL ai_hit
         CMP #$FD
         BCC ai_rts
ai_hit:  LDA #0
         STA JK
         LDA #$40
         STA HIT
ai_rts:  RTS

; nearest enemy: slots 7, 9 ... 17 (the odd ones between are shadows and lower halves)
FIND:    LDX TGT             ; his last one is beaten: a moment before he goes for the next
         BEQ fi_a
         LDA $0568,X
         BNE fi_a
         LDA $1B
         AND #REACT_R
         ADC #REACT
         STA PAUSE
fi_a:    LDA #0
         STA TGT
         LDA #$FF
         STA BEST
         LDA IGN
         BEQ fi_0
         DEC IGN
         RTS
fi_0:    LDX #7
fi_1:    JSR VALID
         BCS fi_n
         JSR DIST
         LDA ADY
         ASL A
         BCS fi_n
         ADC ADX
         BCS fi_n
         CMP BEST
         BCS fi_n
         TAY
         LDA PAUSE           ; that moment is for foot soldiers only, not for bosses, helicopters and machines
         BEQ fi_2
         LDA $0424,X
         CMP #SOLDIER
         BCC fi_n
fi_2:    STY BEST
         STX TGT
fi_n:    INX
         INX
         CPX #18
         BCC fi_1
         RTS

; X = object: carry clear = an enemy on the screen that can be hurt
VALID:   LDA $0424,X
         BEQ va_no
         LDA $0400,X
         BEQ va_no
         LDA $0568,X
         BEQ va_no
         CMP #$FF
         BEQ va_no
         LDA $0556,X
         AND #3
         BNE va_no
         LDA $047E,X
         CMP #$10
         BCC va_no
         CMP #$FA
         RTS
va_no:   SEC
         RTS

; PAUSE: his reaction time, over at once when he is hit himself
TIMERS:
         LDA PAUSE
         BEQ ti_x
         DEC PAUSE
         LDA $0414
         AND #4
         BEQ ti_x
         LDA #0
         STA PAUSE
ti_x:    RTS

; X = object: ADX/SGX and ADY/SGY = distance and direction (pad bits) from the partner
DIST:    LDA $047E,X
         SEC
         SBC $0480
         BCS di_r
         EOR #$FF
         ADC #1
         LDY #2
         BNE di_1
di_r:    LDY #1
di_1:    STA ADX
         STY SGX
         LDA $04A2,X
         SEC
         SBC $04A4
         BCS di_d
         EOR #$FF
         ADC #1
         LDY #8
         BNE di_2
di_d:    LDY #4
di_2:    STA ADY
         STY SGY
         RTS

; stage 1's big balls (8 damage) come down the stairs and always roll to the right, many as fast as he walks: walking on
; in front of one of those means walking along with it. So: a slow one, or one that starts well behind him: on, forward.
; Else back, and let it pass. RDIR = walk this way, WAY,X = his choice for that ball (kept), RBLK = not this way
ROLL:    LDA #0
         STA RDIR
         STA RBLK
         STA $00             ; the lowest ball decides
         LDX #7
ro_1:    LDA $0424,X
         CMP #BALL
         BNE ro_0
         LDA $0556,X
         AND #3
         BNE ro_0
         LDA $04A2,X
         SEC
         SBC $04A4
         BCC ro_2
         CMP #ROLL_Y         ; it has rolled past him
         BCC ro_2
ro_0:    LDA #0
         STA WAY,X
         BEQ ro_n
ro_2:
         LDA $0480
         SEC
         SBC $047E,X
         BCS ro_3
         CMP #ROLL_L         ; he is left of it
         BCS ro_l
         CMP #ROLL_LM
         BCC ro_n
         LDA #1
         STA RBLK
         BNE ro_n
ro_3:    CMP #ROLL_R         ; he is right of it
         BCC ro_6
         CMP #ROLL_RM        ; far enough: he waits there
         BCS ro_n
         LDA RBLK
         ORA #2
         STA RBLK
         BNE ro_n
ro_6:    LDY WAY,X
         BNE ro_go
         LDY $04EA,X
         BNE ro_4
         LDY $04FC,X
         CPY #SLOW
         BCS ro_4
         CMP #ROLL_S
         BCS ro_5
ro_4:    CMP #ROLL_F
         BCC ro_l
         LDY #1
         BNE ro_go
ro_5:    LDY $0480
         CPY #$D0            ; no room there
         BCS ro_l
         LDY #1
         BNE ro_go
ro_l:    LDY #2
ro_go:   TYA
         STA WAY,X
         LDA $04A2,X
         CMP $00
         BCC ro_n
         STA $00
         STY RDIR
ro_n:    INX
         INX
         CPX #18
         BCS ro_x
         JMP ro_1
ro_x:    RTS

; the sewer's gates (traps of type 3 in the game's list $0670,X; X $0678, depth $0680, both of the corner): the bars hurt
; while their counter ($0698,Y, 3 frames a step, 0-$1D) is $0A-$13. Getting hit there takes as long as one round, so he
; got hit again and again. He waits beside it until the bars are up, then walks through in one go.
GATES:   LDX #3
gt_1:    LDA $0670,X
         CMP #3
         BNE gt_n
         LDA $0680,X
         CLC
         ADC #GATE_H
         CMP $04A4
         BCC gt_n            ; he is in front of it
         LDY #3
         LDA $0688,X
         CMP #$1C
         BEQ gt_2
         INY
gt_2:    TYA                 ; its counter: the one of animation 9 (tile $1C) or $0A
         CLC
         ADC #6
         STA $00
         LDY #3
gt_3:    LDA $0694,Y
         CMP $00
         BEQ gt_4
         DEY
         BPL gt_3
         BMI gt_n
gt_4:    LDA $0698,Y
         BEQ gt_n
         CMP #$14
         BCS gt_n
         LDA $0480
         SEC
         SBC $0678,X
         BCS gt_5
         CMP #GATE_L       ; left of it: waits
         BCC gt_n
         LDA #1
         BNE gt_b
gt_5:    CMP #GATE_W
         BCS gt_6
         LDY RDIR            ; under it: out, the short way
         BNE gt_n
         LDY #1
         CMP #GATE_C
         BCS gt_7
         INY
gt_7:    STY RDIR
         BNE gt_n
gt_6:    CMP #GATE_W+GATE_M
         BCS gt_n
         LDA #2
gt_b:    ORA RBLK
         STA RBLK
gt_n:    DEX
         BPL gt_1
         RTS

; something that can't be hurt (a shot, a barrel, a snowball) comes at him: a jump kick over it. Z clear = yes
DODGE:   LDA TGT
         BEQ do_0
         LDA BEST            ; but not with an enemy in reach: then he fights
         CMP #48
         LDA #0
         BCC do_no
do_0:    LDX #7
do_1:    LDA $0424,X
         BEQ do_n
         CMP #GUNSHOT
         BEQ do_las
         CMP #BALL           ; (see ROLL)
         BEQ do_n
         CMP #HELISHOT       ; (he jumps in, see FIGHT)
         BEQ do_n
         CMP #HELISHOT+1
         BEQ do_n
         LDA $0568,X
         CMP #$FF
         BNE do_n
         LDA $0556,X
         AND #3
         BNE do_n
         LDA $0400,X
         BEQ do_n
         LDA $04EA,X         ; its direction: 2 = left, 1 = right
         BMI do_l
         ORA $04FC,X
         BEQ do_n
         LDA #2              ; it goes right: only from his left
         BNE do_2
do_l:    LDA #1
do_2:    STA $06
         JSR DIST
         LDA SGX
         CMP $06
         BNE do_n
         LDA ADX
         CMP #SHOT_X
         BCS do_n
         LDA ADY
         CMP #SHOT_Y
         BCS do_n
         LDA SGX             ; a jump kick over it
do_3:    JSR sp_go
         LDA #1
         RTS
do_n:    INX
         CPX #18
         BCC do_1
         LDA #0
do_no:   RTS

; stage 10's lasers fly to the left at knee height, 5 pixels a frame: a jump kick over them, forward
do_las:  LDA $0556,X
         AND #3
         BNE do_n
         JSR DIST
         LDA SGX
         LSR A
         BCC do_n            ; it is past him
         LDA ADX
         CMP #LAS_X
         BCS do_n
         LDA ADY
         CMP #LAS_Y
         BCS do_n
         LDA #1
         BNE do_3

; he wanted to walk and didn't get anywhere
STUCK:   LDA WALK
         BEQ sk_0
         LDA $0480
         CMP LX
         BNE sk_0
         LDA $04A4
         CMP LY
         BNE sk_0
         INC STK
         BNE sk_1
sk_0:    LDA #0
         STA STK
sk_1:    LDA $0480
         STA LX
         LDA $04A4
         STA LY
         LDA #0
         STA WALK
         RTS

GO:      STA OUT             ; A = pad directions
         STA WALK
         STA WDY
         LDA STK
         CMP #12
         BCC go_rts
         LDA #0
         STA STK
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
         LDA #120            ; can't get at this one: stay with player 1 for a while
         STA IGN
         RTS
go_w:    STA MOVING          ; (A = 0) near enough: he stays where he is
         LDA ADX
         CMP #FAR+8
         BCC go_rts
         LDA #1
         STA WARP
go_rts:  RTS

FIGHT:   LDX TGT
         JSR DIST
         LDA $04C6,X         ; it flies (the bosses of stages 3 and 5, the helicopter)
         BPL fg_g
         CMP #HIGH
         BCC fg_air
fg_g:    JMP fg_0
fg_air:
         LDA $0424,X
         CMP #HELI
         BEQ fg_h
         LDA ADY
         CMP #FLY_Y+1
         BCS fg_wk
         LDA ADX
         CMP #FLY_X+1
         BCS fg_f
fg_f3:   LDA $04C6,X         ; low and close: the strong attack
         CMP #FLY
         BCC fg_f2
         JSR fg_face
         JMP fg_s
fg_f:    CMP #FLY_K+1        ; else a jump kick
         BCS fg_wk
fg_f2:   JSR fg_face
         JMP fg_dive
fg_wk:   JMP fg_walk
fg_face: LDA #0
         STA LOST
         LDA SGX
         STA WDY
         STA OUT
         RTS
; the helicopter fires along the ground, in its own line. Never on foot in that line: there he always comes jumping, with a
; kick; the strong attack only from beside it
fg_h:    LDA ADY
         CMP #HELI_Y+1
         BCS fg_h2
         LDA ADX
         CMP #FLY_X+1
         BCS fg_h1
         CMP #HELI_U         ; (right under it the strong attack misses)
         BCC fg_h1
         LDA ADY
         CMP #HIT_Y+1
         BCC fg_f3
fg_h1:   JSR fg_face         ; the jump kick, also towards its line
         LDA ADY
         CMP #4
         BCC fg_h4
         LDA SGY
fg_h4:   AND #$0C
         ORA SGX
         STA OUT
         STA WDY
         LDA #2
         STA JK
         LDA #$80
         STA HIT
         RTS
fg_h2:   LDA ADX             ; beside its line: on foot, forward first
         CMP #HELI_K+1
         BCC fg_wk
         LDA SGX
         JMP GO
fg_0:    LDA $0424,X
         CMP #GUN
         BNE fg_0a
         LDA ADX
         CMP #HIT_X+1
         BCC fg_0a
         JMP fg_h1           ; the wall guns: jumping in, over the lasers
fg_0a:   LDA ADY
         CMP #HIT_Y+1
         BCS fg_walk
         LDA ADX
         CMP #HIT_X+1
         BCS fg_walk
         LDA #0
         STA LOST
         LDA SGX
         STA WDY
         STA OUT
fg_s:    LDA #1              ; the strong attack (A, then B at once: 4 damage, a normal hit 2)
         STA JK
         LDA #$80
         STA HIT
         RTS
fg_dive: LDA SGX             ; dive kick
         STA OUT
         STA WDY
         LDA #2
         STA JK
         LDA #$80
         STA HIT
         RTS
fg_walk: LDA #0
         STA $06
         LDA ADX
         CMP #STOP_X+1
         BCC fg_1
         LDA SGX
         STA $06
fg_1:    LDA ADY
         CMP #GO_Y+1
         BCC fg_2
         LDA SGY
         ORA $06
         STA $06
fg_2:    LDA $06
         JMP GO

; nobody to fight: stay near player 1, and stand still once there
FOLLOW:  LDX #0
         JSR DIST
         LDA $04C6           ; on another level than player 1
         SEC
         SBC $04C8
         BPL fo_1
         EOR #$FF
fo_1:    CMP #8
         BCC fo_2
         LDA $0412
         AND #$0F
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
         STA $06
         LDA ADX
         CMP #FAR
         BCS fo_x
         CMP #NEAR
         BCC fo_y
         LDA MOVING
         LSR A
         BCC fo_y
fo_x:    LDA SGX
         STA $06
fo_y:    LDA ADY
         CMP #FAR_DY
         BCS fo_v
         CMP #NEAR_DY
         BCC fo_go
         LDA MOVING
         AND #2
         BEQ fo_go
fo_v:    LDA SGY
         ORA $06
         STA $06
fo_go:   LDX #0
         LDA $06
         AND #3
         BEQ fo_g1
         INX
fo_g1:   LDA $06
         AND #$0C
         BEQ fo_g2
         INX
         INX
fo_g2:   STX MOVING
         LDA $06
         BNE fo_g3
         STA LOST
fo_g3:   JMP GO
"""


CODE_BANK, CODE_ORG, CODE_END = 29, 0xA000, 0xBFFF      # the last byte is the bank's number


def build(rom):
    if zlib.crc32(rom) != ROM_CRC:
        sys.exit('Wrong ROM: need Teenage Mutant Ninja Turtles II - The Arcade Game (USA), CRC32 %08X' % ROM_CRC)
    out = bytearray(rom)

    def put(bank, addr, new, old=None):
        o = 16 + bank * 0x2000 + (addr & 0x1FFF)
        have = bytes(out[o:o + len(new)])
        if (old if old is not None else b'\xFF' * len(new)) != have:
            sys.exit('Unexpected bytes at bank %d $%04X: %s' % (bank, addr, have.hex(' ')))
        out[o:o + len(new)] = new

    code, labels = assemble(SRC, CODE_ORG, SYM)
    if CODE_ORG + len(code) > CODE_END:
        sys.exit('bank 29 is full')
    fixed, flabels = assemble(FIXED, FIXED_ORG, {**SYM, **labels})
    if FIXED_ORG + len(fixed) > FIXED_END:
        sys.exit('the fixed bank is full')
    labels = {**labels, **flabels}
    put(CODE_BANK, CODE_ORG, code)
    put(31, FIXED_ORG, fixed)
    for bank, addr, old, (op, label), nops in HOOKS:
        t = labels[label]
        new = bytes([{'JSR': 0x20, 'JMP': 0x4C}[op], t & 0xFF, t >> 8]) + b'\xEA' * nops
        put(bank, addr, new, bytes.fromhex(old))
    speedup.apply(out, assemble)
    return bytes(out), labels, len(code), len(fixed)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, NAME)
    data, labels, n, f = build(open(sys.argv[1], 'rb').read())
    open(out, 'wb').write(data)
    print('%s: CRC32 %08X, %d bytes in bank 29, %d in the fixed bank' % (out, zlib.crc32(data), n, f))


if __name__ == '__main__':
    main()
