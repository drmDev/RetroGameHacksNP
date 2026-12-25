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

WEAPON OVERFLOW (v1.2). Weapon level $50,X (0-3). It goes up on picking up a flashing prisoner
($E581: $06A0,X bit 0 -> $E59A, then $33 = min(3, $50 + $51) at $E5A7) and when the 4th, 9th and
15th prisoner of a player ($60,X, BCD) gets off at the landing zone ($E9C5 -> $E9D1, sound $21);
a death zeroes it ($ECA3); bonus item $51 sets it to 3 ($E5E0). Both upgrade sites now call
WPN_UP (fixed bank): with the CPU partner on, an upgrade a jeep at level 3 can't use goes to the
other jeep if it is driving and below 3 (so jeep 1's extras power up the CPU jeep, and the
other way round). With two humans, or 1 PLAYER, nothing changes.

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
them unwritten. $07D4-$07DF (AI per-think values, CALM_T, WF_PREF, STUCK_N, DG_ROT), after
the PPU buffer ($0770 + index $21, at most $07D2 seen; the high score starts at $07E0; checked unwritten in every stage). Per frame: the game's
zero-page scratch $00-$03, $06-$0B, $10-$12, $16, $17 (every routine sets them before use; the
pad read keeps $04/$05), and $0C-$0F, which PADHOOK saves and restores. NOT FREE: object slots $1A-$1F of the $20-wide rows ($05x0): never
written in play, but data kept there made the frame's game logic run into a BRK.

AI_THINK (bank 0): aggressive and simple (v1.2; v1.1 followed a trail of jeep 1's positions
and dodged everything, and stayed back). It thinks every other frame (TICK odd: the previous
buttons, BTN, again). With jeep 2 not driving ($0531 != 1) or out of lives it presses nothing
(so never A+B: it doesn't take jeep 1's lives; jeep 1 may still take one of its lives with A+B).
PADHOOK saves $0C-$0F (the AI's terrain scratch) on the stack around the call.
- WARP: pad 1 Select (TP_REQ), or jeep 2 far from jeep 1 (FAR_DX/FAR_DY px apart, or below
  Y $B0 while jeep 1 waits to scroll) for FAR_TIME think frames: jeep 2 jumps onto jeep 1's
  spot ($56/$58 into $57/$59 and $05B1/$0571, facing $64 into $63/$65) and blinks for WARP_INV
  frames (invincible, $53). Only while jeep 1 is driving.
- HOME (nothing to fight): SIDE_DX px beside jeep 1 (the side jeep 2 is on, or the other near
  a screen edge) and FOLLOW_DY px lower, kept between Y Y_MIN and Y_MAX (below Y $B0 jeep 2
  would hold jeep 1's scrolling). Jeep 1 out of lives: up to Y ALONE_Y (scrolling the screen)
  alone. Jeep 1 dying: stay. Carrying prisoners ($55, not yet at the zone $5B) with the
  landing zone ($3F) on screen: the landing zone.
- SCAN of slots 0-$0F: machine gun (B, every 4th frame) when any enemy is above within MG_DX
  px sideways; the target is the nearest enemy (not a shot: flags bit 6 clear; not a
  prisoner/item/landing zone) within LEASH px (half a screen) of jeep 1.
- ATTACK: grenade (A, every 8th frame) when the target is in the facing direction ($65)
  within GREN_D. Foot soldiers (type < 5) are run over: drive at them. Anything else: drive to
  GUN_DY px below it (in line for the machine gun and an upward grenade), or, when that would
  be below Y_MAX, SIDE_OFF px beside it on its row; never above Y_TOP. There, turn to it
  (facing only turns while driving).
- NAV (to the target): the game's terrain map, read like its own wheel probes do (TERRAIN, a
  copy of $E2EF-$E365: pages $0300/$0400 by x + $40, 8 bytes a row of 8 px from $4F, 2 bits
  per 8 px; 0 open, 1 solid, 2 water/trees, 3 stage 4's tall grass, passable there only).
  FREE(dir) tests three points LOOK px ahead of the game's own probe points for that direction
  ($EA5B), and the screen bounds X_LO-X_HI, Y_LO-Y_HI (Y_HI keeps jeep 2 above jeep 1's
  scrolling line). Drive straight at the target if FREE, else up to 45 degrees off (the side
  WF_PREF first). Turned 90+ degrees: follow the wall (a "bug" algorithm): each think, try
  turning back into the wall (-90, -45), then straight on, then away (+45..+135); stop
  following once the straight way is FREE and the target is nearer than where the wall began
  (WF_D), or after WF_TIME thinks. Within NEAR_D px but blocked: arrived.
- GIVE UP (a follow timeout, or STUCK_TIME thinks wanting to move without moving): try the
  other side next time (WF_PREF); STUCK_WARP of these in a row: stop chasing enemies for
  CALM_TIME thinks (one behind a wall), or, already on the way back, warp to jeep 1 unless
  within CATCH_D px of it.
- DODGE (bare minimum, last, overriding the steering): enemy shots (flags bit 6) within
  SCAN_R px, anything else dangerous only within CLOSE_R px (soldiers, prisoners, items and
  contact-free objects never). Each is moved along its velocity (Y $05E0.$0600, X
  $0620.$0640, signed 8.8 px/frame) in 4-frame steps up to SIM_STEPS to its closest approach
  (Chebyshev). Under HIT_SHOT px (shots) or HIT_BIG px (others) the soonest decides: drive
  away from the point where it passes, or, head-on (under 4 px), sideways to its line, towards
  the screen's middle. Not below DODGE_YMAX or past DODGE_XMIN/XMAX. Dodging without moving (a
  wall) turns the escape direction by DG_ROT each think: 0, +1, -1, +2, -2, ... octants.
Tested headless with a Lua driver for jeep 1 (Up + fire, sidestepping when blocked; jeep 1
invincible) from the start of each of the 6 stages, 12000 frames each: jeep 2 lost 1 life in
all and warped 30 times (v1.1: 0 and 62); it stayed nearer the nearest enemy (mean 75-127 px
against 89-146) and threw 2-9 times as many grenades. Scores ($07E4 jeep 1, $07E8 jeep 2, BCD)
depend mostly on how far the scripted jeep 1 gets, so they compare badly between builds.
The AI costs ~1200-1650 cycles a frame on average, as v1.1 did.
SPEED-UPS. speedup.py (applied first) makes the sprite builder (bank 1 $8008), the terrain
lookup ($E323) and a divide ($F411) faster with identical results: less slowdown. It uses
bank 1 $BC20- and the fixed bank from $FF90 (so FIXED_END here is $FF90).

Notes:
Object slots $1A-$1F look unused, but writing there crashes the game.
Testing: the scripted jeep 1 of tools/jackal/aitest gets stuck early in most stages, so compare builds on deaths,
warps and enemy distance, not on score.
"""
import os
import sys
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools', 'common'))
from asm6502 import assemble  # noqa: E402

import speedup  # noqa: E402

ROM_SIZE = 0x10 + 8 * 0x4000
ROM_CRC = 0xB9950F4D

FIXED_ORG, FIXED_END = 0xFDD1, speedup.FIXED_ORG   # bank 7, $FF up to speedup.py's code
AI_BANK, AI_ORG, AI_END = 0, 0xB480, 0xC000

RAM = dict(
    # persistent: bottom of the stack page (BTN is per-frame, HELI_X/BEST_* per think)
    AI_OFF=0x0100, P2_PREV=0x0101, TP_REQ=0x0102, FAR_T=0x0103, STUCK_T=0x0104,
    WF_DIR=0x0105, WF_SIDE=0x0106, WF_T=0x0107, LASTX=0x0108, LASTY=0x0109, TICK=0x010A,
    WF_D=0x010B, BEST_DIR=0x010C, HELI_X=0x010D, BTN=0x010E, BEST_T=0x010F,
    # the end of the PPU buffer page (the buffer at $0770 ends by $07D2): per think except
    # CALM_T, WF_PREF, STUCK_N, DG_ROT
    GOAL=0x07D4, GDIST=0x07D5, CAND=0x07D6, KIDX=0x07D7, FR_N=0x07D8, PX=0x07D9,
    CALM_T=0x07DA, ALN_T=0x07DB, WF_PREF=0x07DC, ALN_O=0x07DD, STUCK_N=0x07DE, DG_ROT=0x07DF,
    # stage select: the stage (0-5) picked on the title screen
    STAGE_SEL=0x07D3,
    # per-frame: the game's zero-page scratch
    TX=0x00, TY=0x01, ALN_D=0x02, ALN_X=0x03, TYP=0x09, T_X=0x0C, T_PG=0x0D, T_R=0x0E,
    FR_I=0x0F, ADX=0x10, ADY=0x11, PAD=0x12, ALN_Y=0x16, HELI_Y=0x17,
    # dodge pass (after the steering: these were the scan's)
    SLOT=0x00, SXL=0x02, SXH=0x03, SYL=0x06, SYH=0x07, VXL=0x08, VXH=0x0A, VYL=0x0B,
    VYH=0x16, DPREV=0x17,
)

GAME = dict(
    PAD2=0x05, STATE=0x18, NPLAY=0x22, MODE=0x1D, BANK=0x27, SETBANK=0xC3B5,
    P1X=0x56, P2X=0x57, P1Y=0x58, P2Y=0x59, LIV1=0x31, LIV2=0x32, INV2=0x53,
    WANT2=0x63, FACE1=0x64, FACE2=0x65, CARRY2=0x55, HELI2=0x5B,
    SCRX=0x40, SCRY=0x44, MAPROW=0x4F, STAGE=0x30, PRESS1=0xF5, PAD1=0x04, HELD1=0xF1, PAUSE=0x25, PPUBUF=0x0770, PPUIDX=0x21,
    TITLE_TIMER=0xC8B8, TIMER_RESET=0xC9E5, NEW_GAME_INIT=0xC9F9,
    WLEV=0x50, P1ST=0x0530, P2ST=0x0531, P1XO=0x05B0, P1YO=0x0570, START_LIVES=5, P2XO=0x05B1, P2YO=0x0571,
    OTYPE=0x0720, OACT=0x0520, OFLG=0x0730, OX=0x05A0, OY=0x0560, OXL=0x05C0, OYL=0x0580,
    OVYH=0x05E0, OVYL=0x0600, OVXH=0x0620, OVXL=0x0640,
)

TUNE = dict(
    FAR_DX=0x98, FAR_DY=0x90, FAR_TIME=75, WARP_INV=0x40,
    MG_DX=0x0C, GREN_D=0x60, LEASH=0x80, GUN_DY=0x38, SIDE_OFF=0x40, Y_TOP=0x30,
    SIDE_DX=0x20, FOLLOW_DY=0x10, Y_MIN=0x68, Y_MAX=0xA8, X_MIN=0x28, X_MAX=0xD8,
    DZ=4, NEAR_D=0x14, CATCH_D=0x30, STUCK_TIME=8, STUCK_WARP=3, WF_TIME=50, LOOK=6,
    X_LO=0x0C, X_HI=0xF4, Y_LO=0x20, Y_HI=0xB4,
    SCAN_R=0x30, CLOSE_R=0x20, CALM_TIME=60, HIT_SHOT=0x0E, HIT_BIG=0x18, SIM_STEPS=4, DODGE_YMAX=0xB0, DODGE_XMIN=0x14, DODGE_XMAX=0xEC,
    ALONE_Y=0x50,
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
    LDX #3                  ; the AI's terrain scratch $0C-$0F: kept for the game
ph_sv:
    LDA $0C,X
    PHA
    DEX
    BPL ph_sv
    JSR AI_THINK
    STA PAD2
    LDX #0
ph_ld:
    PLA
    STA $0C,X
    INX
    CPX #4
    BCC ph_ld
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

; weapon upgrade for player A (flashing prisoner $E59A, 4th/9th/15th prisoner delivered $E9D1):
; a player already at the top level (3) passes it to the CPU partner's jeep (or the CPU jeep
; to jeep 1) if that one is driving and not at the top. C clear: someone got it (the callers
; play the sound / recompute $33). X and Y kept.
WPN_UP:
    PHA
    TXA
    PHA
    TYA
    PHA
    TSX
    LDY $0103,X
    LDA WLEV,Y
    CMP #3
    BCC wu_give
    LDA NPLAY
    BEQ wu_none
    LDA AI_OFF
    BNE wu_none
    TYA
    EOR #1
    TAY
    LDA LIV1,Y
    BEQ wu_none
    LDA P1ST,Y
    CMP #1
    BNE wu_none
    LDA WLEV,Y
    CMP #3
    BCS wu_none
wu_give:
    ADC #1
    STA WLEV,Y
    CLC
    BCC wu_x
wu_none:
    SEC
wu_x:
    PLA
    TAY
    PLA
    TAX
    PLA
    RTS
"""

AI = """
AI_THINK:
    INC TICK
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
    STA WF_DIR
    RTS

ai_alive:
    JSR P1_OK
    BCS ai_p1
    LDA #0
    STA TP_REQ
    STA FAR_T
    JMP ai_home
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
    BEQ ai_home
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
    STA WF_DIR

; ---- with nothing to fight: beside jeep 1, or up the screen alone, or stay
ai_home:
    LDA P2X
    STA TX
    LDA P2Y
    STA TY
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

; ---- scan the objects: machine gun at anything above, the nearest enemy within LEASH of
; jeep 1 to go for, the landing zone
ai_scan:
    LDA #$FF
    STA ALN_D
    LDA #0
    STA HELI_Y
    LDX #$0F
sc_loop:
    LDA OTYPE,X
    AND #$7F
    BEQ sc_skip
    STA TYP
    LDA OACT,X
    BMI sc_skip
    AND #$7F
    BEQ sc_skip
    LDA TYP
    CMP #$3F
    BEQ sc_heli0
    CMP #$16                ; prisoners and items: not targets
    BEQ sc_skip
    CMP #$44
    BEQ sc_skip
    CMP #$50
    BCC sc_en
    CMP #$53
    BCC sc_skip
sc_en:
    LDA OFLG,X              ; shots (machine gun passes through): not targets
    AND #$40
    BEQ sc_en1
sc_skip:
    JMP sc_next
sc_heli0:
    JMP sc_heli
sc_en1:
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
    LDA OY,X                ; machine gun: above, within MG_DX sideways
    CMP P2Y
    BCS sc_lea
    LDA ADX
    CMP #MG_DX
    BCS sc_lea
    LDA BTN
    ORA #$40
    STA BTN
sc_lea:
    JSR P1_OK               ; on the leash: within LEASH px of jeep 1
    BCC sc_near
    LDA OX,X
    SEC
    SBC P1X
    JSR ABS
    CMP #LEASH
    BCS sc_next
    LDA OY,X
    SEC
    SBC P1Y
    JSR ABS
    CMP #LEASH
    BCS sc_next
sc_near:
    JSR DIST
    CMP ALN_D
    BCS sc_next
    STA ALN_D
    LDA OX,X
    STA ALN_X
    LDA OY,X
    STA ALN_Y
    LDA TYP
    STA ALN_T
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
    LDA CALM_T              ; gave up on a target: leave them alone for a while
    BEQ sc_d1
    DEC CALM_T
    BNE sc_d2
sc_d1:
    LDA ALN_D
    CMP #$FF
    BNE tg_enemy
sc_d2:
    LDA HELI_Y              ; nothing to fight: the landing zone while carrying prisoners
    BEQ tg_nav
    LDA CARRY2
    BEQ tg_nav
    LDA HELI2
    BNE tg_nav
    LDA HELI_X
    STA TX
    LDA HELI_Y
    STA TY
tg_nav:
    JSR NAV
    JMP ai_stuck

; ---- attack: grenade when facing it within GREN_D; foot soldiers: run them over; the rest:
; GUN_DY px below it (machine gun, grenades up), or SIDE_OFF px beside it when that is too low
tg_enemy:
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
    STA ALN_O
    CMP FACE2
    BNE tg_0
    LDA ALN_D
    CMP #GREN_D
    BCS tg_0
    LDA BTN
    ORA #$80
    STA BTN
tg_0:
    LDA ALN_X
    STA TX
    LDA ALN_Y
    STA TY
    LDA ALN_T
    CMP #5
    BCC tg_go               ; foot soldier: at it
    LDA ALN_Y
    CLC
    ADC #GUN_DY
    BCS tg_side
    CMP #Y_MAX
    BCS tg_side
    STA TY
    BCC tg_top
tg_side:
    LDA ALN_Y               ; same row (not below Y_MAX), on jeep 2's side if there is room
    CMP #Y_MAX
    BCC tg_s0
    LDA #Y_MAX
tg_s0:
    STA TY
    LDA P2X
    CMP ALN_X
    BCC tg_sl
tg_sr:
    LDA ALN_X
    CLC
    ADC #SIDE_OFF
    BCS tg_sl2
    CMP #X_MAX
    BCS tg_sl2
    STA TX
    BCC tg_top
tg_sl:
    LDA ALN_X
    SEC
    SBC #SIDE_OFF
    BCC tg_sr2
    CMP #X_MIN
    BCC tg_sr2
    STA TX
    BCS tg_top
tg_sr2:
    LDA ALN_X               ; no room on the left either: the right, clamped
    CLC
    ADC #SIDE_OFF
    BCC tg_s1
    LDA #X_MAX
tg_s1:
    STA TX
    BCS tg_top
    BCC tg_top
tg_sl2:
    LDA ALN_X               ; no room on the right: the left, clamped
    SEC
    SBC #SIDE_OFF
    BCS tg_s2
    LDA #X_MIN
tg_s2:
    STA TX
tg_top:
    LDA TY
    CMP #Y_TOP
    BCS tg_go
    LDA #Y_TOP
    STA TY
tg_go:
    JSR NAV
    LDA PAD                 ; there and not facing it: turn to it
    BNE ai_stuck
    LDA ALN_O
    BEQ ai_stuck
    CMP FACE2
    BEQ ai_stuck
    TAY
    LDA dir_pad,Y
    STA PAD

; ---- wanting to move but not moving for STUCK_TIME thinks: give up (as a follow timeout)
ai_stuck:
    LDA PAD
    BEQ st_moved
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
    JSR GIVE_UP
st_moved:
    LDA #0
    STA STUCK_T
st_last:
    JSR DODGE
    LDA P2X
    STA LASTX
    LDA P2Y
    STA LASTY

; ---- buttons: machine gun every 4th frame, grenade every 8th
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

; the way round didn't work: the other side next time; STUCK_WARP of these in a row: warp
GIVE_UP:
    LDA #0
    STA WF_DIR
    STA STUCK_T
    LDA WF_PREF
    EOR #$80
    STA WF_PREF
    INC STUCK_N
    LDA STUCK_N
    CMP #STUCK_WARP
    BCC gu_x
    LDA #0
    STA STUCK_N
    LDA CALM_T              ; after an enemy: stop chasing for CALM_TIME thinks
    BNE gu_warp
    LDA ALN_D
    CMP #$FF
    BEQ gu_warp
    LDA #CALM_TIME
    STA CALM_T
    RTS
gu_warp:
    JSR P1_OK               ; else (on the way back to jeep 1) warp, unless near it already
    BCC gu_x
    LDA P1X
    SEC
    SBC P2X
    JSR ABS
    CMP #CATCH_D
    BCS gu_w1
    LDA P1Y
    SEC
    SBC P2Y
    JSR ABS
    CMP #CATCH_D
    BCC gu_x
gu_w1:
    LDA #1
    STA TP_REQ
gu_x:
    RTS

; ---- PAD = the way to (TX, TY) (0 there). Straight at it when the way is clear, else up to
; 45 degrees off; turned 90 or more by walls: follow the wall (keep turning back towards it)
; until the way to the target is clear and it is nearer than where the wall began, or
; WF_TIME thinks.
NAV:
    LDA #0
    STA PAD
    LDA TX
    SEC
    SBC P2X
    JSR ABS
    STA ADX
    LDA TY
    SEC
    SBC P2Y
    JSR ABS
    STA ADY
    CMP #DZ
    BCS nv_go
    LDA ADX
    CMP #DZ
    BCS nv_go
    LDA #0                  ; there
    STA WF_DIR
    STA STUCK_N
    RTS
nv_go:
    JSR DIST
    STA GDIST
    LDA TX
    LDY TY
    JSR OCTANT
    STA GOAL
    LDA GDIST               ; nearly there but blocked: there is near enough
    CMP #NEAR_D
    BCS nv_go1
    LDA GOAL
    JSR FREE
    BCC nv_go1
    LDA #0
    STA WF_DIR
    STA STUCK_N
    RTS
nv_go1:
    LDA WF_DIR
    BEQ nv_free
    DEC WF_T
    BNE nv_wf
    JSR GIVE_UP
    JMP nv_free
nv_wf:
    LDA GDIST
    CMP WF_D
    BCS nv_hug
    LDA GOAL
    JSR FREE
    BCS nv_hug
    LDA #0                  ; past it
    STA WF_DIR
    STA STUCK_N
    LDA GOAL
    JMP nv_pad
nv_hug:
    LDA #0
    STA KIDX
nv_h1:
    LDY KIDX
    LDA hug_k,Y
    LDX WF_SIDE
    JSR KTURN
    CLC
    ADC WF_DIR
    JSR WRAP8
    STA CAND
    JSR FREE
    BCC nv_h2
    INC KIDX
    LDA KIDX
    CMP #6
    BCC nv_h1
    LDA WF_DIR              ; boxed in: push on (the stuck check takes over)
    JMP nv_pad
nv_h2:
    LDA CAND
    STA WF_DIR
    JMP nv_pad
nv_free:
    LDA #0
    STA KIDX
nv_f1:
    LDY KIDX
    LDA try_k,Y
    LDX WF_PREF
    JSR KTURN
    CLC
    ADC GOAL
    JSR WRAP8
    STA CAND
    JSR FREE
    BCC nv_f2
    INC KIDX
    LDA KIDX
    CMP #7
    BCC nv_f1
    LDA GOAL                ; all blocked: push on
    JMP nv_pad
nv_f2:
    LDY KIDX
    CPY #3
    BCC nv_f3
    LDA try_s,Y             ; turned 90+ degrees: follow the wall on the turned side
    EOR WF_PREF
    STA WF_SIDE
    LDA CAND
    STA WF_DIR
    LDA GDIST
    STA WF_D
    LDA #WF_TIME
    STA WF_T
nv_f3:
    LDA CAND
nv_pad:
    TAY
    LDA dir_pad,Y
    STA PAD
    RTS

; turns (octants) to try: towards the target first, then the preferred side; signs (bit 7)
try_k:
    .db 0, 1, 7, 2, 6, 3, 5
try_s:
    .db 0, 0, 0, 0, $80, 0, $80
; following a wall on the side opposite WF_SIDE: into it first, then away
hug_k:
    .db 6, 7, 0, 1, 2, 3

; A = turn A (0-7), negated when X has bit 7 set
KTURN:
    CPX #$80
    BCC kt_x
    EOR #$FF
    CLC
    ADC #9
    AND #$07
kt_x:
    RTS

; A = 1-8 from 1-15 (direction + turn)
WRAP8:
    CMP #9
    BCC w8_x
    SBC #8
w8_x:
    RTS

; C clear if jeep 2 can drive LOOK px further in direction A (1-8): PROBES points ahead
; (the game's own wheel probes, $EA5B, moved LOOK px on) are open ground (terrain 0; 3 is
; stage 4's tall grass), on screen and above Y_LOW (jeep 1's scrolling).
FREE:
    SEC
    SBC #1
    STA FR_I
    ASL A
    ADC FR_I
    ASL A                   ; (dir - 1) * 6
    TAX
    LDA #3
    STA FR_N
fr_lp:
    LDA P2X
    CLC
    ADC prb,X
    CMP #X_LO
    BCC fr_bl
    CMP #X_HI
    BCS fr_bl
    STA PX
    LDA P2Y
    CLC
    ADC prb+1,X
    CMP #Y_HI
    BCS fr_bl
    CMP #Y_LO
    BCC fr_bl
    TAY
    LDA PX
    JSR TERRAIN
    BEQ fr_ok
    CMP #3
    BNE fr_bl
    LDA STAGE
    CMP #3
    BNE fr_bl
fr_ok:
    INX
    INX
    DEC FR_N
    BNE fr_lp
    CLC
    RTS
fr_bl:
    SEC
    RTS

; terrain (0-3) under screen point (A, Y), read as the game's $E2EF-$E365 does: map pages
; $0300/$0400 (x + $40 carries), 8 bytes a row of 8 px from $4F, 2 bits per 8 px, high first
TERRAIN:
    CLC
    ADC SCRX
    STA T_X
    LDA #0
    ROL A
    STA T_PG
    LDA SCRY
    AND #$07
    STA T_R
    TYA
    SEC
    SBC T_R
    AND #$F8
    CLC
    ADC MAPROW
    CLC
    ADC #8
    STA T_R
    LDA T_X
    LSR A
    LSR A
    LSR A
    LSR A
    LSR A
    CLC
    ADC T_R
    TAY
    LDA T_PG
    BNE te_hi
    LDA $0300,Y
    JMP te_f
te_hi:
    LDA $0400,Y
te_f:
    STA T_R
    LDA T_X
    AND #$18
    LSR A
    LSR A
    LSR A
    TAY
    LDA T_R
te_sh:
    CPY #3
    BCS te_x
    LSR A
    LSR A
    INY
    BNE te_sh
te_x:
    AND #$03
    RTS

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
    LDA OFLG,X              ; contact flag (bit 7) clear
    BMI dg_next
    LDY #SCAN_R             ; enemy shots (bit 6) within SCAN_R px, anything else CLOSE_R
    AND #$40
    BNE dg_r
    LDY #CLOSE_R
dg_r:
    STY ADX
    LDA OX,X
    SEC
    SBC P2X
    JSR ABS
    CMP ADX
    BCS dg_next
    LDA OY,X
    SEC
    SBC P2Y
    JSR ABS
    CMP ADX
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


def probes(look):
    """.db table for FREE: per direction 1-8, three (dx, dy) points: the game's two wheel
    probes ($EA5B) and the point between them, moved look px on in that direction."""
    game = [(-4, -8, 4, -8), (0, -6, 6, 0), (8, -4, 8, 4), (6, 0, 0, 6),
            (-4, 8, 4, 8), (-6, 0, 0, 6), (-8, -4, -8, 4), (-6, 0, 0, -6)]
    unit = [(0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1)]
    rows = []
    for (x1, y1, x2, y2), (ux, uy) in zip(game, unit):
        k = look if ux == 0 or uy == 0 else (look * 3 + 3) // 4    # diagonals: ~look / sqrt 2
        pts = [(x1, y1), ((x1 + x2) // 2 + (ux * 3 if ux and uy else 0), (y1 + y2) // 2 + (uy * 3 if ux and uy else 0)), (x2, y2)]
        rows.append(', '.join(f'${(x + ux * k) & 0xFF:02X}, ${(y + uy * k) & 0xFF:02X}' for x, y in pts))
    return 'prb:\n' + ''.join(f'    .db {r}\n' for r in rows)


AI += probes(TUNE['LOOK'])

# (CPU address, original bytes, new bytes or the name of a routine to JSR to), fixed bank
PATCHES = [
    (0xC98F, bytes.fromhex('A5 1D 29 04'), 'PADHOOK'),
    (0xC550, bytes.fromhex('20 B8 C8'), 'STAGE_MENU'),
    (0xC6A3, bytes.fromhex('20 F9 C9'), 'NEW_GAME'),
    (0xDCAF, bytes.fromhex('A5 31 18 65 32'), 'GO_CHECK'),
    (0xC82F, bytes.fromhex('E6 30 A5 30'), 'NEXT_STAGE'),
    # flashing prisoner picked up (Y = player): TYA / JSR WPN_UP, NOPs up to $E5A7 ($33 = levels)
    (0xE59A, bytes.fromhex('B9 50 00 C9 03 B0 06 18 69 01 99 50 00'), (b'\x98', 'WPN_UP', b'')),
    # prisoners delivered (X = player): TXA / JSR WPN_UP / BCS $E9DE (no sound) / NOP NOP
    (0xE9D1, bytes.fromhex('B5 50 C9 03 B0 07 F6 50'), (b'\x8A', 'WPN_UP', b'\xB0\x07')),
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
            new = (b'', new, b'')
        if isinstance(new, tuple):
            pre, name, post = new
            t = fixed_syms[name]
            new = pre + bytes([0x20, t & 0xFF, t >> 8]) + post
            new += b'\xEA' * (len(old) - len(new))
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
