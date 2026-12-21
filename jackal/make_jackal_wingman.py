"""Build the 'Wingman' hack of Jackal (USA).nes: 2 PLAYERS with a CPU-driven second jeep, and a stage select.

Usage: python make_jackal_wingman.py "<Jackal (USA).nes>" [output.nes]

A 2 PLAYERS game starts with the CPU driving jeep 2 (P2). Pad 2 Start hands jeep 2 to a human
and back, at any time in the game. Pad 1 Select (with the CPU driving) warps jeep 2 to jeep 1,
or brings it back with 5 lives when it has none. With the CPU partner the game is over (to the
continue screen) when jeep 1 is out of lives. At a new stage a player out of lives comes back
with 5 (CPU or human). The CPU only presses pad 2's buttons. 1 PLAYER is unchanged apart from
the stage select.

ROM. UNROM (mapper 2), 8 x 16 KiB PRG, CHR RAM. Bank 7 is fixed at $C000; $8000-$BFFF is
switched by $C3B5 (Y = bank, kept in $27; every bank starts with bytes 00 01 .. 07 so the
write avoids bus conflicts). Bank 0 holds the sound engine ($8008, called from the NMI by
$C390, which restores bank $27 afterwards).

GAME LOOP. All game logic runs in the NMI ($C292; the main loop is JMP $C28F, $1B guards
re-entry). Order: OAM DMA, sound ($C390), pads ($C949), bank 1 $8008, main state machine
($C508: state $18 via jump table $C518, gameplay = 5, continue screen = 8; title states < 3).

PADS ($C949). Pad 1 into $04, pad 2 into $05, read twice; on equal reads ($C98F) held buttons
go to $F1/$F2 and new presses to $F5/$F6. When $1D bit 2 is clear (title, demo) pad 2 is ORed
into pad 1. $22 = player count - 1 (title Select toggles it at $C9CE). In game only pad 1's
Start pauses ($DE2F, $25); pad 1's Select (read only on the continue screen, $C876) and pad 2's
Start and Select are unused, so the hack takes pad 1 Select and pad 2 Start.

PLAYERS (X = 0 P1, 1 P2). Update $E88A (from $E674 / $E682 when $22 != 0). Object slots $10/$11:
screen X $05B0,X (copy $56,X), Y $0570,X (copy $58,X), state $0530,X (0 spawn, 1 driving,
2+ dying: jump table at $E95C). Lives $31,X; with none left the player waits at $E890 and
A+B alone ($F1,X = $C0) takes a life from the partner if it has 2+ ($E8BE). Invincibility/blink
timer $52,X (contact deaths skip it, $E5B7). Facing $64,X (1 = up, clockwise to 8 = up-left),
wanted direction $62,X; facing turns one step per 4 frames towards the pad ($EA0F, table $E987).
Prisoners on board $54,X; $5A,X = touched the helicopter's landing zone, after which they get
off one every $20 frames ($E997). Weapon level $50,X. Pad B ($40): machine gun, 3 shots per
player (slots $12-$17), always straight up ($ED4B: Y speed $FA). Pad A ($80): grenade/missile
(slots $18/$19) in the facing direction.

SCROLLING ($E674-$E7E8). The screen scrolls up when a player is above Y $60 and the other is
above Y $B0 ($E6EB); sideways (where $66 bit 1) likewise with X $40/$C1 and the other player's
X. So the partner must stay above Y $B0 or jeep 1 cannot scroll.

OBJECTS. Slots 0-$0F are enemies, their shots and the things you touch. Type $0720,X & $7F
(0 = empty), $0520,X (bit 7 or & $7F = 0: not active), X $05A0,X, Y $0560,X, flags $0730,X
(bit 7: no contact; bit 6: machine gun passes through, e.g. enemy shots $36 with flags $74;
bit 5: grenades pass), hit points $0740,X, hit box size table $FA22 (by flags & $0F).
Touching ($E4F4): type < 5 (foot soldiers) dies under the wheels; $16 prisoner (picked up,
$E581); $3F helicopter landing zone ($E576); $44/$50/$51/$52 bonus items; any other type kills
the jeep ($E5BC, $0530 = 2) unless it is invincible. Shots ($E394 machine gun, $E414
grenades) hit slots 0-$0F with the flags above.

HOOK. $C98F (LDA $1D / AND #$04, the start of the equal-reads path) -> JSR PADHOOK (fixed bank
$FDD1, free $FF space to $FFF9). On title states ($18 < 3) it clears AI_OFF, so every game
starts with the CPU partner. In a 2 PLAYERS game ($22 != 0, $1D bit 2 set) it finds pad 2's new
presses (P2_PREV): Start toggles AI_OFF. With the CPU on and the game not paused ($25), a new
pad 1 Select (raw $04 against last frame's held $F1, which $C98F has not updated yet) sets TP_REQ. With the CPU on, $05
(pad 2) is replaced by AI_THINK's buttons during gameplay ($18 = 5) and by 0 elsewhere.
AI_THINK lives in bank 0 ($B480-, free $FF space to $BFFF): PADHOOK maps bank 0 with $C3B5
(so $27 = 0: a nested NMI's sound call puts bank 0 back) and restores the old bank after.

PADHOOK must leave X = 0 and Y = 0 as it found them: $C995 goes on to store pad 1 at $F1,X.

STAGE SELECT (1 and 2 players). The stage is $30 (0-5; INC at a stage clear, $C82F, wrapping
after 6). The title menu (state $18 = 1, handler $C53E) calls the demo countdown $C8B8 every
frame at $C550 -> STAGE_MENU: pad 1 Left/Right (new presses $F5; on the title pad 2 is merged
into pad 1) change STAGE_SEL ($07D3, 0-5, wrapping; zeroed by the cold-boot clear of $0700-
$07FF at $C26F, anything >= 6 after a warm reset reads as 0) and restart the countdown like
Start/Select ($C9E5), then "STAGE n" is appended to the PPU buffer at $22ED (row under
2 PLAYERS): entry 01 hi lo tiles.. FF at $0770 + $21, as $D20B writes the title strings.
Before it, an entry sets the bottom quadrants of attribute bytes $23EB-$23ED (row 23 holds
nothing else) to background palette 2, so the line is green, not the menu's white. Stage
screens rewrite the attributes.
Font: '0'-'9' = $01-$0A, 'A' = $11, space $00. New game: $C6A3 JSR $C9F9 (clears zero page
$23-$DF, sets lives) -> NEW_GAME, which then copies STAGE_SEL into $30. A continue keeps $30,
so the choice also holds for the next game.

LIVES. New game and continue ($C85F JSR $C9FC, which keeps $30) set lives $31/$32 to 5 (shown
as 4). Game over: $DCAF LDA $31 / CLC / ADC $32 / BNE (both out -> state 6, then the continue
screen, state 8) -> GO_CHECK, which with the CPU partner on ($22 != 0, AI_OFF = 0) loads $31
alone. Next stage: $C82F INC $30 / LDA $30 (stage clear, state 7) -> NEXT_STAGE, which in a
2 PLAYERS game first sets any player's 0 lives to START_LIVES; the stage start then spawns
both. Revive (pad 1 Select in play, $18 = 5, not paused, CPU on, $32 = 0): REVIVE2 does
what the game's A+B borrow does ($E8DC): jeep 2 to jeep 1's spot, lives, state $0531 = 0
(spawn). Tested: revive, game over with the CPU's lives left, continue (both 5), no game
over with a human jeep 2 still in, stage clear (poke $18 = 7, $19 = 0) bringing jeep 2 back.

RAM. Persistent: $0100-$010F, the bottom of the stack page (the stack never gets that deep;
$0110-$0119 are the game's). Nothing in the ROM addresses $0100-$010F and a play session left
them unwritten. Trail ($07D4-$07DD), STUCK_N and DG_ROT: $07D4-$07DF, after the PPU buffer ($0770 + index $21, at most $07D2
seen; the high score starts at $07E0; checked unwritten in every stage). Per frame: the game's
zero-page scratch $00-$03, $06-$0B, $10-$12, $16, $17 (every routine sets them before use; the
pad read keeps $04/$05). NOT FREE: object slots $1A-$1F of the $20-wide rows ($05x0): never
written in play, but a trail kept there made the frame's game logic run into a BRK.

AI_THINK (bank 0). TR_SCROLL runs every frame; the rest every other frame (TICK odd: the
previous buttons, BTN, again), which keeps its cost down: stage 1 scripted play, 5000 frames,
lagged 250 frames with the CPU partner against 104 with an active scripted pad 2 in the
original. With jeep 2 not driving ($0531 != 1) or out of lives it presses nothing (so never
A+B: it doesn't take jeep 1's lives; jeep 1 may still take one of its lives with A+B).
- WARP: pad 1 Select (TP_REQ), or jeep 2 far from jeep 1 (FAR_DX/FAR_DY px apart, or below
  Y $B0 while jeep 1 waits to scroll) for FAR_TIME think frames: jeep 2 jumps onto jeep 1's
  spot ($56/$58 into $57/$59 and $05B1/$0571, facing $64 into $63/$65) and blinks for WARP_INV
  frames (invincible, $53). Only while jeep 1 is driving.
- TRAIL: jeep 1's position is pushed (TRX/TRY, up to TR_MAX points, the oldest dropped when
  full) whenever it is TRAIL_D px from the newest point (or from jeep 2 with none). Jeep 2
  drives to the oldest point and drops it within REACH_D px, so it goes round walls, trees and
  water the way jeep 1 did. Within CATCH_D px of jeep 1 the trail is cleared. TR_SCROLL moves
  the points with the screen: the game scrolls up by INC $58/$59/$44 ($44 wraps $EF -> 0,
  $E7A2) and back by DEC ($E7C1), sideways by DEC $56/$57 + INC $40 ($E7DA) or the reverse;
  a jump over 4 px (new stage, AI just switched on) drops the trail.
- NO TRAIL: SIDE_DX px beside jeep 1 (the side jeep 2 is on, or the other near a screen
  edge) and FOLLOW_DY px lower, kept between Y Y_MIN and Y_MAX (above Y_MIN jeep 2 would
  scroll the screen itself; below Y $B0 it would hold jeep 1's scrolling). Jeep 1 out of
  lives: drive up to Y ALONE_Y (scrolling the screen) on its own. Jeep 1 dying: stay.
- SCAN of slots 0-$0F: nearest prisoner, the landing zone and the nearest enemy (flags bit 6
  clear). Machine gun
  (B, pressed every 4th frame) when an enemy is above within MG_DX px sideways; grenade (A,
  every 8th frame) when the nearest enemy is within GREN_D px in the facing direction ($65).
- OVERRIDES: with no trail, the nearest enemy within ATK_D px (and LEASH px of jeep 1): drive
  at it, and closer than ATK_MIN px stop once facing it (facing only turns while driving); a
  prisoner within POW_LEASH of jeep 1; the landing zone while it carries prisoners ($55, $5B).
- STUCK: wanting to move but not moving for STUCK_TIME think frames: drop the trail point
  and drive sideways (or up/down; the side alternates) for DETOUR_TIME + 8 * STUCK_N think
  frames. STUCK_N counts detours and clears on progress (target reached, trail point
  reached, warp); at STUCK_WARP detours jeep 2 warps to jeep 1 (TP_REQ).
- DODGE (last, overriding steering and detours): every dangerous object (type >= 5, not a
  prisoner/landing zone/item, flags bit 7 clear) within SCAN_R px is moved along its velocity
  (Y $05E0.$0600, X $0620.$0640, signed 8.8 px/frame; enemy shots ~1 px/frame, as fast as a
  jeep) in 4-frame steps up to SIM_STEPS, to its closest approach (Chebyshev). If that is
  under HIT_SHOT px (flags bit 6: shots) or HIT_BIG px (anything else), the object with the
  soonest closest approach decides: drive away from the point where it passes, or, head-on
  (under 4 px), sideways to its line, to the side towards the screen's middle. Not below
  DODGE_YMAX or past DODGE_XMIN/XMAX. Dodging without moving (a wall) turns the escape
  direction by DG_ROT each think: 0, +1, -1, +2, -2, ... octants. The old dodge (nearest
  danger, sideways if mostly above) moved along the path of diagonal shots; most deaths were
  shots ($36, flags $74) arriving diagonally.
Tested headless with a Lua driver for jeep 1 (Up + fire, sidestepping when blocked) from the
start of stage 1: it follows through the scrolling, warps back when cut off, fights (it
outscored the scripted jeep 1). From the start of each of the 6 stages, 12000 frames with jeep
1 invincible: 2 lives lost in all (20 with the old dodge); 48 warps in all, half of them in
one run where the scripted jeep 1 sat at a closed gate for minutes.
SPEED-UPS. speedup.py (applied first) makes the sprite builder (bank 1 $8008), the terrain
lookup ($E323) and a divide ($F411) faster with identical results: less slowdown. It uses
bank 1 $BC20- and the fixed bank from $FF90 (so FIXED_END here is $FF90).
"""
import os
import sys
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools', 'common'))
from asm6502 import assemble  # noqa: E402

import speedup  # noqa: E402

ROM_SIZE = 0x10 + 8 * 0x4000
ROM_CRC = 0xB9950F4D

FIXED_ORG, FIXED_END = 0xFDD1, speedup.FIXED_ORG   # bank 7, $FF up to speedup.py's code
AI_BANK, AI_ORG, AI_END = 0, 0xB480, 0xC000

RAM = dict(
    # persistent: bottom of the stack page (BTN, DNG_D, HELI_X are per-frame)
    AI_OFF=0x0100, P2_PREV=0x0101, TP_REQ=0x0102, FAR_T=0x0103, STUCK_T=0x0104,
    DETOUR=0x0105, DET_PAD=0x0106, HELI_X=0x0107, LASTX=0x0108, LASTY=0x0109, TICK=0x010A,
    TR_N=0x010B, LAST44=0x010C, LAST40=0x010D, BTN=0x010E, DNG_D=0x010F,
    # trail of jeep 1: the end of the PPU buffer page (the buffer at $0770 ends by $07D2)
    TRX=0x07D4, TRY=0x07D9, STUCK_N=0x07DE, DG_ROT=0x07DF,
    # stage select: the stage (0-5) picked on the title screen
    STAGE_SEL=0x07D3,
    # per-frame: the game's zero-page scratch
    TX=0x00, TY=0x01, ALN_D=0x02, ALN_X=0x03, POW_D=0x06, POW_X=0x07, POW_Y=0x08,
    TYP=0x09, ADX=0x10, ADY=0x11, PAD=0x12, ALN_Y=0x16, HELI_Y=0x17,
    # dodge pass (after the overrides: these were the scan's)
    SLOT=0x00, SXL=0x02, SXH=0x03, SYL=0x06, SYH=0x07, VXL=0x08, VXH=0x0A, VYL=0x0B,
    VYH=0x16, DPREV=0x17, BEST_T=0x010F, BEST_DIR=0x0107,
)

GAME = dict(
    PAD2=0x05, STATE=0x18, NPLAY=0x22, MODE=0x1D, BANK=0x27, SETBANK=0xC3B5,
    P1X=0x56, P2X=0x57, P1Y=0x58, P2Y=0x59, LIV1=0x31, LIV2=0x32, INV2=0x53,
    WANT2=0x63, FACE1=0x64, FACE2=0x65, CARRY2=0x55, HELI2=0x5B,
    SCRX=0x40, SCRY=0x44, STAGE=0x30, PRESS1=0xF5, PAD1=0x04, HELD1=0xF1, PAUSE=0x25, PPUBUF=0x0770, PPUIDX=0x21,
    TITLE_TIMER=0xC8B8, TIMER_RESET=0xC9E5, NEW_GAME_INIT=0xC9F9,
    P1ST=0x0530, P2ST=0x0531, P1XO=0x05B0, P1YO=0x0570, START_LIVES=5, P2XO=0x05B1, P2YO=0x0571,
    OTYPE=0x0720, OACT=0x0520, OFLG=0x0730, OX=0x05A0, OY=0x0560, OXL=0x05C0, OYL=0x0580,
    OVYH=0x05E0, OVYL=0x0600, OVXH=0x0620, OVXL=0x0640,
)

TUNE = dict(
    FAR_DX=0x70, FAR_DY=0x68, FAR_TIME=75, WARP_INV=0x40,
    MG_DX=0x0C, GREN_D=0x60,
    SIDE_DX=0x20, FOLLOW_DY=0x10, Y_MIN=0x68, Y_MAX=0xA8, X_MIN=0x28, X_MAX=0xD8,
    LEASH=0x60, ATK_D=0x60, ATK_MIN=0x30, POW_LEASH=0x70,
    DZ=4, STUCK_TIME=12, DETOUR_TIME=14, STUCK_WARP=3,
    SCAN_R=0x48, HIT_SHOT=0x10, HIT_BIG=0x18, SIM_STEPS=9, DODGE_YMAX=0xB0, DODGE_XMIN=0x14, DODGE_XMAX=0xEC,
    ALONE_Y=0x50, TR_MAX=5, TRAIL_D=0x10, CATCH_D=0x20, REACH_D=0x08,
    # "STAGE n" in title background palette 2 (font: dark green, brown shadow; 1 = blue/red,
    # 3 = yellow/grey): both bottom quadrants (row 23) of attribute bytes $23EB-$23ED
    SM_ATTR=2 * 0x50,
)

FIXED = """
PADHOOK:
    LDA STATE
    CMP #3
    BCS ph_game
    LDA #0                  ; title: the next game starts with the CPU partner
    STA AI_OFF
    STA TP_REQ
    BEQ ph_x
ph_game:
    LDA NPLAY
    BEQ ph_x
    LDA MODE
    AND #$04
    BEQ ph_x
    LDA PAD2                ; pad 2's new presses
    TAY
    EOR P2_PREV
    STY P2_PREV
    AND P2_PREV
    TAY
    AND #$10                ; Start: CPU <-> human
    BEQ ph_1
    LDA AI_OFF
    EOR #1
    STA AI_OFF
ph_1:
    LDA AI_OFF
    BNE ph_x
    LDA STATE               ; Select only in play (the continue screen uses pad 1 Select)
    CMP #5
    BNE ph_2
    LDA PAUSE
    BNE ph_2
    LDA HELD1               ; pad 1 Select (new press: held last frame clear): warp to jeep 1
    EOR #$FF
    AND PAD1
    AND #$20
    BEQ ph_2
    LDY LIV2
    BNE ph_warp
    JSR REVIVE2             ; jeep 2 out of lives: back in the game beside jeep 1
    JMP ph_2
ph_warp:
    STA TP_REQ
ph_2:
    LDA #0
    LDY STATE
    CPY #5
    BNE ph_pad
    LDA BANK
    PHA
    LDY #0
    JSR SETBANK
    JSR AI_THINK
    STA PAD2
    PLA
    TAY
    JSR SETBANK
    JMP ph_x
ph_pad:
    STA PAD2
ph_x:
    LDX #0                  ; X = 0 and Y = 0 at $C98F (after the pad read loop)
    LDY #0
    LDA MODE                ; the instructions replaced at $C98F
    AND #$04
    RTS

; title screen (state 1), every frame from $C550: Left/Right pick the stage, "STAGE n" drawn
STAGE_MENU:
    LDA STAGE_SEL           ; a warm reset keeps the page: anything odd is stage 1
    CMP #6
    BCC sm_0
    LDA #0
    STA STAGE_SEL
sm_0:
    LDA PRESS1
    AND #$03
    BEQ sm_draw
    LSR A
    BCC sm_left
    LDA STAGE_SEL           ; Right
    CLC
    ADC #1
    CMP #6
    BCC sm_set
    LDA #0
    BEQ sm_set
sm_left:
    LDA STAGE_SEL           ; Left
    SEC
    SBC #1
    BCS sm_set
    LDA #5
sm_set:
    STA STAGE_SEL
    JSR TIMER_RESET         ; as Start/Select do: the demo waits
sm_draw:
    LDX PPUIDX
    LDY #0
sm_copy:
    LDA sm_text,Y
    STA PPUBUF,X
    INX
    INY
    CPY #16
    BNE sm_copy
    LDA STAGE_SEL
    CLC
    ADC #2                  ; '1' = $02
    STA PPUBUF,X
    INX
    LDA #$FF
    STA PPUBUF,X
    INX
    STX PPUIDX
    JMP TITLE_TIMER         ; the call replaced at $C550 (its Z result is used)
sm_text:
    .db $01, $23, $EB, SM_ATTR, SM_ATTR, SM_ATTR, $FF   ; attributes: row 23, columns 12-23
    .db $01, $22, $ED, $23, $24, $11, $17, $15, $00   ; at $22ED (under 2 PLAYERS): "STAGE "

; jeep 2 back with START_LIVES, spawning at jeep 1's spot (as the game's own A+B borrow does, $E8DC)
REVIVE2:
    LDA P1XO
    STA P2XO
    STA P2X
    LDA P1YO
    STA P2YO
    STA P2Y
    LDA #START_LIVES
    STA LIV2
    LDA #0
    STA P2ST
    RTS

; game over check ($DCAF, Z set = game over): with the CPU partner only jeep 1's lives count
GO_CHECK:
    LDA NPLAY
    BEQ go_both
    LDA AI_OFF
    BNE go_both
    LDA LIV1
    RTS
go_both:
    LDA LIV1                ; the instructions replaced: both players out
    CLC
    ADC LIV2
    RTS

; next stage ($C82F): in a 2 PLAYERS game a player out of lives comes back with START_LIVES
NEXT_STAGE:
    LDA NPLAY
    BEQ ns_x
    LDX #1
ns_1:
    LDA LIV1,X
    BNE ns_2
    LDA #START_LIVES
    STA LIV1,X
ns_2:
    DEX
    BPL ns_1
ns_x:
    INC STAGE               ; the instructions replaced
    LDA STAGE
    RTS

; new game ($C6A3): the game's init clears $23-$DF, then start at the chosen stage
NEW_GAME:
    JSR NEW_GAME_INIT
    LDA STAGE_SEL
    STA STAGE
    RTS
"""

AI = """
AI_THINK:
    INC TICK
    JSR TR_SCROLL
    LDA TICK                ; think every other frame, hold the buttons between
    LSR A
    BCC ai_think
    LDA BTN
    RTS
ai_think:
    LDA #0
    STA BTN
    LDA LIV2
    BEQ ai_idle
    LDA P2ST
    CMP #1
    BEQ ai_alive
ai_idle:
    LDA #0
    STA FAR_T
    STA TP_REQ
    STA STUCK_T
    STA DETOUR
    STA TR_N
    RTS

ai_alive:
    JSR P1_OK
    BCS ai_p1
    JMP ai_nowarp
; ---- warp: Select, or far from jeep 1 for a while
ai_p1:
    LDA P1X
    SEC
    SBC P2X
    JSR ABS
    CMP #FAR_DX
    BCS ai_far
    LDA P1Y
    SEC
    SBC P2Y
    JSR ABS
    CMP #FAR_DY
    BCS ai_far
    LDA P2Y
    CMP #$B0
    BCC ai_near
    LDA P1Y
    CMP #Y_MIN
    BCS ai_near
ai_far:
    INC FAR_T
    LDA FAR_T
    CMP #FAR_TIME
    BCS ai_warp
    BCC ai_req
ai_near:
    LDA #0
    STA FAR_T
ai_req:
    LDA TP_REQ
    BEQ ai_trail
ai_warp:
    LDA P1X
    STA P2X
    STA P2XO
    LDA P1Y
    STA P2Y
    STA P2YO
    LDA FACE1
    STA FACE2
    STA WANT2
    LDA INV2
    CMP #WARP_INV
    BCS ai_w1
    LDA #WARP_INV
    STA INV2
ai_w1:
    LDA #0
    STA STUCK_N
    STA FAR_T
    STA TP_REQ
    STA STUCK_T
    STA DETOUR
    STA TR_N

; ---- jeep 1's trail: push its position every TRAIL_D px, drop it when caught up
ai_trail:
    LDX TR_N
    BEQ tr_ref2
    LDA TRX-1,X
    STA TX
    LDA TRY-1,X
    STA TY
    JMP tr_ref
tr_ref2:
    LDA P2X
    STA TX
    LDA P2Y
    STA TY
tr_ref:
    LDA P1X
    SEC
    SBC TX
    JSR ABS
    STA ADX
    LDA P1Y
    SEC
    SBC TY
    JSR ABS
    STA ADY
    JSR DIST
    CMP #TRAIL_D
    BCC tr_1
    LDA TR_N
    CMP #TR_MAX
    BCC tr_0
    JSR TR_POP              ; full: forget the oldest
tr_0:
    LDX TR_N
    LDA P1X
    STA TRX,X
    LDA P1Y
    STA TRY,X
    INC TR_N
tr_1:
    LDA P1X
    SEC
    SBC P2X
    JSR ABS
    STA ADX
    LDA P1Y
    SEC
    SBC P2Y
    JSR ABS
    STA ADY
    JSR DIST
    CMP #CATCH_D
    BCS tr_2
    LDA #0                  ; next to jeep 1: no trail to follow
    STA TR_N
tr_2:
    LDA TR_N                ; reached the oldest point: next one
    BEQ ai_follow
    LDA TRX
    SEC
    SBC P2X
    JSR ABS
    STA ADX
    LDA TRY
    SEC
    SBC P2Y
    JSR ABS
    STA ADY
    JSR DIST
    CMP #REACH_D
    BCS ai_follow
    JSR TR_POP
    LDA #0                  ; progress
    STA STUCK_N
    JMP ai_follow
ai_nowarp:
    LDA #0
    STA TP_REQ
    STA FAR_T
    STA TR_N

; ---- where to go: the trail, else beside jeep 1, else stay
ai_follow:
    LDA P2X
    STA TX
    LDA P2Y
    STA TY
    LDA TR_N
    BEQ ai_side
    LDA TRX
    STA TX
    LDA TRY
    STA TY
    JMP ai_scan
ai_side:
    LDA LIV1                ; jeep 1 out of lives: push on up the screen alone
    BNE ai_side1
    LDA #ALONE_Y
    STA TY
    JMP ai_scan
ai_side1:
    JSR P1_OK
    BCC ai_scan
    LDA P2X
    CMP P1X
    BCC ai_tl
    JSR RIGHT_OF
    BCC ai_tx
    JSR LEFT_OF
    JMP ai_tx
ai_tl:
    JSR LEFT_OF
    BCC ai_tx
    JSR RIGHT_OF
ai_tx:
    STA TX
    LDA P1Y
    CLC
    ADC #FOLLOW_DY
    BCC ai_ty1
    LDA #$FF
ai_ty1:
    CMP #Y_MIN
    BCS ai_ty2
    LDA #Y_MIN
ai_ty2:
    CMP #Y_MAX
    BCC ai_ty3
    LDA #Y_MAX
ai_ty3:
    STA TY

; ---- scan the objects
ai_scan:
    LDA #$FF
    STA ALN_D
    STA POW_D
    LDA #0
    STA HELI_Y
    LDX #$0F
    BNE sc_loop
sc_skip:
    JMP sc_next
sc_loop:
    LDA OTYPE,X
    AND #$7F
    BEQ sc_skip
    STA TYP
    LDA OACT,X
    BMI sc_skip
    AND #$7F
    BEQ sc_skip
    LDA OX,X
    SEC
    SBC P2X
    JSR ABS
    STA ADX
    LDA OY,X
    SEC
    SBC P2Y
    JSR ABS
    STA ADY
    LDA TYP
    CMP #$16
    BEQ sc_pow0
    CMP #$3F
    BNE sc_nh
    JMP sc_heli
sc_pow0:
    JMP sc_pow
sc_nh:
    CMP #$44
    BEQ sc_skip
    CMP #$50
    BCC sc_enemy
    CMP #$53
    BCC sc_skip             ; $50-$52: bonus items
sc_enemy:
sc_shoot:
    LDA OFLG,X
    AND #$40
    BNE sc_skip
    LDA OY,X
    CMP P2Y
    BCS sc_align            ; not above: no machine gun
    LDA ADX
    CMP #MG_DX
    BCS sc_align
    LDA BTN
    ORA #$40
    STA BTN
sc_align:
    JSR DIST                ; nearest enemy to attack
    CMP ALN_D
    BCS sc_next
    STA ALN_D
    LDA OX,X
    STA ALN_X
    LDA OY,X
    STA ALN_Y
sc_pow:
    JSR DIST
    CMP POW_D
    BCS sc_next
    STA POW_D
    LDA OX,X
    STA POW_X
    LDA OY,X
    STA POW_Y
    JMP sc_next
sc_heli:
    LDA OX,X
    STA HELI_X
    LDA OY,X
    ORA #1                  ; never 0 (0 = none)
    STA HELI_Y
sc_next:
    DEX
    BMI sc_done
    JMP sc_loop
sc_done:
    LDA ALN_D               ; grenade: the nearest enemy, if facing it
    CMP #GREN_D
    BCS sc_ng
    LDA ALN_X
    SEC
    SBC P2X
    JSR ABS
    STA ADX
    LDA ALN_Y
    SEC
    SBC P2Y
    JSR ABS
    STA ADY
    LDA ALN_X
    LDY ALN_Y
    JSR OCTANT
    CMP FACE2
    BNE sc_ng
    LDA BTN
    ORA #$80
    STA BTN
sc_ng:

; ---- overrides: attack the nearest enemy (caught up only), prisoners, landing zone
    LDA TR_N
    BNE ov_pow
    LDA ALN_D
    CMP #ATK_D
    BCS ov_pow
    JSR P1_OK
    BCC ov_atk
    LDA ALN_X
    SEC
    SBC P1X
    JSR ABS
    CMP #LEASH
    BCS ov_pow
    LDA ALN_Y
    SEC
    SBC P1Y
    JSR ABS
    CMP #LEASH
    BCS ov_pow
ov_atk:
    LDA ALN_D
    CMP #ATK_MIN
    BCC ov_close
ov_go:
    LDA ALN_X               ; drive at it
    STA TX
    LDA ALN_Y
    STA TY
    JMP ov_pow
ov_close:
    LDA ALN_X               ; close enough: stop once facing it
    SEC
    SBC P2X
    JSR ABS
    STA ADX
    LDA ALN_Y
    SEC
    SBC P2Y
    JSR ABS
    STA ADY
    LDA ALN_X
    LDY ALN_Y
    JSR OCTANT
    CMP FACE2
    BNE ov_go
    LDA P2X
    STA TX
    LDA P2Y
    STA TY
ov_pow:
    LDA POW_D
    CMP #$FF
    BEQ ov_heli
    JSR P1_OK
    BCC ov_pow2
    LDA POW_X
    SEC
    SBC P1X
    JSR ABS
    CMP #POW_LEASH
    BCS ov_heli
    LDA POW_Y
    SEC
    SBC P1Y
    JSR ABS
    CMP #POW_LEASH
    BCS ov_heli
ov_pow2:
    LDA POW_X
    STA TX
    LDA POW_Y
    STA TY
ov_heli:
    LDA HELI_Y
    BEQ steer
    LDA CARRY2
    BEQ steer
    LDA HELI2
    BNE steer
    LDA HELI_X
    STA TX
    LDA HELI_Y
    STA TY

; ---- steer towards (TX, TY)
steer:
    LDA #0
    STA PAD
    LDA TX
    SEC
    SBC P2X
    BCC st_l
    CMP #DZ
    BCC st_y
    LDA #$01
    BNE st_x
st_l:
    EOR #$FF
    ADC #1
    CMP #DZ
    BCC st_y
    LDA #$02
st_x:
    STA PAD
st_y:
    LDA TY
    SEC
    SBC P2Y
    BCC st_u
    CMP #DZ
    BCC st_stuck
    LDA #$04
    BNE st_y2
st_u:
    EOR #$FF
    ADC #1
    CMP #DZ
    BCC st_stuck
    LDA #$08
st_y2:
    ORA PAD
    STA PAD

; ---- stuck against something: skip a trail point, detour sideways (alternating sides,
; longer each time); after STUCK_WARP detours without getting anywhere, warp to jeep 1
st_stuck:
    LDA DETOUR
    BEQ st_s0
    DEC DETOUR
    LDA DET_PAD
    STA PAD
    JMP st_last
st_s0:
    LDA PAD
    BNE st_s0b
    STA STUCK_N             ; arrived: progress
    BEQ st_moved
st_s0b:
    LDA P2X
    CMP LASTX
    BNE st_moved
    LDA P2Y
    CMP LASTY
    BNE st_moved
    INC STUCK_T
    LDA STUCK_T
    CMP #STUCK_TIME
    BCC st_last
    LDA TR_N
    BEQ st_s1
    JSR TR_POP
st_s1:
    INC STUCK_N
    LDA STUCK_N
    CMP #STUCK_WARP
    BCC st_s1b
    JSR P1_OK
    BCC st_s1b
    LDA #1                  ; still stuck: warp on the next think
    STA TP_REQ
st_s1b:
    LDA STUCK_N
    AND #$07
    ASL A
    ASL A
    ASL A
    ADC #DETOUR_TIME
    STA DETOUR
    LDA PAD
    AND #$0C
    BEQ st_s2
    LDA STUCK_N             ; blocked going up/down: left or right, alternating
    AND #1
    CLC
    ADC #1
    BNE st_s3
st_s2:
    LDA STUCK_N             ; blocked going sideways: up or down, alternating
    AND #1
    TAY
    LDA updown,Y
st_s3:
    STA DET_PAD
    STA PAD
st_moved:
    LDA #0
    STA STUCK_T
st_last:
    JSR DODGE
    LDA P2X
    STA LASTX
    LDA P2Y
    STA LASTY

; ---- dodge: for each dangerous object near jeep 2, follow its velocity ($05E0/$0600 Y,
; $0620/$0640 X, 8.8 px/frame) in 2-frame steps to its closest approach. The one that comes
; within HIT_SHOT (shots) / HIT_BIG (others) px soonest decides: drive away from the point
; where it passes (head-on: sideways to its path). Overrides steering, detours and all.
; Dodging without moving (a wall): DG_ROT turns the escape direction a bit more each think.
; DODGE runs at st_last, before LASTX/LASTY take the new position.

; ---- buttons
    LDA TICK
    AND #$03
    BEQ bt_1
    LDA BTN
    AND #$BF
    STA BTN
bt_1:
    LDA TICK
    AND #$07
    BEQ bt_2
    LDA BTN
    AND #$7F
    STA BTN
bt_2:
    LDA BTN
    ORA PAD
    STA BTN
    RTS

updown:
    .db $08, $04

DODGE:
    LDA #$FF
    STA BEST_T
    LDX #$0F
dg_loop:
    LDA OTYPE,X
    AND #$7F
    BEQ dg_next
    CMP #5
    BCC dg_next             ; foot soldiers: run them over
    CMP #$16
    BEQ dg_next
    CMP #$3F
    BEQ dg_next
    CMP #$44
    BEQ dg_next
    CMP #$50
    BCC dg_1
    CMP #$53
    BCC dg_next
dg_1:
    LDA OACT,X
    BMI dg_next
    AND #$7F
    BEQ dg_next
    LDA OFLG,X
    BMI dg_next
    LDA OX,X
    SEC
    SBC P2X
    JSR ABS
    CMP #SCAN_R
    BCS dg_next
    LDA OY,X
    SEC
    SBC P2Y
    JSR ABS
    CMP #SCAN_R
    BCS dg_next
    STX SLOT
    JSR DG_SIM
    LDX SLOT
dg_next:
    DEX
    BPL dg_loop
    LDA BEST_T
    CMP #$FF
    BNE dg_0
    LDA #0
    STA DG_ROT
    RTS
dg_0:
    LDA P2X                 ; dodging but not moving: try another direction
    CMP LASTX
    BNE dg_0b
    LDA P2Y
    CMP LASTY
    BNE dg_0b
    INC DG_ROT
dg_0b:
    LDA DG_ROT
    AND #$07
    TAY
    LDA rot_tab,Y
    CLC
    ADC BEST_DIR
    CMP #9
    BCC dg_0c
    SBC #8
dg_0c:
    TAY
    LDA dir_pad,Y
    LDY P2Y                 ; not too low (jeep 1's scrolling) or off the sides
    CPY #DODGE_YMAX
    BCC dg_2
    AND #$FB
dg_2:
    LDY P2X
    CPY #DODGE_XMIN
    BCS dg_3
    AND #$FD
dg_3:
    CPY #DODGE_XMAX
    BCC dg_4
    AND #$FE
dg_4:
    TAY
    BEQ dg_x
    STA PAD
dg_x:
    RTS

; object SLOT (in X): closest approach to jeep 2 within SIM_STEPS steps of 2 frames
DG_SIM:
    LDA OXL,X
    STA SXL
    LDA OX,X
    STA SXH
    LDA OYL,X
    STA SYL
    LDA OY,X
    STA SYH
    LDA OVXL,X              ; 4 frames per step
    ASL A
    STA VXL
    LDA OVXH,X
    ROL A
    ASL VXL
    ROL A
    STA VXH
    LDA OVYL,X
    ASL A
    STA VYL
    LDA OVYH,X
    ROL A
    ASL VYL
    ROL A
    STA VYH
    LDA #$FF
    STA DPREV
    LDY #0
ds_loop:
    LDA SXH
    SEC
    SBC P2X
    JSR ABS
    STA ADX
    LDA SYH
    SEC
    SBC P2Y
    JSR ABS
    STA ADY
    JSR DIST
    CMP DPREV
    BCS ds_back             ; moving away again: the previous step was the closest
    STA DPREV
    CPY #SIM_STEPS
    BCS ds_at
    INY
    LDA SXL
    CLC
    ADC VXL
    STA SXL
    LDA SXH
    ADC VXH
    STA SXH
    LDA SYL
    CLC
    ADC VYL
    STA SYL
    LDA SYH
    ADC VYH
    STA SYH
    JMP ds_loop
ds_back:
    DEY
    LDA SXL
    SEC
    SBC VXL
    STA SXL
    LDA SXH
    SBC VXH
    STA SXH
    LDA SYL
    SEC
    SBC VYL
    STA SYL
    LDA SYH
    SBC VYH
    STA SYH
ds_at:
    LDA OFLG,X              ; does it hit? (shots: machine gun passes through, flags bit 6)
    AND #$40
    BEQ ds_big
    LDA DPREV
    CMP #HIT_SHOT
    BCS ds_no
    BCC ds_hit
ds_big:
    LDA DPREV
    CMP #HIT_BIG
    BCS ds_no
ds_hit:
    CPY BEST_T              ; the soonest one decides
    BCC ds_yes
ds_no:
    RTS
ds_yes:
    STY BEST_T
    LDA DPREV
    CMP #4
    BCC ds_head
    LDA SXH                 ; away from where it passes: octant to it + 4
    SEC
    SBC P2X
    JSR ABS
    STA ADX
    LDA SYH
    SEC
    SBC P2Y
    JSR ABS
    STA ADY
    LDA PAD
    PHA
    LDA SXH
    LDY SYH
    JSR OCTANT
    CLC
    ADC #4
    BNE ds_dir
ds_head:
    LDA OX,X                ; head-on: sideways to the line from it to jeep 2
    SEC
    SBC P2X
    JSR ABS
    STA ADX
    LDA OY,X
    SEC
    SBC P2Y
    JSR ABS
    STA ADY
    LDA PAD
    PHA
    LDA OX,X
    LDY OY,X
    JSR OCTANT
    CLC
    ADC #2
    CMP #9
    BCC ds_h1
    SBC #8
ds_h1:
    STA BEST_DIR
    TAY                     ; of the two sides, the one towards the middle of the screen
    LDA dir_pad,Y
    LDY P2X
    BMI ds_h2
    AND #$02                ; left half: not leftwards
    BPL ds_h3
ds_h2:
    AND #$01                ; right half: not rightwards
ds_h3:
    BEQ ds_h4
    LDA #4
ds_h4:
    CLC
    ADC BEST_DIR
ds_dir:
    CMP #9
    BCC ds_d1
    SBC #8
ds_d1:
    STA BEST_DIR
    PLA
    STA PAD
ds_x:
    RTS

; escape direction turns for DG_ROT 0-7: 0, +1, -1, +2, -2, +3, -3, +4
rot_tab:
    .db 0, 1, 7, 2, 6, 3, 5, 4

; pad bits for directions 0-8 (1 = up, clockwise)
dir_pad:
    .db $00, $08, $09, $01, $05, $04, $06, $02, $0A

; Every frame: move the trail with the screen. The game scrolls up by INC $58/$59/$44 ($44
; wraps $EF -> 0, $E7A2) and back by DEC; sideways by DEC $56/$57 + INC $40 ($E7DA) or the
; reverse. Anything bigger than 4 px is a new stage or the AI just switched on: drop the trail.
TR_SCROLL:
    LDA SCRY
    SEC
    SBC LAST44
    CMP #$11
    BNE ts_1
    LDA #1
ts_1:
    CMP #$EF
    BNE ts_2
    LDA #$FF
ts_2:
    STA ADY
    LDA SCRY
    STA LAST44
    LDA LAST40
    SEC
    SBC SCRX
    STA ADX
    LDA SCRX
    STA LAST40
    LDA ADY
    CLC
    ADC #4
    CMP #9
    BCS ts_drop
    LDA ADX
    CLC
    ADC #4
    CMP #9
    BCS ts_drop
    LDX TR_N
    BEQ ts_x
ts_loop:
    DEX
    LDA TRX,X
    CLC
    ADC ADX
    STA TRX,X
    LDA TRY,X
    CLC
    ADC ADY
    STA TRY,X
    TXA
    BNE ts_loop
ts_x:
    RTS
ts_drop:
    LDA #0
    STA TR_N
    RTS

; drop the oldest trail point
TR_POP:
    LDX #0
tp_loop:
    LDA TRX+1,X
    STA TRX,X
    LDA TRY+1,X
    STA TRY,X
    INX
    CPX #TR_MAX-1
    BCC tp_loop
    DEC TR_N
    RTS

; C set if jeep 1 is driving (has lives and state 1)
P1_OK:
    LDA LIV1
    BEQ p1_no
    LDA P1ST
    CMP #1
    BNE p1_no
    SEC
    RTS
p1_no:
    CLC
    RTS

; A = |A| (A = difference, C = borrow flag from SBC)
ABS:
    BCS abs_x
    EOR #$FF
    ADC #1
abs_x:
    RTS

; A = max(ADX, ADY)
DIST:
    LDA ADX
    CMP ADY
    BCS dist_x
    LDA ADY
dist_x:
    RTS

; A = P1X + SIDE_DX if within X_MAX (C clear), else C set
RIGHT_OF:
    LDA P1X
    CLC
    ADC #SIDE_DX
    BCS ro_no
    CMP #X_MAX
    BCS ro_no
    CLC
    RTS
ro_no:
    LDA P1X
    SEC
    RTS

; A = P1X - SIDE_DX if within X_MIN (C clear), else C set
LEFT_OF:
    LDA P1X
    SEC
    SBC #SIDE_DX
    BCC lo_no
    CMP #X_MIN
    BCC lo_no
    CLC
    RTS
lo_no:
    LDA P1X
    SEC
    RTS

; direction 1-8 (1 up, clockwise) from jeep 2 to (A, Y); 0 = same spot. Uses ADX/ADY.
OCTANT:
    STY PAD
    LDY #1                  ; x sign + 1
    CMP P2X
    BEQ oc_1
    LDY #2
    BCS oc_1
    LDY #0
oc_1:
    LDA ADX                 ; mostly vertical: x sign 0
    ASL A
    BCS oc_2
    CMP ADY
    BCS oc_2
    LDY #1
oc_2:
    TYA
    ASL A
    STA TYP
    TYA
    CLC
    ADC TYP                 ; (x sign + 1) * 3
    STA TYP
    LDY #1
    LDA PAD
    CMP P2Y
    BEQ oc_3
    LDY #2
    BCS oc_3
    LDY #0
oc_3:
    LDA ADY                 ; mostly horizontal: y sign 0
    ASL A
    BCS oc_4
    CMP ADX
    BCS oc_4
    LDY #1
oc_4:
    TYA
    CLC
    ADC TYP
    TAY
    LDA oct_tab,Y
    RTS
oct_tab:
    .db 8, 7, 6, 1, 0, 5, 2, 3, 4
"""

# (CPU address, original bytes, new bytes or the name of a routine to JSR to), fixed bank
PATCHES = [
    (0xC98F, bytes.fromhex('A5 1D 29 04'), 'PADHOOK'),
    (0xC550, bytes.fromhex('20 B8 C8'), 'STAGE_MENU'),
    (0xC6A3, bytes.fromhex('20 F9 C9'), 'NEW_GAME'),
    (0xDCAF, bytes.fromhex('A5 31 18 65 32'), 'GO_CHECK'),
    (0xC82F, bytes.fromhex('E6 30 A5 30'), 'NEXT_STAGE'),
]


def off(bank, addr):
    if addr >= 0xC000:
        bank = 7
    return 0x10 + bank * 0x4000 + (addr & 0x3FFF)


def write(rom, bank, addr, old, new):
    o = off(bank, addr)
    if rom[o:o + len(old)] != old:
        sys.exit(f'bank {bank} ${addr:04X}: expected {old.hex(" ")}, found '
                 f'{rom[o:o + len(old)].hex(" ")} (wrong ROM revision?)')
    rom[o:o + len(new)] = new


def apply(rom):
    speedup.apply(rom)
    syms = dict(RAM, **GAME, **TUNE)
    ai, ai_syms = assemble(AI, AI_ORG, syms)
    if AI_ORG + len(ai) > AI_END:
        sys.exit(f'AI code too big: {len(ai)} bytes')
    syms['AI_THINK'] = ai_syms['AI_THINK']
    fixed, fixed_syms = assemble(FIXED, FIXED_ORG, syms)
    if FIXED_ORG + len(fixed) > FIXED_END:
        sys.exit(f'fixed-bank code too big: {len(fixed)} bytes')
    write(rom, AI_BANK, AI_ORG, b'\xFF' * len(ai), ai)
    write(rom, 7, FIXED_ORG, b'\xFF' * len(fixed), fixed)
    for addr, old, new in PATCHES:
        if isinstance(new, str):
            t = fixed_syms[new]
            new = bytes([0x20, t & 0xFF, t >> 8]) + b'\xEA' * (len(old) - 3)
        write(rom, 7, addr, old, new)
    return {**ai_syms, **fixed_syms}, (len(fixed), len(ai))


def main():
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(
        os.path.dirname(src) or '.', 'Jackal (Wingman).nes')
    rom = bytearray(open(src, 'rb').read())
    if len(rom) != ROM_SIZE or zlib.crc32(rom) != ROM_CRC:
        sys.exit(f'Expected Jackal (USA).nes: {ROM_SIZE} bytes, CRC32 {ROM_CRC:08X}.')
    syms, (nfixed, nai) = apply(rom)
    open(dst, 'wb').write(rom)
    print(f'{dst}: {nfixed} bytes at ${FIXED_ORG:04X}, {nai} bytes in bank {AI_BANK} at ${AI_ORG:04X}')
    if os.environ.get('JK_SYMS'):
        for k, v in sorted(syms.items(), key=lambda kv: kv[1]):
            if v >= 0x8000:
                print(f'  {k} ${v:04X}')


if __name__ == '__main__':
    main()
