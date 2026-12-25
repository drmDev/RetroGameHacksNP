"""Bad Dudes: what the computer partner presses (used by make_baddudes_twiceasbad.py). A bank of its own at $8000 (BANK), called by pad2_src.

AI_THINK runs every other frame with player 1 in the main record and the partner in P2BUF, and returns the buttons in A (A $80, B $40, Down $04,
Up $08, Left $02, Right $01). In this order:
 1. In the air: keep the direction; over an edge: straight down, unless that hurts.
 2. On ground that hurts: Up+B (up to the roof, or if player 1 is higher) and a jump towards player 1 in turn. After half a second TP_REQ: he is put beside player 1.
 3. An enemy near (|dx| < SEE_D, anywhere in a locked arena; |dy| < SEE_DY): face it, walk up to it, hit it from HIT_D on: two punches, then low and
    high in turn (dogs, crouching ninjas); in a boss's arena he charges the super
    punch on the way and lets go when he is there (standing still for it, as in version 1.1, got him hit). Not more than LEASH from player 1 unless that brings him nearer.
 4. Player 1 on another floor and landed: Up+B / Down+B (never down to the road of the truck before its boss, nor onto ground that hurts).
 5. Else to $14 behind player 1 (his right side on the train, which scrolls to the left).
Far from player 1 ($28 higher or lower, or $60 beside) for FAR_MAX thinks (0.8 seconds): TP_REQ. P2_IN does it, and Select on pad 1 asks for the same.
KEEPING UP. Walking makes 0.8 pixels a frame, a player who jumps along 1.3: RUN pixels behind him or more he jumps along, too. FOLLOW pixels or
more from player 1 he leaves an enemy on the other side alone (outside an arena); he used to stand and wait for it, was hit, and was
dragged along by the edge of the screen. A caltrop (type $17) only a low kick clears: armed he can't hit it and leaves it alone.

GROUND. Every step goes through WALK, which asks the game's floor look-up ($F766, floor.py: kinds of floor) about the place AHEAD pixels further on:
line Y - 1 is the cell he stands in (1 = a wall, 4 = a floor in the cell itself, right over the water in stage 3, 5 = a spike pit, 7 = water), Y + 15 the floor under it, then on down to $CF. Every blow of the
ground costs 4 of 10 health: kinds 5 and 7, and everything from line $C0 down on the truck and the train (road, rails; not in the boss's
arena, $02C1 = $8D / $CE, as in the game's own check, bank 13 $835B). A normal jump goes 48 pixels far and 26 high, enough for every pit and
gap: he jumps if the places JUMP_IN and JUMP pixels further on are good and not at the screen's edge, where the jump would end, else he stops.
(Taking off 12 pixels before the edge, he missed the far side by a pixel now and then.) A step down to a lower floor only if player 1 is lower.
Walking without getting anywhere (STUCK): a jump, too.
"""
BANK = 61
SRC = """
AI_THINK:
    LDA PLR_Y               ; count the thinks player 1 has stayed at this height
    CMP B_LASTY
    STA B_LASTY
    BNE ai_moved
    INC B_STILL
    BNE ai_still
    DEC B_STILL
    BNE ai_still
ai_moved:
    LDA #0
    STA B_STILL
ai_still:
    LDA PLR_X               ; DL/DH = player 1's X - his
    SEC
    SBC P2BUF+4
    STA DL
    LDA PLR_XHI
    SBC P2BUF+5
    STA DH
    JSR abs16
    STA B_DX
    LDA PLR_Y               ; |dy|
    SEC
    SBC P2BUF+2
    BCS ai_dyp
    EOR #$FF
    ADC #1
ai_dyp:
    STA DIST_Y
    CMP #$28
    BCS ai_far
    LDA B_DX
    CMP #$60
    BCS ai_far
    LDA #0
    STA FAR_T
    BEQ ai_pose
ai_far:
    INC FAR_T
    LDA FAR_T
    CMP #FAR_MAX
    BCC ai_pose
    JSR call_me
ai_pose:
    LDA P2BUF+7             ; 1. in the air
    AND #$7F
    CMP #$11
    BCC ai_ground
    CMP #$15
    BCC ai_air
    CMP #$18
    BNE ai_ground
    LDA WDIR                ; over an edge: straight down, unless that hurts
    BEQ ai_air
    LDA #0
    JSR PROBE
    CMP #1
    BEQ ai_air
    LDA #0
    STA WDIR
ai_air:
    LDA #0
    STA STUCK
    LDA WDIR
    RTS
ai_ground:
    LDA P2ZP+5              ; 2. ground that hurts: $CC 5 or 7, $CD 8
    CMP #5
    BEQ ai_hot
    CMP #7
    BEQ ai_hot
    LDA P2ZP+6
    CMP #8
    BNE ai_cool
ai_hot:
    JSR exempt
    BEQ ai_cool
    INC HAZ_T
    LDA HAZ_T
    CMP #HAZ_MAX
    BCC ho_1
    LDA #0
    STA HAZ_T
    JSR call_me
ho_1:
    LDA AI_TICK             ; a new press every 8 frames
    AND #$06
    BNE ho_wait
    LDA AI_TICK
    AND #$08
    BNE ho_side
    JSR roadstage
    BEQ ho_up
    LDA PLR_Y
    CLC
    ADC #$18
    BCS ho_side
    CMP P2BUF+2
    BCS ho_side
ho_up:
    LDA #0
    STA WDIR
    LDA #$48                ; Up+B
    RTS
ho_side:
    LDA #$01
    LDX DH
    BPL ho_go
    LDA #$02
ho_go:
    STA WDIR
    ORA #$40
    RTS
ho_wait:
    LDA #0
    RTS
ai_cool:
    LDA #0
    STA HAZ_T
; 3. the nearest enemy near (in a locked arena: anywhere)
    LDA #SEE_D
    LDX CAM_LOCK
    CPX #1
    BNE ai_lim
    LDA #ARENA_D
ai_lim:
    STA BEST_D
    STA SEE_LIM
    LDX #0
    LDY #9
ai_lp:
    LDA $0327,X
    BPL ai_nx
    AND #$7F                ; types $19-$1C are pickups (one handler, bank 9 $8755): skip
    CMP #$19
    BCC ai_enemy
    CMP #$1D
    BCC ai_nx
ai_enemy:
    LDA $0328,X
    SEC
    SBC P2BUF+2
    BCS ai_eyp
    EOR #$FF
    ADC #1
ai_eyp:
    CMP #SEE_DY
    BCS ai_nx
    LDA $0327,X             ; a caltrop: armed he can't hit it
    CMP #$97
    BNE ai_edx
    LDA P2BUF+0
    BNE ai_nx
ai_edx:
    LDA $032A,X
    SEC
    SBC P2BUF+4
    STA DL
    LDA $032B,X
    SBC P2BUF+5
    STA TMP16
    JSR abs16
    CMP BEST_D
    BCS ai_nx
    STA BEST_D
    LDA TMP16
    STA BEST_XH             ; bit 7: on the left
    STX BEST_S
ai_nx:
    TXA
    CLC
    ADC #$15
    TAX
    DEY
    BNE ai_lp
    LDA BEST_D
    CMP SEE_LIM
    BCS ai_nofoe
    LDA CAM_LOCK            ; player 1 runs on: not back to an enemy behind
    CMP #1
    BEQ ai_target
    LDA B_DX
    CMP #FOLLOW
    BCC ai_target
    LDA BEST_XH
    EOR DH
    BMI ai_nofoe
ai_target:
    LDA BEST_S              ; a new target restarts the punch pattern
    CMP LAST_S
    BEQ ai_att_j
    STA LAST_S
    LDA #0
    STA ATK_N
ai_att_j:
    JMP ai_attack
ai_nofoe:
    LDA DIST_Y              ; 4. player 1 on another floor and landed
    CMP #$28
    BCC ai_walk
    LDA B_STILL
    CMP #$08
    BCC ai_walk
    JSR standing
    BCS ai_walk
    LDA AI_TICK
    AND #$0F
    BNE ai_walk
    STA WDIR
    LDA PLR_Y
    CMP P2BUF+2
    BCS ai_down
    LDA #$48                ; Up+B: player 1 is higher
    RTS
ai_down:
    LDA PLR_Y               ; not where the road or the rails are
    CMP #$C0
    BCC ai_dok
    JSR roadstage
    BNE ai_dok
    JSR exempt
    BNE ai_walk
ai_dok:
    LDA #$44                ; Down+B
    RTS
ai_walk:                    ; 5. to player 1's X - $14
    LDA STAGE
    CMP #4
    BEQ ai_train
    LDA PLR_X
    SEC
    SBC #$14
    STA DL
    LDA PLR_XHI
    SBC #0
    JMP ai_to
ai_train:
    LDA PLR_X
    CLC
    ADC #$14
    STA DL
    LDA PLR_XHI
    ADC #0
ai_to:
    STA TMP16
    LDA DL
    SEC
    SBC P2BUF+4
    STA DL
    LDA TMP16
    SBC P2BUF+5
    BMI ai_wl
    BNE ai_right
    LDA DL
    CMP #6
    BCC ai_stop
ai_right:
    LDA #$01
    JMP WALK
ai_wl:
    CMP #$FF
    BNE ai_left
    LDA DL
    CMP #$FA
    BCS ai_stop
ai_left:
    LDA #$02
    JMP WALK
ai_stop:
    LDA #0
    STA STUCK
    RTS

ai_attack:                  ; face it, then punch (or charge on a boss)
    LDA P2BUF+1             ; P2's $02A3: bit 7 = facing left
    AND #$80
    STA TMP8
    LDA BEST_XH
    AND #$80
    CMP TMP8
    BEQ ai_facing
    BIT BEST_XH
    BMI ai_left
    BPL ai_right
ai_facing:
    LDA BEST_D              ; not yet in reach: step up to it
    CMP #HIT_D
    BCS ai_close
    LDA P2_CHARGE           ; the super punch is ready: let go
    CMP #$2B
    BCS ai_stop
    LDA AI_TICK             ; every other think = every 4th frame
    AND #3
    BNE ai_stop
    LDX BEST_S              ; (a caltrop: only low)
    LDA $0327,X
    CMP #$97
    BEQ ai_low
    INC ATK_N               ; 2 punches, then low and high in turn
    LDA ATK_N
    CMP #3
    BCC ai_a
    LSR A
    BCC ai_a
ai_low:
    LDA #$84
    RTS
ai_a:
    LDA #$80
    RTS
ai_close:
    LDA CAM_LOCK
    CMP #1
    BNE ai_near
    LDA #$01                ; a boss: A held on the way
    BIT BEST_XH
    BPL ai_boss
    LDA #$02
ai_boss:
    JSR WALK
    CMP #$40
    BCS ai_jumps
    ORA #$80
ai_jumps:
    RTS
ai_near:
    LDA BEST_XH
    EOR DH                  ; DH bit 7: player 1 is left of him
    BPL ai_step
    LDA B_DX
    CMP #LEASH
    BCS ai_stop
ai_step:
    BIT BEST_XH
    BMI ai_left
    LDA P2BUF+4             ; right: not past the scroll line
    SEC
    SBC CAM_X
    CMP #$80
    BCS ai_stop
    BCC ai_right

; a step in direction A (1 right, 2 left), if the ground allows it
WALK:
    STA WDIR
    JSR standing
    BCS wa_stay             ; (a blow: a direction that is still held when it ends takes him over the edge)
    LDA P2BUF+4             ; getting anywhere?
    CMP LASTX
    STA LASTX
    BNE wa_moves
    INC STUCK
    LDA STUCK
    CMP #STUCK_MAX
    BCC wa_look
    LDA #0
    STA STUCK
    BEQ wa_jump
wa_moves:
    LDA #0
    STA STUCK
wa_look:
    LDA #AHEAD
    JSR PROBE
    TAX
    BEQ wa_go
    CPX #3
    BEQ wa_jump             ; a wall
    CPX #2
    BNE wa_hurts
    LDA P2BUF+2             ; a step down: if player 1 is lower
    CLC
    ADC #$10
    CMP PLR_Y
    BCC wa_go
wa_hurts:
    LDA #JUMP_IN            ; over it, if there is ground on the other side, with a margin
    JSR PROBE
    TAX
    BNE wa_stay
    LDA #JUMP
    JSR PROBE
    TAX
    BNE wa_stay
    SEC                     ; (and room on the screen)
    LDA PX
    SBC CAM_X
    CMP #EDGE
    BCC wa_stay
    CMP #FAREDGE
    BCS wa_stay
wa_jump:
    LDA AI_TICK
    AND #2
    BNE wa_stay
    LDA WDIR
    ORA #$40
    RTS
wa_go:
    LDA B_DX                ; far behind player 1: jump along, that is faster than walking
    CMP #RUN
    BCC wa_walk
    LDA DH
    ASL A                   ; (C: player 1 is on the left)
    LDA WDIR
    AND #1
    ADC #0
    LSR A
    BCC wa_walk             ; (the other way)
    LDA #JUMP_IN
    JSR PROBE
    TAX
    BNE wa_walk
    LDA #JUMP
    JSR PROBE
    TAX
    BEQ wa_jump
wa_walk:
    LDA WDIR
    RTS
wa_stay:
    LDA #0
    RTS

; the ground A pixels in direction WDIR: 0 good, 1 it hurts, 2 a lower floor, 3 a wall
PROBE:
    STA TMP8
    LDX #0
    LDA WDIR
    LSR A
    BCS pr_r
    LDA P2BUF+4
    SBC TMP8                ; (C = 0: one more, no matter)
    STA PX
    LDA P2BUF+5
    SBC #0
    STA PX+1
    JMP pr_1
pr_r:
    CLC
    LDA P2BUF+4
    ADC TMP8
    STA PX
    LDA P2BUF+5
    ADC #0
    STA PX+1
pr_1:
    LDY P2BUF+2
    DEY
    STY PLINE
    JSR KIND
    CMP #1
    BEQ pr_wall
    JSR bad
    BEQ pr_hurts
    CMP #4                  ; (a floor in this very cell, whatever is below it: the sewer's walkway)
    BEQ pr_good
    LDA #0
    STA PSTEP
pr_down:
    LDA PLINE
    CLC
    ADC #$10
    CMP #$D0
    BCS pr_hurts            ; (nothing down there)
    STA PLINE
    INC PSTEP
    JSR KIND
    TAX
    BEQ pr_down
    JSR bad
    BEQ pr_hurts
    LDA PLINE
    CMP #$C0
    BCC pr_safe
    JSR roadstage
    BNE pr_safe
    JSR exempt
    BNE pr_hurts
pr_safe:
    LDX PSTEP
    CPX #2
    BCC pr_good
    LDA #2
    RTS
pr_good:
    LDA #0
    RTS
pr_hurts:
    LDA #1
    RTS
pr_wall:
    LDA #3
    RTS

bad:                        ; Z = 1: kind A hurts
    CMP #5
    BEQ bd_x
    CMP #7
bd_x:
    RTS
KIND:                       ; the kind of floor at line PLINE, column PX
    LDA PLINE
    STA $0252
    LDA #0
    STA $0253
    LDA PX
    STA $0254
    LDA PX+1
    STA $0255
    JSR $F766
    LDA $0251
    RTS
roadstage:                  ; Z = 1: the truck or the train
    LDA STAGE
    CMP #1
    BEQ rs_x
    CMP #4
rs_x:
    RTS
exempt:                     ; Z = 1: the ground doesn't hurt here (a boss's arena)
    LDA $02C1
    CMP #$8D
    BEQ ex_x
    CMP #$CE
ex_x:
    RTS
standing:                   ; C = 0: he stands or walks (armed: $1D, $1E)
    LDA P2BUF+7
    AND #$7F
    CMP #2
    BCC st_x
    CMP #$1D
    BEQ st_y
    CMP #$1E
    BEQ st_y
    SEC
st_x:
    RTS
st_y:
    CLC
    RTS
call_me:                    ; P2_IN puts him beside player 1 as soon as that is possible
    LDA #0
    STA FAR_T
    LDA #$80
    STA TP_REQ
    RTS

abs16:                      ; A:DL signed 16 -> A = |value|, at most $FF
    CMP #0
    BMI ab_neg
    BNE ab_sat
    LDA DL
    RTS
ab_neg:
    CMP #$FF
    BNE ab_sat
    LDA DL
    BEQ ab_sat
    EOR #$FF
    CLC
    ADC #1
    RTS
ab_sat:
    LDA #$FF
    RTS
"""
CONST = dict(AHEAD=8, JUMP=46, JUMP_IN=41, EDGE=0x20, FAREDGE=0xE0, FAR_MAX=24, FOLLOW=0x40, RUN=0x30, HAZ_MAX=15, STUCK_MAX=6)


def build(assemble, ram):
    code, _ = assemble(SRC, 0x8000, dict(ram, **CONST), far=True)
    assert len(code) < 0x1FFF
    return code + b'\xFF' * (0x1FFF - len(code)) + bytes([BANK]), (len(code), 0x1FFF)
