"""Build the 'Twice as Bad' hack of Bad Dudes (USA).nes: simultaneous 2-player co-op.

Usage: python make_baddudes_twiceasbad.py "<Bad Dudes (USA).nes>" [output.nes]

2 PLAYER on the title menu becomes simultaneous co-op: P1 (pad 1, the character picked on the
select screen) and P2 (pad 2, the other one) on screen at once, with separate health and
lives. "Striker" in these notes means P2 / the partner (the code's names); which dude he
is only changes his look (GRAPHICS). A co-op game starts with the CPU playing P2 (AI below):
most players have no one on pad 2. Start on pad 2 hands P2 to a human, and back, during any
co-op game. Enemies go after P1 (the main record).
1 PLAYER plays as before. Includes the stage select of make_baddudes_stageselect.py, whose
apply() assembles everything (bank-switched code: FAR in the fixed bank maps bank 1 at $A000).

PLAYER RECORD. The game has one player: a 30-byte record at $02A2-$02BF (Y $02A4, X $02A6/7,
anim $02A9, timer slots $02AA/$02BB/$02BC, health $02AB, flags $02A3/$02AC/$02AE/$02AF, attr
$02B8, pose $02B9, state $02BD, lives $02BE, continues $02BF) plus zero page $0D/$C7/$C8/$C9/
$CA/$CC/$CD. $C9 (facing last frame) was shared at first: with Blade and Striker facing
opposite ways in an animation that can turn ($02A9 bit 7, e.g. the knife stab), each update
saw a turn ($88A5: $CA = $80, which stops $02A8 advancing) and both froze in that pose until
something hit one of them. P2's copy is P2BUF/P2ZP. The player update (bank 13 $8000) and the collision pass
(bank 8 $8003) run a second time with the records exchanged (SWAP, unrolled), right after P1's
collisions ($C402 -> COLLIDE2): P2_IN swaps P2 in, P2_OUT swaps P1 back. P2 has its own timer
slots ($16-$18; the boot code hands out $0D-$15), so his hurt/attack timers don't clash.
The stage's walking bounds $02B0-$02B7 (margins, left/right limit X; set at stage start $C729
and at checkpoints $8DA4 by P1's update) are copied from P1 into P2's record before his update:
stale ones held him at a wall that the train stage's left-scrolling camera had left behind.

PADS. The NMI ($CD1F) reads held buttons into $0221/$0222; in gameplay it ORs new pad-1
presses into $0225 and counts A held in $0227 (charged attack, up to $2B). For P2's update
$0221/$0225/$0227 hold pad 2's values (P2_PRESS/P2_CHARGE kept between frames) and PAD_HOLD
makes the NMI ($CD63, where the take-turns mode merged pad 2) keep pad 1 in S_HELD/S_PRESS/
S_CHARGE instead (NMI_HOLD). When Striker plays alone (ROLE) the NMI ORs pad 2 into $0221 there,
as the take-turns mode did (NMI_ROLE).

CAMERA. The player update asks for a scroll in $0260 (bits 0-3 pixels, bit 7 left) when the
player leaves the deadzone x $70-$8F (margins $02B0/$02B1); the NMI ($CBE1) scrolls 1-2 pixels
a frame while the player update waits. P2's update sees no scroll request/step and its camera
outputs ($0260, $04C1-$04C4) are kept apart (CAM_SAVE, REQ2). P2_OUT then keeps P1's request if
P2 stays on screen (x >= $10 after a scroll right, <= $90 after a scroll left, so the camera
doesn't shake between two players pulling apart), else P2's on the same terms, capped at 15
pixels, and clamps both players to camera + $08..$F8.

ENEMIES. Enemies only ever go after Blade (the main record): the game's enemy update is
untouched. Striker fights them and they hurt him when they touch him (the collision pass
runs for each player), but none chooses him as its target. An earlier version made each
enemy chase the nearer player (swapping Striker's fields into the main record around its
handler); it cost about 1000 cycles a frame in busy fights, so it was dropped.

AI. With AI_ON (set by AI_MENU when 2 PLAYER starts, pad 2 Start toggles it) pad2_src (P2_IN)
gets Striker's buttons from AI_THINK (bank 8 $9697-, free $FF space) instead of pad 2. It is
kept simple: an enemy on his floor (|dy| < SEE_DY, pickups $19-$1C skipped) within SEE_D px
in front or behind (any distance in a locked arena): face it ($02A3 bit 7) and walk up to it
(if that keeps him within LEASH px of Blade or brings him closer to Blade, and never past the
scroll line); within HIT_D px punch every 4th frame (two, then Down+A and A in
turn: low hits reach dogs and crouching ninjas), or in a boss arena ($90 = 1; 2 is the
truck/train stages' own scrolling) hold A for the super punch. Else Blade $28+ px higher or
lower and landed (his Y unchanged for 16 frames): Up+B / Down+B every 16 frames. Else walk to
Blade X - $14. Never past the scroll line outside boss arenas (he doesn't lead the camera).
TELEPORT (far): pad 1 Select (SEL_PREV edge), or Striker $28+ px above/below or $60+ px beside
Blade for 180 frames (FAR_T, TP_REQ), puts a fresh copy of Blade's record (SPAWN2) next to
him, keeping Striker's health and lives; only with Blade standing or walking and Striker not
dying. Scripted vertical scrolls (stage 6 and 7 lifts: bank 7 $BDAD/$BDCD move the screen a
pixel per step of $74 and P1's Y with it) move P2's Y the same way (VSYNC2 from KEEP, $74
compared with LAST74), or he sank into the floor / stuck in the wall until it ended.
On the truck stage (1) he never goes down to the road before the boss ($90 = 1): the drop
costs 4 health. Down+B is off there, and during his update the 4 "no floor under him: fall"
jumps of the stand/walk/attack/landing handlers (FALL_SITES, JMP $8BD3 -> JMP (FALL_VEC))
go to NOFALL (code in RAM, copied at each new game by STAGE_IN), which puts him back where
he stood when he was on the roof (Y $60); in the air, dying or on the road he falls as ever.
FALL_VEC is $8BD3 for everyone else (STAGE_IN, P2_OUT); the reset clears it to 0, so
STAGE_IN sets it before any stage runs.
HUD label 'C' instead of '2'. AI_MENU (called first by the stage select's menu code
STAGE_MENU, which runs on title frames with a press, Start included) sets AI_ON from the
cursor line. TAKE_OVER doesn't hand the game to the CPU when Blade is out: with the AI
partner Blade's last life ends the game (game over / continue), as decided.

HUD COLOUR. P2's label and health bars are red: HUD_SPR (bank 8, after POST) puts a sprite
(palette 1 = the game's flash palette 0F 30 16 38, colour 2 = red $16; the same in every
stage) over each of those row-2 cells in a free OAM slot
(Y >= $EF), Y $D7. Glyphs: copies of the HUD font ('P', 'C', '1', '2', bars) in blank tile
pairs $D2/$D4/$E2/$E4/$F2/$F4 of the HUD's BG bank $36, which the HUD IRQ ($D269) maps into R1
above them; 8x16 sprites with even tile numbers come from $0000-$0FFF. No free slot: the white
BG glyph shows.

HEALTH BAR. P2's update draws the bar of whoever is in the main record when he is hit or
heals ($811B/$87E3 -> $C12F -> $D6B3, from $02AB into row 1): P1's bar showed P2's health
until P1's own next change (about 40% of the frames of a fight). P2_OUT, with P1 back and a
HUD upload pending ($BE bit 0), draws P1's bar again ($D6B3).

LIVES. P2's death (his $02AC bit 5, as $C571 checks for P1) costs one of his own lives and he
drops in at the top of the screen ($C843 style); with none left he is out (P2_ON = $40). When P1
loses his last life ($C578 -> LIFE_LOST) while P2 still plays, P2's record takes over the main
one (TAKE_OVER, ROLE: pad 2) and the game goes on; game over / continue only when
both are out (human partner only; see AI). A continue ($C59B -> CONT_HOOK) brings both back. A cleared stage ($C3DD ->
NEXT_STAGE: the game's bonus life and full health) also brings back a player who is out, with
the starting lives ($010A): Blade from ROLE (records swapped back), Striker from P2_ON = $40;
a Striker still in gets the bonus life too. Striker then drops in with Blade (P2_ON = 0 ->
SPAWN2; $C902 runs only at a new game, not between stages). P2 keeps his lives across stages
(P2_EVER, SP_LIVES); a new game starts him with P1's.

GRAPHICS. Each pose is drawn from one 1 KiB CHR bank in sprite register R2 ($0111 -> $44 ->
NMI $CC46), the first byte of the pose's tile list (bank 13 $9A22, index $02B9); R3 holds the
items bank ($3C), R4/R5 the enemies' banks, which each enemy draw requests ($0113/$0115/$0117,
bit 7 = map) every frame it is drawn. CHR grows from 128 to 256 KiB: Striker's copy of each
player bank sits at bank | $80 with black trousers (striker_chr.py: trouser pixels -> colour
1, like the vest), so he uses Blade's palette 0 and the game's own effects stay as they were:
sprite palette 1 is its charge flash ($02B8 bit 5, which the draw turns into palette 1), hit
sparks and the stage 1 boss (an earlier blue-trousered Striker borrowed it, so Blade flashed in
Striker's colours and the boss wore them). The draw ($FD8F ->
DRAW2) draws both and notes their OAM buffer slots; after the whole sprite build ($C8A9 ->
SPR_HOOK -> POST) Striker gets a register no other sprite uses this frame: R5 or R4 if no enemy
asked for it, else R3 if no items tile is in the OAM buffer; his tiles move into that
register's quarter of $1000-$1FFF (+$C0/$80/$40) and the NMI maps his bank there (P2CHR/P2REG,
$CC54, after the game's own requests). If all three are busy (about 4-22% of frames in a busy
fight) Blade and Striker take turns, one frame each (the other's slots off screen, Striker in
R2). R3 lent to Striker is given back (R3_BASE, the game's last request) the first frame he
doesn't use it. With Striker alone in the main record (ROLE) R2 gets his bank.
WHO IS WHO. The select screen sets $023F bit 0 when P1 picks Striker; the original game only
loads a different sprite palette 0 for him ($C7ED: Blade $C823, skin $26; Striker $C833, $28).
Both co-op players share palette 0, so in co-op the black trousers mark Striker instead:
PAL_PICK ($C7ED) loads Blade's palette for both, and with P1 as Striker (STRK = $80) POST
gives P1 the bank | $80 (P1CHR, mapped into R2 by NMI_OVR after the game's own R2 write) and
P2 the plain bank (P2CHR = bank, not bank | $80). 1 PLAYER is as before (Striker's palette). HUD row 2 shows
P2 ("2P", health bar, lives) over the high score ($0262+$28-$32, upload flag $BE).

COST. Co-op runs a second player update, collision pass and player draw every frame (about
twice those parts of the original), plus the hack's own work (record swaps, AI,
P2's CHR register and HUD sprites). Measured in BizHawk on stage 1 (scripted walk and fight,
4000 frames; "lag" = frames where the game logic didn't finish in time): original 1 PLAYER
16%, co-op with the AI partner 36% before the speed-ups below, 26% after.
- SET_BANK ($F758) and two other bank switches ($C8DA, $F766/$F7C8) spun while $04CD was set,
  from the HUD IRQ ($D07F) until the NMI cleared it: they avoided an NMI landing between the
  two MMC3 writes, which leaves the NMI's own register selected for the second write. Busy
  co-op frames reached that window often and lost up to ~30 scanlines there. Now SET_BANK
  notes its register (SEL_SHADOW) and the NMI selects it again on its way out (NMI_END), so
  nothing waits.
- HUD_SPR uses the OAM slots the sprite build left free (from OAM_IDX in the build's
  direction) instead of scanning the buffer, and maps the bar tiles arithmetically.
- The AI thinks every other frame (AI_TICK); its buttons are held in between.
- Enemies no longer pick the nearer player as their target (see ENEMIES).
- speedup.py rewrites slow original code with identical results (checked on RAM snapshots of
  real play, tools/bad-dudes/perf/): the enemy and player sprite draws (~245 and ~180 cycles
  per sprite -> ~140 and ~130) and the collision pass's slot offset and hit box helpers.
  Sprite build in a co-op fight ~11,300 -> ~9,800 cycles a frame, collisions ~600 less.
- ENEMY CAP (co-op): the stage spawner (bank 8 $867F -> SPAWN_CAP) waits while SPAWN_MAX (3)
  of its enemies are in; each one held back comes once one is beaten.
Measured again on all 7 stages (3000 frames of scripted co-op each, Dec 2026): lag 7.9/11.7/
13.6/5.5/13.2/7.5/6.3% before speedup.py and the cap, 6.4/6.7/5.6/3.0/7.1/4.7/3.0% after.

PLAYERS FIRST (flicker). The NES shows 8 sprites per scanline and every fighter is 3 sprites
wide, so both players and one enemy on a line already overflow. The sprite build ($FCE8)
rotates between 4 draw orders by $0500 & 7 (forward/backward OAM fill, enemies in slot order
or reversed), so whatever is drawn last on a full line flickers; the players were drawn
after the items/enemies in 3 of the 4. Now the players come first in the forward orders
($FD13, $FD27) and last in the backward ones ($FD40), so they take the highest-priority
OAM slots: on full lines the enemies flicker, the players don't (dropped player
sprite-lines in co-op fights 5.3 -> 0.2 a frame; the rest are the projectile/item sprites
of $FE4F and bank 7 $A003, still drawn after them).
1 PLAYER runs the original code apart from a few hooks and the bank switches above (which
also make it lag a little less than the original).

FREE SPACE USED. Fixed: $C2EB-$C2F2 and $C459-$C55F (take-turns 2-player code, dead now
that $C2E8 jumps straight on), $C5FB-$C632 (its record save/restore, only called from $C88D,
now NOPs), $CC54-$CC80 (NMI bank requests, rewritten as a loop), $FEDB-$FF2F, $FFE2-$FFF9.
Bank 1 $B694-$BFFE (+ its last byte, $FF, set to $01 so the NMI's bank restore works). Bank 8
$9697-$9FFE (AI, HUD sprites, SPAWN_CAP). RAM $0513-$05C0 (never written by the game). CHR banks $80-$FF
(new); 6 blank tile pairs of CHR bank $36 (HUD glyphs).

Patches (bank, address, original -> new; fixed bank unless noted):
  iNES header byte 5  $10 -> $20 (CHR 256 KiB; Striker's banks appended).
  CHR bank $36 tiles $D2/$D4/$E2/$E4/$F2/$F4 (blank, checked) -> red-HUD glyphs.
  $C2E8  AD 3F 02 30 03 4C 20 C4 4C 59 C4 (to the take-turns 2-player code if $023F bit 7)
         -> JMP $C420, then DRAW1.
  $C8A9  20 E8 FC (JSR sprite build) -> JSR SPR_HOOK.
  $CC54  45 bytes (map R3/R4/R5 requests) -> loop + Striker's bank (CHR_SRC).
  bank 6 $A4DD  8D 3F 02 (STA $023F, title Start) -> JSR COOP_SET: co-op flag, $023F = 0.
  $C7ED  AD 3F 02 29 01 (LDA $023F / AND #1, palette pick) -> JSR PAL_PICK + NOP NOP: Blade's
         palette in co-op (WHO IS WHO).
  $CC54-$CC80 (NMI R3-R5 writes) -> CHR_SRC loop + JMP NMI_OVR (P1CHR into R2, P2CHR into P2REG).
  $C902  AD 09 01 (new game's stage init, LDA $0109) -> JSR STAGE_START (-> STAGE_IN):
         NOFALL and FALL_VEC set.
  $C3DD  EE BE 02 A9 0A 8D AB 02 (stage cleared: INC lives, health 10) -> LDA #8 / JSR FAR /
         3x NOP (NEXT_STAGE).
  bank 13 $8819, $8866, $88DF, $8B6B  4C D3 8B (JMP $8BD3, fall) -> 6C 92 05 (JMP (FALL_VEC)).
  $C402  20 03 80 (collision pass) -> JSR COLLIDE2.
  $FD8F  AD BD 02 (player draw) -> JMP DRAW2.
  $C88D  20 FB C5 20 09 C6 (take-turns record saves) -> 6x NOP.
  $C578  CE BE 02 (DEC lives) -> JSR LIFE_LOST.
  $C59B  A9 0A 8D AB 02 (continue: health 10) -> JSR CONT_HOOK, NOP, NOP.
  $CD63  18 bytes (take-turns pad merge) -> PAD_HOLD / ROLE checks (NMI_SRC).
  bank 1 $BFFF  FF -> 01.
  $CB27  A9 00 8D CD 04 (NMI end: clear $04CD) -> JSR NMI_END, NOP, NOP.
  $F758  AD CD 04 D0 FB 78 8E 00 80 8C 01 80 58 60 (SET_BANK: wait for $04CD = 0, then
         select/write) -> STX SEL_SHADOW / SEI / STX $8000 / STY $8001 / CLI / LDA #0 / RTS.
  $C8DA, $F766, $F7C8  AD CD 04 D0 FB (the same wait) -> JMP past it.
  $FD13  20 1C FE 20 8F FD -> 20 8F FD 20 1C FE; $FD27  20 1C FE 20 EB FD 20 8F FD ->
         20 8F FD 20 1C FE 20 EB FD; $FD40  20 8F FD 20 1C FE -> 20 1C FE 20 8F FD
         (PLAYERS FIRST).
  bank 8 $867F  20 EC C1 (JSR free slot search) -> JSR SPAWN_CAP.
  speedup.py: bank 12 $A105-$A208 + $BF51-, bank 13 $98D8-$9A21, bank 8 $921D-$9231 and
         $92E8-$9323 (see its docstring).

Notes:
User's choice: the AI is deliberately simple. Enemy handlers are dispatched at $EECA.
Testing: areas end only when a player walks back toward the screen centre, and tall obstacles need Up+B. A test
that clears enemy slots must also clear $0333 (the spawner refills them anyway, so fight them). Sample RAM at
$C3EB, the start of a gameplay frame: end-of-frame dumps can catch player 2 swapped in. Prove speedup.py changes
with tools/bad-dudes/perf/ (snaps.lua, check.py).
"""
import os
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_baddudes_stageselect as ss  # noqa: E402
import speedup  # noqa: E402
import striker_chr  # noqa: E402

ROM_CRC = 0xADA49341

RAM = {
    'COOP': 0x0513,        # bit 7: co-op game
    'PAD_HOLD': 0x0514,    # bit 7: P2's pad is in $0221/$0225/$0227, the NMI keeps off them
    'S_HELD': 0x0515,      # P1's $0221/$0225/$0227 during P2's update
    'S_PRESS': 0x0516,
    'S_CHARGE': 0x0517,
    'P2_HELD': 0x0518,     # pad 2 held, as read at the start of P2's update
    'P2_PRESS': 0x0519,    # pad 2 new presses (accumulated until used)
    'P2_PREV': 0x051A,
    'P2_CHARGE': 0x051B,
    'P2_ON': 0x051C,       # $80: P2 playing, $40: P2 out of lives, 0: spawn P2 next frame
    'P2_EVER': 0x051D,     # bit 7: P2 has lives of its own (spawned before this game)
    'ROLE': 0x051F,        # bit 7: P1 is out and Striker took over the main record
    'TOOK': 0x0550,        # TAKE_OVER result
    'HUDBUF': 0x0551,      # $0551-$055B: P2's HUD tiles ($0262+$28..$32)
    'DRAWSEL': 0x051E,     # bit 0 draw P1, bit 1 draw P2
    'P2BUF': 0x0520,       # $0520-$053D: P2's $02A2-$02BF
    'P2ZP': 0x05C2,        # $05C2-$05C8: P2's zero-page state (ZP_LIST)
    'REQ2': 0x054A,        # P2's scroll request
    'OTHER_X': 0x054B,     # $054B-$054C
    'TMP16': 0x054D,       # $054D-$054E
    'TMP8': 0x054F,
    'SP_LIVES': 0x055C,    # $055C-$055D
    'T1': 0x056B,          # $056B-$0575: P1's fields while P2's are in the main record
    'P1_S': 0x0576,        # OAM buffer index ($0501) before P1's draw,
    'P2_S': 0x0577,        # before P2's (= after P1's),
    'P2_E': 0x0578,        # after P2's
    'P2CHR': 0x0579,       # Striker's CHR bank for the NMI to map (0: none)
    'P2REG': 0x057A,       # ... into this MMC3 register (2-5)
    'OFFS': 0x057B,        # tile offset of that register ($00/$40/$80/$C0)
    'R3_BORROW': 0x057C,   # nonzero: R3 holds Striker, give the items bank back
    'R3_BASE': 0x057D,     # the game's last R3 request (0: never seen, $BC)
    'END_SLOT': 0x057E,
    'AI_ON': 0x057F,       # bit 7: the CPU plays Striker (pad 2 Start toggles)
    'RAW2_ST': 0x0581,     # pad 2 Start as last seen (toggle on its press)
    'AI_OUT': 0x0582,      # the AI's buttons this frame
    'BEST_D': 0x0583,      # |dx| of the nearest enemy near (SEE_D: none)
    'BEST_XH': 0x0585,     # bit 7: that enemy is left of Striker
    'SEL_PREV': 0x0586,    # pad 1 Select as last seen (teleport on its press)
    'SEL_SHADOW': 0x05C0,  # MMC3 register SET_BANK selected last (NMI_END selects it again)
    'AI_TICK': 0x05C1,     # game frames counted by pad2_src: the AI thinks on even ones
    'LAST74': 0x0587,      # vertical scroll $74 as last seen by KEEP (VSYNC2)
    'SCROLL_Y': 0x74,      # vertical scroll (PPU $2005 second write)
    'DL': 0x0588, 'DH': 0x0589,
    'ATK_N': 0x058A,       # attacks on this target (from the 3rd, every other one is low)
    'SPAWN_MAX': 3,        # co-op: the stage spawns no more enemies while this many are in
    'SEE_D': 0x40,         # the AI turns to an enemy this near (|dx|) and waits for it,
    'HIT_D': 0x1C,         # ... and punches once it is this near
    'SEE_DY': 0x1C,        # ... counting enemies only this near in height (|dy|)
    'ARENA_D': 0xC0,       # SEE_D in a locked arena ($90 = 1): any enemy on his floor
    'LEASH': 0x30,         # he walks up to an enemy away from Blade only this far from him
    'B_DX': 0x05C9,        # |Blade X - Striker X| (saturated at $FF)
    'SEE_LIM': 0x05CA,     # SEE_D or ARENA_D this think
    'P1CHR': 0x05CB,       # P1's CHR bank for the NMI to map into R2 (0: none): P1 is Striker
    'STRK': 0x05CC,        # $80: P1 picked Striker ($023F bit 0), so P2 is Blade
    'B_STILL': 0x058B,     # frames Blade's Y has not changed (saturates at $FF)
    'B_LASTY': 0x058C,     # Blade's Y last frame
    'DIST_Y': 0x058D,      # |Blade Y - Striker Y|
    'FAR_T': 0x058E,       # frames Striker has been far from Blade (180: teleport)
    'BEST_S': 0x0590,      # slot offset of the AI's target this frame
    'LAST_S': 0x0591,      # ... and last frame's (a new target restarts the attack pattern)
    'TP_REQ': 0x058F,      # bit 7: the AI asks P2_IN to teleport Striker to Blade
    'FALL_VEC': 0x0592,    # $0592-$0593: where bank 13's 7 "no floor: fall" jumps go ($8BD3,
                           # or NOFALL during the AI's update on the truck stage)
    'SAVE_XY': 0x0594,     # $0594-$0597: P2's Y, X before his update (NOFALL puts them back)
    'NOFALL': 0x0599,      # $0599-$05BF: NOFALL's code, copied to RAM by STAGE_IN
    'CAM_LOCK': 0x90,      # 1: camera locked (boss arena); 2: truck/train stage
    'PLR_ANIM': 0x02A9, 'MENU_CUR': 0x40,
    'CAM_X': 0x0202,       # camera X, 16 bits
    'CAM_SAVE': 0x0544,    # $0544-$0549: P1's $0260, $021F, $04C1-$04C4 during P2's update
    'PLR': 0x02A2, 'PLR_LEN': 30, 'ZP_N': 7,
    'HELD1': 0x0221, 'HELD2': 0x0222, 'PREV1': 0x0223, 'PRESS1': 0x0225, 'CHARGE1': 0x0227,
    'OAM_IDX': 0x0501, 'OAM_DIR': 0x0502, 'REQ_R2': 0x0111, 'REQ_R3': 0x0113,
    'REQ_R4': 0x0115, 'REQ_R5': 0x0117, 'SPR_BUILD': 0xFCE8,
    'PLAYERS': 0x023F, 'FRAME': 0x04DF, 'SCROLL_REQ': 0x0260, 'SCROLL_STEP': 0x021F,
    'PLR_X': 0x02A6, 'PLR_XHI': 0x02A7, 'PLR_ATTR': 0x02B8, 'PLR_FRAME': 0x02B9,
    'PLR_STATE': 0x02BD, 'PLR_LIVES': 0x02BE, 'PLR_HP': 0x02AB, 'PLR_Y': 0x02A4,
    'HUD_ROWS': 0x0262, 'HUD_FLAGS': 0xBE, 'POSE_TABLE': 0x9A22, 'STAGE': 0x0109,
    'PLAYER_UPDATE': 0x8000, 'HP_BAR': 0xD6B3, 'COLLISIONS': 0x8003, 'DRAW_CONT': 0xFD92,
    'ZPTR': 0x42,   # zero page never written by the game (stage 1 watch)
}

FIXED = """
NMI_END:                    ; $CB27, end of the NMI (was LDA #0 / STA $04CD): an NMI between
    LDA SEL_SHADOW          ; SET_BANK's two MMC3 writes leaves its own register selected, so
    STA $8000               ; select SET_BANK's again before returning to it
    LDA #0
    STA $04CD
    RTS

PAL_PICK:                   ; $C7ED, stage palettes (was LDA $023F / AND #1): Z = Blade's.
    BIT COOP                ; Co-op: always Blade's (both share sprite palette 0; who is
    BMI pp_blade            ; who shows in the trousers: Striker's are black)
    LDA PLAYERS
    AND #$01
    RTS
pp_blade:
    LDA #0
    RTS

NMI_OVR:                    ; end of the NMI's sprite CHR writes (CHR_SRC): the players' own
    LDA P1CHR               ; banks, after the game's requests so they win; each once (POST
    BEQ no_p1               ; sets them again every gameplay frame)
    LDX #2                  ; P1 is Striker: his bank in R2
    STX $8000
    STA $8001
    LDA #0
    STA P1CHR
no_p1:
    LDA P2CHR               ; P2's bank in P2REG
    BEQ no_p2
    LDX P2REG
    STX $8000
    STA $8001
    LDA #0
    STA P2CHR
no_p2:
    RTS

NMI_ROLE:                   ; NMI pad read ($CD63) while Striker plays alone: pad 2 drives
    LDA HELD1               ; the main record, as in the take-turns mode; Start/Select
    AND #$30                ; still from pad 1
    ORA HELD2
    STA HELD1
    JMP $CD75

STAGE_START:                ; $C902, was LDA $0109
    LDA #7
    JSR FAR                 ; STAGE_IN
    LDA STAGE
    RTS

COLLIDE2:                   ; $C402, was JSR $8003 (bank 8 at $8000, bank 12 at $A000)
    JSR COLLISIONS
    BIT COOP
    BPL c2_done
    LDA #4
    JSR FAR                 ; KEEP: Striker's palette, P2's HUD
    BIT P2_ON
    BVS c2_done             ; P2 out
    LDA #1
    JSR FAR                 ; P2_IN: swap P2 in (spawn first if needed), pad 2, and the
    JSR PLAYER_UPDATE       ; banks P1's update has ($C3EB: 13 at $8000, 7 at $A000)
    LDX #6
    LDY #8
    JSR SET_BANK
    LDX #7
    LDY #12                 ; always 12 at $C402 (sampled in stages 1-7)
    JSR SET_BANK
    JSR COLLISIONS          ; P2's collisions
    LDA #2
    JMP FAR                 ; P2_OUT: P1's pad and camera back, swap P1 in
c2_done:
    RTS

DRAW2:                      ; $FD8F, was LDA $02BD
    BIT P2_ON
    BMI d2_coop
    JMP DRAW1
d2_coop:                    ; both, noting where each lands in the OAM buffer (POST
    LDX OAM_IDX             ; gives Striker a CHR register of his own afterwards)
    STX P1_S
    JSR DRAW1
    LDX OAM_IDX
    STX P2_S
    JSR PUT2
    JSR SWAP0D
    JSR DRAW1
    JSR PUT1
    LDX OAM_IDX
    STX P2_E
SWAP0D:                     ; the draw also reads $0D
    LDA $0D
    LDY P2ZP+0
    STA P2ZP+0
    STY $0D
d2_done:
    RTS

PUT2:                       ; P2's copy of the fields the draw ($FD8F, bank 13 $98D8) and the
    LDX #{n_ufields}                 ; enemies ($EE94) read into the main record (neither writes
pt2_loop:                   ; them); P1's kept in T1
    LDY ufields,X
    LDA PLR,Y
    STA T1,X
    LDA P2BUF,Y
    STA PLR,Y
    DEX
    BPL pt2_loop
    RTS

PUT1:                       ; P1's fields back
    LDX #{n_ufields}
pt1_loop:
    LDY ufields,X
    LDA T1,X
    STA PLR,Y
    DEX
    BPL pt1_loop
    RTS
ufields:
    .db {ufields}

SPR_HOOK:                   ; $C8A9, was JSR $FCE8 (sprite build)
    JSR SPR_BUILD
    BIT COOP
    BPL sh_done
    LDA #3
    JMP FAR                 ; POST: Striker's CHR bank and register
sh_done:
    RTS

"""

REGION3 = """
COOP_SET:                   ; bank 6 $A4DD, was STA $023F (A = $80 for 2 PLAYER)
    STA COOP
    LDA #0
    STA PLAYERS
    STA P2_ON
    STA P2_EVER
    STA ROLE
    STA P2CHR
    STA P1CHR
    RTS
"""

REGION2 = """
NMI_HOLD:                   ; NMI pad read ($CD63) during P2's update: what $CD75-$CDAA does,
    LDA HELD1               ; on P1's saved pad instead of $0221/$0225/$0227
    STA S_HELD
    LDA PREV1
    EOR #$FF
    AND S_HELD
    ORA S_PRESS
    STA S_PRESS
    LDA S_HELD
    BPL nh_noa
    LDA S_CHARGE
    CMP #$2B
    BCS nh_prev
    INC S_CHARGE
    BNE nh_prev
nh_noa:                     ; (the NMI keeps the charge while $021F bit 5 is set; this
    LDA #0                  ; rare path doesn't)
    STA S_CHARGE
nh_prev:
    LDA S_HELD
    STA PREV1
    LDA P2_HELD             ; P2's held buttons stay in $0221
    STA HELD1
    RTS
"""

# more fixed code, after FAR at $FEDB
TAIL = """
LIFE_LOST:                  ; $C578, was DEC $02BE (BNE $C5CF: lives left -> respawn)
    DEC PLR_LIVES
    BNE ll_done
    BIT COOP
    BPL ll_zero
    LDA #5
    JSR FAR                 ; TAKE_OVER: Striker into the main record if he still plays
    LDA TOOK
    BEQ ll_done             ; no: game over / continue as usual
    PLA                     ; yes: return 0 from $C571 (play on)
    PLA
ll_zero:
    LDA #0
ll_done:
    RTS

CONT_HOOK:                  ; $C59B, continue chosen (was LDA #$0A / STA $02AB)
    LDA #6
    JSR FAR                 ; CONT: both players back
    LDA #$0A
    STA PLR_HP
    RTS
"""

FAR = """
KEEP:                       ; every co-op frame, P1 in the main record
    JSR VSYNC2              ; (bank 8 at $8000 here)
kp_pal:
    LDA FRAME               ; P2's HUD (row 2, over the high score): label, health, lives,
    AND #3                  ; every 4th frame
    CMP #2
    BNE kp_nohud
    LDA P2_ON
    BNE kp_hud
kp_nohud:
    RTS
kp_hud:
    LDX #$82                ; '2', or '1' when Blade is the one waiting, 'C' while the AI
    LDA ROLE                ; plays Striker
    BPL kp_ai
    DEX
kp_ai:
    BIT AI_ON
    BPL kp_lbl
    LDX #$8D
kp_lbl:
    STX HUDBUF+1
    LDA #$80
    STA HUDBUF+0
    STA HUDBUF+3
    STA HUDBUF+9
    LDA #$9A                ; 'P'
    STA HUDBUF+2
    LDA #0
    TAY
    BIT P2_ON
    BVS kp_out
    LDA P2BUF+9             ; health
    LDY P2BUF+$1C           ; lives
    DEY
kp_out:
    STY TMP8
    LDX #0
kp_full:
    CMP #2
    BCC kp_half
    PHA
    LDA #$A5
    STA HUDBUF+4,X
    PLA
    SBC #2
    INX
    BNE kp_full
kp_half:
    CMP #1
    BNE kp_pad
    LDA #$A6
    STA HUDBUF+4,X
    INX
kp_pad:
    LDA #$80
kp_padl:
    CPX #5
    BCS kp_lives
    STA HUDBUF+4,X
    INX
    BNE kp_padl
kp_lives:
    LDA TMP8                ; digits: '0' = $8A, '1'-'9' = $81-$89
    BNE kp_dig
    LDA #$0A
kp_dig:
    ORA #$80
    STA HUDBUF+10
    LDX #10
    LDY #0
kp_cmp:
    LDA HUDBUF,X
    CMP HUD_ROWS+$28,X
    BEQ kp_same
    STA HUD_ROWS+$28,X
    INY
kp_same:
    DEX
    BPL kp_cmp
    LDA ROLE                ; row 1 label: '2P' while Striker plays alone
    BPL kp_row1
    LDA #$82
    CMP HUD_ROWS+2
    BEQ kp_row1
    STA HUD_ROWS+2
    INY
kp_row1:
    TYA
    BEQ kp_done
    LDA HUD_FLAGS           ; upload the HUD rows at the next NMI (as $D6B3/$D6A6 do)
    ORA #$83
    STA HUD_FLAGS
kp_done:
    RTS

TAKE_OVER:                  ; P1 has no lives left: if a human Striker still plays, he takes
    LDA #0                  ; over the main record (pad 2 through NMI_ROLE) and the game
    STA TOOK                ; goes on; with the AI partner it is game over / continue
    BIT AI_ON
    BMI to_done
    LDA P2_ON
    BPL to_done
    JSR SWAP
    LDA #$80
    STA ROLE
    STA TOOK
    LDA #$40
    STA P2_ON
to_done:
    RTS

CONT:                       ; continue: Blade back in the main record, Striker respawns
    LDA #0                  ; with fresh lives
    STA ROLE
    STA P2_ON
    STA P2_EVER
    RTS

P2_IN:                      ; after P1's collisions, co-op only
    TSX                     ; FAR maps back the $A000 bank it saved (stack: return to FAR,
    LDA #7                  ; then that bank): make it 7, as for P1's update
    STA $0103,X
    LDX #6
    LDY #13
    JSR SET_BANK
    BIT P2_ON
    BMI p1_pad2
    JSR SPAWN2
p1_pad2:
    JSR pad2_src            ; pad 2 or the AI -> AI_OUT
    LDA HELD1               ; Select pressed on pad 1, or the AI far from Blade for 3 s:
    AND #$20                ; the AI's Striker joins Blade
    TAY
    EOR SEL_PREV
    AND HELD1
    STY SEL_PREV
    AND #$20
    ORA TP_REQ
    BEQ p1_notp
    LDA #0
    STA TP_REQ
    BIT AI_ON
    BPL p1_notp
    JSR TELEPORT
p1_notp:
    LDA P2_PREV             ; new presses, charge
    EOR #$FF
    AND AI_OUT
    ORA P2_PRESS
    STA P2_PRESS
    LDA AI_OUT
    STA P2_PREV
    BPL p1_nocharge         ; A not held
    LDA P2_CHARGE
    CMP #$2B
    BCS p1_cur
    INC P2_CHARGE
    BNE p1_cur
p1_nocharge:
    LDA #0
    STA P2_CHARGE
p1_cur:                     ; pad 2 into $0221/$0225/$0227 for P2's update
    LDA AI_OUT
    STA P2_HELD
    LDA HELD1               ; P1's pad, kept up to date by the NMI (NMI_HOLD)
    STA S_HELD              ; while PAD_HOLD is set
    LDA PRESS1
    STA S_PRESS
    LDA CHARGE1
    STA S_CHARGE
    LDA #$80
    STA PAD_HOLD
    LDA PRESS1              ; again, for an NMI that came before PAD_HOLD was set
    ORA S_PRESS
    STA S_PRESS
    LDA CHARGE1
    STA S_CHARGE
    LDA P2_HELD
    STA HELD1
    LDA P2_PRESS
    STA PRESS1
    LDA P2_CHARGE
    STA CHARGE1
    JSR SWAP
    LDX #7                  ; the stage's walking bounds ($02B0-$02B7, set by P1's update at
p1_bounds:                  ; checkpoints, $8DA4): P1's, or P2 walks into stale walls
    LDA P2BUF+$0E,X
    STA PLR+$0E,X
    DEX
    BPL p1_bounds
    LDX #3                  ; truck stage, AI: a walk into a gap between trailers puts him
p1_save:                    ; back instead of dropping him to the road (NOFALL)
    LDA PLR_Y,X
    STA SAVE_XY,X
    DEX
    BPL p1_save
    LDA #$D3
    LDX #$8B
    BIT AI_ON
    BPL p1_vec
    LDY STAGE
    CPY #1
    BNE p1_vec
    LDY CAM_LOCK            ; (the boss is on the road: walk off the cab to him)
    CPY #1
    BEQ p1_vec
    LDA #<NOFALL
    LDX #>NOFALL
p1_vec:
    STA FALL_VEC
    STX FALL_VEC+1
                            ; the camera follows P1: P2's update sees no scroll
                            ; request or scroll in progress, and its camera outputs
                            ; are dropped afterwards
    LDA SCROLL_REQ
    STA CAM_SAVE+0
    LDA SCROLL_STEP
    STA CAM_SAVE+1
    LDA $04C1
    STA CAM_SAVE+2
    LDA $04C2
    STA CAM_SAVE+3
    LDA $04C3
    STA CAM_SAVE+4
    LDA $04C4
    STA CAM_SAVE+5
    LDA SCROLL_REQ          ; P1's scroll request / scroll in progress would freeze
    AND #$F0                ; P2 ($8032 -> $81DB)
    STA SCROLL_REQ
    LDA SCROLL_STEP
    AND #$F0
    STA SCROLL_STEP
    RTS

P2_OUT:                     ; after P2's collisions
    LDA #$D3                ; P1 falls as ever
    STA FALL_VEC
    LDA #$8B
    STA FALL_VEC+1
    LDA SCROLL_REQ          ; P2's scroll request
    STA REQ2
    LDA CAM_SAVE+0
    STA SCROLL_REQ
    LDA CAM_SAVE+1
    STA SCROLL_STEP
    LDA CAM_SAVE+2
    STA $04C1
    LDA CAM_SAVE+3
    STA $04C2
    LDA CAM_SAVE+4
    STA $04C3
    LDA CAM_SAVE+5
    STA $04C4
                            ; camera: a scroll request (amount, bit 7 = left) is
                            ; kept only if the other player stays on screen
    LDA P2BUF+4             ; P2 is swapped in: P1's X is in P2BUF
    STA OTHER_X
    LDA P2BUF+5
    STA OTHER_X+1
    LDA REQ2                ; requests past 15 pixels (a player left far behind the
    JSR cap_req             ; scroll point while scrolling was held back) become 15:
    STA REQ2                ; the NMI ($CBE1) only uses the low nibble
    LDA SCROLL_REQ
    JSR cap_req
    STA SCROLL_REQ
    AND #$7F                ; P1's request: P2 must stay on screen
    BEQ po_req2
    LDA PLR_X
    LDY PLR_XHI
    JSR other_set
    LDA SCROLL_REQ
    JSR scroll_ok
    BCS po_clamp
    LDA #0                  ; denied: P1 just walks on (clamped to the screen)
    STA SCROLL_REQ
    JMP po_clamp
po_req2:
    LDA SCROLL_STEP         ; no request from P1, no scroll running: P2's request, if P1
    AND #$0F                ; stays on screen
    BNE po_clamp
    LDA REQ2
    AND #$7F
    BEQ po_clamp
    LDA OTHER_X
    LDY OTHER_X+1
    JSR other_set
    LDA REQ2
    JSR scroll_ok
    BCC po_clamp
    LDA REQ2
    STA SCROLL_REQ
po_clamp:
{clamp_body}    LDA $02AC               ; P2's death animation over ($C571 does this for P1)
    AND #$20
    BEQ po_alive
    DEC PLR_LIVES
    BEQ po_dead
    LDA #$0A                ; respawn like P1 ($C5CF, $C843): full health, dropping in
    STA PLR_HP              ; from the top of the screen at its middle
    LDA #0
    STA $02A2
    STA $02A3
    STA $02AC
    STA PLR_Y+1
    LDA #$10
    STA PLR_Y
    CLC
    LDA CAM_X
    ADC #$80
    STA PLR_X
    LDA CAM_X+1
    ADC #0
    STA PLR_XHI
    LDA #$81
    STA PLR_STATE
    BNE po_alive
po_dead:
    LDA #$40                ; out of lives: P2 stays out (until a continue)
    STA P2_ON
po_alive:
    LDA PRESS1              ; P2's unused presses and charge
    STA P2_PRESS
    LDA CHARGE1
    STA P2_CHARGE
    LDA S_PRESS             ; P1's pad back
    STA PRESS1
    LDA S_CHARGE
    STA CHARGE1
    LDA S_HELD
    STA HELD1
    LDA #0
    STA PAD_HOLD
    LDA S_HELD              ; again, for an NMI that came before PAD_HOLD was cleared
    STA HELD1
    LDA PRESS1
    ORA S_PRESS
    STA PRESS1
    JSR SWAP
    LDA HUD_FLAGS           ; P2's update draws HIS health into P1's bar when he is hit
    AND #$01                ; or heals ($811B/$87E3 -> $C12F -> $D6B3): with a HUD upload
    BNE po_bar              ; pending, draw P1's bar again from P1's health
    RTS
po_bar:
    JMP HP_BAR

abs16:                      ; |A:TMP16| -> A:TMP16 (A = high byte)
    BPL ab_pos
    EOR #$FF
    PHA
    LDA TMP16
    EOR #$FF
    CLC
    ADC #1
    STA TMP16
    PLA
    ADC #0
ab_pos:
    RTS

cap_req:
    TAY
    AND #$7F
    CMP #$10
    TYA
    BCC cr_done
    AND #$80
    ORA #$0F
cr_done:
    RTS

other_set:                  ; OTHER_X = A/Y
    STA OTHER_X
    STY OTHER_X+1
    RTS

scroll_ok:                  ; C = 1 if scrolling by request A keeps OTHER_X on screen
    TAY
    SEC                     ; T = OTHER_X - camera
    LDA OTHER_X
    SBC CAM_X
    STA TMP16
    LDA OTHER_X+1
    SBC CAM_X+1
    STA TMP16+1
    TYA
    BMI so_left
    AND #$7F                ; right: T - amount >= $10
    STA TMP8
    LDA TMP16
    SEC
    SBC TMP8
    TAY
    LDA TMP16+1
    SBC #0
    BNE so_no
    CPY #$10
    RTS
so_left:                    ; left: T + amount <= $90, so the other player stays left of
    AND #$7F                ; his own scroll point (screen x $8F) and doesn't scroll back
    CLC                     ; right the next frame (the camera would shake between them)
    ADC TMP16
    TAY
    LDA TMP16+1
    ADC #0
    BNE so_no
    CPY #$91
    BCS so_no
    SEC
    RTS
so_no:
    CLC
    RTS

TELEPORT:                   ; Striker (in P2BUF) next to Blade: a fresh copy of Blade's record
    LDA PLR_ANIM            ; (SPAWN2) keeping Striker's health and lives; only with Blade
    AND #$7F                ; standing or walking, and Striker not dying ($21-$23)
    CMP #2
    BCS tp_no
    LDA P2BUF+7
    AND #$7F
    CMP #$21
    BCC tp_go
    CMP #$24
    BCC tp_no
tp_go:
    LDA P2BUF+9
    PHA
    JSR SPAWN2
    PLA
    STA P2BUF+9
    LDA #0
    STA FAR_T
tp_no:
    RTS

SPAWN2:                     ; P2 = copy of P1, $20 pixels to the left
    LDA P2BUF+$1C
    STA SP_LIVES
    LDA P2BUF+$1D
    STA SP_LIVES+1
    LDX #PLR_LEN-1
sp_copy:
    LDA PLR,X
    STA P2BUF,X
    DEX
    BPL sp_copy
    LDX #ZP_N-1
sp_zp:
    LDY zp_list,X
    LDA $0000,Y
    STA P2ZP,X
    DEX
    BPL sp_zp
    SEC
    LDA PLR_X
    SBC #$20
    STA P2BUF+4
    LDA PLR_XHI
    SBC #0
    STA P2BUF+5
    LDA #$11                ; P2's own timer slots: the ones the main record doesn't use
    CMP $02AA               ; (Blade has $11-$13 in $02AA/$02BB/$02BC; the boot code
    BNE sp_slots            ; $F835-$F877 hands out $0D-$15, and $16-$18 are never used)
    LDA #$16
sp_slots:
    STA P2BUF+$08
    CLC
    ADC #1
    STA P2BUF+$19
    ADC #1
    STA P2BUF+$1A
    BIT P2_EVER             ; lives and continues: P1's at the start of a game, P2's own
    BPL sp_new              ; later
    LDA SP_LIVES
    STA P2BUF+$1C
    LDA SP_LIVES+1
    STA P2BUF+$1D
sp_new:
    LDA #$80
    STA P2_EVER
    LDA #0
    STA P2_PRESS
    STA P2_CHARGE
    LDA HELD2
    STA P2_PREV
    LDA #$80
    STA P2_ON
    RTS

SWAP:                       ; exchange P1's and P2's records (unrolled: runs 6 times a frame)
{swap_body}    RTS
zp_list:                    ; per-player zero page: $0D (attack object), $C7/$C8 (riding a
    .db $0D, $C7, $C8, $C9, $CA, $CC, $CD   ; vehicle/platform), $C9 (facing last frame:
                            ; a change sets $CA bit 7, which holds the animation), $CA,
                            ; $CC/$CD (ground below)

POSTX:                      ; after the sprite build ($C8A9), co-op: POST, then P2's HUD in red
    JSR POST
    LDX #6
    LDY #8
    JSR SET_BANK
    JSR HUD_SPR
    LDX #6
    LDY #13
    JMP SET_BANK

POST:                       ; Striker's sprites
    LDA REQ_R3              ; use his own (recoloured) CHR bank: pose bank | $80
    BPL po_nr3
    STA R3_BASE             ; the game's own R3 (items) request
po_nr3:
    LDA #0
    STA P2CHR
    STA P1CHR
    LDA PLAYERS             ; $023F bit 0: P1 picked Striker; then P1 wears the black
    LSR A                   ; trousers and P2 is Blade
    ROR A
    AND #$80
    STA STRK
    BIT P2_ON
    BMI po_pair
    BIT ROLE                ; P2 alone in the main record: R2 = his bank if he is Striker
    BMI po_role
    BIT STRK                ; P1 alone: R2 = his bank if he is Striker
    BPL po_j
    LDA REQ_R2              ; (bit 7, the request flag, doubles as Striker's bank bit)
    BPL po_j
    STA P1CHR
po_j:
    JMP po_r3fix
po_role:
    BIT STRK
    BMI po_j
    LDA REQ_R2
    BPL po_j
    STA P2CHR
    LDA #2
    STA P2REG
    JMP po_r3fix
po_pair:
    LDX #6
    LDY #13
    JSR SET_BANK            ; pose table
    LDA P1_S
    CMP P2_S
    BEQ po_nop1
    LDA PLR_FRAME           ; P2's draw replaced P1's R2 request: put it back
    JSR pose_bank
    ORA #$80
    STA REQ_R2
    BIT STRK
    BPL po_nop1
    STA P1CHR               ; P1 is Striker: bank | $80
po_nop1:
    LDA P2_S
    CMP P2_E
    BEQ po_j                ; Striker drew nothing
    LDA P2BUF+$17           ; P2's $02B9
    JSR pose_bank
    ORA #$80                ; Striker's bank | $80, Blade's (P1 is Striker) as it is
    EOR STRK
    STA P2CHR
    LDA P1_S
    CMP P2_S
    BEQ po_r2               ; Blade drew nothing: R2 is free
    LDX #5                  ; a register no other sprite uses this frame: R5, R4 (no enemy
    LDY #$C0                ; asked for them), R3 (no items tile in the OAM buffer)
    LDA REQ_R5
    BPL po_use
    DEX
    LDY #$80
    LDA REQ_R4
    BPL po_use
    LDA REQ_R3
    BMI po_none
    JSR r3_scan
    BCS po_none
    LDX #3
    LDY #$40
po_use:
    STX P2REG
    STY OFFS
    LDX P2_S                ; his tiles move to that register's quarter of $1000-$1FFF
    LDY P2_E
    JSR range_end
po_rt:
    LDA $0701,X
    AND #$C1
    CMP #$01                ; an R2 tile ($01-$3F, odd: 8x16 from $1000)
    BNE po_rtn
    LDA $0701,X
    CLC
    ADC OFFS
    STA $0701,X
po_rtn:
    JSR next_slot
    BNE po_rt
    JMP po_r3fix
po_none:                    ; all busy: Blade on even frames, Striker (in R2) on odd ones
    LDA FRAME
    LSR A
    BCC po_hide2
    LDX P1_S
    LDY P2_S
    JSR hide
po_r2:
    LDA #2
    STA P2REG
    BNE po_r3fix
po_hide2:
    LDX P2_S
    LDY P2_E
    JSR hide
    LDA #0
    STA P2CHR
po_r3fix:                   ; R3 lent to Striker last frame: the items bank back
    LDA P2CHR
    BEQ po_give
    LDA P2REG
    CMP #3
    BNE po_give
    STA R3_BORROW
    RTS
po_give:
    LDA R3_BORROW
    BEQ po_ret
    LDA #0
    STA R3_BORROW
    LDA REQ_R3
    BMI po_ret
    LDA R3_BASE
    BNE po_base
    LDA #$BC
po_base:
    STA REQ_R3
po_ret:
    RTS

hide:                       ; OAM buffer slots X up to Y (exclusive) off screen
    JSR range_end
    BEQ hd_ret
hd_lp:
    LDA #$F8
    STA $0700,X
    JSR next_slot
    BNE hd_lp
hd_ret:
    RTS
range_end:                  ; END_SLOT = Y, or where a full buffer ($FF) stopped; Z: empty
    CPY #$FF
    BNE re_set
    LDY #0
    LDA OAM_DIR
    BEQ re_set
    LDY #$FC
re_set:
    STY END_SLOT
    CPX #$FF
    BEQ re_ret
    CPX END_SLOT
re_ret:
    RTS
next_slot:                  ; X = next slot in the build's direction; Z: reached END_SLOT
    TXA
    LDX OAM_DIR
    BNE ns_down
    CLC
    ADC #4
    JMP ns_cmp
ns_down:
    SEC
    SBC #4
ns_cmp:
    TAX
    CPX END_SLOT
    RTS
r3_scan:                    ; C = an R3 tile ($41-$7F odd) on screen in the OAM buffer
    LDX #0
r3_lp:
    LDA $0701,X
    AND #$C1
    CMP #$41
    BNE r3_nx
    LDA $0700,X
    CMP #$EF
    BCC r3_ret
r3_nx:
    INX
    INX
    INX
    INX
    BNE r3_lp
    CLC
    RTS
r3_ret:
    SEC
    RTS
pad2_src:                   ; AI_OUT = Striker's buttons: pad 2, or the AI's; Start on pad 2
    LDA HELD2               ; toggles the AI
    AND #$10
    CMP RAW2_ST
    STA RAW2_ST
    BEQ ps_go
    LDA RAW2_ST
    BEQ ps_go
    LDA AI_ON
    EOR #$80
    STA AI_ON
    LDA #0                  ; a fresh pad state either way
    STA P2_PRESS
ps_go:
    BIT AI_ON
    BMI ps_ai
    LDA HELD2
    AND #$EF                ; Start is the toggle, not a game button
    STA AI_OUT
    RTS
ps_ai:
    INC AI_TICK             ; the AI thinks every other frame (AI_OUT held in between)
    LDA AI_TICK
    LSR A
    BCC ps_think
    RTS
ps_think:
    LDX #6                  ; the AI lives in bank 8 (free at $9697)
    LDY #8
    JSR SET_BANK
    JSR AI_THINK
    PHA
    LDX #6
    LDY #13
    JSR SET_BANK
    PLA
    STA AI_OUT
    RTS

STAGE_IN:                   ; new game ($C228 -> $C902 -> STAGE_START), demo and 1 PLAYER too
    LDX #{nofall_len}       ; NOFALL into RAM, the fall vector set (nothing but the reset
si_nf:                      ; clears that RAM, and it zeroes the vector)
    LDA NOFALL_SRC,X
    STA NOFALL,X
    DEX
    BPL si_nf
    LDA #$D3
    STA FALL_VEC
    LDA #$8B
    STA FALL_VEC+1
    RTS

NEXT_STAGE:                 ; stage cleared ($C3DD, was INC $02BE / LDA #$0A / STA $02AB):
    INC PLR_LIVES           ; the game's bonus life and full health, and in co-op a player
    LDA #$0A                ; out of lives comes back with the starting lives ($010A);
    STA PLR_HP              ; Striker drops in with Blade (SPAWN2)
    BIT COOP
    BPL ns_done
    BIT ROLE
    BPL ns_p2
    JSR SWAP                ; Blade was out (Striker in the main record): Blade back in it
    LDA #0
    STA ROLE
    STA $02A2
    STA $02A3
    STA $02AC
    LDA #$0A
    STA PLR_HP
    LDA $010A
    STA PLR_LIVES
    JMP ns_on
ns_p2:
    LDA P2_ON
    AND #$40
    BEQ ns_bonus
    LDA $010A               ; Striker was out
    STA P2BUF+$1C
    JMP ns_on
ns_bonus:
    INC P2BUF+$1C           ; Striker's bonus life too
ns_on:
    LDA #0
    STA P2_ON
ns_done:
    RTS

AI_MENU:                    ; title menu (from STAGE_MENU, on frames with a press, Start
    LDA MENU_CUR            ; included): 2 PLAYER starts with the CPU playing Striker; Start
    BEQ am_set              ; on pad 2 hands him to a human (and back)
    LDA #$80
am_set:
    STA AI_ON
    RTS

pose_bank:                  ; A = pose number -> its CHR bank (first byte of its tile list)
    SEC
    SBC #1
    ASL A
    ASL A
    TAY
    LDA POSE_TABLE,Y
    STA ZPTR
    LDA POSE_TABLE+1,Y
    STA ZPTR+1
    LDY #0
    LDA (ZPTR),Y
    RTS
"""

AI_ORG, AI_END = 0x9697, 0x9FFF   # bank 8, free ($FF) up to its last byte
AI_SRC = """
; Scripted vertical scrolls (stage 6 down into the cave, stage 7 up to the roof) move the
; screen one pixel per step of $74 and P1 with it (bank 7 $BDAD/$BDCD: $02A4 -1 when $74
; goes up, +1 when it goes down; $74 wraps $EF <-> 0). P2's record gets the same here, or
; he sinks into the floor / sticks in the wall until the scroll ends.
VSYNC2:
    LDA SCROLL_Y
    TAX
    SEC
    SBC LAST74
    STX LAST74
    AND #$0F                ; +1 or +$11 (wrap): up; -1 or -$11: down
    CMP #$01
    BEQ vy_up
    CMP #$0F
    BNE vy_done
    INC P2BUF+2
    BNE vy_done
    INC P2BUF+3
vy_done:
    RTS
vy_up:
    LDA P2BUF+2
    BNE vy_lo
    DEC P2BUF+3
vy_lo:
    DEC P2BUF+2
    RTS

; P2's HUD label and health bars in red: a sprite (palette 1, colour 2 = red $16; colour 0
; elsewhere, so the BG glyph's grey edge shows) over each of those row-2 HUD cells, in a free OAM slot. The glyphs are copies of the
; HUD font in blank tiles of the HUD's BG bank $36, which the HUD IRQ ($D269) maps into R1 above
; them: 8x16 sprites with an even tile number come from $0000-$0FFF. No free slot: the white BG
; glyph shows. Not while Blade's details are on row 2 (ROLE).
HUD_SPR:                    ; in the OAM buffer slots the sprite build left free: from
    BIT ROLE                ; OAM_IDX on, in the build's direction (OAM_DIR)
    BMI hs_ret
    LDA P2_ON
    BEQ hs_ret
    LDX OAM_IDX
    CPX #$FF                ; buffer full
    BEQ hs_ret
    LDY #6                  ; cell
hs_cell:
    LDA HS_CELL,Y
    STY TMP8
    TAY
    LDA HUD_ROWS,Y          ; the BG tile there -> the sprite glyph
    LDY TMP8
    CPY #2
    BCC hs_label
    SEC                     ; bar cells: full $A5 -> $D2, half $A6 -> $D4, else blank
    SBC #$A5
    CMP #2
    BCS hs_next
    ASL A
    ADC #$D2
    BCC hs_hit              ; (always: C clear after the ASL of 0/1)
hs_label:
    LDY #3                  ; label cells: 'P', 'C', '1', '2'
hs_map:
    CMP HS_FROM,Y
    BEQ hs_lhit
    DEY
    BPL hs_map
    BMI hs_next             ; blank: no sprite
hs_lhit:
    LDA HS_TO,Y
hs_hit:
    TAY
    LDA $0700,X             ; (free slots are hidden: Y >= $EF)
    CMP #$EF
    BCC hs_ret
    TYA
    STA $0701,X
    LDA #$D7                ; row 27 (Y 216)
    STA $0700,X
    LDA #$01                ; palette 1, in front
    STA $0702,X
    LDY TMP8
    LDA HS_X,Y
    STA $0703,X
    LDA OAM_DIR
    BNE hs_down
    INX
    INX
    INX
    INX
    BEQ hs_ret              ; past the last slot
    BNE hs_next
hs_down:
    TXA
    BEQ hs_ret              ; slot 0 was the last
    DEX
    DEX
    DEX
    DEX
hs_next:
    LDY TMP8
    DEY
    BPL hs_cell
hs_ret:
    RTS
HS_CELL:                    ; HUD_ROWS offsets: label (row 2 cols 9-10), bars (cols 12-16)
    .db $29, $2A, $2C, $2D, $2E, $2F, $30
HS_X:
    .db 72, 80, 96, 104, 112, 120, 128
HS_FROM:                    ; 'P', 'C', '1', '2', full bar, half bar
    .db $9A, $8D, $81, $82, $A5, $A6
HS_TO:
    .db $E2, $E4, $F2, $F4, $D2, $D4

; The AI, run with Blade in the main record and Striker in P2BUF. Returns the buttons in A
; (A = punch, Down+A low punch, Up+B / Down+B change floor, $01/$02 walk). Plain rules:
;  1. an enemy near (|dx| < SEE_D, anywhere in a locked arena; |dy| < SEE_DY) in front or
;     behind: face it and walk up to it, unless that takes Striker more than LEASH px from
;     Blade (then wait for it there); within reach (|dx| < HIT_D) punch (two punches, then low and high in turn;
;     a boss gets the charged super punch). Turning early matters: an enemy closes the last
;     $18 px in a few frames, faster than a turn plus a punch;
;  2. Blade on another floor and landed: Up+B / Down+B every 16 frames (never down on the
;     truck before its boss: the road costs 4 health);
;  3. else walk to $14 px behind Blade (left of him: he leads the scroll).
; Far from Blade for 3 seconds (another floor, or $60+ px apart), TP_REQ asks P2_IN to put
; Striker next to him (TELEPORT), as Select on pad 1 does.
AI_THINK:
    LDA PLR_Y               ; count the frames Blade has stayed at this height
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
    LDA PLR_X               ; DL/DH = Blade X - Striker X
    SEC
    SBC P2BUF+4
    STA DL
    LDA PLR_XHI
    SBC P2BUF+5
    STA DH
    JSR abs16
    STA TMP8                ; |dx|
    STA B_DX
    LDA PLR_Y               ; |dy|
    SEC
    SBC P2BUF+2
    BCS ai_dyp
    EOR #$FF
    ADC #1
ai_dyp:
    STA DIST_Y
    CMP #$28                ; far: another floor, or $60+ px apart, for 3 seconds
    BCS ai_far
    LDA TMP8
    CMP #$60
    BCS ai_far
    LDA #0
    STA FAR_T
    BEQ ai_scan
ai_far:
    INC FAR_T
    LDA FAR_T               ; (counted per think: 180 frames)
    CMP #90
    BCC ai_scan
    LDA #0
    STA FAR_T
    LDA #$80
    STA TP_REQ
ai_scan:                    ; 1. the nearest enemy near (in a locked arena: anywhere)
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
    LDA $0328,X             ; |enemy Y - Striker Y| < $18
    SEC
    SBC P2BUF+2
    BCS ai_eyp
    EOR #$FF
    ADC #1
ai_eyp:
    CMP #SEE_DY
    BCS ai_nx
    LDA $032A,X             ; |enemy X - Striker X| nearest, < SEE_D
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
    STA BEST_XH             ; sign of enemy X - Striker X (bit 7: on the left)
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
    LDA BEST_S              ; a new target restarts the punch pattern
    CMP LAST_S
    BEQ ai_att_j
    STA LAST_S
    LDA #0
    STA ATK_N
ai_att_j:
    JMP ai_attack
ai_nofoe:
    LDA DIST_Y              ; 2. Blade on another floor and landed
    CMP #$28
    BCC ai_walk
    LDA B_STILL             ; (counted per think: 16 frames)
    CMP #$08
    BCC ai_walk
    LDA P2BUF+7             ; Striker standing or walking
    AND #$7F
    CMP #2
    BCS ai_walk
    LDA AI_TICK
    AND #$0F
    BNE ai_walk
    LDA PLR_Y
    CMP P2BUF+2
    BCS ai_down
    LDA #$48                ; Up+B: Blade is higher
    RTS
ai_down:
    LDX STAGE               ; truck stage (1): not down to the road before the boss
    CPX #1
    BNE ai_dok
    LDX CAM_LOCK
    CPX #1
    BNE ai_walk
ai_dok:
    LDA #$44                ; Down+B
    RTS
ai_walk:                    ; 3. to $14 px behind (left of) Blade: Blade X - $14 - Striker X
    LDA PLR_X
    SEC
    SBC #$14
    STA DL
    LDA PLR_XHI
    SBC #0
    STA DH
    LDA DL
    SEC
    SBC P2BUF+4
    STA DL
    LDA DH
    SBC P2BUF+5
    BMI ai_wl
    BNE ai_right
    LDA DL
    CMP #6
    BCC ai_stop
ai_right:
    LDA #$01
    RTS
ai_wl:
    CMP #$FF
    BNE ai_left
    LDA DL
    CMP #$FA
    BCS ai_stop
ai_left:
    LDA #$02
    RTS
ai_stop:
    LDA #0
    RTS

ai_attack:                  ; face it, then punch (or charge on a boss)
    LDA P2BUF+1             ; P2's $02A3: bit 7 = facing left
    AND #$80
    STA TMP8
    LDA BEST_XH
    AND #$80                ; $80 if the enemy is on the left
    CMP TMP8
    BEQ ai_facing
    BIT BEST_XH
    BMI ai_left
    BPL ai_right
ai_facing:
    LDA BEST_D              ; not yet in reach: step up to it
    CMP #HIT_D
    BCS ai_close
    LDA CAM_LOCK
    CMP #1
    BNE ai_punch
    LDA P2_CHARGE           ; boss: hold A to full charge, then let go (super punch)
    CMP #$2B
    BCS ai_stop
    LDA #$80
    RTS
ai_punch:
    LDA AI_TICK             ; every other think = every 4th frame
    AND #3
    BNE ai_stop
    INC ATK_N               ; 2 punches, then low and high in turn (Down+A reaches dogs and
    LDA ATK_N               ; crouching ninjas)
    CMP #3
    BCC ai_a
    LSR A
    BCC ai_a
    LDA #$84
    RTS
ai_a:
    LDA #$80
    RTS
ai_close:                   ; walk to it in a locked arena, or if it is on Blade's side
    LDA CAM_LOCK            ; (closer to him too), or while Striker is within LEASH of
    CMP #1                  ; Blade; else wait for it there
    BEQ ai_step
    LDA BEST_XH
    EOR DH                  ; DH bit 7: Blade is left of Striker
    BPL ai_step
    LDA B_DX
    CMP #LEASH
    BCS ai_wait
ai_step:
    BIT BEST_XH
    BMI ai_sl
    LDA CAM_LOCK            ; right: not past the scroll line (he never leads the camera),
    CMP #1                  ; except in a locked arena
    BEQ ai_sr
    LDA P2BUF+4
    SEC
    SBC CAM_X
    CMP #$80
    BCS ai_wait
ai_sr:
    LDA #$01
    RTS
ai_sl:
    LDA #$02
    RTS
ai_wait:
    LDA #0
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


; ENEMY CAP (co-op): the stage's enemy spawner (bank 8 $867F, from $83C6/$8503/$8535) asks the
; free-slot search ($C1EC -> $F0B2) for a slot; with SPAWN_MAX fighters (types $01-$15:
; the spawner's enemies; not pickups, projectiles or bosses' parts) already in the slots it
; is told none is free, and tries again on a later frame (it advances its list only after a
; spawn), so the enemy comes once one is beaten. 1 PLAYER: the game's own search.
SPAWN_CAP:
    BIT COOP
    BPL sc_free
    LDY #0
    LDX #0
sc_loop:
    LDA $0327,X
    BPL sc_next
    AND #$7F
    CMP #$16
    BCS sc_next
    INY
sc_next:
    TXA
    CLC
    ADC #$15
    TAX
    CMP #$BD
    BCC sc_loop
    CPY #SPAWN_MAX
    BCC sc_free
    LDA #$FF                ; "no free slot"
    RTS
sc_free:
    JMP $F0B2
"""

# Runs from RAM (FALL_VEC points here during the AI's update on the truck stage): instead of
# falling through a gap, Striker standing on the roof goes back to where he stood (he waits
# at the gap; Select or the 3-second rule teleports him to Blade). Anywhere else (in the air,
# on the road) he falls as ever.
NOFALL_SRC = """
    LDA SAVE_XY             ; only on the roof (Y $60): hit in the air he would float there
    CMP #$60
    BNE nf_fall
    LDA SAVE_XY+1
    BNE nf_fall
    LDX #3
nf_lp:
    LDA SAVE_XY,X
    STA PLR_Y,X
    DEX
    BPL nf_lp
    RTS
nf_fall:
    JMP $8BD3
"""

# bank 13: the "no floor under him: fall" jumps of the stand (anim 0), walk (1), attack
# ($02-$10) and $15/$16 (landing, hit) handlers ($8BD3 = drop) go through FALL_VEC. Not those
# of $1B ($8C68), $1C ($8CAB) or dying ($8CD6, $21-$23): a dying Striker kept up by NOFALL
# floated over the gap forever.
FALL_SITES = (0x8819, 0x8866, 0x88DF, 0x8B6B)

ROUTINES = ('P2_IN', 'P2_OUT', 'POSTX', 'KEEP', 'TAKE_OVER', 'CONT', 'STAGE_IN', 'NEXT_STAGE')

ZP_LIST = (0x0D, 0xC7, 0xC8, 0xC9, 0xCA, 0xCC, 0xCD)


def swap_body():
    lines = []
    for i in range(30):
        lines += [f'    LDA PLR+{i}', f'    LDY P2BUF+{i}', f'    STA P2BUF+{i}', f'    STY PLR+{i}']
    for i, z in enumerate(ZP_LIST):
        lines += [f'    LDA ${z:02X}', f'    LDY P2ZP+{i}', f'    STA P2ZP+{i}', f'    STY ${z:02X}']
    return '\n'.join(lines) + '\n'


def clamp_body():
    """Keep both players' X within camera + $08..$F8."""
    lines = []
    for n, x, xh in (('a', 'PLR_X', 'PLR_XHI'), ('b', 'P2BUF+4', 'P2BUF+5')):
        lines += f'''    SEC
    LDA {x}
    SBC CAM_X
    TAY
    LDA {xh}
    SBC CAM_X+1
    BMI cl_{n}lo
    BNE cl_{n}hi
    CPY #$08
    BCC cl_{n}lo
    CPY #$F9
    BCC cl_{n}ok
cl_{n}hi:
    LDA #$F8
    BNE cl_{n}set
cl_{n}lo:
    LDA #$08
cl_{n}set:
    CLC
    ADC CAM_X
    STA {x}
    LDA CAM_X+1
    ADC #0
    STA {xh}
cl_{n}ok:'''.split('\n')
    return '\n'.join(lines) + '\n'


# fields the player draw reads ($FD8F, bank 13 $98D8: $02A4/$02A6/$02AE/$02B8/$02B9/$02BD, and
# $0D, swapped apart) and the enemy update reads ($EE94: $02A3-$02A7/$02A9/$02AC/$02BD, never
# written), as offsets in the player record
UFIELDS = sorted({a - 0x02A2 for a in (0x02A4, 0x02A6, 0x02AE, 0x02B8, 0x02B9, 0x02BD,
                                       0x02A3, 0x02A5, 0x02A7, 0x02A9, 0x02AC)})


# NMI pad read, $CD63-$CD74: the take-turns pad merge (LDA $023F / AND #$40 / BEQ $CD75 /
# $0221 = $0221 & $30 | $0222), dead now that $023F bit 6 is never set.
NMI_ORG = 0xCD63
NMI_OLD = bytes.fromhex('AD 3F 02 29 40 F0 0B AD 21 02 29 30 0D 22 02 8D 21 02')
NMI_SRC = """
    BIT PAD_HOLD
    BMI nmi_h
    BIT ROLE
    BPL $CD75               ; normal: presses, charge, previous pad
    JMP NMI_ROLE            ; Striker alone: pad 2
nmi_h:
    JMP NMI_HOLD            ; P2's update running
"""

# NMI sprite CHR banks, $CC54-$CC80: the R3/R4/R5 requests ($0112/$0114/$0116, bit 7 = map
# bits 0-6) as a loop, which leaves room for Striker's bank (P2CHR, 8 bits: banks $80-$FF
# are his) in register P2REG, written last so it wins over the game's own request, then
# cleared so it can't outlive gameplay (continue screen, cutscenes).
CHR_ORG = 0xCC54
CHR_OLD = bytes.fromhex('AD 12 01 10 0A 29 7F A2 03 8E 00 80 8D 01 80'
                        'AD 14 01 10 0A 29 7F A2 04 8E 00 80 8D 01 80'
                        'AD 16 01 10 0A 29 7F A2 05 8E 00 80 8D 01 80')
CHR_SRC = """
    LDY #0
    LDX #3
nc_lp:
    LDA $0112,Y
    BPL nc_nx
    AND #$7F
    STX $8000
    STA $8001
nc_nx:
    INY
    INY
    INX
    CPX #6
    BNE nc_lp
    JMP NMI_OVR             ; the players' own banks (fixed bank)
"""

# $C2E8: LDA $023F / BMI $C2F0 / JMP $C420 / $C2F0 JMP $C459 (to the take-turns 2-player
# code; $023F bit 7 is never set now) -> JMP $C420, and the 8 bytes after it hold DRAW1.
R0_ORG, R0_END = 0xC2E8, 0xC2F3
R0_OLD = bytes.fromhex('AD 3F 02 30 03 4C 20 C4 4C 59 C4')
REGION0 = """
    JMP $C420
DRAW1:                      ; the original player draw ($FD8F)
    LDA PLR_STATE
    JMP DRAW_CONT
"""

FIXED_ORG, FIXED_END = 0xC459, 0xC560
R2_ORG, R2_END = 0xC5FB, 0xC633
R3_ORG, R3_END = 0xFFE2, 0xFFFA  # free before the vectors  # take-turns save/restore, only called from $C88D and dead code


def grow_chr(rom):
    """CHR 128 -> 256 KiB: Striker's copy of each player bank at bank | $80, the rest 0."""
    assert rom[5] == 0x10 and rom[9] == 0 and len(rom) == 16 + 0x20000 + 0x20000
    rom[5] = 0x20
    extra = bytearray(0x20000)
    for bank, data in striker_chr.striker_banks(bytes(rom)).items():
        extra[bank * 1024:(bank + 1) * 1024] = data
    return hud_glyphs(rom + extra)


# P2's HUD sprites (HUD_SPR): HUD font tile -> blank tile pair of the HUD BG bank ($36, tiles
# $80-$FF) that gets the copy. Letters: the body (colour 3) becomes colour 2 (red in sprite
# palette 1), the rest transparent (the BG glyph's grey edge shows); the bars' two greys both
# become red.
HUD_GLYPHS = {0x9A: 0xE2, 0x8D: 0xE4, 0x81: 0xF2, 0x82: 0xF4, 0xA5: 0xD2, 0xA6: 0xD4}


def hud_glyphs(rom):
    base = 16 + 0x20000 + 0x36 * 0x400 - 0x80 * 16
    for src, dst in HUD_GLYPHS.items():
        o, d = base + src * 16, base + dst * 16
        assert not any(rom[d:d + 32]), f'HUD tiles ${dst:02X}/${dst + 1:02X} are not blank'
        bar = src in (0xA5, 0xA6)
        for y in range(8):
            lo, hi = rom[o + y], rom[o + 8 + y]
            nlo = nhi = 0
            for x in range(8):
                c = (lo >> (7 - x) & 1) | (hi >> (7 - x) & 1) << 1
                c = (0, 0, 2 if bar else 0, 2)[c]
                nlo |= (c & 1) << (7 - x)
                nhi |= (c >> 1) << (7 - x)
            rom[d + y], rom[d + 8 + y] = nlo, nhi
    return rom


def main():
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(
        os.path.dirname(src) or '.', 'Bad Dudes (Twice as Bad).nes')
    rom = bytearray(open(src, 'rb').read())
    ss.check_rom(rom)
    if zlib.crc32(rom) != ROM_CRC:
        sys.exit(f'CRC32 {zlib.crc32(rom):08X}, expected {ROM_CRC:08X}: not Bad Dudes (USA).')

    old_region = bytes(rom[ss.off(14, FIXED_ORG):ss.off(14, FIXED_END)])
    old_r2 = bytes(rom[ss.off(14, R2_ORG):ss.off(14, R2_END)])
    old_r3 = bytes(rom[ss.off(15, R3_ORG):ss.off(15, R3_END)])
    patches = [
        (6, 0xA4DD, bytes.fromhex('8D 3F 02'), 'COOP_SET'),
        (14, 0xC902, bytes.fromhex('AD 09 01'), 'STAGE_START'),
        (14, 0xC3DD, bytes.fromhex('EE BE 02 A9 0A 8D AB 02'), bytes.fromhex('A9 08 20 DB FE EA EA EA')),  # LDA #8 / JSR FAR ($FEDB) -> NEXT_STAGE
        (1, 0xBFFF, b'\xFF', b'\x01'),  # bank 1 ends in $FF, not its number: fix for the NMI
        (14, 0xC88D, bytes.fromhex('20 FB C5 20 09 C6'), bytes.fromhex('EA') * 6),
        (14, 0xC578, bytes.fromhex('CE BE 02'), 'LIFE_LOST'),
        (14, 0xC59B, bytes.fromhex('A9 0A 8D AB 02'), 'CONT_HOOK'),
        (14, 0xC402, bytes.fromhex('20 03 80'), 'COLLIDE2'),
        (14, 0xCB27, bytes.fromhex('A9 00 8D CD 04'), 'NMI_END'),
        # SET_BANK: no more waiting for the NMI ($04CD, set by the HUD IRQ) before switching
        (15, 0xF758, bytes.fromhex('AD CD 04 D0 FB 78 8E 00 80 8C 01 80 58 60'),
         bytes([0x8E, RAM['SEL_SHADOW'] & 0xFF, RAM['SEL_SHADOW'] >> 8])
         + bytes.fromhex('78 8E 00 80 8C 01 80 58 A9 00 60')),
        # the same wait before other bank switches: skipped (JMP over it)
        (14, 0xC8DA, bytes.fromhex('AD CD 04 D0 FB'), bytes.fromhex('4C DF C8 EA EA')),
        (15, 0xF766, bytes.fromhex('AD CD 04 D0 FB'), bytes.fromhex('4C 6B F7 EA EA')),
        (15, 0xF7C8, bytes.fromhex('AD CD 04 D0 FB'), bytes.fromhex('4C CD F7 EA EA')),
        (15, 0xFD8F, bytes.fromhex('AD BD 02'), 'JMP DRAW2'),
        (14, 0xC8A9, bytes.fromhex('20 E8 FC'), 'SPR_HOOK'),
        (14, 0xC7ED, bytes.fromhex('AD 3F 02 29 01'), 'PAL_PICK'),
        # PLAYERS FIRST: the players before the items and enemies in every draw order
        (15, 0xFD13, bytes.fromhex('20 1C FE 20 8F FD'), bytes.fromhex('20 8F FD 20 1C FE')),
        (15, 0xFD27, bytes.fromhex('20 1C FE 20 EB FD 20 8F FD'), bytes.fromhex('20 8F FD 20 1C FE 20 EB FD')),
        (15, 0xFD40, bytes.fromhex('20 8F FD 20 1C FE'), bytes.fromhex('20 1C FE 20 8F FD')),
    ]
    patches += [(13, a, bytes.fromhex('4C D3 8B'), bytes([0x6C, RAM['FALL_VEC'] & 0xFF, RAM['FALL_VEC'] >> 8]))
                for a in FALL_SITES]
    nofall, _ = ss.assemble(NOFALL_SRC, RAM['NOFALL'], RAM)
    assert RAM['NOFALL'] + len(nofall) <= 0x05C0
    nofall_db = 'NOFALL_SRC:\n' + ''.join(f'    .db ${b:02X}\n' for b in nofall)
    ai_code, ai_syms = ss.assemble(AI_SRC, AI_ORG, RAM)
    assert AI_ORG + len(ai_code) <= AI_END, len(ai_code)
    ss.write(rom, 8, AI_ORG, b'\xFF' * len(ai_code), ai_code)
    cap = ai_syms['SPAWN_CAP']
    ss.write(rom, 8, 0x867F, bytes.fromhex('20 EC C1'), bytes([0x20, cap & 0xFF, cap >> 8]))
    syms, sizes = ss.apply(rom, far_extra=FAR.replace('{swap_body}', swap_body()).replace('{clamp_body}', clamp_body())
                           .replace('{nofall_len}', str(len(nofall) - 1)) + nofall_db,
                           routines=ROUTINES, menu_hook='AI_MENU',
                           fixed_extra=[(R0_ORG, R0_END, R0_OLD, REGION0),
                                        (R3_ORG, R3_END, old_r3, REGION3),
                                        (R2_ORG, R2_END, old_r2, REGION2),
                                        (FIXED_ORG, FIXED_END, old_region,
                                         FIXED.replace('{n_ufields}', str(len(UFIELDS) - 1))
                                         .replace('{ufields}', ', '.join(f'${o:02X}' for o in UFIELDS)))],
                           fixed_tail=TAIL, patches=patches, symbols=dict(RAM, AI_THINK=ai_syms['AI_THINK'], HUD_SPR=ai_syms['HUD_SPR'], VSYNC2=ai_syms['VSYNC2']),
                           far=(1, 0xB694, 0xBFFF))
    nmi, _ = ss.assemble(NMI_SRC, NMI_ORG, dict(RAM, NMI_HOLD=syms['NMI_HOLD'],
                                                NMI_ROLE=syms['NMI_ROLE']))
    assert len(nmi) <= len(NMI_OLD)
    ss.write(rom, 14, NMI_ORG, NMI_OLD, nmi + b'\xEA' * (len(NMI_OLD) - len(nmi)))
    chr_code, _ = ss.assemble(CHR_SRC, CHR_ORG, dict(RAM, NMI_OVR=syms['NMI_OVR']))
    assert len(chr_code) <= len(CHR_OLD)
    ss.write(rom, 14, CHR_ORG, CHR_OLD, chr_code + b'\xEA' * (len(CHR_OLD) - len(chr_code)))
    assert rom[ss.off(14, CHR_ORG + len(CHR_OLD))] == 0x60  # $CC81 RTS
    speed_sizes = speedup.apply(rom)
    rom = grow_chr(rom)
    open(dst, 'wb').write(rom)
    print(f"{dst}: code sizes {sizes}, speed-ups {speed_sizes}")
    if os.environ.get('BD_SYMS'):  # research: symbol addresses for BizHawk traces
        for k, v in sorted(syms.items(), key=lambda kv: kv[1]):
            if v >= 0x8000:
                print(f'  {k} ${v:04X}')


if __name__ == '__main__':
    main()
