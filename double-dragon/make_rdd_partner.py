"""Build the 'Partner' hack of Real Double Dragon: a CPU-driven Jimmy in 2 PLAYERS, and a mission select.

Usage: python make_rdd_partner.py "<Real Double Dragon (U) [v1.0].nes>" [output.nes]

The input is Corpse Grinder's Real Double Dragon v1.0 (an IPS on Double Dragon (USA), which
adds simultaneous 2-player co-op and moves the game to MMC3). This patch goes on top of it.

A 2 PLAYERS game starts with the CPU driving Jimmy (P2). Pad 2 Start hands Jimmy to a human and
back, at any time. With the CPU driving, pad 1 Select warps Jimmy to Billy (RDD's own use of
Select, the per-player control-mode toggle, is then off for pad 1). In any 2 PLAYERS game
(CPU or human) a player out of lives no longer ends the game: the other plays on, and at the
next mission the player who was out comes back with 2 lives. In 2 PLAYERS a death never sends
anyone back to the start of the area: the player loses a life and gets up on the partner's
last safe spot (or on their own when alone), or drops out with no lives left; only the last
life of the last player standing takes the original path (game over). Choosing mission n
starts both players with n hearts (level n - 1), so the moves of later missions are there. If Billy is out while the CPU
drives Jimmy, pad 1 drives Jimmy until then. The title menu gets "MISSION n" (Left/Right, 1-4).

ROM. MMC3 (mapper 4), 128 KiB PRG, 128 KiB CHR. RDD emulates the original MMC1 layout: the
16 KiB bank at $8000 is switched by $FD32 (A = 16 KiB bank, kept in $0104; R6 = 2A, R7 = 2A+1;
NMI off while switching), $C000-$FFFF is fixed. Gameplay runs with bank 6 mapped.

RAM (found here; Data Crystal has no RAM map for this game).
  $3D mission (0-3), $3E area in the mission (areas per mission: table $E712 = 2,1,4,4).
  $33 = $FF in a real game, 0 in the attract demo. $0527 = title menu choice (1 = 2 PLAYERS);
      kept for the whole game, so it is the 2-player flag here.
  $11/$12 lives of P1/P2 (2 at start, last life 0, $FF = out; a 1 PLAYER game sets $12 = $FF).
  $48 bit 5 = paused. $0502 bit 0: odd frames draw, even frames run the logic (30 Hz).
  Pads (read by $FB84): $F5/$F6 new presses P1/P2, $F7/$F8 held. A $80, B $40, Select $20,
      Start $10, Up $08, Down $04, Left $02, Right $01.
  Objects: 8 slots, stride 1 (X = 0 Billy, 1 Jimmy, 2-7 enemies and items). $4A,X: bit 7 active,
      bits 5-6 class (0 players, 1 enemies ($20), 2/3 others), low bits type. X position
      $5A,X (lo) / $62,X (hi), copied to $037E,X / $0386,X; depth $72,X (Up increases it,
      $40-$60 on the street); height $8A,X / $92,X; facing $CA,X (bit 7 = facing left).
      State $03A8,X: low nibble 0 = free (stand/walk), 4 knocked down, 5/6 hit, 7 getting up,
      8 lying, $C attacking/jumping; bit 7 = state initialised.
  Players: HP $03B4/$03B5 ($40 full), control mode $011F/$0120 (pad Select toggles it, $A71B
      in bank 6; 0 = mode A).
  Free RAM used here: $0150-$016F (stack page; the stack never went below $01E2, nothing else
      wrote $0125-$01E1 from title to Game Over).

GAME FLOW (fixed bank).
  $E16A title; $E201 menu init (lives 2/2, $0527 = 0); $E211 menu loop: $FB84, Select toggles
      $0527, cursor drawn straight to the PPU at $2A8A/$2ACA, $E259 JSR $EC46, held Start
      starts; $E292 1 PLAYER sets $12 = $FF; $E29D JSR $E731 (new game: $E734 zeroes $3D/$3E).
  $E3B2 (re)start the current area (shows "MISSION n" when $3E = 0); spawns players with
      lives >= 0 only (bank 6 $99E4), so a player who is out simply is not there. When Billy is
      out, bank 6 $A61E copies Jimmy's position into Billy's slot (the camera follows slot 0).
  $E4C0 main loop: $E4CA JSR $FB84 (even frames), then Start on either pad toggles pause.
  $E5B1 checks $47: bit 7 a player died -> $E616: DEC $11,X (X = $03A7); still >= 0 -> restart
      the area; < 0 -> $E64A: "GAME OVER" for that player, then $E672 DEC $30 (= 1 in both
      modes), so in RDD either player running out ends the game ($E679 -> title).
      Bit 6 area cleared -> $E6CD: INC $3E, at the end of a mission $E6E1 INC $3D, $3E = 0.

PATCHES (fixed bank; each checks the original bytes).
  $E20B 8D 27 05        -> JSR MENU_INIT   ($0527 = 0 and STAGE_SEL = 0 at each menu entry)
  $E211 20 84 FB        -> JSR MENU_PAD    (pad 1 Left/Right change STAGE_SEL 0-3, wrapping)
  $E259 20 46 EC        -> JSR MENU_DRAW   ("MISSION I".."MISSION IV" at $2B0C, row 24, then
        JMP $EC46). Title font: 'A' = $D0 .. 'Z' = $E9, space 0; the only digits are '1' $EB,
        '2' $EC, '8', '9' (for "1 PLAYER", "1988"), hence Roman numerals.
  $E734 A9 00 85 3D     -> JSR NEW_GAME / NOP (checkpoint $06AB = STAGE_SEL, $3D = 0 so the intro
        plays in mission 1, AI on, AI state cleared, A = 0 for the following STA $3E). Both
        players' level $010B/$010C (zeroed at $E28A; +1 per 1000 exp at $FA36, max 6; hearts
        shown = level + 1, more moves unlock with it, e.g. $AD72 needs level 4) = STAGE_SEL, so
        mission n starts with n hearts.
  $E4CA 20 84 FB        -> JSR GAMEPAD. In a real 2 PLAYERS game: pad 2 Start toggles AI_ON and
        is removed from $F6 (no pause from pad 2); then bank 3 PAD2P runs TRACK and, with AI_ON and not paused, pad 1 Select is
        removed from $F5 and sets WARP_REQ, and AI_MAIN (bank 3) writes Jimmy's pad: held $F8,
        new presses $F6. GAMEPAD maps bank 3 with $FD32 and restores $0104's bank after.
  $E672 C6 30 F0 03     -> JMP GO_CHECK / NOP. 2 PLAYERS: game over only when both $11 and
        $12 are negative, else restart the area without the player who is out. 1 PLAYER: the
        original DEC $30.
  bank 6 $B333 A9 80 05 47 85 47 8E A7 03 60 -> JMP PDOWN. $B307 ends a player's death
        (blinking done) by setting $47 bit 7 and $03A7 = X, and the main loop then restarts the
        area for both. PDOWN maps bank 0 and runs PDOWN_B ($BD40, free $FF space $BD3E-$BFFF):
        in 2 PLAYERS it decrements $11,X and writes the HUD lives digit ($0467 / $0487 = '0'
        $EA + lives, blank 0 when out). With lives left the player gets up on the partner's
        safe spot (partner in play) or their own (alone): X/depth/height from SAFE, HP $40,
        state 0, and $038E,X cleared (bit 1 = "HP ran out", set at $B291, is the death
        trigger; left set, the player dies again at the next knockdown). With none left the
        player drops out ($4A,X = 0, as if never spawned). Only a last-life death with no
        partner in play (and every 1 PLAYER death) takes the original flag: $E616, game over.
        SAFE ($0140 + 8 * player): position of the last logic frame the player was in state 0
        and set up (TRACK, bank 3, every 2 PLAYERS logic frame), so falls into pits get up on
        firm ground.
  $FE2D A9 00 8D 01 20  -> JSR IRQ_OFF / NOP x2. The HUD split IRQ ($FE28) turns rendering off
        ($2001 = 0) as soon as it starts, which lands 67-109 px into a scanline (varies with IRQ
        latency), so the last floor line was cut short at a jagged point. IRQ_OFF waits
        IRQ_WAIT * 5 cycles first so the write lands in horizontal blank: the play area ends on
        a straight line and the HUD is drawn one line lower, unchanged. Measured over 80 frames
        each in BizHawk: 11 still jagged at times, 12-13 always clean, 16 shows a stray line.
  $E88C (16 bytes)      -> camera midpoint as a 16-bit sum halved. RDD halves the low and high
        sums separately, so with the players either side of a $100 boundary the midpoint is
        $100 too small and the screen stops scrolling.
  $E6E1 E6 3D A9 00 85 3E -> JSR NEXT_MISSION / NOP x3: INC $3D, in 2 PLAYERS any player with
        negative lives gets 2, then $3E = 0.

AI (bank 3 $BD00-, free $FF space $BCF1-$BFFF; runs at 30 Hz from GAMEPAD).
  Billy out: pad 1's bytes are copied to pad 2's. Jimmy out or not spawned: no buttons.
  Jimmy's control mode is forced to A (A+B = jump). A pending warp (WARP_REQ, from Select, from
  being $80+ px from Billy for 1.5 s, or from 4 jumps that did not get unstuck) puts
  Jimmy on Billy's spot once Billy is in state 0.
  While Jimmy is busy (state != 0) only the held direction is kept. Otherwise: an enemy (class
  1, state initialised (bit 7; enemies waiting in a doorway are $03), not down: 4/7/8) within SEE px of Jimmy and LEASH px of Billy is the target (closest
  by |dx|/2 + |dy|): line up in depth (|dy| < 3), stand HIT_MIN-HIT_MAX px away, turn to face it,
  and alternate B and A, one press every 4 ticks. No target: walk to within FOLLOW_X px of
  Billy and FOLLOW_Y in depth; when Billy takes off (height $92:$8A positive and rising) within
  $60 px, jump towards him too (gaps and ledges). Holding a direction without moving for 8 ticks presses A+B
  (jump) to get over the obstacle.
"""
import os
import sys
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools', 'common'))
from asm6502 import assemble  # noqa: E402

ROM_SIZE = 262160
ROM_CRC = 0xC65D1A6E          # Real Double Dragon (U) [v1.0].nes (with iNES header)

FIXED_ORG, FIXED_END = 0xFE80, 0xFFFA
AI_BANK, AI_ORG, AI_END = 3, 0xBCF1, 0xC000
PD_BANK, PD_ORG, PD_END = 0, 0xBD40, 0xC000

RAM = dict(
    STAGE_SEL=0x0150, AI_ON=0x0151, AI_HELD=0x0152, WARP_REQ=0x0153, AI_LASTX=0x0154,
    AI_LASTY=0x0155, AI_STUCK=0x0156, AI_JUMPS=0x0157, AI_CD=0x0158, AI_FAR=0x0159,
    AI_ALT=0x015A, AI_TGT=0x015B, BEST=0x015C, OUT=0x015D, P1_LASTZ=0x015E, P1_RISE=0x015F,
    SAFE=0x0140, T_DX=0x0160, T_DXH=0x0161, T_DY=0x0162, T_ADX=0x0163, T_ADY=0x0164,
    SEE=0x70, LEASH=0xB0, HIT_MIN=0x0C, HIT_MAX=0x1C, FOLLOW_X=0x28, FOLLOW_Y=0x08,
    FAR_X=0x80, FAR_TICKS=45, STUCK_TICKS=8, MAX_JUMPS=4,
    FD32=0xFD32, IRQ_WAIT=13, FB84=0xFB84, EC46=0xEC46, E3B2=0xE3B2, E679=0xE679,
)

FIXED_SRC = """
MENU_INIT:  STA $0527           ; A = 0
            STA STAGE_SEL
            RTS

MENU_PAD:   JSR FB84
            LDA $F5
            AND #$01            ; Right
            BEQ mp_left
            INC STAGE_SEL
            LDA STAGE_SEL
            CMP #4
            BCC mp_left
            LDA #0
            STA STAGE_SEL
mp_left:    LDA $F5
            AND #$02            ; Left
            BEQ mp_rts
            DEC STAGE_SEL
            BPL mp_rts
            LDA #3
            STA STAGE_SEL
mp_rts:     RTS

MENU_DRAW:  LDA #$2B
            STA $2006
            LDA #$0C
            STA $2006
            LDX #0
md_loop:    LDA MTEXT,X
            STA $2007
            INX
            CPX #8
            BNE md_loop
            LDA STAGE_SEL       ; then the Roman numeral (this font has no '3' or '4')
            AND #$03
            STA $00
            ASL A
            ADC $00             ; *3
            TAX
            LDY #3
md_num:     LDA ROMAN,X
            STA $2007
            INX
            DEY
            BNE md_num
            JMP EC46
MTEXT:      .db $DC, $D8, $E2, $E2, $D8, $DE, $DD, $00   ; "MISSION "
ROMAN:      .db $D8, $00, $00, $D8, $D8, $00, $D8, $D8, $D8, $D8, $E5, $00   ; I II III IV

NEW_GAME:   LDA STAGE_SEL
            AND #$03
            STA $06AB           ; checkpoint copy of $3D, restored at the first area start
            STA $010B           ; level (hearts - 1) of both players = mission - 1
            STA $010C
            LDA #0
            STA $3D             ; the intro still plays in mission 1
            LDA #1
            STA AI_ON
            LDA #0
            STA WARP_REQ
            STA AI_HELD
            STA AI_STUCK
            STA AI_JUMPS
            STA AI_FAR
            STA AI_CD
            RTS                 ; A = 0 for STA $3E

GAMEPAD:    JSR FB84
            LDA $33
            BEQ gp_rts          ; attract demo
            LDA $0527
            BEQ gp_rts          ; 1 PLAYER
            LDA $F6
            AND #$10            ; pad 2 Start: CPU <-> human
            BEQ gp_sel
            EOR $F6
            STA $F6
            LDA AI_ON
            EOR #1
            STA AI_ON
            LDA #0
            STA AI_HELD
            STA WARP_REQ
gp_sel:     LDA $0104
            PHA
            LDA #AI_BANK
            JSR FD32
            JSR PAD2P
            PLA
            JMP FD32
gp_rts:     RTS

GO_CHECK:   LDA $0527
            BEQ go_orig
            LDA $11
            AND $12
            BMI go_over         ; both out
            JMP E3B2
go_orig:    DEC $30
            BEQ go_over
            JMP E3B2
go_over:    JMP E679

; a player's death blinks are over (bank 6 $B333, X = player): decide in bank 3, back in bank 6
PDOWN:      LDA $0104
            PHA
            LDA #PD_BANK
            JSR FD32
            JSR PDOWN_B
            PLA
            JMP FD32

; HUD split IRQ: wait for the scanline's horizontal blank before turning rendering off
IRQ_OFF:    LDX #IRQ_WAIT
io_loop:    DEX
            BNE io_loop
            LDA #0
            STA $2001
            RTS

NEXT_MISSION: INC $3D
            LDA $0527
            BEQ nm_done
            LDX #1
nm_loop:    LDA $11,X
            BPL nm_next
            LDA #2
            STA $11,X
nm_next:    DEX
            BPL nm_loop
nm_done:    LDA #0
            STA $3E
            RTS
"""

AI_SRC = """
; every logic frame of a real 2 PLAYERS game: note safe spots, then the CPU partner
PAD2P:      JSR TRACK
            LDA AI_ON
            BEQ p2_rts
            LDA $48
            AND #$20            ; paused
            BNE p2_rts
            LDA $F5
            AND #$20            ; pad 1 Select: warp
            BEQ AI_MAIN
            EOR $F5
            STA $F5
            LDA #1
            STA WARP_REQ
            JMP AI_MAIN
p2_rts:     RTS

; last spot where each player stood free (state 0, set up): where a dead player gets up
TRACK:      LDX #1
tr_loop:    LDA $4A,X
            BPL tr_next
            LDA $03A8,X
            BPL tr_next
            AND #$0F
            BNE tr_next
            TXA
            ASL A
            ASL A
            ASL A
            TAY
            LDA $5A,X
            STA SAFE,Y
            LDA $62,X
            STA SAFE+1,Y
            LDA $72,X
            STA SAFE+2,Y
            LDA $7A,X
            STA SAFE+3,Y
            LDA $8A,X
            STA SAFE+4,Y
            LDA $92,X
            STA SAFE+5,Y
tr_next:    DEX
            BPL tr_loop
            RTS

AI_MAIN:    LDA #0
            STA OUT
            LDA $11
            BPL a_p1in
            LDA $F5             ; Billy is out: pad 1 drives Jimmy
            STA $F6
            LDA $F7
            STA $F8
            STA AI_HELD
            RTS
a_p1in:     LDA $12
            BMI a_emit          ; Jimmy is out
            LDA $4B
            BPL a_emit          ; not spawned
            LDA #0
            STA $0120           ; control mode A
            LDA WARP_REQ
            BEQ a_nowarp
            JSR WARP
a_nowarp:   LDA $03A9
            AND #$0F
            BEQ a_free
            LDA AI_HELD         ; busy: keep the direction only
            AND #$0F
            STA OUT
            JMP a_emit
a_free:     LDA #0              ; Billy taking off? (height $92:$8A positive and rising)
            STA P1_RISE
            LDA $92
            BNE a_z
            LDA $8A
            SEC
            SBC P1_LASTZ
            BMI a_z
            CMP #2
            BCC a_z
            INC P1_RISE
a_z:        LDA $8A
            STA P1_LASTZ
            LDX #0              ; distance to Billy
            JSR DXDY
            LDA T_ADX
            CMP #FAR_X
            BCC a_near
            INC AI_FAR
            LDA AI_FAR
            CMP #FAR_TICKS
            BCC a_leash
            LDA #1
            STA WARP_REQ
a_near:     LDA #0
            STA AI_FAR
a_leash:    JSR FIND
            LDX AI_TGT
            BMI a_follow
            JSR FIGHT
            JMP a_stuck
a_follow:   JSR FOLLOW
a_stuck:    JSR STUCK
a_emit:     LDA OUT
            STA $F8
            LDA AI_HELD
            EOR #$FF
            AND OUT
            STA $F6
            LDA OUT
            STA AI_HELD
            RTS

; dx = slot X - Jimmy (T_DX lo, T_DXH hi, T_ADX = |dx| or $FF if >= $80), dy likewise
DXDY:       LDA $5A,X
            SEC
            SBC $5B
            STA T_DX
            LDA $62,X
            SBC $63
            STA T_DXH
            BPL dx_pos
            CMP #$FF
            BNE dx_far
            LDA T_DX
            BPL dx_far
            EOR #$FF
            CLC
            ADC #1
            STA T_ADX
            JMP dx_dy
dx_pos:     BNE dx_far
            LDA T_DX
            BMI dx_far
            STA T_ADX
            JMP dx_dy
dx_far:     LDA #$FF
            STA T_ADX
dx_dy:      LDA $72,X
            SEC
            SBC $73
            STA T_DY
            BPL dy_pos
            EOR #$FF
            CLC
            ADC #1
dy_pos:     STA T_ADY
            RTS

; closest enemy that is up, within SEE of Jimmy and LEASH of Billy -> AI_TGT ($FF none)
FIND:       LDA #$FF
            STA AI_TGT
            STA BEST
            LDX #2
f_loop:     LDA $4A,X
            AND #$E0
            CMP #$A0            ; active enemy
            BNE f_next
            LDA $03A8,X
            BPL f_next          ; not set up yet (e.g. waiting inside a doorway, state $03)
            AND #$0F
            CMP #4
            BEQ f_next
            CMP #7
            BEQ f_next
            CMP #8
            BEQ f_next
            LDA $5A,X           ; |enemy - Billy| < LEASH
            SEC
            SBC $5A
            TAY
            LDA $62,X
            SBC $62
            BEQ f_lpos
            CMP #$FF
            BNE f_next
            TYA
            CMP #$100-LEASH
            BCC f_next
            BCS f_lok
f_lpos:     TYA
            CMP #LEASH
            BCS f_next
f_lok:      JSR DXDY
            LDA T_ADX
            CMP #SEE
            BCS f_next
            LSR A
            CLC
            ADC T_ADY
            BCS f_next
            CMP BEST
            BCS f_next
            STA BEST
            STX AI_TGT
f_next:     INX
            CPX #8
            BNE f_loop
            RTS

FIGHT:      JSR DXDY
            LDA T_ADY
            CMP #3
            BCC fi_h
            JSR VERT
fi_h:       LDA T_ADX
            CMP #HIT_MAX
            BCC fi_inx
            JMP TOWARD          ; too far: walk up to it
fi_inx:     CMP #HIT_MIN
            BCS fi_range
            LDA T_ADY
            CMP #6
            BCS fi_rts
            JMP AWAY            ; too close: step back
fi_range:   LDA T_ADY
            CMP #3
            BCS fi_rts          ; still lining up
            LDA #0
            STA AI_JUMPS
            LDA T_DXH           ; facing it? (bit 7: enemy on the left / facing left)
            EOR $CB
            AND #$80
            BEQ fi_atk
            JMP TOWARD          ; turn round
fi_atk:     LDA AI_CD
            BEQ fi_hit
            DEC AI_CD
fi_rts:     RTS
fi_hit:     LDA #3
            STA AI_CD
            INC AI_ALT
            LDA AI_ALT
            AND #1
            TAY
            LDA ATKBTN,Y
            ORA OUT
            STA OUT
            RTS
ATKBTN:     .db $40, $80

FOLLOW:     LDX #0
            JSR DXDY
            LDA P1_RISE         ; Billy jumps (a gap, a ledge): jump after him
            BEQ fo_x
            LDA T_ADX
            CMP #$60
            BCS fo_x
            LDA T_ADY
            CMP #$0C
            BCS fo_x
            JSR TOWARD
            LDA OUT
            ORA #$C0
            STA OUT
            RTS
fo_x:       LDA T_ADX
            CMP #FOLLOW_X
            BCC fo_v
            JSR TOWARD
            JMP fo_v2
fo_v:       LDA #0
            STA AI_JUMPS
fo_v2:      LDA T_ADY
            CMP #FOLLOW_Y
            BCC fo_rts
            JMP VERT
fo_rts:     RTS

VERT:       LDA T_DY
            BMI v_down
            LDA #$08            ; Up raises depth
            BNE v_set
v_down:     LDA #$04
v_set:      ORA OUT
            STA OUT
            RTS

TOWARD:     LDA T_DXH
            BMI t_left
            LDA #$01
            BNE t_set
t_left:     LDA #$02
t_set:      ORA OUT
            STA OUT
            RTS

AWAY:       LDA T_DXH
            BMI aw_right
            LDA #$02
            BNE t_set
aw_right:   LDA #$01
            BNE t_set

; holding a direction but not moving: jump (A+B); too many jumps: warp
STUCK:      LDA OUT
            AND #$0F
            BEQ st_reset
            LDA $5B
            CMP AI_LASTX
            BNE st_reset
            LDA $73
            CMP AI_LASTY
            BNE st_reset
            INC AI_STUCK
            LDA AI_STUCK
            CMP #STUCK_TICKS
            BCC st_done
            LDA #0
            STA AI_STUCK
            LDA OUT
            ORA #$C0
            STA OUT
            INC AI_JUMPS
            LDA AI_JUMPS
            CMP #MAX_JUMPS
            BCC st_done
            LDA #1
            STA WARP_REQ
            LDA #0
            STA AI_JUMPS
            BEQ st_done
st_reset:   LDA #0
            STA AI_STUCK
st_done:    LDA $5B
            STA AI_LASTX
            LDA $73
            STA AI_LASTY
            RTS

; put Jimmy on Billy's spot (waits until Billy is free, state 0)
WARP:       LDA $03A8
            AND #$0F
            BNE w_rts
            LDA $5A
            STA $5B
            STA $037F
            LDA $62
            STA $63
            STA $0387
            LDA $72
            STA $73
            LDA $7A
            STA $7B
            LDA $8A
            STA $8B
            LDA $92
            STA $93
            LDA #0
            STA WARP_REQ
            STA AI_STUCK
            STA AI_JUMPS
            STA AI_FAR
w_rts:      RTS

"""

PD_SRC = """
; a player is done dying (X). In 2 PLAYERS with the partner up and alive: take a life and
; respawn on the partner, or drop out when none are left; no area restart. Else the original.
PDOWN_B:    LDA $0527
            BEQ pd_orig         ; 1 PLAYER: unchanged
            TXA
            EOR #1
            TAY
            STY T_DX            ; partner
            LDA $004A,Y
            BPL pd_alone
            LDA $0011,Y
            BPL pd_life         ; partner in play: never restart the area
pd_alone:   LDA $11,X
            BEQ pd_orig         ; last life and nobody else: original (game over)
            LDY #$FF
            STY T_DX            ; get up on our own safe spot
pd_life:    DEC $11,X
            LDA #0              ; HUD lives digit ($0467 / $0487): blank when out
            LDY $11,X
            BMI pd_hud
            TYA
            CLC
            ADC #$EA            ; '0'
pd_hud:     PHA
            TXA
            ASL A
            ASL A
            ASL A
            ASL A
            ASL A
            TAY
            PLA
            STA $0467,Y
            LDA $11,X
            BMI pd_gone
            LDY T_DX            ; partner's last safe spot, or ours when alone
            BPL pd_spot
            TXA
            TAY
pd_spot:    TYA
            ASL A
            ASL A
            ASL A
            TAY
            LDA SAFE,Y
            STA $5A,X
            LDA SAFE+1,Y
            STA $62,X
            LDA SAFE+2,Y
            STA $72,X
            LDA SAFE+3,Y
            STA $7A,X
            LDA SAFE+4,Y
            STA $8A,X
            LDA SAFE+5,Y
            STA $92,X
            LDA #$40
            STA $03B4,X
            LDA #0
            STA $03A8,X         ; state 0, set up afresh
            STA $038E,X         ; bit 1 = HP ran out ($B291), the death trigger
            STA $0396,X
            STA $B2,X
            STA $C2,X
            RTS
pd_gone:    LDA #0
            STA $4A,X
            RTS
pd_orig:    LDA #$80            ; original: flag the death ($E5B1 -> $E616 restarts the area)
            ORA $47
            STA $47
            STX $03A7
            RTS
"""

# (cpu address, original bytes, replacement: (JSR|JMP, label) or new bytes, NOP padding[, 16 KiB bank])
HOOKS = [
    (0xE20B, '8D 27 05', ('JSR', 'MENU_INIT'), 0),
    (0xE211, '20 84 FB', ('JSR', 'MENU_PAD'), 0),
    (0xE259, '20 46 EC', ('JSR', 'MENU_DRAW'), 0),
    (0xE734, 'A9 00 85 3D', ('JSR', 'NEW_GAME'), 1),
    (0xE4CA, '20 84 FB', ('JSR', 'GAMEPAD'), 0),
    (0xE672, 'C6 30 F0 03', ('JMP', 'GO_CHECK'), 1),
    (0xE6E1, 'E6 3D A9 00 85 3E', ('JSR', 'NEXT_MISSION'), 3),
    (0xFE2D, 'A9 00 8D 01 20', ('JSR', 'IRQ_OFF'), 2),
    (0xB333, 'A9 80 05 47 85 47 8E A7 03 60', ('JMP', 'PDOWN'), 7, 6),
    # camera midpoint: 16-bit add then halve (RDD halves the low and high sums separately)
    (0xE88C, 'A5 5A 18 65 5B 6A 85 15 A5 62 18 65 63 6A 85 16',
     'A5 5A 18 65 5B 85 15 A5 62 65 63 6A 85 16 66 15', 0),
]


def fixed_off(addr):
    return 16 + 0x1C000 + (addr - 0xC000)


def bank_off(bank, addr):
    return 16 + bank * 0x4000 + (addr - 0x8000)


def put(rom, off, data, end_off, what):
    if any(b != 0xFF for b in rom[off:off + len(data)]) or off + len(data) > end_off:
        sys.exit(f'{what}: {len(data)} bytes do not fit in the free space')
    rom[off:off + len(data)] = data


def apply(rom):
    syms = dict(RAM)
    ai, ai_labels = assemble(AI_SRC, AI_ORG, syms)
    syms.update(ai_labels)
    pd, pd_labels = assemble(PD_SRC, PD_ORG, syms)
    syms.update(pd_labels)
    syms['AI_BANK'], syms['PD_BANK'] = AI_BANK, PD_BANK
    fixed, fixed_labels = assemble(FIXED_SRC, FIXED_ORG, syms)
    syms.update(fixed_labels)
    put(rom, bank_off(AI_BANK, AI_ORG), ai, bank_off(AI_BANK, AI_END), 'AI code')
    put(rom, bank_off(PD_BANK, PD_ORG), pd, bank_off(PD_BANK, PD_END), 'death code')
    put(rom, fixed_off(FIXED_ORG), fixed, fixed_off(FIXED_END), 'fixed-bank code')
    for addr, orig, repl, pad, *bank in HOOKS:
        o = bank_off(bank[0], addr) if bank else fixed_off(addr)
        want = bytes.fromhex(orig)
        if rom[o:o + len(want)] != want:
            sys.exit(f'${addr:04X}: expected {orig}, found {rom[o:o + len(want)].hex(" ").upper()}'
                     ' (not Real Double Dragon v1.0?)')
        if isinstance(repl, tuple):
            op, label = repl
            t = syms[label]
            new = bytes([0x20 if op == 'JSR' else 0x4C, t & 0xFF, t >> 8]) + b'\xEA' * pad
        else:
            new = bytes.fromhex(repl)
        assert len(new) == len(want)
        rom[o:o + len(new)] = new
    return syms, (len(fixed), len(ai))


def main():
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(
        os.path.dirname(src) or '.', 'Real Double Dragon (Partner).nes')
    rom = bytearray(open(src, 'rb').read())
    if len(rom) != ROM_SIZE or zlib.crc32(rom) != ROM_CRC:
        sys.exit(f'Expected Real Double Dragon (U) [v1.0].nes: {ROM_SIZE} bytes, CRC32 {ROM_CRC:08X}.')
    syms, (nfixed, nai) = apply(rom)
    open(dst, 'wb').write(rom)
    print(f'{dst}: {nfixed} bytes at ${FIXED_ORG:04X}, {nai} bytes in bank {AI_BANK} at ${AI_ORG:04X}')
    if os.environ.get('DD_SYMS'):
        for k, v in sorted(syms.items(), key=lambda kv: kv[1]):
            if v >= 0x8000:
                print(f'  {k} ${v:04X}')


if __name__ == '__main__':
    main()
