"""Build the 'AI Co-op' hack of Venom / Spider-Man: Separation Anxiety (USA, Europe), Mega Drive / Genesis.

Usage: python make_sanxiety_coop.py [original.gen] [output.gen]
A TWO PLAYER GAME starts with the computer as the second hero; player 1 picks Spider-Man or Venom first.
Left/Right on the title menu picks the stage a new game starts at.

ROM: 3 MiB, CRC32 512ADE32. Our code goes at $300000 (file grown by 64 KiB); header ROM end and checksum updated.

What it does (the co-op standard: skill hack-coop, tests R1-R11)
- After TWO PLAYER GAME the one player game's own SPIDERMAN / VENOM menu picks player 1's hero.
- The computer plays the other one. Pad 2 Start: computer / human and back.
- Pad 1 Down + Start, or Mode on a 6 button pad: he comes to player 1; when he is out he is back with the lives the game was
  started with. The request waits up to 3 s until both can move. That Start never reaches the game, so it doesn't pause.
- He goes for the closest enemy (|dx| + 2|dy|) near player 1, a hurt one or one who holds player 1 first: punches, web shots
  and jump kicks from further off, keeps hitting an enemy he holds. Hit twice in a short time: he jumps out with a kick (ESC),
  many enemies reach further than his punch. No enemy: he follows.
- He can't touch items, find secret rooms or fall to his death. The screen follows player 1 alone. Left behind or stuck: he is
  put on player 1, blinking 2 s.
- He is out: player 1 plays on, his 0 stays on the screen, he is back at the next stage. Player 1 is out: he takes one of the
  partner's lives if that one has two or more, else game over.
- Secret rooms are for one: pad 1 plays there, the partner waits outside. Doors: he comes along.
- Title menu: Left/Right pick one of the 18 stages, in playing order, for one and two player games; it starts with the helpers
  lying in the stages before it. A password moves the choice to its stage. Back at stage 1 when the title comes up after a game.
- Otherwise one player games, human + human and the demos are unchanged.

Patches (address: replaced code -> ours)
- $0611DC title set up      -> TITLE: computer off (the demos run from here)
- $061242 title menu loop   -> MENU: the game's loop ($700E6) + Left/Right and the stage line
- $0612C8 TWO PLAYER GAME   -> PICKHERO
- $061434 new game ($70980) -> NEWGAME: computer on, helpers; Venom for player 1 = $1F30 negative
- $02C23E pads, one hero    -> SOLO: pad 1 whoever is up
- $02C292 pads, new presses -> PADS: pad 2 Start, the call, then BRAIN writes the computer's pad word
- $01699E screen centre     -> CAMERA
- $024868 lives left?       -> LASTL: player 1 takes one of the partner's
- $0248CE last life lost    -> OUT
- $0216DA fell into a pit   -> PIT: the partner is put beside player 1
- $01EC6C item touched      -> PICKUP
- $022C06 secret room       -> SECRET: only player 1 finds it
- $02C096 its exit line     -> ROOMEND: not for a hero falling over it dead
- $02C13A out in there      -> SOLOVER: the partner doesn't go on alone
- $073F5E at a door         -> DOOR: the partner is put there too and copies Up/Down
- $01EED2 $01EF74 $01F006 display -> HUDB: both heroes, also while $1F22 = 0
- $0748D8 next stage        -> NEXT
- $022808 / $022904 pause   -> PAUSE / UNPAUSE

Engine map (offsets from a4 = $FF0000; the code is compiled, a3 = $38000)
- Interrupt $38B16 reads the pads ($20358) only while the main loop waits ($2132 = $6934), once per tick (60 Hz).
  Main loop $2C05A; per tick pads $2C23E, objects $2C1AC.
- Pads: held $0A/$0C (pad 1/2), before $16/$18, new $0E/$10. Up $800, Down $400, Left $200, Right $100, A $4000,
  B $8000, C $80, Start $1000 (pause); X $10 call the helper, Z $20 next helper, Y $40, Mode $2000 (the game doesn't use it).
  3 button pad: A+B+C = X; Start held 8 ticks = Start, let go sooner = Z. As read: $F9DC/$F9DE, bit 0 Up, 1 Down, 7 Start,
  15 Mode. $1F30 negative = pads swapped ($2C29A, swapped back at $2C07E).
- Mode: $1F24 two player game, $1F22 two heroes in play, $1F26/$1F28/$1F2A object / index / pad of the only one ($1F26 is
  $77E while there are two). A second pad's Start joins a one player game with 3 lives or more ($22CF0): left as it is.
- Stage $139C (0, 2 .. $22; $1A-$22 the TRAP stages, $24-$36 secret rooms), $77C events: $2000 + n = go to stage n, $4000
  stage over, $8000 game over.
- Objects: $7A bytes from $77E (Spider-Man), $7F8 (Venom), others $872-$1273. +0 bit 0 active, +2 bit 15 in play, +4 type
  (bit 15 enemy, $10xx items), +6 x, +8 height (smaller = up), +$A depth (bigger = nearer), +$16 bit 14 faces left,
  +$28 state, +$2C bit 14 can't be touched, +$3E HP (full $30), +$50 an enemy's target. Full HP of an enemy: WOUNDED.
- Hero states: 2 stands, 8 goes through a door, $A walks, $C runs, $E up/down, $10 turns, $12/$18 jumps, $28 punches, $2A web,
  $32 jump kick, $36 hit, $38 held (about 90 ticks), $3A lifted, $3C down, $42 dead, $52-$5C holds an enemy. Change it with
  $20E6E (d0 state, d5 hero). A dead hero must be set to 2 before he joins again, else the game resets.
  Enemies: 4 fights, 6 held, $12 hit, $1A knocked down. The heroes can't hurt each other.
- Per hero (+0 Spider-Man, +2 Venom): lives $1FA2 (1 = the last), blinking $1F52. Lives of a new game $1FFA. Taken at $24958,
  the check for the last one is at $24868. Scroll $70/$74; it follows the point $1DEC/$1DEE/$1DF0,
  only while that moves.
- Pits: only stage 2, where the floor map ($18FD4) is empty. The floor's height is $13B0; below it HP 0 and state $42 ($216A8).
- Doors: stages 4, $A, $C; list at ($3C) + $8550 + stage, room $2012, target $2014, check $73E00. Two heroes have to hold
  Up/Down there together ($201A = 3), at the same depth. The fade ($1FF4) is one counter for both: a hook that changes d5 in
  the camera code ($1696A, called at $23408) puts them out of step and the screen stays black.
- Secret rooms: way in $73CEA, who $13DE, outside again if $13D6; the end is $120 to the right of the scroll ($2C096).
  In the original too: dead over that line = outside with an empty bar (and with no life left he then lives for ever).
- Helpers: number $20DE + 2 x type (at most 9, +2 for each found), selected $20D4, items $1032-$103A.
- Display: what to redraw $D0: $8000 score, $4000 HP, $2000 lives, $100 helper.
- Stage order: 0 2 4 1A 6 8 1C A C 1E E 10 20 12 14 22 16 18 (next one: word $1C of the stage record, $13A2).
- A new game starts at $139C: 0 after a game ($2BFF4), else set by a password ($52D44). Only stage 0 shows the story.
- Text: $70374 prints $78000 + d0 (word), $70382 the address d0. $FE row = centred, $FF end; colour $1460.
  The names come from the game's unused stage menu ($7000E, texts $7021C, table $30000).
- Titles and menus: $611DC; $70090 draws a menu, $70124 runs it. A look-alike title at $2BF4C is never reached.

Tests: tools/sanxiety/run.sh (rules.lua and stages.lua PASS/FAIL, aitest.lua statistics; start.lua makes their states, from the
patched ROM). Measured 2026-12-25, 90 one minute fights, against the version before the co-op standard: damage dealt 292 (308,
within the spread of 12), hits taken 10.5 (12.6), most in a row 8 (17), longest time without hitting anybody 8.1 s on average
(6.7). BRAIN costs 0.8 % of the frames (at most 3 % in a stage).
"""
import glob
import os
import struct
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'tools', 'common'))
from asm68k import assemble  # noqa: E402

ROM_CRC = 0x512ADE32
NAME = 'Separation Anxiety - AI Co-op.gen'
ORG, SIZE = 0x300000, 0x10000

SYM = dict(
    # our RAM: above the initial stack pointer ($FFFE20); nothing in the game refers to it, cleared at power-on
    AI=0xFFFE40, HERO=0xFFFE42, LASTHP=0xFFFE4A, HURT=0xFFFE4C,
    ESC=0xFFFE4E, CDW=0xFFFE50, CDJ=0xFFFE52, FARC=0xFFFE54, FOLW=0xFFFE56, LX=0xFFFE58, LY=0xFFFE5A, STK=0xFFFE5C,
    TICK=0xFFFE5E, PAUSED=0xFFFE60, COOP=0xFFFE62, ST1=0xFFFE64, ST2=0xFFFE66, MASK1=0xFFFE68, MASK2=0xFFFE6A,
    PEND=0xFFFE6C, TGT=0xFFFE6E, STSEL=0xFFFE70, DOORT=0xFFFE72,
    PADR1=0xFFF9DC, PADR2=0xFFF9DE,  # the pads as read: bit 0 up, 1 down, 7 Start, 15 Mode
    # players: P1 = Spider-Man, P2 = Venom
    SPIDEY=0x77E, VENOM=0x7F8, FOES=0x872, FOES_END=0x12EE, OBJ=0x7A,
    # tuning
    MASKT=12, PENDT=180, WOUND=8, RESCUE=0x200, REACH=0x24, STOP=0x1E, LINE=4, SEE_M=0xB0, LEASH=0xA0, SCR_L=8, SCR_R=0xF8,
    WEB_N=0x50, WEB_F=0x90, WEB_T=150, KICK_N=0x34, KICK_F=0x50, KICK_T=200, KICK_A=0x30,
    HURT_1=90, HURT_M=100, ESC_T=4, NEAR_X=0x20, FAR_X=0x38, NEAR_Y=4, FAR_Y=0x0E,
    LOST_X=0xC0, LOST_Z=0x30, LOST_T=150, STUCK_T=90,
    STCOL=0xA000,  # colour of the stage line
    # pad words
    UP=0x800, DOWN=0x400, LEFT=0x200, RIGHT=0x100, BTN_A=0x4000, BTN_B=0x8000, BTN_C=0x80, START=0x1000,
)

# playing order and the game's own names for the stages ($7021C; $0E is INTERNAL LIFE FOUNDATION there, too long)
STAGES = [
    (0x00, 'CITY STREETS'), (0x02, 'THE BRIDGE'), (0x04, 'THE WOODS'), (0x1A, 'TRAP 1'), (0x06, 'ENTER THE FOUNDATION'),
    (0x08, 'UNDERGROUND CITY'), (0x1C, 'TRAP 2'), (0x0A, 'MALL'), (0x0C, 'VENTS'), (0x1E, 'TRAP 3'),
    (0x0E, 'LIFE FOUNDATION'), (0x10, 'SECURITY ZONE 1'), (0x20, 'TRAP 4'), (0x12, 'HI-TECH GREEN HOUSE'),
    (0x14, 'WAREHOUSE'), (0x22, 'TRAP 5'), (0x16, 'SECURITY ZONE 2'), (0x18, 'CARNAGE RESTING PLACE'),
]
# helpers lying in each stage or dropped by its enemies (tools/sanxiety/list.py); each is worth two calls
ICONS = {0x02: [4], 0x04: [1, 2], 0x08: [2], 0x0A: [1, 1, 2], 0x0C: [1, 1, 2], 0x0E: [3, 3], 0x10: [3, 3], 0x12: [1, 2], 0x14: [1, 2],
         0x1A: [2], 0x1C: [1, 1], 0x1E: [2]}
ROW, WIDTH, TEXTLEN = 0x1A, 30, 34   # text: $FE row, WIDTH characters, $FF, 0


def stage_data():
    order = ', '.join(f'${n:x}' for n, _ in STAGES)
    out = [f'ORDER: dc.w {order}', 'TEXTS:']
    for i, (_, name) in enumerate(STAGES):
        t = b'\xfe%c%s\xff' % (ROW, f'STAGE {i + 1} {name}'.center(WIDTH).encode())
        t = t.ljust(TEXTLEN, b'\0')
        out.append('  dc.b ' + ', '.join(map(str, t)))
    got = [0] * 5
    out.append('HELP:')
    for n, _ in STAGES:
        out.append('  dc.b ' + ', '.join(str(min(9, 2 * g)) for g in got))
        for h in ICONS.get(n, ()):
            got[h] += 1
    return '\n'.join(out) + '\n'


# (address, original bytes, replacement source, padded with nop)
HOOKS = [
    (0x61242, '4EB9000700E6', 'jsr MENU.l'),
    (0x612C8, '303C077E2C4C', 'jsr PICKHERO.l'),
    (0x61434, '4EB900070980', 'jsr NEWGAME.l'),
    (0x611DC, '426C2146426C213E', 'jsr TITLE.l'),
    (0x22808, '4EB90003A606', 'jsr PAUSE.l'),
    (0x22904, '4EB90003A61C', 'jsr UNPAUSE.l'),
    (0x2C23E, '4A6C1F226600003C', 'jsr SOLO.l\n bne.s $2C280'),
    (0x2C292, '4EB900020314', 'jsr PADS.l'),
    (0x1699E, '302C1F2267000068', 'jsr CAMERA.l\n beq.s $16A0C'),
    (0x24868, '4DEC1FA230366000', 'jsr LASTL.l'),
    (0x216DA, '4DEC003442765000', 'jsr PIT.l'),
    (0x22C06, '4EB900073CEA', 'jsr SECRET.l'),
    (0x73F5E, '302C1F2267000030', 'jsr DOOR.l\n beq.s $73F94'),
    (0x1EED2, '302C1F2266000014', 'jsr HUDB.l\n bne.s $1EEEC'),
    (0x1EF74, '302C1F226600000E', 'jsr HUDB.l\n bne.s $1EF88'),
    (0x1F006, '302C1F2266000014', 'jsr HUDB.l\n bne.s $1F020'),
    (0x2C096, '3A2C1F264DEC0006', 'jsr ROOMEND.l'),
    (0x2C13A, '302C1F246700003C', 'jsr SOLOVER.l\n beq.s $2C17C'),
    (0x248CE, '302C1F2267000056', 'jsr OUT.l\n beq.s $2492A'),
    (0x1EC6C, '4DD430366000', 'jsr PICKUP.l'),
    (0x748D8, '426C13C4426C213A', 'jsr NEXT.l'),
]

CODE = r"""
; TWO PLAYER GAME chosen: the one player game's own SPIDERMAN / VENOM menu, for player 1
PICKHERO:
        move.w  $a(a4), d0          ; wait until Start is let go
        or.w    $c(a4), d0
        bne.s   PICKHERO
        clr.w   $a(a4)
        clr.w   $c(a4)
        move.l  #$ffff8c7e, d0
        jsr     $70374.l
        lea     $7020c.l, a0
        jsr     $70090.l
        jsr     $70124.l
        move.w  d0, HERO.w
        move.w  #$77e, d0           ; replaced code
        movea.l a4, a6
        rts

; the title menu's loop: d7 = ticks until the demo. Returns the choice in d0, or $FFF9CE set = time is up
MENU:   move.w  d7, $145a(a4)
        bsr     SHOW
mn_l:   jsr     $3820e.l            ; next tick, reads the pads
        move.w  d7, -(a7)
        jsr     $7013e.l            ; Up/Down: d5 = 1, Start: d0 = choice, else -1
        move.w  d0, -(a7)
        bpl.s   mn_2
        move.w  $e(a4), d1
        andi.w  #LEFT+RIGHT, d1
        beq.s   mn_2
        bsr     INDEX
        andi.w  #LEFT, d1
        bne.s   mn_p
        addq.w  #2, d0
        cmpi.w  #NSTAGES*2, d0
        bcs.s   mn_s
        moveq   #0, d0
        bra.s   mn_s
mn_p:   subq.w  #2, d0
        bpl.s   mn_s
        move.w  #NSTAGES*2-2, d0
mn_s:   lea     ORDER.l, a0
        move.w  (a0, d0.w), $139c(a4)
        move.w  $139c(a4), STSEL.w
        bsr     SHOW
        moveq   #1, d5
mn_2:   move.w  (a7)+, d0
        move.w  (a7)+, d7
        tst.w   d0
        bpl.s   mn_go
        tst.w   d5                  ; a press starts the wait again
        beq.s   mn_3
        move.w  $145a(a4), d7
mn_3:   subq.w  #1, d7
        bpl.s   mn_l
        st      $fff9ce.l
        rts
mn_go:  sf      $fff9ce.l
        rts

; d0 = 2 x place of stage $139C in ORDER (0 if it isn't there)
INDEX:  lea     ORDER.l, a0
        moveq   #0, d0
in_l:   move.w  (a0, d0.w), d2
        cmp.w   $139c(a4), d2
        beq.s   in_x
        addq.w  #2, d0
        cmpi.w  #NSTAGES*2, d0
        bcs.s   in_l
        moveq   #0, d0
in_x:   rts

; the stage line
SHOW:   movem.l d0-d7/a0-a6, -(a7)
        bsr.s   INDEX
        mulu.w  #HALFTEXT, d0
        addi.l  #TEXTS, d0
        move.w  $1460(a4), -(a7)
        move.w  #STCOL, $1460(a4)
        bsr.s   PRINT
        move.w  (a7)+, $1460(a4)
        movem.l (a7)+, d0-d7/a0-a6
        rts
PRINT:  dc.w    $40e7, $46fc, $2700 ; the start of $70374: move.w sr, -(a7) / move.w #$2700, sr
        jmp     $70382.l

NEWGAME:
        jsr     $70980.l            ; replaced code; clears $1F30 and the helpers
        clr.w   AI.w
        clr.w   COOP.w
        bsr     HELPERS
        tst.w   $1f24(a4)
        beq.s   ng_x
        move.w  #1, AI.w
        move.w  #1, COOP.w
        clr.w   PAUSED.w
        clr.w   HURT.w
        clr.w   ESC.w
        clr.w   FARC.w
        clr.w   PEND.w
        clr.w   TGT.w
        clr.w   DOORT.w
        clr.w   MASK1.w
        clr.w   MASK2.w
        tst.w   HERO.w
        beq.s   ng_x
        move.w  #$ffff, $1f30(a4)   ; the game's own flag: pads swapped, pad 1 plays Venom
ng_x:   rts

; a stage picked on the title starts with the helpers of the stages before it (HELP: 5 bytes per stage)
HELPERS:
        move.w  $139c(a4), d0
        beq.s   he_x
        cmp.w   STSEL.w, d0
        bne.s   he_x                ; a password: as the original
        bsr     INDEX
        lsr.w   #1, d0
        mulu.w  #5, d0
        lea     HELP.l, a0
        adda.w  d0, a0
        lea     $20de(a4), a1
        moveq   #0, d2
he_l:   moveq   #0, d1
        move.b  (a0)+, d1
        beq.s   he_2
        move.w  d1, (a1)
        tst.w   $20d4(a4)
        bpl.s   he_1
        move.w  d2, $20d4(a4)
he_1:   move.w  d2, d0
        lea     $20de(a4), a2
        adda.w  $20d4(a4), a2
        tst.w   (a2)                ; the selected one has to be there
        bne.s   he_2
        move.w  d2, $20d4(a4)
he_2:   addq.l  #2, a1
        addq.w  #2, d2
        cmpi.w  #10, d2
        bcs.s   he_l
he_x:   rts

TITLE:  clr.w   $2146(a4)           ; replaced code
        clr.w   $213e(a4)
        clr.w   AI.w                ; the demos play as they were
        clr.w   COOP.w
        rts
PAUSE:  move.w  #1, PAUSED.w
        jmp     $3a606.l            ; replaced code (sound off)
UNPAUSE:
        clr.w   PAUSED.w
        jmp     $3a61c.l

; one hero alone in a game with the computer (secret rooms, partner out): pad 1 plays whoever it is
SOLO:   tst.w   $1f22(a4)
        bne.s   so_x
        tst.w   AI.w
        beq.s   so_1
        clr.w   $1f2a(a4)
so_1:   tst.w   $1f22(a4)
so_x:   rts

; a0 = the computer's hero, a1 = player 1's, d1 = index (0/2) of the computer's hero
WHO:    moveq   #2, d1
        lea     VENOM(a4), a0
        lea     SPIDEY(a4), a1
        tst.w   $1f30(a4)
        bpl.s   wh_x
        moveq   #0, d1
        lea     SPIDEY(a4), a0
        lea     VENOM(a4), a1
wh_x:   rts

; every tick, after the pads are read (and swapped)
PADS:   movem.l d0-d7/a0-a6, -(a7)
        tst.w   COOP.w
        beq     pa_x
        lea     $38000.l, a3
        lea     MASK2.w, a2
        bsr     DEC
        btst    #7, PADR2+1.w       ; Start on pad 2, read directly: on a 3 button pad the game only sees it after 8 ticks
        beq.s   pa_2u
        move.w  #MASKT, MASK2.w
        tst.w   ST2.w
        bne.s   pa_2x
        move.w  #1, ST2.w
        bsr     TOGGLE
        bra.s   pa_2x
pa_2u:  clr.w   ST2.w
pa_2x:  lea     MASK1.w, a2
        bsr     DEC
        move.w  PADR1.w, d0         ; pad 1: Mode, or Down + Start
        bmi.s   pa_1d
        btst    #7, d0
        beq.s   pa_1u
        tst.w   MASK1.w             ; the Start of a call never reaches the game
        beq.s   pa_1n
        move.w  #MASKT, MASK1.w
pa_1n:  btst    #1, d0
        beq.s   pa_1h
pa_1d:  tst.w   ST1.w
        bne.s   pa_1x
        tst.w   AI.w
        beq.s   pa_1h
        tst.w   PAUSED.w
        bne.s   pa_1h
        move.w  #PENDT, PEND.w
        move.w  #MASKT, MASK1.w
pa_1h:  move.w  #1, ST1.w
        bra.s   pa_1x
pa_1u:  clr.w   ST1.w
pa_1x:  bsr     WHO
        tst.w   MASK1.w
        beq.s   pa_1y
        moveq   #2, d0
        sub.w   d1, d0
        lea     $a(a4, d0.w), a2
        andi.w  #$efdf, (a2)        ; no Start, no change of the helper
        tst.w   $1f22(a4)
        bne.s   pa_1y
        andi.w  #$efdf, $a(a4)
        andi.w  #$efdf, $c(a4)
pa_1y:  tst.w   PEND.w
        beq.s   pa_1z
        tst.w   PAUSED.w
        bne.s   pa_1z
        subq.w  #1, PEND.w
        bsr     CALL
pa_1z:  tst.w   $1f24(a4)
        beq.s   pa_x
        tst.w   $1f22(a4)
        beq.s   pa_x
        lea     $a(a4, d1.w), a3    ; the pad word of the partner
        tst.w   AI.w
        beq.s   pa_h
        bsr     BRAIN
        tst.w   DOORT.w
        beq.s   pa_b
        subq.w  #1, DOORT.w
        moveq   #2, d0
        sub.w   d1, d0
        move.w  $a(a4, d0.w), d7
        andi.w  #UP+DOWN, d7
pa_b:   move.w  d7, (a3)
        bra.s   pa_x
pa_h:   andi.w  #$efff, (a3)        ; his Start is the switch, only pad 1 pauses
        tst.w   MASK2.w
        beq.s   pa_x
        andi.w  #$ffdf, (a3)
pa_x:   movem.l (a7)+, d0-d7/a0-a6
        jmp     $20314.l            ; replaced code: new presses

; computer <-> human. Not while player 1 is out and the human plays on
TOGGLE: tst.w   AI.w
        bne.s   tg_h
        tst.w   $1f22(a4)
        bne.s   tg_a
        cmpi.w  #$24, $139c(a4)
        bcc.s   tg_x
        bsr     WHO
        move.w  a0, d0
        cmp.w   $1f26(a4), d0
        beq.s   tg_x
tg_a:   move.w  #1, AI.w
        clr.w   FARC.w
        clr.w   HURT.w
        clr.w   ESC.w
        rts
tg_h:   tst.w   $1f22(a4)           ; he is out: nobody to take over
        beq.s   tg_x
        clr.w   AI.w
        clr.w   PEND.w
tg_x:   rts

; player 1 calls: the partner comes, or is back with all his lives. Waits (PEND) until both are free to move
CALL:   tst.w   AI.w
        beq.s   cl_0
        cmpi.w  #$24, $139c(a4)     ; secret rooms are for one
        bcs.s   cl_1
        cmpi.w  #$38, $139c(a4)
        bcc.s   cl_1
cl_0:   clr.w   PEND.w
cl_r:   rts
cl_1:   tst.w   $2(a1)
        bpl.s   cl_r
        move.w  $28(a1), d6
        bsr     FREE
        bne.s   cl_r
        tst.w   $1f22(a4)
        beq.s   cl_new
        tst.w   $2(a0)
        bpl.s   cl_r
        move.w  $28(a0), d6
        bsr     FREE
        bne.s   cl_r
        clr.w   PEND.w
        bra     BESIDE
cl_new: clr.w   PEND.w
        lea     $1fa2(a4), a2
        move.w  $1ffa(a4), (a2, d1.w)
        move.w  #$30, $3e(a0)
        move.w  #SPIDEY, $1f26(a4)
        clr.w   $1f28(a4)
        clr.w   $1f2a(a4)
        move.w  #1, $1f22(a4)
        ori.w   #$e000, $d0(a4)     ; draw the bars and lives again
        clr.w   $2c(a0)
        clr.w   LASTHP.w
        bra     STAND

; him beside player 1, standing, for 2 s blinking and safe. a0/a1/d1 from WHO
STAND:  movem.l d0-d7/a0-a6, -(a7)
        move.w  d1, $84(a4)
        move.w  a0, d5
        ext.l   d5
        clr.w   $34(a0)
        clr.w   $38(a0)
        moveq   #2, d0
        jsr     $20e6e.l
        movem.l (a7)+, d0-d7/a0-a6
        ori.w   #$8000, $2(a0)
BESIDE: move.w  $6(a1), $6(a0)
        move.w  $8(a1), $8(a0)
        move.w  $a(a1), $a(a0)
        lea     $1f52(a4), a2
        move.w  #$78, (a2, d1.w)
        clr.w   FARC.w
        clr.w   STK.w
        rts

; hero d5 fell below the floor: the computer's costs no life
PIT:    clr.w   $34(a4, d5.w)       ; replaced code
        tst.w   AI.w
        beq.s   pt_x
        tst.w   $1f22(a4)
        beq.s   pt_x
        movem.l d0-d1/a0-a2, -(a7)
        bsr     WHO
        cmp.w   a0, d5
        bne.s   pt_n
        move.w  $84(a4), -(a7)
        bsr     STAND
        move.w  (a7)+, $84(a4)
        clr.w   $1cc0(a4)           ; this tick's moves
        clr.w   $1cc2(a4)
        clr.w   $1cc4(a4)
        movem.l (a7)+, d0-d1/a0-a2
        addq.l  #4, a7
        jmp     $2171e.l
pt_n:   movem.l (a7)+, d0-d1/a0-a2
pt_x:   rts

; the lives of the dying hero d6 (index), Z = none. Player 1 takes one of the computer's if that one has two
LASTL:  lea     $1fa2(a4), a6
        move.w  (a6, d6.w), d0
        bne.s   ll_x
        tst.w   AI.w
        beq.s   ll_x
        movem.l d1/a0-a1, -(a7)
        bsr     WHO
        cmp.w   d1, d6
        beq.s   ll_1
        cmpi.w  #2, (a6, d1.w)
        bcs.s   ll_1
        subq.w  #1, (a6, d1.w)
        move.w  #1, (a6, d6.w)
        ori.w   #$2000, $d0(a4)
ll_1:   movem.l (a7)+, d1/a0-a1
        move.w  (a6, d6.w), d0
ll_x:   tst.w   d0
        rts

; hero d5 at a door, Up/Down held. The game waits for both there, at the same depth, and then moves them through in step (one
; fade counter for the two). So the computer's hero is put there too and copies the press (DOORT)
DOOR:   move.w  $1f22(a4), d0       ; replaced code: Z = one hero, through it at once
        beq.s   do_x
        tst.w   AI.w
        beq.s   do_2
        movem.l d0-d7/a0-a6, -(a7)
        bsr     WHO
        cmp.w   a1, d5
        bne.s   do_1
        move.w  #3, DOORT.w
        move.w  $28(a0), d6
        bsr     FREE
        beq.s   do_f
        move.w  $84(a4), -(a7)
        bsr     STAND
        move.w  (a7)+, $84(a4)
        bra.s   do_1
do_f:   bsr     BESIDE
do_1:   movem.l (a7)+, d0-d7/a0-a6
do_2:   moveq   #1, d0
do_x:   rts

; the way into a secret room: player 1's to find
SECRET: tst.w   AI.w
        beq.s   se_1
        tst.w   $1f22(a4)
        beq.s   se_1
        movem.l d1/a0-a1, -(a7)
        bsr     WHO
        cmp.w   a0, d5
        movem.l (a7)+, d1/a0-a1
        bne.s   se_1
        rts
se_1:   jmp     $73cea.l

; are both heroes on the display? Also while the computer's is out or waits outside a secret room
HUDB:   move.w  $1f22(a4), d0
        bne.s   hu_x
        move.w  AI.w, d0
hu_x:   rts
; the end of a secret room is a line on its floor. A hero falling over it dead would leave with no life and go on for ever
ROOMEND:
        move.w  $1f26(a4), d5       ; replaced code
        lea     $6(a4), a6
        tst.w   AI.w
        beq.s   ro_x
        cmpi.w  #$42, $22(a6, d5.w)
        bne.s   ro_x
        addq.l  #4, a7
        jmp     $2c0bc.l
ro_x:   rts

; out in a secret room: does the other hero play on ($1F24, Z = no)? The computer's not without player 1
SOLOVER:
        move.w  $1f24(a4), d0
        beq.s   sv_x
        tst.w   AI.w
        beq.s   sv_2
        movem.l d1/a0-a1, -(a7)
        bsr     WHO
        move.w  $1f28(a4), d0
        cmp.w   d1, d0
        movem.l (a7)+, d1/a0-a1
        beq.s   sv_2
        moveq   #0, d0
        rts
sv_2:   moveq   #1, d0
sv_x:   rts

; the screen follows player 1 alone while the computer plays. The original waits while either hero appears or dies, and scrolls
; only as the point moves: whoever reached the edge meanwhile was stuck there. So only player 1's own state counts here
CAMERA: move.w  $1f22(a4), d0       ; replaced code: Z = one hero
        beq.s   ca_x
        tst.w   AI.w
        beq.s   ca_2
        movem.l d1/a0-a1, -(a7)
        bsr     WHO
        move.w  $28(a1), d0
        beq.s   ca_n
        cmpi.w  #4, d0
        beq.s   ca_n
        cmpi.w  #$40, d0
        beq.s   ca_n
        cmpi.w  #$42, d0
        beq.s   ca_n
        move.w  $6(a1), $1dec(a4)
        move.w  $8(a1), $1dee(a4)
        move.w  $a(a1), $1df0(a4)
ca_n:   movem.l (a7)+, d1/a0-a1
        move.w  #SPIDEY, d5         ; as the original leaves it: the door code ($23408) goes on with it
        addq.l  #4, a7
        rts
ca_2:   moveq   #1, d0
ca_x:   rts

; a hero lost his last life. Z set = game over, else the other one plays on
OUT:    move.w  $1f22(a4), d0
        beq.s   ou_x
        tst.w   AI.w
        beq.s   ou_2
        movem.l d1/a0-a1, -(a7)
        bsr     WHO
        move.w  d1, d0
        movem.l (a7)+, d1/a0-a1
        cmp.w   $84(a4), d0
        beq.s   ou_2
        moveq   #0, d0              ; player 1: game over
        rts
ou_2:   moveq   #1, d0
ou_x:   rts

; item at d5 touched by hero d6? The computer's hero never does. Returns the hero's flags word in d0
PICKUP: movea.l a4, a6
        move.w  (a6, d6.w), d0
        tst.w   AI.w
        beq.s   pi_x
        tst.w   $1f22(a4)
        beq.s   pi_x
        movem.l d1/a0-a1, -(a7)
        bsr     WHO
        cmp.w   a0, d6              ; low words: a4 is $FF0000
        bne.s   pi_1
        moveq   #0, d0
pi_1:   movem.l (a7)+, d1/a0-a1
pi_x:   rts

; the next stage: a computer partner who was out is back
NEXT:   clr.w   $13c4(a4)           ; replaced code
        clr.w   $213a(a4)
        tst.w   AI.w
        beq.s   ne_x
        tst.w   $1f24(a4)
        beq.s   ne_x
        movem.l d0-d1/a0-a2, -(a7)
        bsr     WHO
        lea     $1fa2(a4), a2
        tst.w   (a2, d1.w)
        bne.s   ne_1
        move.w  $1ffa(a4), (a2, d1.w)
        move.w  #$30, $3e(a0)
        move.w  #1, $1f22(a4)
        move.w  #SPIDEY, $1f26(a4)
        clr.w   $1f28(a4)
        clr.w   $1f2a(a4)
ne_1:   movem.l (a7)+, d0-d1/a0-a2
ne_x:   rts

; ---- the computer partner. a0 = him, a1 = player 1, d1 = his index. Returns his pad word in d7
BRAIN:  moveq   #0, d7
        addq.w  #1, TICK.w
        tst.w   PAUSED.w
        bne     br_x
        tst.w   $2(a0)              ; not in play
        bpl     br_x
        lea     CDW.w, a2
        bsr     DEC
        lea     CDJ.w, a2
        bsr     DEC
        lea     HURT.w, a2
        bsr     DEC
        move.w  $28(a0), d6         ; ESC waits for the end of the stun
        bsr     FREE
        bne.s   br_e
        lea     ESC.w, a2
        bsr     DEC
br_e:   move.w  $3e(a0), d0         ; hit twice within HURT_1 ticks: these reach further than he does. Out of there
        cmp.w   LASTHP.w, d0
        bge.s   br_1
        addi.w  #HURT_1, HURT.w
        cmpi.w  #HURT_M, HURT.w
        bcs.s   br_1
        clr.w   HURT.w
        move.w  #ESC_T, ESC.w
br_1:   move.w  d0, LASTHP.w
        bsr     CATCHUP
        bsr     TARGET              ; a2 = target or 0, d2/d3 = its dx/dy, d4/d5 = |dx|/|dy|
        move.w  $28(a0), d6
        cmpi.w  #$12, d6
        beq     AIR
        cmpi.w  #$18, d6
        beq     AIR
        cmpi.w  #$28, d6            ; punching: go on
        beq.s   br_2
        cmpi.w  #$38, d6            ; held by one: struggle
        beq     MASH
        cmpi.w  #$52, d6            ; holding an enemy: hit him
        bcs.s   br_3
        cmpi.w  #$5c, d6
        bls     MASH
br_3:   bsr     FREE
        bne     br_x
br_2:   move.l  a2, d0
        beq     FOLLOW
        clr.w   FOLW.w
        tst.w   ESC.w
        bne     FLEE
        cmpi.w  #LINE, d5
        bhi.s   br_go
        cmpi.w  #REACH, d4
        bls.s   HITIT
        tst.w   CDW.w
        bne.s   br_k
        cmpi.w  #WEB_N, d4
        bcs.s   br_k
        cmpi.w  #WEB_F, d4
        bhi.s   br_k
        bsr     FACE
        bne     br_x
        move.w  #BTN_C, d7          ; web shot
        move.w  #WEB_T, CDW.w
        rts
br_k:   tst.w   CDJ.w
        bne.s   br_go
        cmpi.w  #KICK_N, d4
        bcs.s   br_go
        cmpi.w  #KICK_F, d4
        bhi.s   br_go
        bsr     TOWARD
        ori.w   #BTN_B, d7          ; jump kick
        move.w  #KICK_T, CDJ.w
        rts
br_go:  cmpi.w  #LINE, d5
        bls.s   br_g2
        bsr     VERT
br_g2:  cmpi.w  #STOP, d4
        bls.s   br_x
        bsr     TOWARD
br_x:   rts

HITIT:  bsr     FACE
        bne     br_x
MASH:   move.w  TICK.w, d0          ; 2 ticks on, 2 off
        andi.w  #2, d0
        beq     br_x
        move.w  #BTN_A, d7
        rts

AIR:    move.l  a2, d0
        beq.s   br_x
        cmpi.w  #KICK_A, d4
        bhi.s   ai_1
        tst.w   TICK.w
        move.w  TICK.w, d0
        andi.w  #2, d0
        beq.s   ai_1
        ori.w   #BTN_A, d7
ai_1:   bra     TOWARD

FLEE:   ori.w   #BTN_B, d7          ; jump away; AIR turns it into a kick at him
        neg.w   d2
        bsr     TOWARD
        rts

; pad 1's hero to follow: d2/d3 = dx/dy, d4/d5 = the same without sign
FOLLOW: bsr     MATE
        tst.w   FOLW.w
        bne.s   fo_1
        cmpi.w  #FAR_X, d4
        bhi.s   fo_go
        cmpi.w  #FAR_Y, d5
        bhi.s   fo_go
        rts
fo_go:  move.w  #1, FOLW.w
fo_1:   cmpi.w  #NEAR_X, d4
        bls.s   fo_2
        bsr     TOWARD
fo_2:   cmpi.w  #NEAR_Y, d5
        bls.s   fo_3
        bsr     VERT
fo_3:   tst.w   d7
        bne.s   fo_x
        clr.w   FOLW.w
fo_x:   rts

TOWARD: tst.w   d2
        bmi.s   to_l
        ori.w   #RIGHT, d7
        rts
to_l:   ori.w   #LEFT, d7
        rts
VERT:   tst.w   d3
        bmi.s   ve_u
        ori.w   #DOWN, d7
        rts
ve_u:   ori.w   #UP, d7
        rts

; turned towards dx d2? Z set = yes, else the direction goes into d7
FACE:   move.w  $16(a0), d0
        andi.w  #$4000, d0
        sne     d0                  ; $FF = faces left
        tst.w   d2
        smi     d6
        cmp.b   d0, d6
        beq.s   fa_x
        bsr     TOWARD
        moveq   #1, d0
fa_x:   rts

DEC:    tst.w   (a2)
        beq.s   de_x
        subq.w  #1, (a2)
de_x:   rts

; state d6 = standing, walking, running, up/down? Z set = yes
FREE:   cmpi.w  #2, d6
        beq.s   fr_x
        cmpi.w  #$a, d6
        beq.s   fr_x
        cmpi.w  #$c, d6
        beq.s   fr_x
        cmpi.w  #$e, d6
fr_x:   rts

MATE:   movea.l a1, a2
; d2/d3 = a2's dx/dy from him, d4/d5 = |dx|/|dy|
DIST:   move.w  $6(a2), d2
        sub.w   $6(a0), d2
        move.w  d2, d4
        bpl.s   di_1
        neg.w   d4
di_1:   move.w  $a(a2), d3
        sub.w   $a(a0), d3
        move.w  d3, d5
        bpl.s   di_2
        neg.w   d5
di_2:   rts

; the search costs time (up to 7 % of the frames with a full screen), so only every 4th tick; between them the last one found,
; as long as he can be hit
TARGET: move.w  TICK.w, d0
        andi.w  #3, d0
        beq     FIND
        suba.l  a2, a2
        move.w  TGT.w, d0
        beq.s   ta_x
        lea     (a4, d0.w), a2
        btst    #0, $1(a2)
        beq     FIND
        tst.w   $3e(a2)
        ble     FIND
        move.w  $28(a2), d0
        beq     FIND
        cmpi.w  #6, d0
        beq     FIND
        cmpi.w  #$1a, d0
        beq     FIND
        btst    #6, $2c(a2)
        bne     FIND
        bra     DIST
ta_x:   rts

; the closest enemy (|dx| + 2|dy|) that stands, is on the screen, on his floor and near player 1; TGT = he, for the tests.
; Bigger WOUND, or a bonus for the last target, made him cross the crowd and hit less (tools/sanxiety/aitest.lua)
FIND:   movem.l d1/a1/a3, -(a7)
        suba.l  a3, a3
        move.w  #$7fff, d1
        movea.l a1, a5              ; player 1
        lea     FOES(a4), a2
fi_l:   btst    #0, $1(a2)
        beq     fi_n
        tst.w   $4(a2)              ; enemies: bit 15 of the type
        bpl     fi_n
        move.w  $3e(a2), d0
        ble     fi_n
        move.w  $28(a2), d0         ; not set up yet, held by player 1 (his own is hit before he looks for one), knocked down
        beq     fi_n
        cmpi.w  #6, d0
        beq     fi_n
        cmpi.w  #$1a, d0
        beq     fi_n
        move.w  $2c(a2), d0         ; can't be touched
        andi.w  #$4000, d0
        bne     fi_n
        move.w  $6(a2), d0
        sub.w   $70(a4), d0
        cmpi.w  #SCR_L, d0
        blt     fi_n
        cmpi.w  #SCR_R, d0
        bgt     fi_n
        move.w  $6(a2), d0
        sub.w   $6(a5), d0
        bpl.s   fi_1
        neg.w   d0
fi_1:   cmpi.w  #SEE_M, d0
        bhi     fi_n
        move.w  $8(a2), d0
        sub.w   $8(a0), d0
        bpl.s   fi_2
        neg.w   d0
fi_2:   cmpi.w  #$28, d0
        bhi     fi_n
        bsr     DIST
        move.w  d5, d0
        add.w   d0, d0
        add.w   d4, d0
        bsr     WOUNDED
        beq.s   fi_5
        subi.w  #WOUND, d0
fi_5:   move.w  $28(a5), d2         ; player 1 is held ($38) or lifted ($3A): whoever is at him
        cmpi.w  #$38, d2
        beq.s   fi_6
        cmpi.w  #$3a, d2
        bne.s   fi_7
fi_6:   move.w  $6(a2), d2
        sub.w   $6(a5), d2
        bpl.s   fi_8
        neg.w   d2
fi_8:   cmpi.w  #$30, d2
        bhi.s   fi_7
        subi.w  #RESCUE, d0
fi_7:   cmp.w   d1, d0
        bge     fi_n
        move.w  d0, d1
        movea.l a2, a3
fi_n:   lea     OBJ(a2), a2
        lea     FOES_END(a4), a1
        cmpa.l  a1, a2
        bcs     fi_l
        movea.l a5, a1
        bsr     MATE
        cmpi.w  #LEASH, d4          ; too far from player 1: back first
        bls.s   fi_3
        suba.l  a3, a3
fi_3:   movea.l a3, a2
        move.w  a3, TGT.w
        move.l  a2, d0
        beq.s   fi_x
        bsr     DIST
fi_x:   movem.l (a7)+, d1/a1/a3
        rts

; has enemy a2 less than the full HP of his type ($1AE9C)? Z = no. Changes d2
WOUNDED:
        move.w  $4(a2), d2
        andi.w  #$1ff, d2
        addi.w  #$c16c, d2
        movea.l $3c(a4), a6
        move.w  (a6, d2.w), d2
        movea.l $34(a4), a6
        move.w  (a6, d2.w), d2
        cmp.w   $3e(a2), d2
        bgt.s   wo_y
        moveq   #0, d2
        rts
wo_y:   moveq   #1, d2
        rts

; left behind or stuck: put him on player 1 when both stand
CATCHUP:
        bsr     MATE
        move.w  $8(a1), d0
        sub.w   $8(a0), d0
        bpl.s   cu_1
        neg.w   d0
cu_1:   cmpi.w  #LOST_X, d4
        bhi.s   cu_far
        cmpi.w  #LOST_Z, d0
        bhi.s   cu_far
        tst.w   FOLW.w              ; following but not moving
        beq.s   cu_ok
        move.w  $6(a0), d0
        cmp.w   LX.w, d0
        bne.s   cu_mv
        move.w  $a(a0), d0
        cmp.w   LY.w, d0
        bne.s   cu_mv
        addq.w  #1, STK.w
        cmpi.w  #STUCK_T, STK.w
        bcs.s   cu_ok
        bra.s   cu_go
cu_far: addq.w  #1, FARC.w
        cmpi.w  #LOST_T, FARC.w
        bcc.s   cu_go
        rts
cu_mv:  move.w  $6(a0), LX.w
        move.w  $a(a0), LY.w
        clr.w   STK.w
cu_ok:  clr.w   FARC.w
        rts
cu_go:  move.w  $28(a1), d6
        bsr     FREE
        bne.s   cu_x
        tst.w   $2(a1)
        bpl.s   cu_x
        move.w  $28(a0), d6
        bsr     FREE
        bne.s   cu_x
        bsr     BESIDE
cu_x:   rts
"""


def build(d):
    if zlib.crc32(d) != ROM_CRC:
        raise SystemExit(f'wrong ROM: CRC32 {zlib.crc32(d):08X}, expected {ROM_CRC:08X}')
    code, labels = assemble(CODE + stage_data(), ORG, {**SYM, 'NSTAGES': len(STAGES), 'HALFTEXT': TEXTLEN // 2})
    if len(code) > SIZE:
        raise SystemExit('code too long')
    d = bytearray(d) + code.ljust(SIZE, b'\xff')
    for addr, old, src in HOOKS:
        old = bytes.fromhex(old)
        if d[addr:addr + len(old)] != old:
            raise SystemExit(f'{addr:06X}: {d[addr:addr + len(old)].hex()}, expected {old.hex()}')
        new, _ = assemble(src, addr, {**SYM, **labels})
        assert len(new) <= len(old) and (len(old) - len(new)) % 2 == 0, hex(addr)
        d[addr:addr + len(old)] = new + b'\x4e\x71' * ((len(old) - len(new)) // 2)
    d[0x1A4:0x1A8] = struct.pack('>I', len(d) - 1)
    d[0x18E:0x190] = struct.pack('>H', sum(struct.unpack(f'>{(len(d) - 512) // 2}H', d[512:])) & 0xFFFF)
    return bytes(d), labels


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else glob.glob(os.path.join(HERE, 'Venom*.gen'))[0]
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, NAME)
    rom, labels = build(open(src, 'rb').read())
    open(out, 'wb').write(rom)
    print(f'{out}: CRC32 {zlib.crc32(rom):08X}, code {ORG:06X}-{max(labels.values()):06X}')


if __name__ == '__main__':
    main()
