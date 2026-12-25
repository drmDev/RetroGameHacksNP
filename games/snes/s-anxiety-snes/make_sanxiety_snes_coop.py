"""Build the 'AI Co-op' hack of Venom / Spider-Man: Separation Anxiety (USA), SNES.

Usage: python make_sanxiety_snes_coop.py [original.sfc] [output.sfc]
A TWO PLAYER GAME starts with the computer as the second hero; player 1 picks Spider-Man or Venom first.
Left/Right on the title menu picks the stage a new game starts at.

ROM: 3 MiB LoROM/FastROM without header, CRC32 919C509D. Our code goes to $DA:8000 (free, all 0); size unchanged, checksum updated.

What it does (the co-op standard: skill hack-coop, tests R1-R11)
- After TWO PLAYER GAME the one player game's own SPIDERMAN / VENOM menu picks player 1's hero. The computer plays the other one.
- Pad 2 Start: computer / human and back. It never pauses; only pad 1 does.
- Pad 1 Select (the game doesn't use it): he comes to player 1; when he is out he is back with the lives a game starts with. The
  request waits up to 3 s until both can move.
- He goes for the closest enemy (|dx| + 2|dy|) near player 1, a hurt one or one who holds player 1 first: punches, web shots
  and jump kicks from further off, keeps hitting an enemy he holds. Hit twice in a short time: he jumps out with a kick (ESC).
  No enemy: he follows.
- He can't touch items, find secret rooms or fall to his death. The screen follows player 1 alone. Left behind or stuck: he is
  put on player 1, blinking 2 s.
- He is out: player 1 plays on, his 0 and empty bar stay, he is back at the next stage. Player 1 is out: he takes one of the
  partner's lives if that one has two or more, else game over.
- Secret rooms are for one: pad 1 plays there, the partner waits outside. Doors: he comes along.
- Title menu: Left/Right pick one of the 18 stages, in playing order, for one and two player games; it starts with the helpers
  lying in the stages before it. A password moves the choice to its stage.
- One player games, human + human and the demos are unchanged (one player game and demos: same positions as the original, frame by frame).

Patches (HOOKS: address, replaced bytes -> ours)
- $81D26A start             -> BOOT: our variables
- $859159 title set up      -> TITLE: computer off (the demos run from here)
- $859182 title menu        -> MENU1; $8486B2 the menus' loop -> KEYS: Left/Right and the stage line
- $8591E1 TWO PLAYER GAME   -> PICK
- $8592C3 new game          -> NEWGAME: computer on, helpers; Venom for player 1 = $1A1B negative
- $819111 / $8191E0 pause   -> PAUSE / UNPAUSE
- $82B6B8 $82B6E4 interrupt -> NMI, NMI2: it reads the pads also while a slow frame is still computed: the computer's word stays
- $81D45C pads, one hero    -> SOLO; $819750 a second pad joins with Start -> JOINQ
- $81D48D pads, new presses -> PADS: pad 2 Start, the call, then BRAIN writes the computer's pad word
- $82A2B9 $82A26E $82A494 screen -> CAMERA, CAM2, CAM3
- $81A4C4 lives left?       -> LASTL: player 1 takes one of the partner's
- $81A4FF last life lost    -> OUT
- $8188B8 fell into a pit   -> PIT: the partner is put beside player 1
- $82F5CD item touched      -> PICKUP
- $8196D6 secret room       -> SECRET: only player 1 finds it
- $81D360 its exit line     -> ROOMEND: not for a hero falling over it dead
- $81D3BC out in there      -> SOLOVER: the partner doesn't go on alone
- $84C049 at a door         -> DOOR: the partner is put there too and copies Up/Down
- $82F6D7 $82F6FC $82F721 $82FA79 $82FAB8 $82F783 display -> HUDB, HUDX: both heroes, also while $1A0D = 0
- $84CA52 next stage        -> NEXT
- $81CA95 a held enemy whose holder has an unexpected picture ($2100) -> the first picture's place instead of the RUN TIME ERROR screen.
  A bug of the original: the helper who ends the stage ($82:EDF7) carries off a hero who holds an enemy at that moment.

Traps we fell into
- A jump of ours to an address inside one of our own hooks runs half an instruction: it wrote zeros over the game's counters on every
  slow frame. build() checks for it.
- The camera code has to leave X = Spider-Man: the door code ($81:9B33) goes on with it (else the door loops for ever).
- The words of the last frame ($0350) are ours (PRV0/2); after a loading time they are set anew (AGE), else a Start that is still held
  pauses the stage as it begins.

Engine map (main code: 16 bit A/X/Y, data bank $80, D = 0; RAM $7E)
- Main loop $81:D341, one pass a frame: wait for the interrupt $82:B98C, pads $81:D45C, game $81:D405 (counts $08), pads swapped back
  $81:D34B. $033E = 0 while the game computes, $FFFF while it waits. Interrupt $82:B5F5.
- Pads: held $0A/$0C, before $0350/$0352, new $0E/$10 ($85:9085). B $8000 jump, Y $4000 punch, Select $2000, Start $1000,
  Up $800, Down $400, Left $200, Right $100, A $80 web, X $40, L $20 next helper, R $10 call him. $1A1B negative = pads swapped.
  Stage $06 walks both heroes in: $15C6 bits $1800 = a script writes the pads ($82:CB06); BRAIN waits meanwhile.
- Mode: $1A0F two player game, $1A0D two heroes in play, $1A11/$1A13/$1A15 record / index / pad of the only one ($1A11 is
  Spider-Man while there are two). $6F = index (0/2) of the hero computed now.
- Stage $15A2 (0, 2 .. $22; $1A-$22 the TRAP stages, $24-$36 secret rooms), next one $15A8. $09A2 events: $2000 + n = go to stage n,
  $4000 stage over, $8000 game over. Stage records: pointers at $80:8300 + 3 * stage / 2, word $1C the next stage.
  Order: 0 2 4 1A 6 8 1C A C 1E E 10 20 12 14 22 16 18. Only stage 0 shows the story.
- Objects: $79 bytes from $09A4 (Spider-Man), $0A1D (Venom), others $0A96-$14FB. +0 bit 0 active, +2 bit 15 on the ground, bit 14
  faces left, bit 7 (enemy) has the right to attack, +4 type (bit 15 enemy, $10xx items), +6 x, +8 height (smaller = up), +$A depth
  (bigger = nearer), +$27 state, +$29 step in it, +$2B bit 14 can't be touched, +$33/+$37 speeds, +$3D HP (full $30), +$41 data,
  +$4F an enemy's target. Full HP of an enemy: WOUNDED.
- Hero states: 2 stands, 8 goes through a door, $A walks, $C runs, $E walks up, $10 walks down, $12-$1B jumps, $24 climbs, $28 punches,
  $2A web, $32 jump kick, $36 hit, $38 held, $3A lifted, $3C down, $40 dying, $42 dead, $52-$5C holds an enemy. Change it with
  JSL $81:84C3 (A state, X hero, $6F index).
  Enemies: 4 fights, 6 held, $12 hit, $14 knocked back, $1A knocked down.
- $1B95 enemies with the right to attack; below 0 the game stops with its own RUN TIME ERROR screen ($82:BE4E; other checks go there too).
- Per hero (+0 Spider-Man, +2 Venom): lives $1A89 (1 = the last), blinking $1A39. Lives of a new game $1AE1.
- Scroll $5B/$5F; it follows the point $180F/$1811/$1813.
- Pits: only stage 2 (one at x $140, depth $1A0). The floor's height is $15B6; below it HP 0 and state $42.
- Doors: stages 4, $A, $C; list at $84:82C8 + stage (x, height, depth, target ..), check $84:BF94. Two heroes hold Up/Down there
  together ($1B01 = 3) at the same depth.
- Secret rooms: who found it $15E4; the end is a line on the right ($81:D360).
- Helpers: number $1BC5 + 2 x kind (Captain America, Ghost Rider, Daredevil, Hawkeye, and one who ends the stage: so in the original),
  selected $1BBB.
- Display: what to redraw $E1: $8000 score, $4000 HP, $2000 lives, $100 helper.
- Title $85:9159, menu runner $84:8688 (table $AB04 title, $9AFE hero menu), text writer $84:BCD3.
- Free RAM: $1CA7-$1FFF (the stack starts at $1CA6); ours from $1D00 (VARS).

Measured (tools/s-anxiety-snes/aitest.lua: 40 s on each of the 18 stages, player 1 never hits): 4600-4800 damage, 129-134 enemies
beaten, 138-149 hits taken, never more than 6 s without a hit of his. Lost frames 1.4 % (worst stage 3.8 %); in the stages where a human second
player fights as much, the original loses as many.

Tests (tools/s-anxiety-snes, each docstring says how): start.lua every stage by the title's buttons, rules.lua R1-R11, own.lua pits,
doors, secret rooms, items, pause, display, two humans, rescue; aitest.lua the fight; soak.lua mashing and the end of every stage.
"""
import os
import re
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'tools', 'common'))
from asm65816 import assemble  # noqa: E402

ROM = 'Venom - Spider-Man - Separation Anxiety (USA).sfc'
NAME = 'Venom - Spider-Man - Separation Anxiety - AI Co-op.sfc'
ROM_CRC = 0x919C509D
ORG = 0xDA8000          # free ($00) in the original
SPIDEY, VENOM, FOES, FOES_END, OBJ = 0x9A4, 0xA1D, 0xA96, 0x14FC, 0x79

VARS = ['AI', 'COOP', 'STSEL', 'SHOWN', 'REPT', 'HERO', 'LASTHP', 'HURT', 'ESC', 'CDW', 'CDJ', 'FARC', 'FOLW', 'LX', 'LY', 'STK', 'TICK',
        'PAUSED', 'ST1', 'ST2', 'PEND', 'TGT', 'DOORT', 'PRV0', 'PRV2', 'RAW1', 'RAW2', 'ME', 'P1R', 'MI', 'PI', 'DX', 'DY', 'AX', 'AY',
        'PAD', 'BEST', 'BTGT', 'TMP', 'SAV1', 'SAV2', 'SAV3', 'SAV4', 'AGE']
SYM = {v: 0x1D00 + 2 * i for i, v in enumerate(VARS)}
SYM.update(
    SPIDEY=SPIDEY, VENOM=VENOM, FOES=FOES, FOES_END=FOES_END, OBJ=OBJ, TWO=0x1A0D, GAME2=0x1A0F, LONE=0x1A11, LONEI=0x1A13, LONEP=0x1A15,
    SWAPPED=0x1A1B, BLINK=0x1A39, LIVES=0x1A89, NEWLIVES=0x1AE1, STAGE=0x15A2, HELPN=0x1BC5, HELPSEL=0x1BBB,
    # tuning (frames, pixels)
    PENDT=180, WOUND=8, RESCUE=0x200, REACH=0x24, STOP=0x1E, LINE=4, SEE_M=0xB0, LEASH=0xA0, SCR_W=0x110,
    WEB_N=0x50, WEB_F=0x90, WEB_T=150, KICK_N=0x34, KICK_F=0x50, KICK_T=200, KICK_A=0x30, HURT_1=90, HURT_M=100, ESC_T=4,
    NEAR_X=0x20, FAR_X=0x38, NEAR_Y=4, FAR_Y=0x0E, LOST_X=0xC0, LOST_Z=0x30, LOST_T=150, STUCK_T=90, SAFE=0x78,
    UP=0x800, DOWN=0x400, LEFT=0x200, RIGHT=0x100, BTN_Y=0x4000, BTN_B=0x8000, BTN_A=0x80, START=0x1000, SELECT=0x2000)

# playing order (next stage: word $1C of the stage record) and the game's own names ($84:883D)
STAGES = [
    (0x00, 'CITY STREETS'), (0x02, 'THE BRIDGE'), (0x04, 'THE WOODS'), (0x1A, 'TRAP 1'), (0x06, 'ENTER THE FOUNDATION'),
    (0x08, 'UNDERGROUND CITY'), (0x1C, 'TRAP 2'), (0x0A, 'MALL'), (0x0C, 'VENTS'), (0x1E, 'TRAP 3'),
    (0x0E, 'LIFE FOUNDATION'), (0x10, 'SECURITY ZONE 1'), (0x20, 'TRAP 4'), (0x12, 'HI-TECH GREEN HOUSE'),
    (0x14, 'WAREHOUSE'), (0x22, 'TRAP 5'), (0x16, 'SECURITY ZONE 2'), (0x18, 'CARNAGE RESTING PLACE'),
]
# helpers lying in each stage or dropped by its enemies (tools/s-anxiety-snes/list.py); each is worth two calls
ICONS = {0x02: [4], 0x04: [1, 2], 0x08: [2], 0x0A: [1, 1, 2], 0x0C: [1, 1, 2], 0x0E: [3, 3], 0x10: [3, 3], 0x12: [1, 2], 0x14: [1, 2],
         0x1A: [2], 0x1C: [1, 1], 0x1E: [2]}
ROW, WIDTH = 0x1A, 30


def stage_data():
    out = ['ORDER: .dw ' + ', '.join('$%04X' % n for n, _ in STAGES)]
    out.append('TEXTP: .dw ' + ', '.join('TEXTS+%d' % (i * (WIDTH + 3)) for i in range(len(STAGES))))
    out.append('TEXTS:')
    for i, (_, name) in enumerate(STAGES):
        t = b'\xfe%c%s\xff' % (ROW, f'STAGE {i + 1} {name}'.center(WIDTH).encode())
        out.append(' .db ' + ', '.join('$%02X' % c for c in t))
    out.append('HELPP: .dw ' + ', '.join('%d' % (5 * i) for i in range(len(STAGES))))
    got = [0] * 5
    out.append('HELP:')
    for n, _ in STAGES:
        out.append(' .db ' + ', '.join('%d' % min(9, 2 * g) for g in got))
        for h in ICONS.get(n, ()):
            got[h] += 1
    return '\n'.join(out) + '\n'


POP = ' PLA\n SEP #$20\n PLA\n REP #$20\n'       # forget our JSL's return address

CODE = """
.a16
.i16
; ---- start, title, new game
BOOT:   LDA #$0003              ; replaced code: lives of a new game
        STA NEWLIVES
        STZ AI
        STZ COOP
        STZ STSEL
        STZ SHOWN
        STZ REPT
        STZ PAUSED
        RTL

TITLE:  STZ $1C2B               ; replaced code
        STZ $1C25
        STZ AI                  ; the demos play as they were
        STZ COOP
        RTL

MENU1:  LDA STAGE               ; the title menu opens
        BNE m1_s
        LDA STSEL
        STA STAGE
m1_s:   JSR SHOW
        LDA #$0001
        LDX #$AB04
        JML $848688

; the menus' loop, once a frame. Title menu only: Left/Right pick the stage
KEYS:   JSL $82B983
        LDA $1931
        CMP #$AB04
        BNE ke_x
        LDA STAGE               ; a password changed it
        CMP SHOWN
        BEQ ke_1
        JSR SHOW
ke_1:   LDA $0A
        AND #LEFT+RIGHT
        BEQ ke_up
        INC REPT
        LDA REPT
        CMP #24                 ; held: again after 24 frames, then every 5
        BCC ke_2
        LDA #19
        STA REPT
        LDA $0A
        BRA ke_go
ke_up:  STZ REPT
ke_2:   LDA $0E
ke_go:  AND #LEFT+RIGHT
        BEQ ke_x
        PHA
        JSR INDEX
        PLA
        BIT #LEFT
        BNE ke_l
        INX
        INX
        CPX #NSTAGES2
        BCC ke_s
        LDX #$0000
        BRA ke_s
ke_l:   DEX
        DEX
        BPL ke_s
        LDX #NSTAGES2-2
ke_s:   LDA.l ORDER,X
        STA STAGE
        STA STSEL
        JSR SHOW
        LDA $193B               ; the wait for the demo starts again
        STA $1939
ke_x:   LDA #LEFT+RIGHT
        TRB $0E
        RTL

INDEX:  LDX #$0000              ; X = 2 * place of STAGE in ORDER (0 if it isn't there)
in_l:   LDA.l ORDER,X
        CMP STAGE
        BEQ in_x
        INX
        INX
        CPX #NSTAGES2
        BCC in_l
        LDX #$0000
in_x:   RTS

SHOW:   LDA STAGE               ; the stage line, written in forced blank like the menu's own lines ($84:86F9)
        STA SHOWN
        JSR INDEX
        LDA $D8
        PHA
        LDA $02
        PHA
        LDA $19AD
        PHA
        LDA #$0080
        STA $02
        SEP #$20
        LDA #^TEXTS
        STA $D9
        LDA #$80
sh_1:   BIT $4212
        BVS sh_1
sh_2:   BIT $4212
        BVC sh_2
        STA $2100
        REP #$20
        LDA #$2400
        STA $19AD
        LDA.l TEXTP,X
        JSL $84BCD3
        PLA
        STA $19AD
        PLA
        STA $02
        SEP #$20
sh_3:   BIT $4212
        BVS sh_3
sh_4:   BIT $4212
        BVC sh_4
        STA $2100
        REP #$20
        PLA
        SEP #$20
        XBA
        STA $D9
        REP #$20
        RTS

; TWO PLAYER GAME: the one player game's own SPIDERMAN / VENOM menu, for player 1
PICK:   JSL $8194F9
        LDA #$897B
        JSL $84BCD3
        LDX #$9AFE
        JSL $848665
        LDA $192D
        STA HERO
        LDA #SPIDEY             ; replaced code
        STA LONE
        RTL

NEWGAME:
        JSL $8484B8             ; replaced code; clears SWAPPED and the helpers
        STZ AI
        STZ COOP
        JSR HELPERS
        LDA GAME2
        BEQ ng_x
        LDX #ENDCLR-CLR
ng_l:   STZ CLR,X
        DEX
        DEX
        BPL ng_l
        LDA #$0001
        STA AI
        STA COOP
        LDA HERO
        BEQ ng_x
        LDA #$FFFF              ; the game's own flag: pads swapped, pad 1 plays Venom
        STA SWAPPED
ng_x:   RTL

HELPERS: LDA STAGE              ; a stage picked on the title starts with the helpers of the stages before it
        BEQ he_x
        CMP STSEL
        BNE he_x                ; a password: as the original
        JSR INDEX
        LDA.l HELPP,X
        TAX
        LDY #$0000
he_l:   LDA.l HELP,X
        AND #$00FF
        STA HELPN,Y
        INX
        INY
        INY
        CPY #$000A
        BCC he_l
he_x:   RTS

PAUSE:  LDA #$0001
        STA PAUSED
        JML $82B98C
UNPAUSE: STZ PAUSED
        JML $82B98C

; ---- pads. The vertical blank reads them also while a slow frame is still computed; a computer's pad word would be lost
NMI:    INC AGE
        LDA COOP
        BEQ nm_o
        LDA $033E
        BMI nm_o
        JML $82B6E8             ; busy: keep the words of this frame ($82B6E4-7 are our own jump)
nm_o:   LDA $0A                 ; replaced code
        STA $0350
        JML $82B6BD
NMI2:   STA $0C
        STA RAW2
        LDA $0A
        STA RAW1
        JML $82B6E8

SOLO:   LDA AI                  ; one hero alone in a game with the computer: pad 1 plays whoever it is
        BEQ so_1
        LDA TWO
        BNE so_x
        STZ LONEP
so_1:   LDA TWO
        BNE so_x
        LDA LONEP
        REP #$02
        SEP #$02
        RTL
so_x:   RTL

JOINQ:  LDA AI                  ; a lone hero's second pad joins with Start: not while the computer is the other one
        BNE jq_n
        LDA $0354
        BIT #START
        RTL
jq_n:   LDA #$0000
        RTL

; ME, MI = the computer's hero and his index (0/2), P1R, PI = player 1's
WHO:    LDA SWAPPED
        BMI wh_s
        LDA #SPIDEY
        STA P1R
        LDA #VENOM
        STA ME
        STZ PI
        LDA #$0002
        STA MI
        RTS
wh_s:   LDA #VENOM
        STA P1R
        LDA #SPIDEY
        STA ME
        STZ MI
        LDA #$0002
        STA PI
        RTS

; every frame before the new presses are worked out
PADS:   LDA COOP
        BNE pa_go
        JML $859085             ; replaced code
pa_go:  JSR WHO
        LDA AGE                 ; after a loading time a button still held is no new press: Start paused a stage as it began
        STZ AGE
        CMP #$000A
        BCC pa_0
        LDA $0A
        STA PRV0
        LDA $0C
        STA PRV2
pa_0:
        LDA PRV0                ; the words of the last frame, in the heroes' order (the game mixes them up while paused)
        STA $0350
        LDA PRV2
        STA $0352
        LDA RAW2
        BIT #START
        BEQ pa_2u
        LDA ST2
        BNE pa_1
        INC ST2
        JSR TOGGLE
        BRA pa_1
pa_2u:  STZ ST2
pa_1:   LDA RAW1
        BIT #SELECT
        BEQ pa_1u
        LDA ST1
        BNE pa_c
        INC ST1
        LDA AI
        BEQ pa_c
        LDA PAUSED
        BNE pa_c
        LDA #PENDT
        STA PEND
        BRA pa_c
pa_1u:  STZ ST1
pa_c:   LDA PEND
        BEQ pa_d
        LDA PAUSED
        BNE pa_d
        DEC PEND
        JSR CALL
pa_d:   LDA $15C6               ; the game itself walks them in (stage 5): then he has no will of his own
        BIT #$1800
        BNE pa_x
        LDA GAME2
        BEQ pa_x
        LDA TWO
        BEQ pa_x
        LDA AI
        BEQ pa_h
        JSR BRAIN
        LDA DOORT
        BEQ pa_b
        DEC DOORT               ; at a door he copies Up/Down
        LDY PI
        LDA $000A,Y
        AND #UP+DOWN
        STA PAD
pa_b:   LDY MI
        LDA PAD
        STA $000A,Y
        BRA pa_x
pa_h:   LDY MI                  ; a human's Start there is the switch, only pad 1 pauses
        LDA $000A,Y
        AND #$EFFF
        STA $000A,Y
pa_x:   JSL $859085
        LDA $0A
        STA PRV0
        LDA $0C
        STA PRV2
        RTL

; computer <-> human. Not while player 1 is out and the human plays on
TOGGLE: LDA AI
        BNE tg_h
        LDA TWO
        BNE tg_a
        LDA STAGE
        CMP #$0024
        BCS tg_x
        LDA ME
        CMP LONE
        BEQ tg_x
tg_a:   LDA #$0001
        STA AI
        STZ FARC
        STZ HURT
        STZ ESC
        BRA tg_c
tg_h:   LDA TWO                 ; he is out: nobody to take over
        BEQ tg_x
        STZ AI
        STZ PEND
tg_c:   LDA PAUSED
        BNE tg_x
        LDX P1R                 ; the screen moves over to its new middle smoothly
        STX $17FD
        LDA #$C000
        TSB $1831
        LDA #$0002
        STA $17FF
        STA $1801
        JSL $82A296
tg_x:   RTS

; player 1 calls: the partner comes, or is back with all his lives. Waits (PEND) until it can be
CALL:   LDA AI
        BEQ cl_0
        LDA STAGE               ; secret rooms are for one
        CMP #$0024
        BCC cl_1
        CMP #$0038
        BCS cl_1
cl_0:   STZ PEND
cl_r:   RTS
cl_1:   LDX P1R
        LDA $02,X               ; on the ground
        BPL cl_r
        LDA $27,X
        CMP #$0006
        BCC cl_p
        CMP #$0040
        BCS cl_r
        BRA cl_2
cl_p:   CMP #$0002
        BNE cl_r
cl_2:   LDA TWO
        BEQ cl_new
        LDX ME
        LDA $02,X
        BPL cl_r
        LDA $27,X
        CMP #$0028              ; punching
        BEQ cl_go
        JSR FREE
        BNE cl_r
cl_go:  STZ PEND
        JMP BESIDE
cl_new: STZ PEND
        JSR REVIVE
        LDA #$E000              ; draw the bars and lives again
        TSB $00E1
        JSL $82FA79
        JSL $82FAB8
        LDX ME
        STZ $2B,X
        BRA STAND

REVIVE: LDY MI                  ; new lives, full health, two heroes in play
        LDX ME
        LDA NEWLIVES
        STA LIVES,Y
        LDA #$0030
        STA $3D,X
        LDA #SPIDEY
        STA LONE
        STZ LONEI
        STZ LONEP
        LDA #$0001
        STA TWO
        STZ LASTHP
        STZ HURT
        STZ ESC
        RTS

; him beside player 1, standing, for 2 s blinking and safe
STAND:  LDA $6F
        PHA
        LDA MI
        STA $6F
        LDX ME
        STZ $33,X
        STZ $37,X
        LDA #$0002
        JSL $8184C3
        LDX ME
        LDA $02,X
        ORA #$8000
        STA $02,X
        PLA
        STA $6F
BESIDE: LDX ME
        LDY P1R
        LDA $0006,Y
        STA $06,X
        LDA $0008,Y
        STA $08,X
        LDA $000A,Y
        STA $0A,X
        LDY MI
        LDA #SAFE
        STA BLINK,Y
        STZ FARC
        STZ STK
        RTS

; hero X fell below the floor: the computer's costs no life
PIT:    LDA AI
        BEQ pt_o
        LDA TWO
        BEQ pt_o
        JSR WHO
        CPX ME
        BNE pt_o
        JSR STAND
        STZ $16E3               ; this frame's moves
        STZ $16E5
        STZ $16E7
        LDX ME
POP
        JML $8188D4
pt_o:   LDA $37,X               ; replaced code
        BNE pt_n
        RTL
pt_n:
POP
        JML $8188C0

; the lives of the dying hero ($6F, Y), Z = none. Player 1 takes one of the computer's if that one has two
LASTL:  LDA #$0000              ; replaced code
        STA $1A25,Y
        LDA LIVES,Y
        BNE ll_x
        LDA AI                  ; also in a secret room, where he waits outside (out: he has none)
        BEQ ll_y
        PHX
        JSR WHO
        LDX MI
        CPY MI
        BEQ ll_1
        LDA LIVES,X
        CMP #$0002
        BCC ll_1
        DEC LIVES,X
        LDA #$0001
        STA LIVES,Y
        LDA #$2000
        TSB $00E1
ll_1:   PLX
ll_y:   LDA LIVES,Y
ll_x:   RTL

; a hero ($6F) lost his last life. Z set = game over, else the other one (Y, his index) plays on
OUT:    LDA TWO
        BEQ ou_x
        LDA AI
        BEQ ou_2
        JSR WHO
        LDA MI
        CMP $6F
        BEQ ou_2
        LDA #$0000              ; player 1: game over
        RTL
ou_2:   LDA $6F
        EOR #$0002
        TAY
        LDA #$0001
ou_x:   RTL

; hero X at a door, Up/Down held. The game waits for both there, at the same depth, and then moves them through in step.
; So the computer's hero is put there too and copies the press (DOORT). Returns A = $6F, Z set = one hero
DOOR:   LDA TWO
        BEQ do_1
        LDA AI
        BEQ do_2
        PHX
        PHY
        JSR WHO
        TXA
        CMP P1R
        BNE do_3
        LDA #$0003
        STA DOORT
        LDX ME
        LDA $27,X
        JSR FREE
        BEQ do_f
        LDA $13
        PHA
        LDA $15
        PHA
        JSR STAND
        PLA
        STA $15
        PLA
        STA $13
        BRA do_3
do_f:   JSR BESIDE
do_3:   PLY
        PLX
do_2:   LDA $6F
        REP #$02
        RTL
do_1:   LDA $6F
        SEP #$02
        RTL

SECRET: LDA AI                  ; the way into a secret room: player 1's to find
        BEQ se_1
        LDA TWO
        BEQ se_1
        JSR WHO
        CPX ME
        BNE se_1
        RTL
se_1:   JML $84BF13             ; replaced code

; the end of a secret room is a line on its floor. A hero falling over it dead would leave with no life and go on for ever
ROOMEND: LDX LONE               ; replaced code
        LDA AI
        BEQ ro_1
        LDA $27,X
        CMP #$0042
        BNE ro_1
        REP #$02
        RTL
ro_1:   LDA $2B,X
        BIT #$4400
        RTL

; out in a secret room: does the other hero play on (Z = no)? The computer's not without player 1. A = LONEI
SOLOVER: LDA GAME2
        BEQ sv_n
        LDA AI
        BEQ sv_y
        JSR WHO
        LDA LONEI
        CMP MI
        BNE sv_n
sv_y:   LDA LONEI
        REP #$02
        RTL
sv_n:   LDA LONEI
        SEP #$02
        RTL

; are both heroes on the display? Carry = yes, also while the computer's is out or waits outside a secret room. A, Y = LONEI
HUDB:   LDA TWO
        ORA AI
        CMP #$0001
        LDY LONEI
        LDA LONEI
        RTL
HUDX:   LDA AI                  ; a hero is out: his part of the display goes. Not the computer's, it shows 0
        BEQ hx_1
POP
        RTL
hx_1:   LDY #$0000              ; replaced code
        LDA $09E1
        RTL

; ---- the screen follows player 1 alone while the computer plays
CAMERA: LDA TWO
        BEQ ca_x
        LDA AI
        BEQ ca_2
        JSR WHO
        LDX P1R
        LDA $27,X               ; as the original: not while he appears or dies
        BEQ ca_n
        CMP #$0004
        BEQ ca_n
        CMP #$0040
        BEQ ca_n
        CMP #$0042
        BEQ ca_n
        LDA $06,X
        STA $180F
        LDA $08,X
        STA $1811
        LDA $0A,X
        STA $1813
ca_n:   LDX #SPIDEY             ; as the original leaves it: the door code ($81:9B33) goes on with it
POP
        JML $82A319
ca_2:   LDX #SPIDEY             ; replaced code
ca_x:   RTL
; the hero whose place low on the screen stops it from moving up: Y, Z set = one hero alone
CAM2:   LDA TWO
        BEQ c2_x
        LDA AI
        BEQ c2_o
        JSR WHO
        LDY P1R
        RTL
c2_o:   LDY #SPIDEY             ; replaced code
        LDA $09AE
        CMP $0A27
        BCS c2_x
        LDY #VENOM
c2_x:   RTL
; is a hero jumping (carry)? A stays
CAM3:   PHA
        LDA AI
        BEQ c3_o
        JSR WHO
        LDX P1R
        JSR JUMPS
        PLA
        RTL
c3_o:   LDX #SPIDEY
        JSR JUMPS
        BCS c3_x
        LDX #VENOM
        JSR JUMPS
c3_x:   PLA
        RTL
JUMPS:  LDA $2B,X               ; $82:A4F6
        BIT #$4000
        BNE ju_y
        LDA $27,X
        CMP #$0012
        BCC ju_n
        CMP #$001C
        BCS ju_n
ju_y:   SEC
        RTS
ju_n:   CLC
        RTS

; item X touched by hero Y? The computer's hero never does
PICKUP: LDA AI
        BEQ pi_o
        LDA TWO
        BEQ pi_o
        JSR WHO
        CPY ME
        BNE pi_o
        JML $82F623             ; no
pi_o:   JML $82F5D1             ; the game's test

; the next stage: a computer partner who was out is back
NEXT:   STZ $15CA               ; replaced code
        STZ $1C45
        LDA AI
        BEQ ne_x
        LDA GAME2
        BEQ ne_x
        JSR WHO
        LDY MI
        LDA LIVES,Y
        BNE ne_x
        JSR REVIVE
ne_x:   RTL

; ---- the computer partner: his pad word -> PAD
BRAIN:  STZ PAD
        INC TICK
        LDA PAUSED
        BEQ br_0
br_rts: RTS
br_0:   LDX ME
        LDA CDW
        BEQ br_a
        DEC CDW
br_a:   LDA CDJ
        BEQ br_b
        DEC CDJ
br_b:   LDA HURT
        BEQ br_c
        DEC HURT
br_c:   LDA $27,X
        JSR FREE                ; ESC waits for the end of the stun
        BNE br_d
        LDA ESC
        BEQ br_d
        DEC ESC
br_d:   LDA $3D,X               ; hit twice within HURT_1 frames: they reach further than he does. Out of there
        CMP LASTHP
        BCS br_1
        LDA HURT
        CLC
        ADC #HURT_1
        STA HURT
        CMP #HURT_M
        BCC br_1
        STZ HURT
        LDA #ESC_T
        STA ESC
br_1:   LDA $3D,X
        STA LASTHP
        JSR CATCHUP
        JSR TARGET              ; TGT = target or 0; DX/DY, AX/AY to it
        LDX ME
        LDA $27,X
        CMP #$0012
        BEQ br_air
        CMP #$0018
        BEQ br_air
        CMP #$0028              ; punching: go on
        BEQ br_2
        CMP #$0038              ; held by one: struggle
        BEQ br_mash
        CMP #$0052              ; holding an enemy: hit him
        BCC br_3
        CMP #$005D
        BCC br_mash
br_3:   JSR FREE
        BNE br_rts
br_2:   LDA TGT
        BNE br_4
        JMP FOLLOW
br_air: JMP AIR
br_mash: JMP MASH
br_4:   STZ FOLW
        LDA ESC
        BEQ br_5
        JMP FLEE
br_5:   LDA AY
        CMP #LINE+1
        BCS br_go
        LDA AX
        CMP #REACH+1
        BCC HITIT
        LDA CDW
        BNE br_k
        LDA AX
        CMP #WEB_N
        BCC br_k
        CMP #WEB_F+1
        BCS br_k
        JSR FACE
        BNE br_x
        LDA #BTN_A              ; web shot
        STA PAD
        LDA #WEB_T
        STA CDW
        RTS
br_k:   LDA CDJ
        BNE br_go
        LDA AX
        CMP #KICK_N
        BCC br_go
        CMP #KICK_F+1
        BCS br_go
        JSR TOWARD
        LDA #BTN_B              ; jump kick
        TSB PAD
        LDA #KICK_T
        STA CDJ
        RTS
br_go:  LDA AY
        CMP #LINE+1
        BCC br_g2
        JSR VERT
br_g2:  LDA AX
        CMP #STOP+1
        BCC br_x
        JMP TOWARD
br_x:   RTS

HITIT:  JSR FACE
        BNE br_x
MASH:   LDA TICK                ; 2 frames on, 2 off
        AND #$0002
        BEQ br_x
        LDA #BTN_Y
        STA PAD
        RTS

AIR:    LDA TGT
        BEQ br_x
        LDA AX
        CMP #KICK_A+1
        BCS ai_1
        LDA TICK
        AND #$0002
        BEQ ai_1
        LDA #BTN_Y
        TSB PAD
ai_1:   JMP TOWARD

FLEE:   LDA #BTN_B              ; jump away; AIR turns it into a kick at him
        TSB PAD
        LDA DX
        EOR #$FFFF
        INC
        STA DX
        JMP TOWARD

FOLLOW: LDY P1R
        JSR DIST
        LDA FOLW
        BNE fo_1
        LDA AX
        CMP #FAR_X+1
        BCS fo_go
        LDA AY
        CMP #FAR_Y+1
        BCS fo_go
        RTS
fo_go:  LDA #$0001
        STA FOLW
fo_1:   LDA AX
        CMP #NEAR_X+1
        BCC fo_2
        JSR TOWARD
fo_2:   LDA AY
        CMP #NEAR_Y+1
        BCC fo_3
        JSR VERT
fo_3:   LDA PAD
        BNE fo_x
        STZ FOLW
fo_x:   RTS

TOWARD: LDA #RIGHT
        BIT DX
        BPL to_s
        LDA #LEFT
to_s:   PHA
        PLA
        TSB PAD
        RTS
VERT:   LDA DY
        BMI ve_u
        LDA #DOWN
        TSB PAD
        RTS
ve_u:   LDA #UP
        TSB PAD
        RTS

FACE:   LDX ME                  ; turned towards DX? Z set = yes, else he turns
        LDA $02,X               ; bit 14 = faces left
        ASL
        EOR DX
        BMI fa_n
        LDA #$0000
        RTS
fa_n:   JSR TOWARD
        LDA #$0001
        RTS

; Z = he does what his pad says: stands, walks, runs, up, down
FREE:   CMP #$0002
        BEQ fr_x
        CMP #$000A
        BEQ fr_x
        CMP #$000C
        BEQ fr_x
        CMP #$000E
        BEQ fr_x
        CMP #$0010              ; walks down (the Mega Drive game has this one in $E)
fr_x:   RTS

DIST:   LDX ME                  ; DX/DY = object Y minus him, AX/AY without sign
        LDA $0006,Y
        SEC
        SBC $06,X
        STA DX
        BPL di_1
        EOR #$FFFF
        INC
di_1:   STA AX
        LDA $000A,Y
        SEC
        SBC $0A,X
        STA DY
        BPL di_2
        EOR #$FFFF
        INC
di_2:   STA AY
        RTS

; can enemy Y be fought? Carry = yes. Not set up yet, held by player 1, knocked down, can't be touched: no
FOE:    LDA $0000,Y
        LSR
        BCC fe_n
        LDA $0004,Y             ; enemies: bit 15 of the type
        BPL fe_n
        LDA $003D,Y
        BEQ fe_n
        BMI fe_n
        LDA $0027,Y
        BEQ fe_n
        CMP #$0006
        BEQ fe_n
        CMP #$001A
        BEQ fe_n
        LDA $002B,Y
        BIT #$4000
        BNE fe_n
        SEC
        RTS
fe_n:   CLC
        RTS

TARGET: LDA TICK                ; the search costs time: every 4th frame, between them the last one found
        AND #$0003
        BEQ FIND
        LDY TGT
        BEQ ta_x
        JSR FOE
        BCC FIND
        JMP DIST
ta_x:   RTS

; the closest enemy (|dx| + 2|dy|) on the screen, on his floor and near player 1
FIND:   STZ BTGT
        LDA #$7FFF
        STA BEST
        LDY #FOES
fi_l:   JSR FOE
        BCS fi_0
        JMP fi_n
fi_0:   LDA $0006,Y
        SEC
        SBC $5B
        CLC
        ADC #$0008              ; some fight from the very edge: he reaches them
        CMP #SCR_W
        BCC fi_a
        JMP fi_n
fi_a:   LDX P1R
        LDA $0006,Y
        SEC
        SBC $06,X
        BPL fi_1
        EOR #$FFFF
        INC
fi_1:   STA TMP
        CMP #SEE_M+1
        BCC fi_b
        JMP fi_n
fi_b:   LDX ME
        LDA $0008,Y
        SEC
        SBC $08,X
        BPL fi_2
        EOR #$FFFF
        INC
fi_2:   CMP #$0029
        BCS fi_n
        JSR DIST
        LDA AY
        ASL
        CLC
        ADC AX
        STA SAV1
        JSR WOUNDED
        BCC fi_5
        LDA SAV1
        SEC
        SBC #WOUND
        STA SAV1
fi_5:   LDX P1R                 ; player 1 is held ($38) or lifted ($3A): whoever is at him
        LDA $27,X
        CMP #$0038
        BEQ fi_6
        CMP #$003A
        BNE fi_7
fi_6:   LDA TMP
        CMP #$0031
        BCS fi_7
        LDA SAV1
        SEC
        SBC #RESCUE
        STA SAV1
fi_7:   LDA SAV1
        CLC
        ADC #$0400              ; above 0
        CMP BEST
        BCS fi_n
        STA BEST
        STY BTGT
fi_n:   TYA
        CLC
        ADC #OBJ
        TAY
        CPY #FOES_END
        BCS fi_e
        JMP fi_l
fi_e:   LDY P1R
        JSR DIST
        LDA AX
        CMP #LEASH+1            ; too far from player 1: back first
        BCC fi_3
        STZ BTGT
fi_3:   LDY BTGT
        STY TGT
        BEQ fi_x
        JMP DIST
fi_x:   RTS

WOUNDED: PHY                    ; has enemy Y less than the full HP of his type? Carry = yes
        LDA $003D,Y
        STA SAV2
        LDA $0004,Y
        AND #$01FF
        CLC
        ADC #$C19B
        TAY
        LDA [$2D],Y
        TAY
        LDA [$27],Y
        PLY
        CMP SAV2                ; carry: full >= his
        BEQ wo_n
        RTS
wo_n:   CLC
        RTS

; left behind or stuck: put him on player 1
CATCHUP: LDY P1R
        JSR DIST
        LDX ME
        LDA $0008,Y
        SEC
        SBC $08,X
        BPL cu_1
        EOR #$FFFF
        INC
cu_1:   CMP #LOST_Z+1
        BCS cu_far
        LDA AX
        CMP #LOST_X+1
        BCS cu_far
        LDA FOLW                ; following but not moving
        BEQ cu_ok
        LDA $06,X
        CMP LX
        BNE cu_mv
        LDA $0A,X
        CMP LY
        BNE cu_mv
        INC STK
        LDA STK
        CMP #STUCK_T
        BCC cu_ok
        BRA cu_go
cu_far: INC FARC
        LDA FARC
        CMP #LOST_T
        BCS cu_go
        RTS
cu_mv:  LDA $06,X
        STA LX
        LDA $0A,X
        STA LY
        STZ STK
cu_ok:  STZ FARC
        RTS
cu_go:  LDX P1R
        LDA $02,X
        BPL cu_x
        LDA $27,X
        JSR FREE
        BNE cu_x
        LDX ME
        LDA $27,X
        JSR FREE
        BNE cu_x
        JMP BESIDE
cu_x:   RTS
""".replace('POP\n', POP)

N = 'NOP\n'
HOOKS = [  # address, original bytes, what replaces them (padded with NOPs)
    (0x81D26A, 'A9 03 00 8D E1 1A', 'JSL BOOT'),
    (0x859159, '9C 2B 1C 9C 25 1C', 'JSL TITLE'),
    (0x859182, '22 88 86 84', 'JSL MENU1'),
    (0x8486B2, '22 83 B9 82', 'JSL KEYS'),
    (0x8591E1, 'A9 A4 09 8D 11 1A', 'JSL PICK'),
    (0x8592C3, '22 B8 84 84', 'JSL NEWGAME'),
    (0x819111, '22 8C B9 82', 'JSL PAUSE'),
    (0x8191E0, '22 8C B9 82', 'JSL UNPAUSE'),
    (0x82B6B8, 'A5 0A 8D 50 03', 'JML NMI'),
    (0x82B6E4, '85 0C C2 30', 'JML NMI2'),
    (0x81D45C, 'AD 0D 1A D0 20 AD 15 1A', 'JSL SOLO\n BNE $81D481'),
    (0x81D48D, '22 85 90 85', 'JSL PADS'),
    (0x819750, 'AD 54 03 89 00 10', 'JSL JOINQ'),
    (0x82A2B9, 'AD 0D 1A F0 3B A2 A4 09', 'JSL CAMERA\n BEQ $82A2F9'),
    (0x82A26E, 'AD 0D 1A F0 23 A0 A4 09', 'JSL CAM2\n BEQ $82A296\n BRA $82A281'),
    (0x82A494, 'A2 A4 09 20 F6 A4 B0 08 A2 1D 0A 20 F6 A4 90 04', 'JSL CAM3\n BCC $82A4A8\n BRA $82A4A4'),
    (0x81A4C4, 'A9 00 00 99 25 1A B9 89 1A F0 30', 'JSL LASTL\n BEQ $81A4FF'),
    (0x81A4FF, 'AD 0D 1A F0 2D A5 6F 49 02 00 A8', 'JSL OUT\n BEQ $81A531'),
    (0x8188B8, 'B5 37 D0 04', 'JSL PIT'),
    (0x82F5CD, '20 D1 F5 60', 'JML PICKUP'),
    (0x8196D6, '22 13 BF 84', 'JSL SECRET'),
    (0x81D360, 'AE 11 1A B5 2B 89 00 44 D0 10', 'JSL ROOMEND\n BNE $81D37A'),
    (0x81D3BC, 'AD 0F 1A F0 24 AD 13 1A', 'JSL SOLOVER\n BEQ $81D3E5'),
    (0x84C049, 'AD 0D 1A F0 1D A5 6F', 'JSL DOOR\n BEQ $84C06B'),
    (0x82F6D7, 'AD 0D 1A D0 09 AD 13 1A', 'JSL HUDB\n BCS $82F6E5'),
    (0x82F6FC, 'AD 0D 1A D0 09 AD 13 1A', 'JSL HUDB\n BCS $82F70A'),
    (0x82F721, 'AD 0D 1A D0 07 AC 13 1A', 'JSL HUDB\n BCS $82F72D'),
    (0x82FA79, 'AD 0D 1A D0 09 AD 13 1A', 'JSL HUDB\n BCS $82FA87'),
    (0x82FAB8, 'AD 0D 1A D0 07 AD 13 1A', 'JSL HUDB\n BCS $82FAC4'),
    (0x82F783, 'A0 00 00 AD E1 09', 'JSL HUDX'),
    (0x84CA52, '9C CA 15 9C 45 1C', 'JSL NEXT'),
    (0x81CA95, '8D 8B 19 B9 12 00 A8 A9 00 21 22 4E BE 82', 'LDA #0\n BRA $81CAA3'),
]


def offset(a):
    return ((a >> 16) & 0x7F) * 0x8000 + (a & 0x7FFF)


def build(rom):
    if zlib.crc32(rom) != ROM_CRC:
        sys.exit('Expected Venom - Spider-Man - Separation Anxiety (USA), 3 MiB without header, CRC32 919C509D.')
    d = bytearray(rom)
    for a in re.findall(r'(?:J[MS]L|B[A-Z]{2}) \$([0-9A-F]{6})', CODE + ' '.join(h[2] for h in HOOKS)):
        for pc, old, _ in HOOKS:            # such a jump once wrote zeros over the game's memory
            assert not pc < int(a, 16) < pc + len(bytes.fromhex(old)), 'jump into our own patch at %06X' % pc
    sym = {**SYM, 'NSTAGES2': 2 * len(STAGES), 'CLR': SYM['LASTHP'], 'ENDCLR': SYM['PRV2']}
    code, lab = assemble(CODE + stage_data(), org=ORG, symbols=sym, m=0, x=0)
    o = offset(ORG)
    assert len(code) <= 0x8000 and set(d[o:o + len(code)]) == {0}, 'no room'
    d[o:o + len(code)] = code
    for pc, old, src in HOOKS:
        o, old = offset(pc), bytes.fromhex(old)
        assert d[o:o + len(old)] == old, 'unexpected bytes at %06X' % pc
        new, _ = assemble(src, org=pc, symbols={**sym, **lab}, m=0, x=0)
        assert len(new) <= len(old), hex(pc)
        d[o:o + len(old)] = new + b'\xEA' * (len(old) - len(new))
    d[0x7FDC:0x7FE0] = b'\xff\xff\x00\x00'
    c = (sum(d) + sum(d[0x200000:])) & 0xFFFF        # 3 MiB: the last one counts twice
    d[0x7FDC:0x7FE0] = (c ^ 0xFFFF).to_bytes(2, 'little') + c.to_bytes(2, 'little')
    return bytes(d), lab, len(code)


if __name__ == '__main__':
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, ROM)
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, NAME)
    data, _, n = build(open(src, 'rb').read())
    with open(out, 'wb') as f:
        f.write(data)
    print('Wrote %s: CRC32 %08X, %d bytes of code' % (out, zlib.crc32(data), n))
