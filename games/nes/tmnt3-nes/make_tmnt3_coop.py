"""Build the 'AI Co-op' hack of Teenage Mutant Ninja Turtles III - The Manhattan Project (USA).nes.

2 TURTLES starts with the computer as player 2; the title screen has a stage select. The TMNT II hack
(games/nes/tmnt-2-nes/make_tmnt2_coop.py) is the model.

ROM: CRC32 DBB3BC30 with header, BB6D7949 without. MMC3, 32 x 8 KiB PRG + 256 KiB CHR. No bank is empty, so PRG grows to
512 KiB (CHR moves in the file: BPS patch). The game selects banks $20-$3F, the upper half, but its sound driver selects
$0F and $1A-$1D (mirrors in the original), so these are in the lower half too. The rest of the lower half is ours: $1E the partner and the
menus, $1F and the others the sprites (sprites.py), the end of $1F some of the game's code (speedup.py).
The first build left the lower half empty: no music, and muted test runs don't show it (perf/sound.py does).

What it does
- Title: Left/Right pick STAGE 1-8 (one or two players). The game's own cheat codes on the title still work. Turtle select:
  player 1 picks his turtle from all four, then the partner's from the other three. The game skips the turtle the other cursor is on, so
  the partner has none ($69 = $FF, as with one player) until player 1 is done; using pad 2 there brings it at once and hands the partner
  to a human (both then pick at the same time, as in the original).
- Pad 2 Start in play: computer / human. Pad 1 Select: the partner comes to player 1, or is revived.
- Only player 1 scrolls the screen while the computer plays; the partner is dragged along at the edges.
- Player 1 out of lives takes one of the partner's at once (the game's own rule, there with A); with none to take it is game over, so
  the computer never plays on alone. A partner who is out is back at the next stage.
- Friendly fire (2 TURTLES A) is off while the computer plays, and back when a human takes over.
- What the partner does, and his code: partner.py. Faster versions of the game's own code, same results: sprites.py, speedup.py.

Patches (8 KiB bank:address, original bytes in HOOKS; original file offset = 16 + (bank & $1F) * $2000 + (address & $1FFF))
- 3E:$804F  title set up        -> T_INIT: stage 1, computer partner, draw "STAGE n"
- 3E:$8069  title menu frame    -> T_TITLE: Left/Right (also restarts the wait for the demo)
- 28:$AC6B  new game            -> T_NEW: chosen stage into $58
- 26:$A047  turtle select set up -> T_SEL: no cursor for the partner yet
- 26:$A0EA  turtle select       -> T_PICK: player 1 picks for both
- 3F:$FAC0  players, per frame  -> T_PLAY: PARTNER rules, then the AI writes pad 2's copies $55/$57
- 26:$BB99  a player's scroll   -> T_SCRL: player 1 only
- 35:$DA8F  next stage          -> T_NEXT: a partner who was out returns (Y must stay 5: the game stores it as its next state; losing it
                                   hung every stage clear, so test real stage ends: rules.lua R=7 and R=9)
- (speedup.py and sprites.py have their own lists)
- 3F:$FE9D  (free up to $FFEE)  the stubs that map our bank; from $FF28 on speedup.py's
- 1E:$A000  (new)               all other code (partner.py); its first byte is its number, which the game reads back to restore banks

Engine map
- Bank $3E is fixed at $8000, $3F at $E000; even banks go to $A000, odd ones to $C000. $86F9 pushes the pair and maps A/A+1,
  $871C pops it, $8705 maps a pair without a push. All game logic runs in the NMI ($F814 -> $8000); a late NMI skips it ($24).
- $20 state (2 title, 6 game), $21 sub state, $40 game state (1 turtle select, 3 new game, $0E play, $11 stage end, $12 game
  over), $41 its step, $58 level 0-14 (stages 1-8 = levels 0, 1, 3, 4, 6, 8, 10, 12), $2D low nibble = level to start at, $23
  frame counter, $43/$44 random, $27 demo, $28 two players, $29 menu cursor, $3C friendly fire, $42 turtle select (bits 0/1:
  player still chooses), $45 pause, $78 scroll direction, $7B-$7E camera X/Y.
- Pads: $F8/$F9 pressed, $FA/$FB held (A $80, B $40, Select $20, Start $10, U8 D4 L2 R1); the players read copies $54-$57.
- Players X = 0/1: lives $6A,X (low 5 bits, 0 = the last one; $80 = out), turtle $68,X, score $6C-$6F, HP $04F1,X (max $7F, the
  bar shows HP & $78, negative = dead), state $0505,X (0 normal, 1 hurt or held, 2 dead, 3 special, 5/6/8 falling, 7 in the
  pit, $0B picks a turtle, $0C out), X $0478,X, depth $0496,X, height $04B4,X, floor $04C4,X, facing $043C,X bit 6, vertical
  speed $04E1,X, $04E9,X (bit 0 in the air, 1 attack, 2 special), animation $04EB,X (low nibble 2 jump kick, 3 special, 4
  throw), $050B,X = frames in which B after A is still the special. Special: $D208 (8 HP, never below 0). Throw: bank $23 $D163, kills unless
  $37 >= $3F (boss).
- Enemies X = 0-7: type $0529,X (01-05 states of dying etc.), HP $0621,X, $0609,X bit 7 = can't be hit, $0402,X bit 7 hidden, X $047A,X, depth $0498,X,
  height $04B6,X, floor $04C6,X (0 for Bebop, who stands at height $20), damage $0619,X (bit 7: by player 2). Shots 0-5: $0691,X, off when $0721,X bit 7, X $0482,X,
  depth $04A0,X.
- Enemy types: $50-$57 armoured soldiers (HP 7), $77 barrels (roll at 2 px a frame, bounce up to $17), $7D the water stage's flyers (HP 7,
  height $38-$4C), $71 mousers (HP 0), $73 the lift's ball (falls, bounces, bursts into mousers; can't be hurt),
  $D5 the electric sign (2A:$AA53: shocks a turtle at depth < $84, at any height, X up to $E0 to its left),
  $E2 the electric grid in Krang's room (2A:$AC46: the upper right corner, 0 <= X - its X < $2F and depth - $60 < X - its X, height < $30),
  $78 lasers (a diagonal line over all lanes: X = its X + his depth - its depth, 2 px a frame to the left, height $10 low, $30/$50 high,
  low and high in turns), $C1/$C2/$D1 deck turrets and hatches, $D3 truck (hits: 2B:$A142), $70 mines (HP 0, shock when touched), $C7 manhole. Bosses: $02 stage 2's, $03 Slash, $04 Bebop, $05 the
  miner, $07 Leatherhead. They fight at the very edge of the screen (X $04, $FB). $37 >= $3F also in some waves of ordinary enemies.
- Slowest places: stage 2's surfing, by far, then stage 7's lift. All other frames are in time now (speedup.py).
- Terrain $8641: x $00, depth $02, step $08/$09 -> $97 (0 floor; bit 7 = an edge), $98 height ($80 = a hole).
- PPU buffer $0300, index $26: 01 lo hi tiles FF. Title font: digits $80+, letters $90+. The lowest title line is off most screens.
- Free RAM: $01AE-$01D9 (sound driver below, on busy frames the stack comes down to $01DA); ours is $01B0-$01D2. In the zero page, not used
  by anything: $4F-$51, $5B, $AB, $BF, $E7, $EC, $ED, $EF; speedup.py has $72, $73, $9C-$9F, $A6, $C0-$CF and $03C4-$03CB ($58-$CF is cleared
  when a level starts).
- Copy protection: 2C:$B35D (the copyright text on the title, read back from picture memory) and 2C:$A2xx (bytes at 3E:$810C) set $3D and $5C;
  with one of them not 0 no boss ever dies (25:$C19F). A test that beats a boss shows it.

Tests (only start.lua, rules.lua, banks.lua and perf/sound.py are in the repository, the others are local): tools/tmnt3/start.lua (any stage from power-on; states of a build with other RAM addresses must be remade), aitest.lua + ai.sh (partner statistics), rules.lua (PASS/FAIL),
fullrun.lua (a bot plays the whole game, power-on to THE END: last line DONE), special.lua (reach of the special), watchai.lua (the partner on a play test's inputs),
../common/nesim.py (speed, and same results as before: speedup.py), perf/sound.py (all sounds: must say 0 different), banks.lua (bank numbers the game selects).
"""
import os
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', '..', '..', 'tools', 'common')]
from asm6502 import assemble  # noqa: E402
import speedup  # noqa: E402
import sprites  # noqa: E402
from partner import SRC, SYM  # noqa: E402

ROM_CRC = 0xDBB3BC30
NAME = 'Teenage Mutant Ninja Turtles III - AI Co-op.nes'

FIXED_ORG, FIXED_END = 0xFE9D, 0xFF28
FIXED = """
OURS:    LDA #PAIR
         JMP PUSHPAIR
T_INIT:  LDA #1              ; the title is set up
         STA $5D
         JSR OURS
         JSR TINIT
         JMP POPPAIR
T_TITLE: JSR $A62C           ; each frame of the title menu (first the game's own cheat codes)
         JSR OURS
         JSR TITLE
         JMP POPPAIR
T_NEW:   LDA $2D             ; a new game: the chosen stage, unless one of the game's own menus set a level
         AND #$0F
         BNE tn_1
         LDX SEL
         LDA LEVELS,X
tn_1:    RTS
LEVELS:  .db 0,1,3,4,6,8,10,12
T_SEL:   LDX HUM             ; turtle select is set up, Y = the second cursor: none yet for the computer
         BNE se_1
         LDY #$FF
se_1:    STY $69
         SEC
         ROL A
         RTS
T_PICK:  JSR OURS
         JSR PICK
         JSR POPPAIR
         JMP $A293
T_PLAY:  LDA #PAIR           ; before both players move
         JSR $8705
         JSR PARTNER
         LDA #$26            ; $8547
         JSR $8705
         JSR $CC55
         JMP $C12F
T_SCRL:  CPX #0              ; a player's step would scroll the screen: never for the computer
         BEQ ts_1
         LDA CPU
         BEQ ts_1
         PLA
         PLA
         JMP $BB84
ts_1:    LDA $78
         AND #$7F
         RTS
T_NEXT:  INC $58             ; next stage: a partner who was out is back
         JSR OURS
         JSR NEXT
         JSR POPPAIR
         LDY #5              ; the game is about to store this one (its next state)
         LDA $58
         RTS
SPAWN:   JSR $86B1           ; X = player: the game's own set up of a player in place
         JSR $CB07
         JMP POPPAIR
"""

# (8 KiB bank id, address, original, new, NOPs)
HOOKS = [
    (0x3E, 0x804F, 'A9 01 85 5D', ('JSR', 'T_INIT'), 1),
    (0x3E, 0x8069, '20 2C A6', ('JSR', 'T_TITLE'), 0),
    (0x28, 0xAC6B, 'A5 2D 29 0F', ('JSR', 'T_NEW'), 1),
    (0x26, 0xA047, '84 69 38 2A', ('JSR', 'T_SEL'), 1),
    (0x26, 0xA0EA, '20 93 A2', ('JSR', 'T_PICK'), 0),
    (0x3F, 0xFAC0, '20 47 85', ('JSR', 'T_PLAY'), 0),
    (0x26, 0xBB99, 'A5 78 29 7F', ('JSR', 'T_SCRL'), 1),
    (0x35, 0xDA8F, 'E6 58 A5 58', ('JSR', 'T_NEXT'), 1),
]

CODE_ORG, CODE_END = 0xA000, 0xC000


def build(rom):
    for kv in filter(None, os.environ.get('TUNE', '').split(',')):       # tests: TUNE=NAME=value,...
        k, v = kv.split('=')
        SYM[k] = int(v)
    if zlib.crc32(rom) != ROM_CRC:
        sys.exit('Wrong ROM: need Teenage Mutant Ninja Turtles III - The Manhattan Project (USA), CRC32 %08X' % ROM_CRC)
    prg, chr_ = bytearray(rom[16:16 + 0x40000]), rom[16 + 0x40000:]

    def put(bank, addr, new, old=None):
        o = (bank & 31) * 0x2000 + (addr & 0x1FFF)
        have = bytes(prg[o:o + len(new)])
        if (old if old is not None else b'\xFF' * len(new)) != have:
            sys.exit('Unexpected bytes at bank $%02X:$%04X: %s' % (bank, addr, have.hex(' ')))
        prg[o:o + len(new)] = new

    # the two code parts call each other: the bank's code first gets the fixed stubs' addresses from a dry run
    fake = {k: 0xC000 for k in ('TINIT', 'TITLE', 'PICK', 'PARTNER', 'NEXT')}
    _, flab = assemble(FIXED, FIXED_ORG, {**SYM, **fake})
    code, labels = assemble(SRC, CODE_ORG, {**SYM, 'SPAWN': flab['SPAWN']})
    if CODE_ORG + len(code) > CODE_END:
        sys.exit('our bank is full')
    fixed, flabels = assemble(FIXED, FIXED_ORG, {**SYM, **{k: labels[k] for k in fake}})
    if FIXED_ORG + len(fixed) > FIXED_END:
        sys.exit('the fixed bank is full')
    labels = {**labels, **flabels}
    put(0x3F, FIXED_ORG, fixed)
    for bank, addr, old, (op, label), nops in HOOKS:
        t = labels[label]
        new = bytes([{'JSR': 0x20, 'JMP': 0x4C}[op], t & 0xFF, t >> 8]) + b'\xEA' * nops
        put(bank, addr, new, bytes.fromhex(old))
    if os.environ.get('SPEEDUP') != '0':      # (tests)
        extra = speedup.apply(put, prg, assemble)
    # most code selects banks $20-$3F, so the patched PRG goes into the upper half of 512 KiB. The sound driver leaves bit 5 out ($0F,
    # $1A-$1D: mirrors in 256 KiB), so these must be in the lower half too. $1E is ours ($3E is fixed, never selected), the rest the sprites'
    low = bytearray(prg)
    o = SYM['PAIR'] * 0x2000
    low[o:o + 0x2000] = code + b'\xFF' * (0x2000 - len(code))
    full = low + prg
    if os.environ.get('SPEEDUP') != '0':
        for bank, addr, new, old in sprites.build(bytes(prg), assemble) + [(b, a, c, b'\xFF' * len(c)) for b, a, c in extra]:
            o = bank * 0x2000 + (addr & 0x1FFF)
            if old is not None and full[o:o + len(old)] != old:
                sys.exit('sprites: unexpected bytes at bank $%02X:$%04X: %s' % (bank, addr, full[o:o + len(old)].hex(' ')))
            full[o:o + len(new)] = new
    head = bytearray(rom[:16])
    head[4] = 32
    return bytes(head + full) + chr_, labels, len(code), len(fixed)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, NAME)
    data, labels, n, f = build(open(sys.argv[1], 'rb').read())
    open(out, 'wb').write(data)
    if os.environ.get('LABELS'):        # for the test scripts
        with open(os.environ['LABELS'], 'w') as fh:
            fh.writelines('%s %04X\n' % (k, v) for k, v in labels.items())
    print('%s: CRC32 %08X, %d bytes in bank $1E, %d in the fixed bank' % (out, zlib.crc32(data), n, f))


if __name__ == '__main__':
    main()
