"""Build the 'Flying Jimmy' hack of Double Dragon II - The Revenge (USA) (Rev 1).nes.

Usage: python make_dd2_flyingjimmy.py "<Double Dragon II - The Revenge (USA) (Rev 1).nes>" [output.nes]

2P PLAY A/B start with the computer as player 2 (Jimmy). Pad 2 Start: computer <-> human. Pad 1
Select: warp him to player 1, or bring him back with 3 lives when he is out. Mission select on the
mode menu (Left/Right, only the missions of the chosen difficulty). The Easy Specials patches
(make_dd2_easyspecials.py) are included.

Lives (computer driving): his falls (pits, spikes) cost no life; when he is out he is back at the
next mission; player 1 out of lives takes one of his; if he has none to spare the game is over (he
never plays on alone). With a human player 2 the original rules apply.

ROM. MMC3 (mapper 4), 128 KiB PRG, 128 KiB CHR, nothing free. PRG grows to 256 KiB: the fixed 16 KiB
bank moves to the end, all new code is in 16 KiB bank 8. $FF1D maps 16 KiB bank A at $8000-$BFFF
(every bank's last byte is its number, which the NMI reads back from $BFFF). Gameplay runs with bank
6 mapped. The fixed bank has no free bytes, so the hooks sit in dead code of the Japanese version
(this game tests its region with LDA #$80 / Bxx, so one side of each test never runs).

RAM (X = object 0/1 players, 2/3 enemies (never more than two), 4-6 items; arrays are 9 or 8 apart).
  $3C,X bit 7 active; $43,X state (bit 7 = set up): 0 stand, 1 walk, 3/4/5 ladder up/still/down,
        6 jump, 7 and $23 falling off an edge, 8 jump with a direction, $12 crouch after landing,
        $15-$18 hit, $19 lying, $1A/$1B knocked away, $27 dying on spikes, $35/$39 jump/spin kick,
        $3A flying knee, $7F gone through an exit. Player handlers: table $80A4 (bank 6).
  $4A,X bits 7-6: airborne, hit. $63,X bit 7 = facing left. $77/$80,X x. $92/$9B,X depth (up is
        more; 0 in side-view areas). $AD/$B6,X height. $0359,X terrain piece, $0361,X its type
        (bit 7 = floor with depth; low bits 0 floor, 1 spikes, 6 deadly floor, 7 pit), $0369,X ladder.
        $0325,X vertical speed. $041E,X health.
  $0432/$0433 lives including the current one (the HUD shows one less; 4 at the start, 0 = out).
  $03CC,X respawn: counts to $15, then the player comes back where $D1FF finds room ($D140).
  $34 bit 7 = 2 players, bit 6 = mode B; bit 1 game over. $35 bit 7 paused, bit 6 continue,
        bit 5 mode menu, bit 1 story text. $36/$37 bit 3 = in an exit zone, bits 0-1 = through it (never
        cleared after a lift; state $7F = gone through, $56 = riding).
  $E0/$E1 pressed, $E2/$E3 held (A $80, B $40, Select $20, Start $10, Up 8, Down 4, Left 2, Right 1).
        A attacks to the right, B to the left.
  $0422 area (0-14), $0423 step in the area's script, $0434 mode, $0435 difficulty. Last area by
        difficulty: $94E4 (bank 6) = 2, 12, 15 (never): Practice ends after mission 3, Warrior after
        mission 8, Supreme Master after 9. Missions 1-9 start at areas 0 1 2 3 5 6 7 12 13.
  $D0/$D1 camera x. Free: $0110-$01AF (the stack never goes below $01D7).
  Terrain: bank 4 table $8B21 by area, 5 bytes a piece (outline, height, type).

FLOW. $ED88 main loop: $EEE4 pads and pause, $D9F3 camera, $8825 area script and game over, $FC43...,
  $8020 players. One pass every 2-3 frames. $F3DF mode menu (input in the NMI: $F49F, cursors $F51F).

PATCHES (see HOOKS): what each does is beside it. The camera follows player 1 alone while the
computer drives player 2. An exit normally waits for both brothers: the computer never starts one,
and is put in the exit once player 1 is through it ($43 = $7F).
  $82F5 (bank 6) keeps players on screen and pushes one below it upward; the computer is let off while he
  stands on solid ground ($8352 hook), or he could never reach a ladder player 1 is climbing.
  $0498 (players' sprite tiles, always $40 in play) is set at every area start: mission 9 opens with a scene
  that never sets it, so starting there showed garbage.

STATES worth knowing: $57 = holding an enemy, no timeout (forward attack knees and keeps hold, back attack
  throws). $16-$18 = dizzy: more hits knock an enemy down, and only a knockdown kills one at 0 health.
  Punches reach 19 px. $3C bit 5 = scenery object (Marion in mission 9), not an enemy.

GLITCHES of the original that are fixed (all modes; tools/dub-dragon2/perf/ measures them).
  Half-drawn fighters: the NMI sent the sprite list to the screen every frame, also while $E7A2 was still filling it (up to
  22% of the frames), and swapped its order. DRAWING keeps it out; the screen then shows the last complete list.
  HUD split: the IRQ set the HUD's address at dots 122-164 of a visible line, which left a torn line above the HUD. Now its
  visible writes come in the blank between two lines, and the HUD stays where it was.
  Not fixable: wrong colours in a few px at the left edge. The map is one screen wide, so a 16 px colour block is on both
  edges at once (loading columns later, at $C16D, only moves the fault to the right edge and makes it larger).

PARTNER (bank 8, once per game pass).
  TRAIL notes player 1's jumps, ladders and drops that end on another terrain piece or height (where
  he left the ground and the direction). On another piece, Jimmy walks to that spot and does the same.
  A ladder he follows while player 1 is still on it (LADWALK, bu_both), LAD_GAP px behind, and makes
  way when player 1 turns back.
  Player 1's jumps over a pit, spikes or a deadly floor (type 7, 1, 6 under him on the way) he doesn't copy: he
  waits (still fighting) and warps once player 1 has stood WAITT passes (event type 4). Conveyors, gears (side
  view types 2, 4) and mission 6's vanishing platforms are never safe. In missions 6 and 7 (areas 6-10) he copies no jump
  or drop at all, only ladders.
  On the same piece he fights the nearest enemy, or follows with a dead band so he stands calmly.
  Enemies off the screen, or at its edge without player 1 near them, he leaves alone (ONSCR), and with nobody to fight he
  comes in from the edge: the enemies only come out once nobody waits for them there.
  Side-view areas: he only walks to an enemy on his own piece, so he doesn't step off ledges.
  Mission 4's lower corridor (area 3, piece 2) has a spiked ceiling: height $2B knocks down ($8AEB, bank 4) and takes no
  health. SPIKED: with an enemy near he jumps into it, and does the flying knee as he gets up; the knee hits the ceiling
  too, so he can go on (a knee every ~72 frames).
  CLAWS: the four claws further on in that corridor: he waits in front of one and walks through as it goes up.
  BELTS: mission 4's last room (area 4, two belts, two doors): he walks down off the belt and waits; EXIT takes him along.
  FIGHTING: with an enemy within SEE_J px, PICK chooses the next move (PLAN), and he makes it without waiting. P_KICK and
  P_JUMPS set how often it is the regular jump kick or the punch combo; else a spin kick or a knee: whichever he has done less
  (BAL = spins minus knees really done, counted in BUSY), at random when even (RANDOM is his own; the game's stay as they are).
    0 spin kick: jump, attack at vertical speed 0-2. 1 knee: jump without an attack, knee in the crouch after landing.
    2 jump kick: jump, attack at speed 5-6 or on the way down (4 can still become a spin kick). 3 punches: PUNCHES presses
    beside the enemy; the last ones are the uppercut. A move that comes to nothing within PLAN_T passes is dropped (PT).
  Any crouch (landing, getting up) with an enemy in reach is used for a knee, but never knee after knee, nor when knees are ahead.
  Jumps go forward only over a floor with depth and not into the screen's edge (SIDE_X); otherwise straight up. In the belt room
  only straight up and no knees. In 2P PLAY B hits hurt the other brother: with player 1 in reach (INWAY) only punches.
  Damage: spin kick up to 24, knee ~15, punch ~3.
  GHOST: he never dies on spikes, a deadly floor or in a pit: when he drops below where he stood over one, or the screen's
  edge drags him while he waits at one, he is taken out of play ($3D = 0, HID counts) with his health kept, and put on
  player 1 once that one has stood safely for WAITT / 2 passes (Select: at once).
  Through an exit he is put in the middle of its box, not on player 1. $36/$37 bits 0-1 stay set after a lift: LEAVING looks at the state instead.
  FAR passes away from player 1 without joining him = warp.

Notes:
User's choices: Jimmy fights as aggressively as possible (v1.1's calm partner was dropped; its source is in
commit 859ec90), spin kicks and flying knees about equal, fewer jump kicks and punch combos (PICK, P_KICK,
P_JUMPS). He never plays on alone; 2P PLAY B only has to work.
Testing: a savestate taken while bank 8 runs hangs any other build. Judge the HUD split by the pixels of lines
176-178, not by cycle estimates. A test bot held by an enemy (state $57) must press A and B together.
"""
import os
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'tools', 'common'))
sys.path.insert(0, HERE)
from asm6502 import assemble  # noqa: E402
import make_dd2_easyspecials as easy  # noqa: E402

ROM_CRC = 0x31DDE8D5
NEW_BANK = 8

RAM = dict(
    HUM=0x0110, SEL=0x0111, CONT=0x0112, RAW2=0x0113, AIH=0x0114, OUT=0x0115, WARP=0x0116,
    FAR=0x0117, HEAD=0x0119, TAIL=0x011A, PEND=0x011B, PDIR=0x011C, GND=0x011D,
    DOING=0x011E, MOVX=0x011F, MOVY=0x0120, TGT=0x0121, BEST=0x0122, ATK=0x0123,
    ALT=0x0125, D0=0x0126, D1=0x0127, ADX=0x0128, SGN=0x0129, ADY=0x012A, SGY=0x012B, BURST=0x012C,
    FREE=0x012E,
    # last place player 1 stood, then the ring of 8 events (same order)
    LX=0x0130, LXH=0x0131, LY=0x0132, LZ=0x0133, LZH=0x0134, LPC=0x0135,
    EX=0x0140, EXH=0x0148, EY=0x0150, EZ=0x0158, EZH=0x0160, ETYPE=0x0168, EDIR=0x0170,
    OVER=0x0178, SAFE=0x0179, DRAWING=0x017A, HID=0x017B, GZ=0x017C, GZH=0x017D, HPS=0x017E, CLW=0x017F, CGO=0x0180, KN=0x0181, RND=0x0182,
    # tuning
    EDGE=0x10, EDGE_P1=0x38, HOME=0x30, NEAR_X=0x18, GO_X=0x28, NEAR_Y=0x03, GO_Y=0x0A, SEE=0x70, LEASH=0xA0, HIT_X=0x13, FAR_X=0x90,
    FAR_T=130,
    LAD_GAP=0x28, LAD_MIN=0x18, CEIL_X=0x38, KNEE_X=0x30, DRAG_L=0x17, DRAG_R=0xEE, CLAW_L=8, CLAW_W=24, CLAW_H=12, BELT_Y=0x2A, SPIN_X=0x20,
    LIVES3=4,
    # fighting (see FIGHTING)
    PLAN=0x0185, PT=0x0186, JMPD=0x0187, BAL=0x0188, LST=0x0189,
    P_KICK=64, P_JUMPS=90,  # of 256: jump kicks below P_KICK, punches from there to P_JUMPS
    KNEE_HALF=173,          # half way from P_JUMPS to 256
    PLAN_T=60, PUNCHES=5, PUNCH_CD=4,
    SEE_J=0x58, KNEE_R=0x48, KNEE_Y=8, SIDE_X=0x38, WAY_X=0x40, WAY_Y=0x0C,
    FD7B=0xFD7B, F51F=0xF51F, FEA8=0xFEA8, SOUND=0xFC20,
)

# Pieces for the fixed bank: (address, room, source)
FIXED = [
    (0xF4AE, 18, """
TRAMP:   LDA $BFFF           ; call bank 8, X = function
         PHA
         LDA #8
         JSR $FF1D
         JSR $8000
         JMP $FC2F           ; back to the caller's bank
"""),
    (0xF4C7, 16, """
T_PAD:   LDX #1
         BNE TRAMP
T_MENU:  LDX #2
         BNE TRAMP
T_GAME:  LDX #3
         BNE TRAMP
T_EXIT:  LDX #4
         BNE TRAMP
"""),
    (0xF290, 12, """
T_AREA:  LDX #5
         JMP TRAMP
T_MINIT: LDX #6
         JMP TRAMP
"""),
    (0xEFAF, 20, """
LOSE2:   BNE lo_dec          ; Z = he lies on a deadly floor (type 6), which counts as a fall
LOSE:    CPX #1              ; a fall: the computer's Jimmy keeps his life (N clear)
         BNE lo_dec
         LDA HUM
         BPL lo_rts
lo_dec:  DEC $0432,X
lo_rts:  RTS
SKIPV:   PLA                 ; out of $82F5
         PLA
         RTS
"""),
    (0xEF4C, 10, """
EDGEV:   LDA FREE,X          ; the computer may stand above or below the screen
         BNE SKIPV
         LDA $D2
         CLC
         RTS
"""),
    (0xF278, 12, """
CAM:     LDA $3C             ; N = follow both players
         AND $3D
         AND HUM
         RTS
"""),
    (0xF58C, 17, """
CARD:    LDA $0422           ; new game in a later mission: its title card, not the story
         BEQ ca_st
         BIT $35
         BVS ca_st
         JMP $FAB0
ca_st:   JMP $FAAA
"""),
    (0xFBBA, 12, """
NEXTX:   INX                 ; C clear = look at player X's exit too (not the computer's)
         CPX #2
         BCS nx_rts
         LDA #0
         CMP HUM
nx_rts:  RTS
"""),
    # --- the original's graphics glitches (see GLITCHES in the docstring)
    (0xD0EA, 63, """
SWAP:    LDA $0200,Y         ; the sprite order swap, half as unrolled: makes the room for DRAW and SWAPQ
         PHA
         LDA $0200,X
         STA $0200,Y
         PLA
         STA $0200,X
         INY
         INX
         LDA $0200,Y
         PHA
         LDA $0200,X
         STA $0200,Y
         PLA
         STA $0200,X
         INY
         INX
         TXA
         AND #3
         BNE SWAP
         JMP $D129
DRAW:    LDA #$80            ; the main loop's sprite drawing, marked while it runs
         STA DRAWING
         JSR $E7A2
         ASL DRAWING
dr_rts:  RTS
SWAPQ:   BIT DRAWING         ; NMI: no swap in a list that is being drawn
         BMI dr_rts
         JMP $D0A0
"""),
    (0xEC87, 10, """
DMAQ:    BIT DRAWING         ; NMI: send only finished sprite lists (the screen keeps the last one)
         BMI dq_rts
         JMP $FE52
dq_rts:  RTS
"""),
]

# (16 KiB bank or 'F', address, original, new: (op, label) or bytes, NOPs)
HOOKS = [
    ('F', 0xEEE4, '20 7B FD', ('JSR', 'T_PAD'), 0),            # gameplay pads
    ('F', 0xEB86, '20 1F F5', ('JSR', 'T_MENU'), 0),           # menu cursors (NMI)
    ('F', 0xF3EA, '20 7B FD', ('JSR', 'T_MINIT'), 0),          # menu opens
    ('F', 0xEE28, '20 A8 FE', ('JSR', 'T_GAME'), 0),           # a game starts
    ('F', 0xEE2F, 'D0 05', '10 05', 0),                        # keep $0422 (the menu sets it)
    ('F', 0xED7C, '20 AA FA', ('JSR', 'CARD'), 0),
    ('F', 0xDA02, 'A5 3C 25 3D', ('JSR', 'CAM'), 1),           # camera: one player or two
    ('F', 0xD12B, 'E9 07', 'E9 08', 0),                        # SWAP leaves Y one further
    ('F', 0xED8C, '20 A2 E7', ('JSR', 'DRAW'), 0),
    ('F', 0xEBA0, '20 52 FE', ('JSR', 'DMAQ'), 0),
    ('F', 0xEC1E, '20 A0 D0', ('JSR', 'SWAPQ'), 0),
    ('F', 0xEBFB, 'B9 28 EC', 'B9 2E EC', 0),                  # HUD split: a line earlier, from an unused table...
    ('F', 0xEC2E, 'BC 48 A0 B0', 'B7 48 A0 B0', 0),
    ('F', 0xEC6F, 'A2 0C', 'A2 15', 0),                        # ...and 45 cycles later: between two lines
    # the same for the areas with a moving strip ($F4 = 1-3, mission 5's conveyors): a line earlier, 94 cycles later
    ('F', 0xEC28, 'B8', 'B7', 0),
    ('F', 0xECA9, '8D 00 E0 E6 F2 20 E0 F5 20 34 FC 4C 57 EC', '8D 00 E0 E6 F2 A2 12 CA D0 FD 4C 74 EC EA', 0),
    # the split's writes: the scroll's low bits and the address one right after the other, both in the blank
    ('F', 0xF5EB, 'AD 02 20 A9 00 8D 05 20 A9 D0 8D 05 20 A5 E9 8D 00 20 A2 2B AD 63 06 29 02 F0 02 A2 23 8E 06 20 A2 00 8E 06 20 60',
     '8D 00 20 AD 02 20 A2 2B AD 63 06 29 02 F0 02 A2 23 8E 06 20 A9 C2 8D 05 20 A9 00 AA 8D 05 20 8E 06 20 60 EA EA EA', 0),
    (6, 0x841E, '20 22 84', ('JSR', 'LOSE'), 0),               # fell off the screen
    (6, 0x8352, 'A5 D2 18', ('JSR', 'EDGEV'), 0),              # keep players on screen, vertically
    # beaten, or dead on a floor of type 6 (missions 6-8); the original's guard against lives below 0 can't
    # trigger (a player in play has at least 1)
    (2, 0x8A97, 'DE 32 04 10 05 A5 00 9D 32 04', 'BD 61 03 29 7F C9 06 20 AF EF', 0),
    (2, 0x8B6D, 'DE 32 04', ('JSR', 'LOSE'), 0),               # spikes
    (6, 0x95FC, 'A9 08 85 4A 85 4B', ('JSR', 'T_AREA'), 3),    # an area starts
    (6, 0x96C3, 'A5 36 09 10 85 36', ('JSR', 'T_EXIT'), 3),    # exits with two players
    (6, 0x96EA, 'E8 E0 02', ('JSR', 'NEXTX'), 0),
]

SRC = """
ENTRY:   DEX
         BEQ GAMEPAD
         DEX
         BEQ j_menu
         DEX
         BEQ j_game
         DEX
         BEQ j_exit
         DEX
         BEQ j_area
         JMP MINIT
j_menu:  JMP MENU
j_game:  JMP GAME
j_exit:  JMP EXIT
j_area:  JMP AREA

; ---------------------------------------------------------------- pads, once per game pass
GAMEPAD: LDA #0
         STA FREE
         STA FREE+1
         LDA RAW2            ; what pad 2 really held (FD7B finds new presses from $E3)
         STA $E3
         JSR FD7B
         LDA $E3
         STA RAW2
         LDA $34
         BPL gp_rts          ; 1 player
         LDA $35
         BMI gp_rts          ; paused
         LDA $E1
         AND #$10            ; pad 2 Start: computer / human
         BEQ gp_1
         LDA HUM
         EOR #$FF
         STA HUM
         JSR RESET
         LDA #0
         STA $E1
gp_1:    LDA HUM
         BNE gp_rts
         JSR LIVES
         LDA $E0
         AND #$20            ; pad 1 Select
         BEQ gp_2
         LDA #1
         STA WARP
         LDA $0433
         BNE gp_2
         LDA $3C
         BPL gp_2
         LDA #LIVES3         ; he was out: the game's own respawn brings him in
         STA $0433
         LDA #0
         STA $03CD
gp_2:    LDA $0362           ; on solid ground the rising or sinking screen doesn't push him, so he can
         AND #7              ; follow player 1 up a ladder; over a pit the original check stays
         CMP #7
         BEQ gp_3
         LDA #1
         STA FREE+1
gp_3:    JSR TRAIL
         JSR GHOST
         JSR DOWARP
         JSR THINK
         JSR CLAWS
         LDA OUT
         STA $E3
         LDA AIH
         EOR #$FF
         AND OUT
         STA $E1
         LDA OUT
         STA AIH
gp_rts:  RTS

; player 1 out of lives: take one of the computer's, or end the game
LIVES:   LDA $3C
         BMI li_rts
         LDA $0432
         BNE li_rts
         LDA $0433
         CMP #2
         BCC li_over
         DEC $0433
         INC $0432
         LDA #0
         STA $03CC
li_rts:  RTS
li_over: LDA #0
         STA $0433
         STA $3D
         RTS

RESET:   LDA #0
         STA AIH
         STA OUT
         STA WARP
         STA FAR
         STA HEAD
         STA TAIL
         STA PEND
         STA GND
         STA DOING
         STA MOVX
         STA MOVY
         STA ATK
         STA BURST
         STA OVER
         STA SAFE
         STA HID
         STA JMPD
         STA BAL
         STA LST
         LDA #$80
         STA GZH
         STA PLAN
         RTS

; X = object: Z set when it stands or walks
STANDS:  LDA $4A,X
         AND #$C0
         BNE st_rts
         LDA $43,X
         AND #$7F
         CMP #3
         BCS st_no
         LDA #0
         RTS
st_no:   LDA #1
st_rts:  RTS

; Z set while Jimmy is gone through an exit or rides a lift. Not $37 bits 0-1: they stay set after a lift
LEAVING: LDA $44
         AND #$7F
         CMP #$7F
         BEQ lg_rts
         CMP #$56
lg_rts:  RTS

; ---------------------------------------------------------------- player 1's trail
TRAIL:   LDA $3C
         BMI tr_1
         LDA #0
         STA HEAD
         STA TAIL
         STA PEND
         STA GND
         STA DOING
tr_rts:  RTS
tr_1:    LDX #0
         JSR STANDS
         BNE tr_air
         JMP tr_gnd
tr_air:
         LDA $43             ; in the air or on a ladder
         AND #$7F
         LDX PEND
         BNE tr_on
         LDX GND
         BEQ tr_rts          ; he was not standing before
         LDX #0
         STX GND
         STX OVER
         LDX $E2
         STX PDIR
         LDX #1
         CMP #6
         BEQ tr_set
         CMP #8
         BEQ tr_set
         INX                 ; 2 = ladder
         CMP #3
         BEQ tr_up
         CMP #5
         BEQ tr_dn
         INX                 ; 3 = walked off an edge
         CMP #7
         BEQ tr_set
         CMP #$23
         BEQ tr_set
         LDX #$FF            ; anything else (hit, attack): nothing to copy
tr_set:  STX PEND
         RTS
tr_up:   LDA #8
         BNE tr_lad
tr_dn:   LDA #4
tr_lad:  STA PDIR
         BNE tr_set
tr_on:   CPX #2
         BNE tr_on2
         JSR P1LAD
         BCC tr_on2
         LDX $77             ; the ladder's own place, not where he reached for it: it may be at an edge
         STX LX
         LDX $80
         STX LXH
         LDX $92
         STX LY
tr_on1:  RTS
tr_on2:  LDA $0361           ; what is under him: a jump over something deadly is not for Jimmy
         AND #7
         CMP #1
         BEQ tr_ovr
         CMP #6
         BCC tr_on3
tr_ovr:  STA OVER
tr_on3:  LDA $43
         AND #$7F
         CMP #$15            ; hit on the way: forget it
         BCC tr_on1
         CMP #$1C
         BCS tr_on1
         LDX #$FF
         BNE tr_set
tr_gnd:  LDX PEND
         BNE tr_lnd
         JMP tr_keep
tr_lnd:
         LDA $0359           ; onto or off a vanishing platform: the same
         JSR VANISH
         BEQ tr_van
         LDA LPC
         JSR VANISH
         BNE tr_ov0
tr_van:  INC OVER
tr_ov0:  LDA OVER            ; over a pit or spikes, in a jump (1) or knocked across ($FF)
         BEQ tr_nov
         CPX #2
         BEQ tr_nov
         CPX #3
         BNE tr_new
tr_nov:  LDA #0
         STA OVER
         TXA
         BPL tr_cmp
         JMP tr_none
tr_cmp:
         LDA $0359           ; landed somewhere else?
         CMP LPC
         BNE tr_new
         LDA $AD
         CMP LZ
         BNE tr_new
         LDA $B6
         CMP LZH
         BEQ tr_none
tr_new:  LDX HEAD
         LDA LX
         STA EX,X
         LDA LXH
         STA EXH,X
         LDA LY
         STA EY,X
         LDA LZ
         STA EZ,X
         LDA LZH
         STA EZH,X
         LDY PEND
         CPY #2
         BEQ tr_typ
         LDA OVER
         BNE tr_hard
         STX D0
         LDX $0422           ; missions 6 and 7: no jump or drop of player 1's is copied
         LDA WAITT,X
         LDX D0
         CMP #46
         BCC tr_typ
tr_hard:
         LDY #4              ; 4 = a jump over a pit or spikes: wait, then warp
         LDA #0
         STA SAFE
tr_typ:  TYA
         STA ETYPE,X
         LDA PDIR
         AND #$0F
         STA EDIR,X
         INX
         TXA
         AND #7
         STA HEAD
         CMP TAIL
         BNE tr_none
         LDX TAIL            ; full: drop the oldest
         INX
         TXA
         AND #7
         STA TAIL
         LDA #0
         STA DOING
tr_none: LDA #0
         STA PEND
tr_keep: LDA $77
         STA LX
         LDA $80
         STA LXH
         LDA $92
         STA LY
         LDA $AD
         STA LZ
         LDA $B6
         STA LZH
         LDA $0359
         STA LPC
         LDA #1
         STA GND
         RTS

; ---------------------------------------------------------------- no deaths on spikes or in pits
; About to drop onto spikes or into a pit, or dragged along by the screen's edge while he waits at one: he vanishes, and is
; back beside player 1 once that one stands safely. The game never sees a death; $03CD is its respawn timer
GHOST:   LDA HID
         BEQ gh_look
         LDA $3D
         BMI gh_off
         LDA #0
         STA $03CD
         LDA $3C
         BPL gh_1
         LDX #0
         JSR STANDS
         BNE gh_rts
         LDA $0361
         JSR DEADLY
         BEQ gh_1
         LDA WARP            ; Select: now
         BNE gh_in
         JSR UNSAFE
         BEQ gh_1
         INC HID
         LDX $0422
         LDA WAITT,X
         LSR A
         CMP HID
         BCS gh_rts
gh_in:   JSR PLACE
         LDA #0
         STA $44
         STA $56
         STA $0326
         STA $0447
         STA $044B
         STA WARP
         STA FAR
         STA DOING
         STA HID
         LDA #8
         STA $4B
         LDA #$80
         STA $3D
         LDA #$FF            ; not blinking
         STA $03CD
         LDA HEAD
         STA TAIL
gh_rts:  RTS
gh_1:    LDA #1
         STA HID
         RTS
gh_off:  LDA #0
         STA HID
         RTS
gh_look: LDA $3D
         BPL gh_rts
         JSR LEAVING
         BEQ gh_rts
         LDX #1
         JSR STANDS
         BNE gh_air
         LDA $AE             ; standing: remember how high, and his health
         STA GZ
         LDA $B7
         STA GZH
         LDA $041F
         BEQ gh_rts
         STA HPS
         LDA CLW             ; waiting at a claw?
         BNE gh_drag
         LDX TAIL            ; waiting at a jump he doesn't make?
         CPX HEAD
         BEQ gh_rts
         LDA ETYPE,X
         CMP #4
         BNE gh_rts
gh_drag: LDA $78
         SEC
         SBC $D0
         CMP #DRAG_L
         BCC gh_go
         CMP #DRAG_R
         BCS gh_go
         RTS
gh_air:  LDA $44
         AND #$7F
         CMP #$27            ; on the spikes
         BEQ gh_go
         CMP #3
         BCC gh_air2
         CMP #6
         BCC gh_rts          ; ladder
gh_air2: LDA $0362
         JSR DEADLY
         BNE gh_rts
         LDA GZ              ; lower than where he stood
         SEC
         SBC $AE
         TAX
         LDA GZH
         SBC $B7
         BNE gh_rts
         CPX #6
         BCC gh_rts
gh_go:   LDA HPS
         STA $041F
         LDA #0
         STA $3D
         STA WARP
         JMP gh_1
; Mission 4's corridor: four claws drop from the ceiling ($BF00, bank 2: x $0200 + CLAWX, length $0649,X, $0653,X = $81 going
; down, $82 up). He stops in front of one, walks through as it goes up, and never stands under one. CLW = he waits
CLAWS:   LDA #0
         STA CLW
         LDA $0422
         CMP #3
         BNE cl_rts
         LDA $035A
         CMP #2
         BNE cl_rts
         LDX #1
         JSR STANDS
         BNE cl_rts
         LDX #3
cl_loop: LDA $78             ; D0 = his x from the left end of where it hits (CLAW_W px wide)
         SEC
         SBC CLAWX,X
         STA D0
         LDA $81
         SBC #2
         BEQ cl_pos
         CMP #$FF
         BNE cl_next
         LDA D0              ; left of it
         CMP #$F8
         BCC cl_next
         LDA OUT
         AND #1
         BNE cl_gate
cl_next: DEX
         BPL cl_loop
         LDA #0
         STA CGO
cl_rts:  RTS
cl_pos:  LDA D0
         CMP #CLAW_W
         BCC cl_in
         CMP #CLAW_W+8
         BCS cl_next
         LDA OUT             ; right of it
         AND #2
         BEQ cl_next
cl_gate: JSR ISGO            ; on his way through it already (CGO = 4 + claw, 0 none)
         BEQ cl_rts
         LDA $0653,X
         CMP #$82
         BNE cl_stop
         LDA $0649,X         ; nearly up: from now he has the time to walk through
         ASL A
         ASL A
         SEC
         SBC $064E,X
         CMP #2              ; length 1, timer 2
         BEQ cl_go
         CMP #7              ; length 2, timer 1 or 0
         BEQ cl_go
         CMP #8
         BNE cl_stop
cl_go:   TXA
         ORA #4
         STA CGO
         RTS
cl_stop: LDA OUT
         AND #$FC
         STA OUT
         INC CLW
         LDA #0
         STA CGO
         RTS
cl_in:   JSR ISGO            ; under it: through, or out by the nearer side
         BNE cl_out
         LDA OUT
         AND #3
         BNE cl_rts
         LDY #1
         LDA $64
         BPL cl_side
         INY
         BNE cl_side
cl_out:  LDY #1
         LDA D0
         CMP #CLAW_H
         BCS cl_side
         INY
cl_side: LDA OUT
         AND #$FC
         STA OUT
         TYA
         ORA OUT
         STA OUT
         RTS
ISGO:    TXA
         ORA #4
         CMP CGO
         RTS
CLAWX:   .db $24-CLAW_L, $44-CLAW_L, $94-CLAW_L, $F4-CLAW_L
; Z set when terrain type A is spikes, a deadly floor or a pit
DEADLY:  AND #7
         CMP #1
         BEQ dy_rts
         CMP #6
         BEQ dy_rts
         CMP #7
dy_rts:  RTS

; ---------------------------------------------------------------- warp
DOWARP:  LDA WARP
         BEQ wa_rts
         LDA $3D
         BPL wa_off          ; not there: the game respawns him
         JSR LEAVING
         BEQ wa_off
         LDX #0
         JSR STANDS
         BNE wa_rts          ; wait until player 1 stands
         LDA $0361
         AND #$7F
         CMP #1
         BEQ wa_rts
         CMP #7
         BEQ wa_rts
         LDA $44             ; not while someone holds him
         AND #$7F
         CMP #9
         BCC wa_go
         CMP #$12
         BEQ wa_go
         CMP #$19
         BEQ wa_go
         CMP #$23
         BNE wa_rts
wa_go:   JSR PLACE
         LDA #0
         STA $44
         STA $56
         STA $0326
         LDA #8
         STA $4B
wa_off:  LDA #0
         STA WARP
         STA FAR
         STA DOING
         LDA HEAD
         STA TAIL
wa_rts:  RTS

PLACE:   LDA $77
         STA $78
         LDA $80
         STA $81
         LDA $92
         STA $93
         LDA $9B
         STA $9C
         LDA $AD
         STA $AE
         LDA $B6
         STA $B7
         LDA $0359
         STA $035A
         LDA $0361
         STA $0362
         LDA $0369
         STA $036A
         LDA $0371
         STA $0372
         LDA $0381
         STA $0382
         RTS

; ---------------------------------------------------------------- distances
; from Jimmy to (D0 = x low, D1 = x high): ADX = |dx| (FF if more), SGN = 1 right / 2 left
XDIST:   LDA D0
         SEC
         SBC $78
         STA ADX
         LDA D1
         SBC $81
         BMI xd_neg
         BNE xd_far
         LDA #1
         STA SGN
         RTS
xd_far:  LDA #1
xd_f2:   STA SGN
         LDA #$FF
         STA ADX
         RTS
xd_neg:  CMP #$FF
         BNE xd_fl
         LDA ADX
         BEQ xd_fl
         EOR #$FF
         CLC
         ADC #1
         STA ADX
         LDA #2
         STA SGN
         RTS
xd_fl:   LDA #2
         BNE xd_f2
; depth A: ADY = |dy|, SGY = 8 up / 4 down
YDIST:   SEC
         SBC $93
         BCS yd_up
         EOR #$FF
         ADC #1
         STA ADY
         LDA #4
         STA SGY
         RTS
yd_up:   STA ADY
         LDA #8
         STA SGY
         RTS

; walk to player-like goal D0/D1 + depth A with dead bands (OUT gets the directions)
WALK:    JSR YDIST
         JSR XDIST
         LDX #GO_X
         LDA MOVX
         BEQ wk_x
         LDX #NEAR_X
wk_x:    LDY #0
         CPX ADX
         BCS wk_xs           ; close enough
         LDY SGN
wk_xs:   STY MOVX
         LDX #GO_Y
         LDA MOVY
         BEQ wk_y
         LDX #NEAR_Y
wk_y:    LDY #0
         CPX ADY
         BCS wk_ys
         LDY SGY
wk_ys:   STY MOVY
         TYA
         ORA MOVX
         STA OUT
         RTS

; ---------------------------------------------------------------- the partner
THINK:   LDA #0
         STA OUT
         LDA ATK
         BEQ th_1
         DEC ATK
th_1:    LDA $3D
         BPL th_rts
         JSR LEAVING
         BEQ th_rts
         LDX #1
         JSR STANDS
         BEQ th_gnd
         JMP BUSY
th_rts:  RTS
th_gnd:  LDA $0422           ; the room with two conveyor belts and two doors at the end of mission 4
         CMP #4
         BNE th_gnd2
         JMP BELTS
th_gnd2: LDA DOING           ; landed: that step of the trail is done
         CMP #2
         BNE th_2
         LDA #0
         STA DOING
         JSR NEXTEV
th_2:    LDA $3C
         BPL th_solo
         LDX TAIL            ; a pit or spikes between them, even if the ground is the same piece
         CPX HEAD
         BEQ th_air
         LDA ETYPE,X
         CMP #4
         BEQ th_awj
th_air:  LDA OVER            ; player 1 is over one right now: don't walk after him
         BEQ th_lv
         LDA PEND
         BEQ th_lv
         CMP #2
         BEQ th_lv
         CMP #3
         BNE th_awj
th_lv:   JSR LEVEL           ; on player 1's piece?
         BNE th_awj
         LDA HEAD
         STA TAIL
         LDA #0
         STA DOING
         JSR FIND
         LDA TGT
         BEQ th_lad
         LDA #0
         STA FAR
         JSR ONLAD           ; player 1 is climbing: only an enemy right here holds him up
         BCC th_fgt
         LDA ADX
         CMP #$28
         BCS th_lad
th_fgt:  JMP FIGHT
th_lad:  JSR ONLAD
         BCC th_fol
         JMP LADWALK
th_awj:  JMP th_away
th_solo: JSR FIND            ; player 1 is about to come back
         LDA TGT
         BEQ th_rts
         JMP FIGHT
th_fol:  LDA $78             ; standing at the edge of the screen: go to player 1, not only near him
         SEC
         SBC $D0
         CMP #HOME
         BCC th_home
         CMP #256-HOME
         BCC th_fo2
th_home: LDA #1
         STA MOVX
th_fo2:  LDA $77
         STA D0
         LDA $80
         STA D1
         LDA $92
         JSR WALK
         LDA ADX
         CMP #FAR_X
         BCS FARUP
         LDA #0
         STA FAR
         RTS

; Mission 4's last room (area 4): the belts (type 2) carry him into the gap between them (x $70-$90). He walks down to the flat
; floor in front, away from the gap, and waits there; when player 1 is through a door he is put through it too (EXIT)
BELTS:   LDA HEAD
         STA TAIL
         LDA #0
         STA DOING
         STA FAR
         LDA $0362
         AND #7
         CMP #2
         BEQ be_down
         LDA $93
         CMP #BELT_Y
         BCS be_down
         JSR FIND            ; an enemy beside him
         LDA TGT
         BEQ be_rts
         LDA ADX
         CMP #$28
         BCS be_rts
         JMP FIGHT
be_down: LDY #4
         LDA $78
         CMP #$80
         BCC be_left
         CMP #$B4
         BCS be_out
         INY                 ; and right
         BNE be_out
be_left: CMP #$4C
         BCC be_out
         LDY #6              ; and left
be_out:  STY OUT
be_rts:  RTS

FARUP:   INC FAR
         LDA FAR
         CMP #FAR_T
         BCC fu_rts
         DEC FAR
         JSR UNSAFE
         BEQ fu_rts
         LDA #1
         STA WARP
fu_rts:  RTS

; away from player 1's piece: follow the trail
th_away: JSR FARUP
         JSR FIND            ; an enemy right here comes first
         LDA TGT
         BEQ aw_ev
         LDA ADX
         CMP #$28
         BCS aw_ev
         JMP FIGHT
aw_ev:   LDX TAIL
         CPX HEAD
         BNE aw_ev2
         JMP LADWALK         ; nothing to follow yet but maybe the ladder player 1 is on
aw_ev2:  LDA ETYPE,X
         CMP #4
         BNE aw_ev3
         LDA #0
         STA FAR
         LDA GND             ; stay here until player 1 has stood safely for a while
         BEQ aw_ev4
         JSR UNSAFE
         BEQ aw_ev5
         INC SAFE
         LDX $0422
         LDA SAFE
         CMP WAITT,X
         BCC aw_ev4
         LDA $0359           ; he came back: no need to warp
         CMP $035A
         BNE aw_ev6
         LDA $77
         STA D0
         LDA $80
         STA D1
         JSR XDIST
         LDA ADX
         CMP #GO_X
         BCS aw_ev6
         LDA HEAD
         STA TAIL
aw_ev5:  LDA #0
         STA SAFE
         RTS
aw_ev6:
         LDA #1
         STA WARP
aw_ev4:  RTS
aw_ev3:
         LDA $AE             ; does this step start at his height?
         SEC
         SBC EZ,X
         STA D0
         LDA $B7
         SBC EZH,X
         BEQ aw_pos
         CMP #$FF
         BNE aw_skip
         LDA D0
         CMP #$FA
         BCS aw_go
aw_skip: JSR NEXTEV
         JMP aw_ev
aw_pos:  LDA D0
         CMP #6
         BCS aw_skip
aw_go:   LDA EX,X
         STA D0
         LDA EXH,X
         STA D1
         LDA EY,X
         JSR YDIST
         JSR XDIST
         LDA ADY
         CMP #3
         BCC aw_x
         LDA SGY
         STA OUT
aw_x:    LDA ADX
         CMP #3
         BCC aw_xok
         LDA SGN
         ORA OUT
         STA OUT
aw_rts:  RTS
aw_xok:  LDA OUT
         BNE aw_rts
         LDX TAIL            ; there: do what player 1 did
         LDA #1
         STA DOING
         LDY ETYPE,X
         LDA EDIR,X
         CPY #1
         BNE aw_out
         ORA #$C0
         TAY                 ; A+B must be a new press
         LDA AIH
         AND #$C0
         BNE aw_rts
         TYA
aw_out:  STA OUT
         RTS

; C set while player 1 is on a ladder he took from the ground
ONLAD:   LDA PEND
         CMP #2
         BNE ol_no
P1LAD:   LDA $43
         AND #$7F
         CMP #3
         BCC ol_no
         CMP #6
         BCS ol_no
         SEC
         RTS
ol_no:   CLC
         RTS

; follow player 1 onto the ladder he is on: wait at its end, start when there is room
LADWALK: JSR ONLAD
         BCC lw_rts
         LDA $AE             ; only from the ground he took it from
         CMP LZ
         BNE lw_rts
         LDA $B7
         CMP LZH
         BNE lw_rts
         LDA LX
         STA D0
         LDA LXH
         STA D1
         LDA LY
         JSR YDIST
         JSR XDIST
         LDA ADY
         CMP #3
         BCC lw_x
         LDA SGY
         STA OUT
lw_x:    LDA ADX
         CMP #3
         BCC lw_xok
         LDA SGN
         ORA OUT
         STA OUT
lw_rts:  RTS
lw_xok:  LDA OUT
         BNE lw_rts
         JSR ZDIST
         CMP #LAD_GAP
         BCC lw_rts
         LDA PDIR
         AND #$0C
         STA OUT
         RTS

; A = height between the players (FF if more), SGY = 8 player 1 is higher / 4 lower or level
ZDIST:   LDA #8
         STA SGY
         LDA $AD
         SEC
         SBC $AE
         STA D0
         LDA $B6
         SBC $B7
         BMI zd_neg
         BNE zd_far
         LDA D0
         BNE zd_rts
         LDX #4
         STX SGY
zd_rts:  RTS
zd_neg:  LDX #4
         STX SGY
         CMP #$FF
         BNE zd_far
         LDA D0
         BEQ zd_far
         EOR #$FF
         CLC
         ADC #1
         RTS
zd_far:  LDA #$FF
         RTS

NEXTEV:  LDX TAIL
         CPX HEAD
         BEQ ne_rts
         INX
         TXA
         AND #7
         STA TAIL
         TAX
ne_rts:  RTS

; Z set when Jimmy and player 1 are on the same ground
LEVEL:   LDA $035A
         CMP $0359
         BEQ lv_rts
         LDA $0361           ; floors with depth join up: same height is enough
         AND $0362
         BPL lv_no
         LDX TAIL
         CPX HEAD
         BNE lv_no
         LDA $AD
         CMP $AE
         BNE lv_no
         LDA $B6
         CMP $B7
         RTS
lv_no:   LDA #1
lv_rts:  RTS

; ---------------------------------------------------------------- in the air, on a ladder, hit
BUSY:    LDA $44
         AND #$7F
         CMP LST
         BEQ bu_same
         STA LST
         CMP #$39
         BNE bu_c1
         INC BAL
bu_c1:   CMP #$3A
         BNE bu_same
         DEC BAL
bu_same:
         CMP #6              ; a new jump, or knocked about: forget the last knee and roll again
         BEQ bu_new
         CMP #8
         BEQ bu_new
         CMP #$13
         BCC bu_cr0
         CMP #$23
         BCS bu_cr0
bu_new:  LDX #0
         STX KN
bu_cr0:  CMP #3
         BCC bu_hit
         CMP #6
         BCC bu_trail        ; ladder
         CMP #9
         BCC bu_air
         CMP #$23
         BEQ bu_air
         CMP #$12
         BNE bu_k0
         JMP bu_cr
bu_k0:   CMP #$35
         BEQ bu_air
         CMP #$39
         BEQ bu_air
bu_hit:  LDA #0              ; hit, holding or held: tap the attacks slowly
         STA DOING
         LDA ATK
         BNE bu_rts
         LDA #6
         STA ATK
         LDA ALT
         EOR #$C0
         ORA #$40
         STA ALT
         AND #$C0
         CMP #$C0
         BNE bu_one
         LDA #$80
bu_one:  STA OUT
bu_rts:  RTS
bu_air:  LDA DOING
         BNE bu_trail
         JMP AIRKICK
bu_trail: LDA DOING
         BEQ bu_lad
         LDA #2
         STA DOING
         LDX TAIL
         LDA ETYPE,X
         CMP #3
         BEQ bu_drop
         LDA EDIR,X
         STA OUT
         RTS
bu_lad:  JSR P1LAD           ; on a ladder without a plan
         BCS bu_both
         LDX TAIL            ; player 1 got off it and it is in his trail now: that is the plan
         CPX HEAD
         BEQ bu_to
         LDA ETYPE,X
         CMP #2
         BNE bu_to
         LDA #1
         STA DOING
         BNE bu_trail
bu_to:   JSR ZDIST           ; else towards player 1's height
bu_sgy:  LDA SGY
         STA OUT
         RTS
bu_both: JSR ZDIST           ; both on ladders: keep a body's length apart
         CMP #LAD_GAP
         BCS bu_sgy
         CMP #LAD_MIN
         BCS bu_rts
         LDA SGY             ; he is coming back: make way
         EOR #$0C
         STA OUT
         RTS
bu_drop: LDA $77             ; falling: steer to where player 1 is
         STA D0
         LDA $80
         STA D1
         JSR XDIST
         LDA ADX
         CMP #4
         BCC bu_rts
         LDA SGN
         STA OUT
         RTS
; crouching after a jump or getting up: now and then the flying knee
bu_cr:   LDA DOING
         BEQ bu_k
         RTS
bu_k:    JSR SPIKED          ; under the spikes: every time
         BNE bu_k2
         JSR FIND
         LDA TGT
         BEQ bu_rt2
         LDA ADX
         CMP #KNEE_X
         BCS bu_rt2
         LDA ADY
         CMP #8
         BCS bu_rt2
         BCC bu_k3
bu_k2:   LDA KN              ; never one knee straight after another
         BNE bu_rt2
         LDA BAL             ; a knee ahead already
         BMI bu_rt2
         JSR CEIL
         BEQ bu_rt2
         LDA $0422           ; the belts
         CMP #4
         BEQ bu_rt2
         JSR INWAY
         BCS bu_rt2
         JSR FIND
         LDA TGT
         BEQ bu_rt2
         LDA ADX
         CMP #KNEE_R
         BCS bu_rt2
         LDA ADY
         CMP #KNEE_Y
         BCS bu_rt2
bu_k3:   LDA AIH
         AND #$C0
         BNE bu_rt2
         LDA SGN
         ORA #$C0
         STA OUT
         INC KN
         LDA #$80
         STA PLAN
bu_rt2:  RTS
; his own random numbers (the game's stay as they are)
RANDOM:  LDA RND
         ASL A
         ASL A
         CLC
         ADC RND
         ADC #$35
         STA RND
         EOR $77
         EOR $79
         RTS
; passes player 1 must have stood safely before Jimmy warps over a jump he didn't copy, by area
WAITT:   .db 45, 45, 45, 45, 45, 45, 90, 90, 90, 150, 90, 45, 45, 45, 45, 45
; Z set while player 1 stands on something that won't last: a conveyor (type 2), a gear (4), a vanishing platform
UNSAFE:  LDA $0361
         CMP #2
         BEQ va_rts
         CMP #4
         BEQ va_rts
         LDA $0359
; Z set when terrain piece A is one of mission 6's vanishing platforms (area 6, $04-$06 and $12-$16; the game: $8507, bank 4)
VANISH:  LDY $0422
         CPY #6
         BNE va_rts
         CMP #4
         BCC va_rts
         CMP #7
         BCC va_yes
         CMP #$12
         BCC va_rts
         CMP #$17
         BCS va_no
va_yes:  LDY #0
         RTS
va_no:   LDY #1
va_rts:  RTS
; Z set when he should use the spiked ceiling: jump into it (it knocks him down but takes no health), flying knee when he
; gets up, which hits the ceiling again, and so on. Not in mode B, where the knees could hit player 1
SPIKED:  LDA $34
         AND #$40
         BNE ce_rts
; Z set under mission 4's spiked ceiling
CEIL:    LDA $0422
         CMP #3
         BNE ce_rts
         LDA $035A
         CMP #2
ce_rts:  RTS
; a jump of his own: spin kick near the top if an enemy is close
AIRKICK: JSR CEIL            ; up into the spikes: no kick
         BEQ ak_rts
         JSR FIND
         LDA TGT
         BEQ ak_rts
         LDA SGN
         STA OUT
         LDA PLAN
         CMP #1
         BEQ ak_rts          ; the knee comes after the landing
         LDA ADX
         CMP #SPIN_X
         BCS ak_rts
         LDA $0326           ; 0-2 = spin kick, 5 and more = the regular jump kick
         LDX PLAN
         CPX #2
         BEQ ak_kick
         CMP #3
         BCS ak_rts
         BCC ak_go
ak_kick: CMP #5              ; (4 can still be a spin kick: the speed drops before the game looks)
         BCC ak_rts
         CMP #7              ; early on the way up, or on the way down (negative)
         BCC ak_go
         CMP #$FC
         BCS ak_rts
         CMP #$80
         BCC ak_rts
ak_go:   JSR INWAY
         BCS ak_rts
         LDA AIH
         AND #$C0
         BNE ak_rts
         LDA OUT
         ORA #$80
         STA OUT
ak_rts:  RTS

; C set when his flying moves could hit player 1: 2P PLAY B and player 1 near
INWAY:   LDA $34
         AND #$40
         BEQ iw_no
         LDA $3C
         BPL iw_no
         LDA $92
         SEC
         SBC $93
         BCS iw_y
         EOR #$FF
         ADC #1
iw_y:    CMP #WAY_Y
         BCS iw_no
         LDA $77
         SEC
         SBC $78
         STA D0
         LDA $80
         SBC $81
         BEQ iw_pos
         CMP #$FF
         BNE iw_no
         LDA D0
         EOR #$FF
         JMP iw_x
iw_pos:  LDA D0
iw_x:    CMP #WAY_X
         BCS iw_no
         SEC
         RTS
iw_no:   CLC
         RTS

; the next move
PICK:    LDA #PLAN_T
         STA PT
         LDA #0
         STA BURST
         STA JMPD
         JSR CEIL            ; under the spikes, or player 1 in the way: punches
         BEQ pk_pun
         JSR INWAY
         BCS pk_pun
         JSR RANDOM
         CMP #P_KICK
         BCC pk_kick
         CMP #P_JUMPS
         BCC pk_pun
         TAY
         LDX #0
         LDA BAL
         BMI pk_set          ; knees ahead
         BNE pk_kne          ; spins ahead
         TYA
         CMP #KNEE_HALF
         BCC pk_set
pk_kne:  LDA $0422           ; no knees on the belts
         CMP #4
         BEQ pk_set
         INX
         BNE pk_set
pk_kick: LDX #2
         BNE pk_set
pk_pun:  LDX #3
pk_set:  STX PLAN
         RTS
; ---------------------------------------------------------------- enemies
; TGT = nearest enemy he can walk to (0 none), with its ADX/SGN/ADY/SGY
FIND:    LDA #0
         STA TGT
         LDA #$FF
         STA BEST
         LDX #2
fi_loop: LDA $3C,X
         BPL fi_next
         AND #$20            ; Marion in mission 9
         BNE fi_next
         LDA $43,X
         AND #$7F
         CMP #$7F
         BEQ fi_next
         LDY $4A,X
         BMI fi_next         ; in the air
         CMP #$16            ; dizzy from a punch: go on, the next hits knock him down
         BCC fi_4a
         CMP #$19
         BCC fi_ok
fi_4a:   TYA
         AND #$40            ; down or being hit away
         BNE fi_next
fi_ok:
         LDA $0359,X         ; reachable: same piece, or both on floors with depth
         CMP $035A
         BEQ fi_z
         LDA $0361,X
         AND $0362
         BPL fi_next
fi_z:    JSR ZNEAR
         BCS fi_next
         LDA $77,X
         STA D0
         LDA $80,X
         STA D1
         JSR XDIST
         LDA $92,X
         JSR YDIST
         LDA ADX
         CMP #SEE
         BCS fi_next
         JSR LEASHED
         BCS fi_next
         JSR ONSCR
         BCS fi_next
         LDA ADY
         LSR A
         CLC
         ADC ADX
         CMP BEST
         BCS fi_next
         STA BEST
         STX TGT
fi_next: INX
         CPX #4
         BCC fi_loop
         LDX TGT
         BEQ fi_rts
         LDA $77,X
         STA D0
         LDA $80,X
         STA D1
         JSR XDIST
         LDA $92,X
         JMP YDIST
fi_rts:  RTS

; C set when enemy X is not at his height. Within 64 px counts too when a 256 px line lies between them: mission 5's floor is
; at 224, and he lost sight of everybody at the top of a jump
ZNEAR:   LDA $B6,X
         CMP $B7
         BEQ zn_yes
         LDA $AD,X
         SEC
         SBC $AE
         TAY
         LDA $B6,X
         SBC $B7
         BEQ zn_up
         CMP #$FF
         BNE zn_no
         CPY #$C0
         BCC zn_no
zn_yes:  CLC
         RTS
zn_up:   CPY #$40
         RTS
zn_no:   SEC
         RTS

; C set when enemy X is not worth going for: off the screen, or at its edge (EDGE px) with player 1 not near it. Enemies
; wait out there until the brothers leave the edge, so Jimmy would stand in the corner punching at nothing
ONSCR:   LDA $77,X
         SEC
         SBC $D0
         STA D0
         LDA $80,X
         SBC $D1
         BNE le_no
         LDA D0
         CMP #8
         BCC le_no
         CMP #$F8
         BCS le_no
         CMP #EDGE
         BCC os_edge
         CMP #256-EDGE
         BCC le_ok
os_edge: LDA $77,X           ; the leash put player 1 within $A0 px: the low byte is enough
         SEC
         SBC $77
         BPL os_pos
         EOR #$FF
os_pos:  CMP #EDGE_P1
         RTS

; C set when enemy X is too far from player 1
LEASHED: LDA $3C
         BPL le_ok
         LDA $77,X
         SEC
         SBC $77
         STA D0
         LDA $80,X
         SBC $80
         BEQ le_pos
         CMP #$FF
         BNE le_no
         LDA D0
         EOR #$FF
         CMP #LEASH
         RTS
le_pos:  LDA D0
         CMP #LEASH
         RTS
le_no:   SEC
         RTS
le_ok:   CLC
         RTS

FIGHT:   LDA ADY             ; same depth first
         CMP #4
         BCC fg_x
         LDA SGY
         STA OUT
         LDA ADX             ; not straight onto him
         CMP #$1C
         BCC fg_rts
         LDA SGN
         ORA OUT
         STA OUT
fg_rts:  RTS
fg_x:    JSR SPIKED
         BNE fg_x2
         LDA ADX
         CMP #CEIL_X
         BCS fg_x2
         LDA AIH
         AND #$C0
         BNE fg_rts
         LDA #$C0            ; straight up into the spikes, for the knee after it
         STA OUT
         RTS
fg_x2:   LDA ADX             ; still far: walk
         CMP #SEE_J
         BCS fg_walk
         LDA PLAN
         BMI fg_new
         LDA JMPD            ; landed from it
         BNE fg_new
         DEC PT
         BNE fg_plan
fg_new:  JSR PICK
fg_plan: LDA PLAN
         CMP #3
         BEQ fg_pun
         JSR INWAY           ; player 1 stepped in
         BCS fg_new2
         LDA AIH
         AND #$C0
         BNE fg_wait
         LDY #$C0
         LDA $0362
         BPL fg_side         ; forward only where there is a floor all around...
         LDA $0422
         CMP #4
         BEQ fg_side
         LDA $78             ; ...and not into the screen's edge
         SEC
         SBC $D0
         LDX SGN
         CPX #1
         BNE fg_left
         EOR #$FF
fg_left: CMP #SIDE_X
         BCC fg_side
         LDX PLAN
         LDA ADX
         CMP FROM,X
         BCC fg_jmp          ; close: straight up
         CMP UPTO,X
         BCS fg_walk
         LDA SGN
         ORA #$C0
         TAY
         BNE fg_jmp
fg_side: LDX PLAN
         LDA ADX
         CMP SIDE,X
         BCS fg_walk
fg_jmp:  STY OUT
         LDA #1
         STA JMPD
         RTS
fg_new2: LDA #3
         STA PLAN
fg_pun:  LDA ADX
         CMP #HIT_X
         BCC fg_hit
fg_walk: LDY SGN
         STY OUT
fg_wait: RTS
fg_hit:  LDA $64             ; face him, then attack on his side
         ASL A
         LDA #1
         BCC fg_f
         LDA #2
fg_f:    CMP SGN
         BEQ fg_at
         LDX ADX             ; right on top of him: no turning back and forth, the side he faces will do
         CPX #6
         BCS fg_walk
         STA SGN
fg_at:   LDA ATK
         BNE fg_wait
         LDA #PUNCH_CD
         STA ATK
         INC BURST
         LDA BURST
         CMP #PUNCHES
         BCC fg_cd
         LDA #$80            ; the combo is done
         STA PLAN
fg_cd:   LDA #$80            ; A to the right, B to the left
         LDX SGN
         CPX #1
         BEQ fg_b
         LDA #$40
fg_b:    STA OUT
         RTS
; by PLAN: jump forward from here on (nearer: straight up), up to here; and how near for a jump straight up
FROM:    .db $14, $38, $14
UPTO:    .db $38, $58, $28
SIDE:    .db $20, $38, $20

; ---------------------------------------------------------------- menu
MISSION: .db 0, 1, 2, 3, 5, 6, 7, 12, 13
LAST:    .db 2, 7, 8
OFAREA:  .db 0, 1, 2, 3, 3, 4, 5, 6, 6, 6, 6, 6, 7, 8, 8
TEXT:    .db $DC, $D8, $E2, $E2, $D8, $DE, $DD, $00

MINIT:   JSR FD7B
         LDA #0
         STA SEL
         LDA #$FF
         STA CONT
         STA HUM
         LDA $35
         AND #$40
         BEQ mi_rts
         LDX $0422           ; a continue: the mission it goes back to
         STX CONT
         LDA OFAREA,X
         STA SEL
mi_rts:  RTS

MENU:    JSR F51F
         LDA $35
         AND #$20
         BEQ mi_rts
         LDX $0435
         LDA SEL
         CMP LAST,X
         BCC me_1
         LDA LAST,X
         STA SEL
me_1:    LDA $E0
         LSR A
         BCC me_left
         INC SEL
         LDA LAST,X
         CMP SEL
         BCS me_snd
         LDA #0
         STA SEL
         BEQ me_snd
me_left: LSR A
         BCC me_draw
         DEC SEL
         BPL me_snd
         LDA LAST,X
         STA SEL
me_snd:  LDA #$49
         JSR SOUND
me_draw: LDX SEL
         LDY MISSION,X
         LDX CONT            ; continue: the exact area, unless another mission is picked
         BMI me_set
         LDA OFAREA,X
         CMP SEL
         BNE me_set
         LDY CONT
me_set:  STY $0422
         LDA $2002
         LDA #$21
         STA $2006
         LDA #$EA
         STA $2006
         LDX #0
me_txt:  LDA TEXT,X
         STA $2007
         INX
         CPX #8
         BNE me_txt
         LDA SEL
         CLC
         ADC #$EB            ; '1'
         STA $2007
         RTS

; ---------------------------------------------------------------- a game starts
GAME:    JSR FEA8
         JSR RESET
         LDA #0
         STA RAW2
         STA DRAWING
         LDX #$FF
         LDA $34
         BPL ga_1
         LDX #0              ; 2 players: the computer drives player 2
ga_1:    STX HUM
         RTS

; an area starts
AREA:    LDA #8
         STA $4A
         STA $4B
         LDA #$40            ; players' sprite tiles: mission 9 relies on mission 8 having set this
         STA $0498
         LDA HUM
         BNE ar_rts
         JSR RESET
         LDA $0433
         BNE ar_rts
         LDX $0422           ; out: back at the next mission
         LDA OFAREA,X
         TAY
         TXA
         CMP MISSION,Y
         BNE ar_rts
         LDA #LIVES3
         STA $0433
ar_rts:  RTS

; both players in the area and an exit in it: bring the computer along
EXIT:    LDA $36
         ORA #$10
         STA $36
         LDA HUM
         BNE ex_rts
         LDA $36
         AND #$08            ; in the exit now: bits 0-1 can be left over from a lift
         BEQ ex_rts
         LDA $43
         AND #$7F
         CMP #$7F
         BNE ex_rts
         LDA $36
         AND #$03
         CMP #2
         BCC ex_rts
         JSR PLACE
         LDX $0428           ; into the exit itself: a conveyor belt can carry player 1 out of it meanwhile
         LDA EXITX,X
         STA $78
         LDA EXITXH,X
         STA $81
         LDA EXITY,X
         STA $93
         LDA EXITZ,X
         STA $AE
         LDA EXITZH,X
         STA $B7
         LDA #$0B            ; "holds" any exit direction
         STA $E3
ex_rts:  RTS
"""


def foff(bank, addr):
    """File offset in the new ROM ('F' = fixed bank, now 16 KiB bank 15)."""
    return 16 + (15 if bank == 'F' else bank) * 0x4000 + (addr & 0x3FFF)


def exit_tables(prg):
    """The middle of each exit ($0428; bank 6 table $9859 -> direction, x from, x to, depth from, to, height)."""
    b = prg[6 * 0x4000:7 * 0x4000]
    rows = []
    for n in range(9):
        p = b[0x1859 + 2 * n] + 256 * b[0x185A + 2 * n] - 0x8000
        x = (b[p + 1] + 256 * b[p + 2] + b[p + 3] + 256 * b[p + 4]) // 2
        rows.append((x & 255, x >> 8, (b[p + 5] + b[p + 6]) // 2, b[p + 7], b[p + 8]))
    names = 'EXITX', 'EXITXH', 'EXITY', 'EXITZ', 'EXITZH'
    return ''.join(f"{n}: .db {', '.join(map(str, col))}\n" for n, col in zip(names, zip(*rows)))


def build(rom):
    rom = bytearray(rom)
    if zlib.crc32(rom) != ROM_CRC:
        sys.exit(f'Expected Double Dragon II - The Revenge (USA) (Rev 1), CRC32 {ROM_CRC:08X}.')
    for addr, old, new in easy.PATCHES:
        o = 16 + easy.PRG_BANK * 0x2000 + (addr & 0x1FFF)
        old, new = bytes.fromhex(old), bytes.fromhex(new)
        assert rom[o:o + len(old)] == old
        rom[o:o + len(new)] = new
    head, prg, chr_ = rom[:16], rom[16:16 + 0x20000], rom[16 + 0x20000:]
    head[4] = 16
    fixed = prg[0x1C000:]
    out = head + prg[:0x1C000] + bytes(0x20000) + fixed + chr_

    syms = dict(RAM)
    # stubs refer to TRAMP; assemble them in order
    pieces = []
    for addr, room, src in FIXED:
        code, labels = assemble(src, addr, syms)
        if len(code) > room:
            sys.exit(f'${addr:04X}: {len(code)} bytes, room for {room}')
        syms.update(labels)
        pieces.append((addr, code))
    code, labels = assemble(SRC + exit_tables(prg), 0x8000, syms)
    syms.update(labels)
    assert len(code) < 0x3FFF
    o = foff(NEW_BANK, 0x8000)
    out[o:o + len(code)] = code
    out[foff(NEW_BANK, 0xBFFF)] = NEW_BANK
    for bank, addr, old, new, nops in HOOKS:
        o, old = foff(bank, addr), bytes.fromhex(old)
        if out[o:o + len(old)] != old:
            sys.exit(f'Unexpected bytes at {bank}:${addr:04X}: {out[o:o + len(old)].hex(" ")}')
        if isinstance(new, tuple):
            t = syms[new[1]]
            new = bytes([0x20 if new[0] == 'JSR' else 0x4C, t & 0xFF, t >> 8]) + b'\xEA' * nops
        else:
            new = bytes.fromhex(new)
        assert len(new) == len(old)
        out[o:o + len(new)] = new
    for addr, c in pieces:
        out[foff('F', addr):foff('F', addr) + len(c)] = c
    return bytes(out), syms, len(code)


def main():
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, 'Double Dragon II - Flying Jimmy.nes')
    rom, syms, n = build(open(src, 'rb').read())
    open(dst, 'wb').write(rom)
    print(f'{dst}: {n} bytes of new code, CRC32 {zlib.crc32(rom):08X}')
    if os.environ.get('DD_SYMS'):
        for k, v in sorted(syms.items(), key=lambda kv: kv[1]):
            if v >= 0x8000:
                print(f'  {k} ${v:04X}')


if __name__ == '__main__':
    main()
