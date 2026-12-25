"""Build the 'AI Co-op' hack of Venom / Spider-Man: Separation Anxiety (USA, Europe), Mega Drive / Genesis.

Usage: python make_sanxiety_coop.py [original.gen] [output.gen]
A TWO PLAYER GAME starts with the computer as the second hero; player 1 picks Spider-Man or Venom first.
Left/Right on the title menu picks the stage a new game starts at.

ROM: 3 MiB, CRC32 512ADE32. Our code goes at $300000 (file grown by 64 KiB); header ROM end and checksum updated.

What it does
- After TWO PLAYER GAME the one player game's own SPIDERMAN / VENOM menu picks player 1's hero.
- The computer plays the other one. Any button on pad 2: a human takes over; Start held 2 s on pad 2: the computer
  again (a held Start also pauses the game, so the switch ends the pause).
- He goes for the closest enemy (|dx| + 2|dy|) near player 1: punches, web shots and jump kicks from further off, keeps
  hitting an enemy he holds; two hits taken in a row make him step away (ESC). No enemy: he follows.
- He can't touch items. The screen follows player 1 alone. Left behind or stuck: he is put on player 1, blinking 2 s.
- He is out: player 1 plays on, he is back at the next stage with LIVES lives. Player 1 is out: game over.
- Trap rooms are solo rounds: pad 1 plays whichever hero is up.
- Title menu: Left/Right pick one of the 18 stages, in playing order, for one and two player games; a password moves
  the choice to its stage. It is back at stage 1 when the title comes up again after a game.
- Otherwise one player games, human + human and the demos are unchanged.

Patches (address: replaced code -> ours)
- $0611DC title set up      -> TITLE: computer off (the demos run from here)
- $061242 title menu loop   -> MENU: the game's loop ($700E6) + Left/Right and the stage line
- $0612C8 TWO PLAYER GAME   -> PICKHERO
- $061434 new game ($70980) -> NEWGAME: computer on; Venom for player 1 = $1F30 negative
- $02C23E pads, one hero    -> SOLO: pad 1 whoever is up
- $02C292 pads, new presses -> PADS: hand-over, then BRAIN writes the computer's pad word
- $016A44 screen centre     -> CAMERA
- $0248CE last life lost    -> OUT
- $01EC6C item touched      -> PICKUP
- $0748D8 next stage        -> NEXT
- $022808 / $022904 pause   -> PAUSE / UNPAUSE

Engine map (offsets from a4 = $FF0000; the code is compiled, a3 = $38000)
- Interrupt $38B16 reads the pads ($20358) only while the main loop waits ($2132 = $6934), once per tick (60 Hz).
  Main loop $2C05A; per tick pads $2C23E, objects $2C1AC.
- Pads: held $0A/$0C (pad 1/2), before $16/$18, new $0E/$10. Up $800, Down $400, Left $200, Right $100, A $4000,
  B $8000, C $80, Start $1000. $1F30 negative = pads swapped ($2C29A, swapped back at $2C07E).
- Mode: $1F24 two player game, $1F22 two heroes in play, $1F26/$1F28/$1F2A object / index / pad of the only one.
- Stage $139C (0, 2 .. $22; $24-$36 trap rooms), $77C events: $2000 + n = go to stage n, $4000 stage over, $8000 game over.
- Objects: $7A bytes from $77E (Spider-Man), $7F8 (Venom), others $872-$1273. +0 bit 0 active, +2 bit 15 in play, +4 type
  (bit 15 enemy, $10xx items), +6 x, +8 height (smaller = up), +$A depth (bigger = nearer), +$16 bit 14 faces left,
  +$28 state, +$2C bit 14 can't be touched, +$3E HP (full $30), +$50 an enemy's target.
- Hero states: 2 stands, $A walks, $C runs, $E up/down, $12/$18 jumps, $28 punches, $2A web, $32 jump kick, $36 hit,
  $3C down, $42 dead, $52-$5C holds an enemy. Enemies: $12 hit, $1A knocked down.
- Per hero (+0 Spider-Man, +2 Venom): lives $1FA2 (1 = the last), blinking $1F52. Scroll $70/$74.
- Stage order: 0 2 4 1A 6 8 1C A C 1E E 10 20 12 14 22 16 18 (next one: word $1C of the stage record, $13A2).
- A new game starts at $139C: 0 after a game ($2BFF4), else set by a password ($52D44). Only stage 0 shows the story.
- Text: $70374 prints $78000 + d0 (word), $70382 the address d0. $FE row = centred, $FF end; colour $1460.
  The names come from the game's unused stage menu ($7000E, texts $7021C, table $30000).
- Titles and menus: $611DC; $70090 draws a menu, $70124 runs it. A look-alike title at $2BF4C is never reached.

Tests: tools/sanxiety/run.sh (start.lua makes its states; rules.lua PASS/FAIL, aitest.lua statistics), long.lua (stalemates),
stages.lua (stage select; its title.State has to come from the patched ROM).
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
    AI=0xFFFE40, HERO=0xFFFE42, WREL=0xFFFE44, HOLD=0xFFFE46, UNP=0xFFFE48, LASTHP=0xFFFE4A, HURT=0xFFFE4C,
    ESC=0xFFFE4E, CDW=0xFFFE50, CDJ=0xFFFE52, FARC=0xFFFE54, FOLW=0xFFFE56, LX=0xFFFE58, LY=0xFFFE5A, STK=0xFFFE5C,
    TICK=0xFFFE5E, PAUSED=0xFFFE60,
    # players: P1 = Spider-Man, P2 = Venom
    SPIDEY=0x77E, VENOM=0x7F8, FOES=0x872, FOES_END=0x12EE, OBJ=0x7A,
    # tuning
    HOLDT=120, REACH=0x24, STOP=0x1E, LINE=4, SEE_M=0xB0, LEASH=0xA0, SCR_L=8, SCR_R=0xF8,
    WEB_N=0x50, WEB_F=0x90, WEB_T=150, KICK_N=0x34, KICK_F=0x50, KICK_T=200, KICK_A=0x30,
    HURT_1=45, HURT_M=80, ESC_T=36, NEAR_X=0x20, FAR_X=0x38, NEAR_Y=4, FAR_Y=0x0E,
    LOST_X=0xC0, LOST_Z=0x30, LOST_T=150, STUCK_T=90, LIVES=2,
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
ROW, WIDTH, TEXTLEN = 0x1A, 30, 34   # text: $FE row, WIDTH characters, $FF, 0


def stage_data():
    order = ', '.join(f'${n:x}' for n, _ in STAGES)
    out = [f'ORDER: dc.w {order}', 'TEXTS:']
    for i, (_, name) in enumerate(STAGES):
        t = b'\xfe%c%s\xff' % (ROW, f'STAGE {i + 1} {name}'.center(WIDTH).encode())
        t = t.ljust(TEXTLEN, b'\0')
        out.append('  dc.b ' + ', '.join(map(str, t)))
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
    (0x16A44, '302C1F226700002E', 'jsr CAMERA.l\n beq.s $16A78'),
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
        jsr     $70980.l            ; replaced code; clears $1F30
        clr.w   AI.w
        tst.w   $1f24(a4)
        beq.s   ng_x
        move.w  #1, AI.w
        move.w  #1, WREL.w
        clr.w   HOLD.w
        clr.w   UNP.w
        clr.w   PAUSED.w
        clr.w   HURT.w
        clr.w   ESC.w
        clr.w   FARC.w
        tst.w   HERO.w
        beq.s   ng_x
        move.w  #$ffff, $1f30(a4)   ; the game's own flag: pads swapped, pad 1 plays Venom
ng_x:   rts

TITLE:  clr.w   $2146(a4)           ; replaced code
        clr.w   $213e(a4)
        clr.w   AI.w                ; the demos play as they were
        rts
PAUSE:  move.w  #1, PAUSED.w
        jmp     $3a606.l            ; replaced code (sound off)
UNPAUSE:
        clr.w   PAUSED.w
        jmp     $3a61c.l

; one hero alone in a game with the computer (trap rooms, partner out): pad 1 plays whoever it is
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
        tst.w   $1f24(a4)
        beq     pa_x
        tst.w   $1f22(a4)
        beq     pa_x
        bsr     WHO
        lea     $a(a4, d1.w), a3    ; the computer hero's pad word
        move.w  (a3), d0
        tst.w   WREL.w              ; after a switch pad 2 has to be let go first
        beq.s   pa_1
        tst.w   d0
        bne.s   pa_0
        clr.w   WREL.w
pa_0:   moveq   #0, d0
        move.w  d0, (a3)
pa_1:   tst.w   AI.w
        beq.s   pa_h
        tst.w   d0
        beq.s   pa_ai
        clr.w   AI.w                ; any button: a human takes over
        move.w  #1, WREL.w
        clr.w   HOLD.w
        clr.w   (a3)
        bra.s   pa_x
pa_ai:  bsr     BRAIN
        move.w  d7, (a3)
        bra.s   pa_x
pa_h:   andi.w  #START, d0
        beq.s   pa_h0
        addq.w  #1, HOLD.w
        cmpi.w  #HOLDT, HOLD.w
        bcs.s   pa_x
        move.w  #1, AI.w            ; Start held: back to the computer
        move.w  #1, WREL.w
        clr.w   (a3)
        clr.w   FARC.w
        move.w  PAUSED.w, UNP.w     ; the press paused the game: go on
pa_h0:  clr.w   HOLD.w
pa_x:   movem.l (a7)+, d0-d7/a0-a6
        jsr     $20314.l            ; replaced code: new presses
        tst.w   UNP.w
        beq.s   pa_r
        clr.w   UNP.w
        ori.w   #START, $e(a4)
pa_r:   rts

; the screen follows player 1 alone while the computer plays
CAMERA: tst.w   $1f22(a4)
        beq.s   ca_x
        tst.w   AI.w
        beq.s   ca_2
        movem.l d1/a0-a1, -(a7)
        bsr     WHO
        move.w  a1, d5
        movem.l (a7)+, d1/a0-a1
        moveq   #0, d0
ca_x:   rts
ca_2:   moveq   #1, d0
        rts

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
        move.w  #LIVES, (a2, d1.w)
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
        lea     ESC.w, a2
        bsr     DEC
        move.w  $3e(a0), d0         ; hit again and again: get out of there
        cmp.w   LASTHP.w, d0
        bge.s   br_1
        addi.w  #HURT_1, HURT.w
        cmpi.w  #HURT_M, HURT.w
        bcs.s   br_1
        clr.w   HURT.w
        move.w  #ESC_T, ESC.w
br_1:   move.w  d0, LASTHP.w
        bsr     CATCHUP
        bsr     FIND                ; a2 = target or 0, d2/d3 = its dx/dy, d4/d5 = |dx|/|dy|
        move.w  $28(a0), d6
        cmpi.w  #$12, d6
        beq     AIR
        cmpi.w  #$18, d6
        beq     AIR
        cmpi.w  #$28, d6            ; punching: go on
        beq.s   br_2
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

FLEE:   neg.w   d2                  ; away from him, towards player 1's line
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

; the closest enemy (|dx| + 2|dy|) that stands, is on the screen, on his floor and near player 1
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
        move.w  $28(a2), d0         ; not set up yet, knocked down
        beq.s   fi_n
        cmpi.w  #$1a, d0
        beq.s   fi_n
        move.w  $2c(a2), d0         ; can't be touched
        andi.w  #$4000, d0
        bne.s   fi_n
        move.w  $6(a2), d0
        sub.w   $70(a4), d0
        cmpi.w  #SCR_L, d0
        blt.s   fi_n
        cmpi.w  #SCR_R, d0
        bgt.s   fi_n
        move.w  $6(a2), d0
        sub.w   $6(a5), d0
        bpl.s   fi_1
        neg.w   d0
fi_1:   cmpi.w  #SEE_M, d0
        bhi.s   fi_n
        move.w  $8(a2), d0
        sub.w   $8(a0), d0
        bpl.s   fi_2
        neg.w   d0
fi_2:   cmpi.w  #$28, d0
        bhi.s   fi_n
        bsr     DIST
        move.w  d5, d0
        add.w   d0, d0
        add.w   d4, d0
        cmp.w   d1, d0
        bcc.s   fi_n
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
        move.l  a2, d0
        beq.s   fi_x
        bsr     DIST
fi_x:   movem.l (a7)+, d1/a1/a3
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
        move.w  $6(a1), $6(a0)
        move.w  $8(a1), $8(a0)
        move.w  $a(a1), $a(a0)
        lea     $1f52(a4), a2
        move.w  #$78, (a2, d1.w)    ; blink for 2 s
        clr.w   FARC.w
        clr.w   STK.w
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
