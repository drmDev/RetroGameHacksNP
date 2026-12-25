"""Build the 'Partner' hack of Real Double Dragon: a CPU-driven Jimmy in 2 PLAYERS, and a mission select.

Usage: python make_rdd_partner.py "<Double Dragon (USA).nes>" [output.nes]

The input is the original Double Dragon (USA) (CRC32 62AFE166). The build first applies Corpse
Grinder's Real Double Dragon v1.0 IPS (`Real Double Dragon (U) [v1.0].ips`, next to this script;
it adds simultaneous 2-player co-op and moves the game to MMC3), checks the result is RDD v1.0
(CRC32 C65D1A6E), then patches that. A Real Double Dragon v1.0 ROM is also accepted as input.
The released .ips goes from Double Dragon (USA) to the result, so it holds RDD too.

A 2 PLAYERS game starts with the CPU driving Jimmy (P2). Pad 2 Start hands Jimmy to a human and
back, at any time. With the CPU driving, pad 1 Select warps Jimmy to Billy, or brings him back
with 3 lives when he is out (RDD's own use of Select, the per-player control-mode toggle, is
then off for pad 1). A fall of the CPU's Jimmy (pit, water, conveyor: he dies with HP left)
costs no life: he stays hidden until Billy stands free, then gets up next to him. In any 2 PLAYERS game
(CPU or human) a player out of lives no longer ends the game: the other plays on, and at the
next mission the player who was out comes back with 2 lives. In 2 PLAYERS a death never sends
anyone back to the start of the area: the player loses a life and gets up on the partner's
last safe spot (or on their own when alone), or drops out with no lives left; only the last
life of the last player standing takes the original path (game over). Choosing mission n
starts both players with n hearts (level n - 1; mission 4: 5 hearts), so the moves of later missions are there. If Billy is out while the CPU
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
  Free RAM used here: $0140-$017D (stack page; the stack never went below $01E2, nothing else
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
  $C282 4C 32 FD        -> JMP CRED_X     (end of the screen loader $C240: A = screen, pointer
        table bank 2 $8000 via $C20D; stream = 00 hi lo inc-flag, then count/len/bytes groups,
        00 00 ends). After screen 0 (the title with the credits) it also runs CRED_TXT (bank 2):
        "AI BY NP" at $2A6E (row 19 cols 14-21, above TRADEWEST) and attribute bytes
        $2BE3-$2BE5 = $5A $5A $9A (bottom quadrants palette 1, white, except the kanji tiles at row 18
        cols 22-23; top stays palette 2 for the kanji).
        The menu clears rows 19+ ($E19D), so the text shows only on the credits title.
  $E734 A9 00 85 3D     -> JSR NEW_GAME / NOP (checkpoint $06AB = STAGE_SEL, $3D = 0 so the intro
        plays in mission 1, AI on, AI state cleared, A = 0 for the following STA $3E). Both
        players' level $010B/$010C (zeroed at $E28A; +1 per 1000 exp at $FA36, max 6; hearts
        shown = level + 1, more moves unlock with it, e.g. $AD72 needs level 4) = STAGE_SEL (+1 for
        mission 4), so missions 1-3 start with 1-3 hearts and mission 4 with 5.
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
        SAFE ($0140 + 8 * player): position and floor ($0368/$0370) of the last logic frame the
        player was in state 0 and set up (TRACK, bank 2, every 2 PLAYERS logic frame), so falls
        into pits get up on firm ground. Falls are deaths with HP left (state $0E/$8E, "off the
        ground"; HP 0 means beaten): one by the CPU's Jimmy (Billy in play) costs no life, he is
        hidden ($4B = 0) and WARP_REQ = 2 puts him on Billy once Billy stands free.
  $FE2D A9 00 8D 01 20  -> JSR IRQ_OFF / NOP x2. The HUD split IRQ ($FE28) turns rendering off
        ($2001 = 0) as soon as it starts, which lands 67-109 px into a scanline (varies with IRQ
        latency), so the last floor line was cut short at a jagged point. IRQ_OFF waits
        IRQ_WAIT * 5 cycles first so the write lands in horizontal blank: the play area ends on
        a straight line and the HUD is drawn one line lower, unchanged. Measured over 80 frames
        each in BizHawk: 11 still jagged at times, 12-13 always clean, 16 shows a stray line.
  $E88C (16 bytes)      -> camera midpoint as a 16-bit sum halved. RDD halves the low and high
        sums separately, so with the players either side of a $100 boundary the midpoint is
        $100 too small and the screen stops scrolling.
  $E886 A5 11 05 12     -> JSR CAM_PICK / NOP (then the original BMI $E8AC). The camera follows
        the midpoint of the players, or one player when either is out ($E8AC: Billy, else
        Jimmy). While the CPU drives Jimmy (2 PLAYERS, AI_ON) it follows Billy alone as in
        1 PLAYER when both are on the same floor or Jimmy is hidden: no lag from a trailing
        Jimmy (e.g. mission 2's floors, which only scroll up once the camera reaches their
        right end). $E900 A5 11 05 12 -> JSR CAM_PICK / NOP too: the vertical scroll (floors
        that scroll down/up, e.g. mission 3's cave ledges) averages both players' heights
        ($0117/$0118) unless one is out ($E949: one player), so a Jimmy left behind held the
        screen; it now follows Billy the same way. On different floors (Billy on a ladder or mission 3's moving platforms,
        Jimmy waiting) it keeps the midpoint, else the screen's edge pushes Jimmy off his ledge.
  $E6E1 E6 3D A9 00 85 3E -> JSR NEXT_MISSION / NOP x3: INC $3D, in 2 PLAYERS any player with
        negative lives gets 2, then $3E = 0.

TERRAIN (bank 5, found here). Floors: $0368,X = 0 ground, 1 upper floor, 2 on a ladder
  (state $02; $0370,X = ladder id | $80 while climbing). A ladder is taken by holding Up at the
  deepest point of the floor next to it (mission 2: x $14C, depth $60) and climbing with Up
  (height +0.5 px/frame up to $3E, then floor 1); Down takes it back. $AFD3 looks up the
  walkable depth band for x in a per-area list (pointers $B0C7 + mission * 4, + area * 4;
  12-byte records: x end, top edge base/slope/kind, bottom edge base/slope/kind, flags), kind
  1 = a drop: stepping out of the band there sets state $0E (falling, bank 5 $A5E7) and the
  player dies with his HP left. Caves and later areas use other hazards too.

GAME LOGIC OF THE CPU PARTNER (30 Hz from GAMEPAD).
  PRE (bank 2 $BD90-, free $BD83-$BFFF): TRACK, LADTRK (when Billy gets on a ladder: x, depth,
  his floor before it and his held Up/Down), pending warps/revives (WARP, whoever drives
  Jimmy), pad 1 Select (CPU driving: WARP_REQ 1 = warp, 2 = Jimmy is not on screen: revive with
  3 lives if out), then FIND: the closest enemy (class 1, set up (bit 7; enemies waiting in a
  doorway are $03), not down: 4/7/8, on Jimmy's floor) within SEE px of Jimmy and LEASH px of
  Billy, and on screen at least EDGE px from its sides (camera left $DB/$DC: enemies walk in
  from the sides, and fighting them there kept them out) (closest by |dx|/2 + |dy|) -> AI_TGT.
  AI_MAIN (bank 3 $BCF1-, free $FF space $BCF1-$BFFF): Billy out: pad 1's bytes are copied to
  pad 2's. Jimmy out or hidden: no buttons. Jimmy's control mode is forced to A (A+B = jump).
  A warp request also comes from being $80+ px from Billy for 1.5 s, from 4 jumps that did not
  get unstuck, or from 5 s on another floor than Billy; it waits until Billy is in state 0.
  While Jimmy is busy (state != 0) only the held direction is kept (so a climb goes on).
  Billy jumped a gap (JS_D) and Jimmy is within EDGE_P px of the screen's trailing side: warp
  request (a screen change scroll pushes him into the gap). Billy jumping or landing and no
  target: Jimmy stands still (JUMP_POST takes the gap once Billy has landed).
  Other floor than Billy (LADDER): walk to where Billy got on the ladder (within 2 px, same
  depth) and hold his direction there. Target (FIGHT): line up in depth (|dy| < 3); the enemy
  attacking (state $C) and closer than DODGE_X: step away; HIT_MAX-JK_MAX px away, lined up and
  facing it and Jimmy has 3 hearts ($010C >= 2; no jump kick before): jump kick (A+B towards
  it, on 1 chance tick in JK_MASK+1 (JK_T counts them), then JK_CD ticks without one); HIT_MIN-HIT_MAX: face it
  and alternate B and A every ATK_CD + 1 ticks. No target: walk to within FOLLOW_X px of Billy and FOLLOW_Y in
  depth (no copying Billy's jumps from wherever Jimmy stands: that jumped into the water short
  of mission 3's bridge; JUMP_POST below copies them from Billy's spot). Holding a direction without moving for 8 ticks presses A+B (jump)
  to get over the obstacle, except within JK_MAX px of the target (enemies block him). Before
  Jimmy's 3rd heart ($010C < 2) a_emit drops every A+B: no jumps at all (stuck counts still
  end in a warp). Jimmy holding an enemy in a headlock (state $B) or sitting on one (state $3) presses B and A in turn (the
  game waits for the holder, so doing nothing there soft-locks it).
  MP_POST (bank 5 $BED0, after JUMP_POST; MP_FLAG $017D): Billy rode a moving platform Jimmy is
  not on, then reached a solid floor: Jimmy stands still and is warped to him.
  JUMP_POST (bank 1 $BE52, after AI_MAIN; RAM $0170-$017A): copies Billy's gap jumps. A jump
  of Billy's (only states $C/7 between two free logic frames) that lands on another terrain
  record ($0370: mission 3's broken bridge 3 -> 5, the cave's lava ledges 2 -> 3 -> 4) and
  JS_MIN-JS_MAX px sideways marks his take-off spot. While Billy is past it and Jimmy, on his floor, is within
  JS_MAX px behind it (or up to JS_MIN - 1 px past it, on the edge), Jimmy walks onto the spot
  (same depth) and jumps the same way. Jump spots are the only jumps allowed before 3 hearts.
  Moving platforms (mission 3): a player riding one has floor $0368 = 3 and $0370 = the
  platform. Jimmy then stays where he is (LADDER does nothing), the camera keeps the midpoint
  (CAM_PICK), and warps and revives wait until Billy stands on a floor other than 3 (WARP), so
  Jimmy is brought over once Billy reaches solid ground. The fight constants were picked with a bench (Billy invincible and
  passive, Jimmy's HP lost and damage dealt over 5 states x 8000 frames): v1.0 lost 425 HP and
  dealt 211; with dodging (DODGE_X $30), jump kicks and attacks every 2 ticks it lost 238 and
  dealt 260. Keeping away from enemies when low on health, a wider dodge ($3C) or more jump
  kicks all did worse.

Notes:
Testing: bench.lua runs vary by 30% with any code change (timing shifts the RNG), so compare several states.
$017E-$01E1 is still free.
"""
import os
import sys
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools', 'common'))
from asm6502 import assemble  # noqa: E402
import ips  # noqa: E402

ROM_SIZE = 262160
ROM_CRC = 0xC65D1A6E          # Real Double Dragon (U) [v1.0].nes (with iNES header)
DD_CRC = 0x62AFE166           # Double Dragon (USA).nes (with iNES header)
RDD_IPS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'Real Double Dragon (U) [v1.0].ips')

FIXED_ORG, FIXED_END = 0xFE80, 0xFFFA
AI_BANK, AI_ORG, AI_END = 3, 0xBCF1, 0xC000
PRE_BANK, PRE_ORG, PRE_END = 2, 0xBD90, 0xC000
CRED_PAL = 1   # BG palette of the "AI BY NP" title credit
JUMP_BANK, JUMP_ORG, JUMP_END = 1, 0xBE52, 0xC000
PD_BANK, PD_ORG, PD_END = 0, 0xBD40, 0xC000
MP_BANK, MP_ORG, MP_END = 5, 0xBED0, 0xC000   # bank 5 $BEC4-$BFFF is unused

RAM = dict(
    STAGE_SEL=0x0150, AI_ON=0x0151, AI_HELD=0x0152, WARP_REQ=0x0153, AI_LASTX=0x0154,
    AI_LASTY=0x0155, AI_STUCK=0x0156, AI_JUMPS=0x0157, AI_CD=0x0158, AI_FAR=0x0159,
    AI_ALT=0x015A, AI_TGT=0x015B, BEST=0x015C, OUT=0x015D,
    SAFE=0x0140, T_DX=0x0160, T_DXH=0x0161, T_DY=0x0162, T_ADX=0x0163, T_ADY=0x0164,
    LAD_X=0x0165, LAD_XH=0x0166, LAD_Y=0x0167, LAD_DIR=0x0168, LAD_FROM=0x0169, LAD_ON=0x016A,
    B_LAYER=0x016B, LAD_T=0x016C,
    LAD_TICKS=150,
    CX=0x0170, CXH=0x0171, CY=0x0172, CREC=0x0173, B_BAD=0x0174, JS_X=0x0175, JS_XH=0x0176,
    JS_Y=0x0177, JS_D=0x0178, JS_LX=0x0179, T0=0x017A, T1=0x017B, JK_T=0x017C, MP_FLAG=0x017D, JS_MIN=0x10, JS_NMIN=0xF1, JS_MAX=0x60, JS_NMAX=0xA0, JS_MAX1=0x61,
    SEE=0x70, LEASH=0xB0, EDGE=0x28, EDGE_P=0x18, HIT_MIN=0x0C, HIT_MAX=0x1C, FOLLOW_X=0x28, FOLLOW_Y=0x08,
    FAR_X=0x80, FAR_TICKS=45, STUCK_TICKS=8, MAX_JUMPS=4,
    DODGE_X=0x30, JK_MAX=0x2C, JK_CD=12, JK_MASK=0x0F, ATK_CD=1,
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
            CMP #3              ; level (hearts - 1) of both players = mission - 1, but mission 4
            ADC #0              ; gets level 4 (5 hearts): +1 when A >= 3
            STA $010B
            STA $010C
            LDA #1
            STA AI_ON
            LDA #0
            STA $3D             ; the intro still plays in mission 1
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
            LDA #PRE_BANK
            JSR FD32
            JSR PRE             ; A = 1: the CPU drives Jimmy this tick
            BEQ gp_back
            LDA #AI_BANK
            JSR FD32
            JSR AI_MAIN
            LDA #JUMP_BANK
            JSR FD32
            JSR JUMP_POST
            LDA #MP_BANK
            JSR FD32
            JSR MP_POST
gp_back:    PLA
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

; camera: N set = follow one player ($E8AC: Billy, or Jimmy if Billy is out). While the CPU
; drives Jimmy in a 2 PLAYERS game, always; else the original test (either player out).
CAM_PICK:   LDA $33
            BEQ cp_orig         ; attract demo
            LDA $0527
            BEQ cp_orig         ; 1 PLAYER
            LDA AI_ON
            BEQ cp_orig
            LDA $4B
            BPL cp_billy        ; Jimmy hidden (after a fall): Billy
            LDA $0368           ; on different floors (Billy on a ladder or a moving
            CMP $0369           ; platform, Jimmy waiting): both, so the screen's edge
            BNE cp_orig         ; does not push Jimmy off his ledge
cp_billy:   LDA #$FF
            RTS
cp_orig:    LDA $11
            ORA $12
            RTS

; HUD split IRQ: wait for the scanline's horizontal blank before turning rendering off
IRQ_OFF:    LDX #IRQ_WAIT
io_loop:    DEX
            BNE io_loop
            LDA #0
            STA $2001
            RTS

; end of the screen loader $C240 (A = 6, bank 2 still mapped): after the title screen (screen 0)
; run the CRED_TXT stream too, once ($22 then points into it)
CRED_X:     LDX $16
            BNE cx_out
            LDX $22
            CPX #>CRED_TXT
            BEQ cx_out
            LDX #<CRED_TXT
            STX $21
            LDX #>CRED_TXT
            STX $22
            JMP $C265
cx_out:     JMP $FD32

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
            BMI a_none          ; Jimmy is out
            LDA $4B
            BMI a_in
a_none:     JMP a_emit          ; out or not spawned: no buttons
a_in:       LDX JS_D            ; Billy jumped a gap and Jimmy is within EDGE_P px of the
            BEQ a_in2           ; screen's trailing side: a scroll (mission 4's screen change
            LDA $5B             ; after the first gap freezes him) is pushing him into it, so
            SEC                 ; warp him to Billy
            SBC $DB
            TAY
            LDA $63
            SBC $DC
            BNE a_in2
            TYA
            DEX
            BNE a_epl
            CMP #EDGE_P
            BCS a_in2
            BCC a_ewarp
a_epl:      CMP #$100-EDGE_P
            BCC a_in2
a_ewarp:    LDA #1
            STA WARP_REQ
a_in2:
            LDA #0
            STA $0120           ; control mode A
            LDA $03A9
            AND #$0F
            BEQ a_free
            CMP #$0B            ; holding an enemy (headlock, $B) or sitting on one ($3):
            BEQ a_hold          ; punch / knee / throw, or the game waits for him
            CMP #$03
            BNE a_busy
a_hold:     INC AI_ALT
            LDA AI_ALT
            AND #1
            TAY
            LDA ATKBTN,Y
            STA OUT
            JMP a_emit
a_busy:     LDA AI_HELD         ; busy: keep the direction only
            AND #$0F
            STA OUT
            JMP a_emit
a_free:     LDA $0369           ; on another floor than Billy (ladders): go his way
            CMP $0368
            BEQ a_samefl
            JSR LADDER
            JMP a_emit
a_samefl:   LDA #0
            STA LAD_T
            LDA AI_CD
            BEQ a_cd0
            DEC AI_CD
a_cd0:      LDX #0              ; distance to Billy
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
a_leash:    LDX AI_TGT          ; FIND ran in PRE (bank 2)
            BMI a_follow
            JSR FIGHT
            LDA T_ADX           ; next to the enemy, bodies block: no stuck jumps
            CMP #JK_MAX
            BCS a_stuck
            LDA #0
            STA AI_STUCK
            BEQ a_emit
a_follow:   LDA $03A8           ; Billy jumping ($C) or landing (7): wait where he is (he may
            AND #$0F            ; be jumping a gap; following him walked off mission 4's ledge,
            CMP #$0C            ; JUMP_POST jumps it once Billy has landed)
            BEQ a_emit
            CMP #$07
            BEQ a_emit
            JSR FOLLOW
a_stuck:    JSR STUCK
a_emit:     LDA $010C           ; no jumping at all before the 3rd heart (level 2)
            CMP #2
            BCS a_out
            LDA OUT
            AND #$C0
            CMP #$C0
            BNE a_out
            LDA OUT
            AND #$3F
            STA OUT
a_out:      LDA OUT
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

FIGHT:      JSR DXDY
            LDA T_ADY
            CMP #3
            BCC fi_h
            JSR VERT
fi_h:       LDA $03A8,X         ; the enemy is attacking: keep out of its reach
            AND #$0F
            CMP #$0C
            BNE fi_dist
            LDA T_ADX
            CMP #DODGE_X
            BCS fi_rts
            JMP AWAY
fi_dist:    LDA T_ADX
            CMP #HIT_MAX
            BCC fi_inx
            CMP #JK_MAX         ; a bit further, lined up and facing it: jump kick
            BCS fi_walk
            LDA T_ADY
            CMP #3
            BCS fi_walk
            LDA T_DXH
            EOR $CB
            AND #$80
            BNE fi_walk
            LDA AI_CD
            BNE fi_walk
            INC JK_T            ; only on 1 tick in JK_MASK+1 of these chances (it was too
            LDA JK_T            ; frequent: walking in through the band gives ~8 of them)
            AND #JK_MASK
            BNE fi_walk
            LDA $010C           ; the jump kick comes with the 3rd heart (level 2)
            CMP #2
            BCC fi_walk
            LDA #JK_CD
            STA AI_CD
            JSR TOWARD
            LDA OUT
            ORA #$C0
            STA OUT
            RTS
fi_walk:    JMP TOWARD          ; too far: walk up to it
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
fi_rts:     RTS
fi_hit:     LDA #ATK_CD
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
            LDA T_ADX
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

;   Billy is on another floor (or on a ladder): walk to where he got on the ladder and
; press his direction there; climbing (state 2) keeps it held. Warp if it takes too long.
LADDER:     INC LAD_T
            LDA LAD_T
            CMP #LAD_TICKS
            BCC la_go
            LDA #1
            STA WARP_REQ
            LDA #0
            STA LAD_T
            RTS
la_go:      LDA $0368           ; Billy on a moving platform (floor 3): stay put until
            CMP #3              ; he stands on solid ground, then the warp brings Jimmy
            BEQ la_rts
            LDA LAD_ON
            BEQ la_rts          ; no ladder seen: wait for the warp
            LDA $0369
            CMP LAD_FROM
            BNE la_rts
            LDA LAD_X           ; dx = ladder - Jimmy
            SEC
            SBC $5B
            STA T_DX
            LDA LAD_XH
            SBC $63
            STA T_DXH
            BPL la_pos
            LDA T_DX
            EOR #$FF
            CLC
            ADC #1
            JMP la_ax
la_pos:     LDA T_DX
la_ax:      CMP #3
            BCC la_y
            JSR TOWARD
la_y:       LDA LAD_Y
            SEC
            SBC $73
            STA T_DY
            BEQ la_iny
            JSR VERT
            RTS
la_iny:     LDA OUT
            AND #$03
            BNE la_rts
            LDA LAD_DIR         ; on the spot: climb
            STA OUT
la_rts:     RTS
"""

PRE_SRC = """
; every logic frame of a real 2 PLAYERS game, before the CPU partner: safe spots, Billy's
; ladders, Select (warp / revive) and pending warps. Returns A = 1 when the CPU drives Jimmy.
PRE:        JSR TRACK
            JSR LADTRK
            LDA $48
            AND #$20            ; paused
            BNE pr_no
            LDA WARP_REQ
            BEQ pr_ai
            JSR WARP
pr_ai:      LDA AI_ON
            BEQ pr_no
            LDA $F5
            AND #$20            ; pad 1 Select: warp Jimmy, or bring him back when he is out
            BEQ pr_req
            EOR $F5
            STA $F5
            LDA #1
            LDX $4B
            BMI pr_set
            LDA #2
pr_set:     STA WARP_REQ
pr_req:     JSR FIND
            LDA #1
            RTS
pr_no:      LDA #0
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
            LDA $0368,X         ; same floor as Jimmy (not on a ladder)
            CMP $0369
            BNE f_next
            LDA $5A,X           ; on screen, EDGE px or more from its sides (camera left = $DB/$DC):
            SEC                 ; enemies walk in from there, fighting them at the edge holds them back
            SBC $DB
            TAY
            LDA $62,X
            SBC $DC
            BNE f_next
            TYA
            CMP #EDGE
            BCC f_next
            CMP #$100-EDGE
            BCS f_next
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
f_lok:      JSR DXDY2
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

; dx = slot X - Jimmy (T_DX lo, T_DXH hi, T_ADX = |dx| or $FF if >= $80), dy likewise
DXDY2:       LDA $5A,X
            SEC
            SBC $5B
            STA T_DX
            LDA $62,X
            SBC $63
            STA T_DXH
            BPL dx_pos2
            CMP #$FF
            BNE dx_far2
            LDA T_DX
            BPL dx_far2
            EOR #$FF
            CLC
            ADC #1
            STA T_ADX
            JMP dx_dy2
dx_pos2:     BNE dx_far2
            LDA T_DX
            BMI dx_far2
            STA T_ADX
            JMP dx_dy2
dx_far2:     LDA #$FF
            STA T_ADX
dx_dy2:      LDA $72,X
            SEC
            SBC $73
            STA T_DY
            BPL dy_pos2
            EOR #$FF
            CLC
            ADC #1
dy_pos2:     STA T_ADY
            RTS

; slot X onto the safe spot at SAFE+Y
PD_PUT:     LDA SAFE,Y
            STA $5A,X
            STA $037E,X
            LDA SAFE+1,Y
            STA $62,X
            STA $0386,X
            LDA SAFE+2,Y
            STA $72,X
            LDA SAFE+3,Y
            STA $7A,X
            LDA SAFE+4,Y
            STA $8A,X
            LDA SAFE+5,Y
            STA $92,X
            LDA SAFE+6,Y
            STA $0368,X
            LDA SAFE+7,Y
            STA $0370,X
            RTS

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
            LDA $0368,X
            STA SAFE+6,Y
            LDA $0370,X
            STA SAFE+7,Y
tr_next:    DEX
            BPL tr_loop
            RTS

; Billy gets on a ladder ($0368 becomes 2): note where, from which floor, and his direction
LADTRK:     LDA $4A
            BPL lt_rts
            LDA $0368
            CMP #2
            BNE lt_keep
            LDA B_LAYER
            CMP #2
            BEQ lt_keep
            STA LAD_FROM
            LDA $5A
            STA LAD_X
            LDA $62
            STA LAD_XH
            LDA $72
            STA LAD_Y
            LDA $F7
            AND #$0C            ; Up / Down
            BNE lt_dir
            LDA #$08
lt_dir:     STA LAD_DIR
            LDA #1
            STA LAD_ON
lt_keep:    LDA $0368
            STA B_LAYER
lt_rts:     RTS

; WARP_REQ 1: put Jimmy on Billy's spot; 2: Jimmy is not on screen (out of lives, or hidden
; after a fall): bring him back there, with 3 lives if he was out. Waits until Billy stands free
; (state 0). With Billy out, a hidden Jimmy gets up on his own last safe spot instead.
WARP:       LDA $11
            BPL w_b
            LDA $4B
            BMI w_jdrop
            LDA $12
            BPL w_own
w_jdrop:    JMP w_drop
w_own:      JSR W_INIT          ; Billy is out, Jimmy hidden: his own safe spot
            LDY #8
            LDX #1
            JSR PD_PUT
            JMP w_drop
w_b:        LDA $4A
            BPL w_rts0
            LDA $03A8
            AND #$0F
            BNE w_rts0
            LDA $0368           ; floor 3 = a moving platform: wait for solid ground
            CMP #3
            BNE w_solid
w_rts0:     RTS
w_solid:    LDA $4B
            BMI w_put
            LDA WARP_REQ
            CMP #2
            BNE w_jdrop
            JSR W_INIT
            JMP w_put
W_INIT:     LDA $12
            BPL wi_lives
            LDA #2              ; was out: 3 lives
            STA $12
            LDA #$EC            ; HUD '2'
            STA $0487
wi_lives:   LDA #$80            ; set up afresh, full health
            STA $4B
            LDA #$40
            STA $03B5
            LDA #0
            STA $9B
            STA $03A9
            STA $038F
            STA $0397
            STA $B3
            STA $C3
            LDA $CA
            STA $CB
            RTS
w_put:      LDA $5A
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
            LDA $0368
            STA $0369
            LDA $0370
            STA $0371
w_drop:     LDA #0
            STA WARP_REQ
            STA AI_STUCK
            STA AI_JUMPS
            STA AI_FAR
            STA LAD_T
w_rts:      RTS

; extra nametable stream for the title screen (format of the loader $C240): "AI BY NP" at row 19
; cols 14-21 ($2A6E, lined up with TRADEWEST; green tiles from CRED_TILES), and attribute bytes $2BE3-$2BE5
; (bottom quadrants CRED_PAL, except $2BE5's right one: kanji tiles at row 18 cols 22-23) = palette 2 above (kanji), palette CRED_PAL below
CRED_TXT:   .db $00, $2A, $6E, $00, $01, $08, $7C, $9C, $00, $CD, $E0, $00, $E7, $E9
            .db $00, $2B, $E3, $00, $01, $03, CRED_ATTR, CRED_ATTR, CRED_ATTR2, $00, $00
"""

MP_SRC = """
; After JUMP_POST, CPU driving Jimmy. Billy rode a moving platform (floor 3) that Jimmy is not on:
; note it; once Billy is off it on a solid floor, warp Jimmy to him (the warp waits for Billy to
; stand free). Jimmy never tries the lifts (mission 4's are timing jumps; on the same floor as
; Billy's landing ledge he used to follow him by walking into the gap).
MP_POST:    LDA $0368
            CMP #3
            BNE mp_solid
            LDA $0369
            CMP #3
            BEQ mp_rts
            LDA #1
            STA MP_FLAG
            RTS
mp_solid:   LDA MP_FLAG         ; 1: Billy just left the platform: request the warp (MP_FLAG 2)
            BEQ mp_rts          ; 2: until the warp is done (WARP_REQ 0 again) Jimmy stands still
            CMP #2              ; and no gap jump is copied (JUMP_POST took Billy's jump off
            BNE mp_req          ; the platform for one and walked Jimmy into the gap)
            LDA WARP_REQ
            BNE mp_hold
            STA MP_FLAG
            RTS
mp_req:     LDA #2
            STA MP_FLAG
            LDA #1
            STA WARP_REQ
mp_hold:    LDA #0
            STA JS_D
            STA $F8
            STA $F6
            STA AI_HELD
mp_rts:     RTS
"""

JUMP_SRC = """
; After AI_MAIN, CPU driving Jimmy. Billy's gap jumps: on each logic frame where Billy is free
; (state 0) note x, depth and terrain record ($0370); if since the last such frame he was only
; jumping/landing (states $C, 7), landed on another record (mission 3: the bridge skips the
; broken record, the cave's lava ledges are records side by side) and moved JS_MIN..JS_MAX
; px (walking across a record boundary moves 2 px a frame), his take-off spot and direction become the jump spot (JS_D 1 right, 2 left,
; 0 none). While Billy is past it and Jimmy is free, on his floor, within JS_MAX px behind it:
; walk Jimmy onto the spot (x +-1, same depth; a tick without x movement walks without the depth
; direction: mission 4's ledge blocked a diagonal walk, and the screen scroll after Billy's jump
; then pushed Jimmy into the pit) and jump the same way, overriding AI_MAIN's pad.
JUMP_POST:  JSR JTRACK
            JMP jt_done
JTRACK:     LDA $4A
            BPL jt_rts
            LDA $03A8
            AND #$0F
            BEQ jt_free
            CMP #$0C
            BEQ jt_air
            CMP #$07
            BEQ jt_air
            LDA #1
            STA B_BAD
jt_rts:     RTS
jt_air:     LDA B_BAD           ; jumping or landing: a record skipped yet?
            BNE jt_rts
            JMP JT_CHK
jt_free:    LDA B_BAD
            BNE jt_cand
            JSR JT_CHK
            JMP jt_cand
JT_CHK:     LDA $0370           ; landed on another terrain record than he took off from
            CMP CREC
            BEQ jt_c_rts
            LDA $5A             ; |x - CX| within JS_MIN..JS_MAX
            SEC
            SBC CX
            STA T0
            LDA $62
            SBC CXH
            STA T1
            BPL jt_xp
            CMP #$FF
            BNE jt_c_rts
            LDA T0
            EOR #$FF
            CLC
            ADC #1
            LDX #2
            BNE jt_xc
jt_xp:      BNE jt_c_rts
            LDA T0
            LDX #1
jt_xc:      CMP #JS_MIN
            BCC jt_c_rts
            CMP #JS_MAX
            BCS jt_c_rts
            STX JS_D
            LDA CX
            STA JS_X
            LDA CXH
            STA JS_XH
            LDA CY
            STA JS_Y
jt_c_rts:   RTS
jt_cand:    LDA $5A
            STA CX
            LDA $62
            STA CXH
            LDA $72
            STA CY
            LDA $0370
            STA CREC
            LDA #0
            STA B_BAD
            RTS
jt_done:
            LDX JS_D
            BEQ jp_rts
            LDA $4B
            BPL jp_rts
            LDA $03A9
            AND #$0F
            BNE jp_rts
            LDA $0369
            CMP $0368
            BNE jp_rts
            LDA $5A             ; b = Billy - spot
            SEC
            SBC JS_X
            STA T0
            LDA $62
            SBC JS_XH
            STA T1
            CPX #2
            BEQ jb_l
            LDA T1              ; right: b >= $10 go, b < -$10 off, else wait
            BPL jb_rp
            CMP #$FF
            BNE jp_off
            LDA T0
            CMP #$F0
            BCC jp_off
jp_rts:     RTS
jp_off:     LDA #0
            STA JS_D
            RTS
jb_rp:      BNE jj
            LDA T0
            CMP #$10
            BCC jp_rts
            BCS jj
jb_l:       LDA T1              ; left: b <= -$10 go, b > $10 off, else wait
            BMI jb_ln
            BNE jp_off
            LDA T0
            CMP #$11
            BCS jp_off
            RTS
jb_ln:      CMP #$FF
            BNE jj
            LDA T0
            CMP #$F1
            BCS jp_rts
jj:         LDA #0
            STA OUT
            LDA $5B             ; j = Jimmy - spot
            SEC
            SBC JS_X
            STA T0
            LDA $63
            SBC JS_XH
            STA T1
            CPX #2
            BEQ jj_l
            LDA T1              ; right: -JS_MAX <= j <= 1
            BEQ jj_r0
            CMP #$FF
            BNE jj_rts
            LDA T0
            CMP #JS_NMAX
            BCC jj_rts
            CMP #$FF
            BEQ jj_v
            LDA #$01
            STA OUT
            BNE jj_v
jj_r0:      LDA T0
            CMP #JS_MIN
            BCS jj_rts
            BCC jj_v
jj_rts:     RTS
jj_l:       LDA T1              ; left: 1 - JS_MIN <= j <= JS_MAX
            BEQ jj_l0
            CMP #$FF
            BNE jj_rts
            LDA T0
            CMP #JS_NMIN
            BCC jj_rts
            BCS jj_v
jj_l0:      LDA T0
            CMP #JS_MAX1
            BCS jj_rts
            CMP #2
            BCC jj_v
            LDA #$02
            STA OUT
jj_v:       LDA JS_Y
            SEC
            SBC $73
            BEQ jj_at
            BMI jj_dn
            LDA #$08
            BNE jj_vs
jj_dn:      LDA #$04
jj_vs:      LDY $5B             ; x unchanged since the last tick: a diagonal into the floor's
            CPY JS_LX           ; edge moves neither way, so walk only (depth when he stopped)
            STY JS_LX
            BNE jj_or
            LDY OUT
            BNE jp_emit
jj_or:      ORA OUT
            STA OUT             ; nonzero: on through jj_at to jp_emit
jj_at:      LDA OUT
            BNE jp_emit
            TXA                 ; on the spot: jump (A+B) the way Billy did
            ORA #$C0
            STA OUT
jp_emit:    LDA OUT
            STA $F8
            LDA AI_HELD
            EOR #$FF
            AND OUT
            STA $F6
            LDA OUT
            STA AI_HELD
            RTS
"""

PD_SRC = """
; a player is done dying (X). In 2 PLAYERS with the partner up and alive: take a life and
; respawn on the partner, or drop out when none are left; no area restart. Else the original.
PDOWN_B:    LDA $0527
            BNE pd_2p
            JMP pd_orig         ; 1 PLAYER: unchanged
pd_2p:      CPX #1
            BNE pd_norm
            LDA AI_ON           ; the CPU's Jimmy fell (HP left: a pit, water, a conveyor):
            BEQ pd_norm         ; no life lost, he gets up on Billy's safe spot
            LDA $11
            BMI pd_norm
            LDA $4A
            BPL pd_norm
            LDA $03B5
            BEQ pd_norm
            LDA #0              ; hidden until Billy stands free, then he gets up there
            STA $4B
            STA $03A9
            STA $038F
            LDA #2
            STA WARP_REQ
            RTS
pd_norm:    TXA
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
            LDA SAFE+6,Y
            STA $0368,X
            LDA SAFE+7,Y
            STA $0370,X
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
    (0xE886, 'A5 11 05 12', ('JSR', 'CAM_PICK'), 1),
    (0xE900, 'A5 11 05 12', ('JSR', 'CAM_PICK'), 1),
    (0xC282, '4C 32 FD', ('JMP', 'CRED_X'), 0),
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


# Green copies of the title font's A I B Y N P for "AI BY NP" (the font draws in colour 1, which is
# white in palette 1; colour 2 is the DOUBLE DRAGON logo's green). Title BG CHR = 1 KiB banks
# $6C-$6F at $1000 (mapped only by the title screens); each new tile replaces one the title never
# shows: the blank tiles $7C, $9C, $CD and the letters Q $E0, X $E7, Z $E9.
CRED_TILES = [(0xD0, 0x7C), (0xD8, 0x9C), (0xD1, 0xCD), (0xE8, 0xE0), (0xDD, 0xE7), (0xDF, 0xE9)]


def title_tile_off(t):
    return 16 + 0x20000 + (0x6C + t // 64) * 0x400 + (t % 64) * 16


def green_tiles(rom):
    for src, dst in CRED_TILES:
        so, do = title_tile_off(src), title_tile_off(dst)
        old = bytes(rom[do:do + 16])
        if any(old[8:]) or (dst in (0x7C, 0x9C, 0xCD) and any(old)) or any(rom[so + 8:so + 16]):
            sys.exit(f'title CHR tile ${dst:02X}: unexpected bytes {old.hex()} (not Real Double Dragon v1.0?)')
        rom[do:do + 16] = bytes(8) + bytes(rom[so:so + 8])


def apply(rom):
    green_tiles(rom)
    syms = dict(RAM)
    syms['CRED_ATTR'] = 0x0A | CRED_PAL * 0x50
    syms['CRED_ATTR2'] = 0x8A | CRED_PAL * 0x10   # cols 22-23 of row 18 are kanji: palette 2
    ai, ai_labels = assemble(AI_SRC, AI_ORG, syms)
    syms.update(ai_labels)
    pd, pd_labels = assemble(PD_SRC, PD_ORG, syms)
    syms.update(pd_labels)
    pre, pre_labels = assemble(PRE_SRC, PRE_ORG, syms)
    syms.update(pre_labels)
    jump, jump_labels = assemble(JUMP_SRC, JUMP_ORG, syms)
    syms.update(jump_labels)
    syms['AI_BANK'], syms['PD_BANK'], syms['PRE_BANK'] = AI_BANK, PD_BANK, PRE_BANK
    syms['JUMP_BANK'] = JUMP_BANK
    mp, mp_labels = assemble(MP_SRC, MP_ORG, syms)
    syms.update(mp_labels)
    syms['MP_BANK'] = MP_BANK
    fixed, fixed_labels = assemble(FIXED_SRC, FIXED_ORG, syms)
    syms.update(fixed_labels)
    put(rom, bank_off(AI_BANK, AI_ORG), ai, bank_off(AI_BANK, AI_END), 'AI code')
    put(rom, bank_off(PD_BANK, PD_ORG), pd, bank_off(PD_BANK, PD_END), 'death code')
    put(rom, bank_off(PRE_BANK, PRE_ORG), pre, bank_off(PRE_BANK, PRE_END), 'bank 2 code')
    put(rom, bank_off(JUMP_BANK, JUMP_ORG), jump, bank_off(JUMP_BANK, JUMP_END), 'bank 1 code')
    put(rom, bank_off(MP_BANK, MP_ORG), mp, bank_off(MP_BANK, MP_END), 'bank 5 code')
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
    print(f'fixed {len(fixed)}, AI {len(ai)}, bank 2 {len(pre)}, bank 1 {len(jump)}, bank 0 {len(pd)} bytes')
    return syms, (len(fixed), len(ai))


def main():
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(
        os.path.dirname(src) or '.', 'Real Double Dragon (Partner).nes')
    rom = bytearray(open(src, 'rb').read())
    if zlib.crc32(rom) == DD_CRC:
        if not os.path.isfile(RDD_IPS):
            sys.exit(f'Missing {RDD_IPS} (Corpse Grinder\'s Real Double Dragon v1.0 patch).')
        rom = bytearray(ips.apply(bytes(rom), open(RDD_IPS, 'rb').read()))
    if len(rom) != ROM_SIZE or zlib.crc32(rom) != ROM_CRC:
        sys.exit(f'Expected Double Dragon (USA).nes (CRC32 {DD_CRC:08X}) or Real Double Dragon (U) [v1.0].nes '
                 f'({ROM_SIZE} bytes, CRC32 {ROM_CRC:08X}).')
    syms, (nfixed, nai) = apply(rom)
    open(dst, 'wb').write(rom)
    print(f'{dst}: {nfixed} bytes at ${FIXED_ORG:04X}, {nai} bytes in bank {AI_BANK} at ${AI_ORG:04X}')
    if os.environ.get('DD_SYMS'):
        for k, v in sorted(syms.items(), key=lambda kv: kv[1]):
            if v >= 0x8000:
                print(f'  {k} ${v:04X}')


if __name__ == '__main__':
    main()
