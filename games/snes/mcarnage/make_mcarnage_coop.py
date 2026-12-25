"""Build the 'AI Co-op' hack of Spider-Man - Venom - Maximum Carnage (USA).sfc (SNES, LoROM, FastROM, 2 MiB, no header).

Usage: python make_mcarnage_coop.py ["<original>.sfc" [output.sfc]]

The original is single-player. The other hero (Venom beside Spider-Man, and the reverse) joins as a partner: the
computer plays him, Start on pad 2 hands him to a human and back. ROM: CRC32 7EF2BB0C. The output is 4 MiB (our code
is at $C0:8000), so the patch is a BPS.

HOW IT WORKS
- Every character is a $74-byte record in the object table ($0B3B + n * $74, 24 slots, end $161B). The hero is slot 0; his
  whole update is $81:81DE, which addresses him absolutely ($0B3B...) and keeps more state in GLOBALS.
- The partner lives in the last slot (P2, $15A7), so the game's own drawing and graphics loading handle him. Each frame
  (FRAME, hooked at $81:81A3) UPDATE2 exchanges his record and globals with player 1's (SWAP), puts his buttons in $A2/$A4,
  runs $81:81DE again and exchanges back. RAM for his globals: $7E:F800; our variables: $7E:F700 (both never used by the
  game, checked through cutscenes and stages).
- Graphics: every object streams its current frame into its own video memory (one 2 KiB transfer per vblank, $82:AA8B picks who
  waited longest). The partner has the area at $0A00 (attribute $00A0) and OBJ palette 7 ($1BFA marks it taken): no stage
  uses them, except the helper heroes the player calls with R, who load at $0A00. So he hides while a helper is out.
- Enemies' hits: each enemy tests the hero in its own update ($81:C7BC). HITS2 repeats that test for the partner while he
  is swapped in. An attack hits only one of the two (the enemy's $27 bit 7). Enemies always walk to player 1.
- Heroes' hits: an attack marks each enemy it hit (+02 bit $0800, count $0950) so that it hits once; a hero's next attack clears all
  marks if his $0950 is not 0 ($81:A18C). $0950 is swapped, so the marks must be too (MARKS, his are in MARK): else an enemy
  whom the partner hit last can't be hit by player 1 until the partner attacks again (Carrion, floating out of his reach).
- Grabs: $94/$96 (holder, held) are single, so the partner never grabs or lifts (GRABCHK in $81:B48F and $81:B44C); without
  it, lifting the dumpster of stage 14 hangs the game. Web shots (A) are blocked for him too: a web finds its owner through
  $099C, which is player 1's in the objects' update; with two owners the attack loop $81:8339 never ends (stage 1E).
- The partner's $0A10 writes (game over, end of stage) are undone; game over = he is out until Select (FRESH) or
  the next stage (STAGE; his health is refilled there when player 1's is, $0AA0).
  $1A44/$1A1E (camera requests) are cleared after his update: his revival waits for $1A44, which only the camera clears.
- He isn't there while the game itself has both heroes ($0992 not 0, or an object of type $0838: the last battle, $34), nor
  until player 1 stands on the ground (the chase $0C, climbing).
- Speed: the original never drops a frame; a second hero cost up to 18 % in crowds. SPR replaces the sprite loop $82:C13E
  (same output, about half the time; objects 256 pixels off the screen are skipped, no piece lies more than 170 from its
  object), GLOBALS holds only what the hero code needs, AI and HITS2 take turns. Left: 0-2 % on most stages, 8 % on $30, 11 % in
  the boss fight of $06 (type $8048; not looked into yet).
- HUD2 draws his bar and lives in OAM 33-40: the game leaves 33-39 blank, and its objects now start at 41 ($82:BD36). 17 and 32
  are its helper icons ($82:D6C3), which slide while the pause begins ($81:A8D0). While he is out (OUT) the empty bar and a 0 stay.
- Lives: $81:997F adds A to $0990 when the dying starts ($81:98EE). BORROW: at 0 player 1 takes one of the partner's lives if he
  has 2 or more; else the game over stays. Not in the final battle.
- FREE: an enemy who holds player 1 ($84:D02E: $94 = him, $96 = player 1, hero state $180) lets go only in his own holding state
  ($84:D071). The partner's hit takes him out of it, and player 1 hung in the air; so a hit holder frees him at once.
- Stage select: the title's menu (START GAME, $82:FA56) shows STAGE n and the name (STDRAW, one line per vblank); KEYS takes
  Left/Right on pad 1 before the menu does. The choice (STSEL) stays until power-off. TITLE: stage 1 goes on as the original
  (comic); another one is started like the next stage after a finished one ($82:EA9B), with the hero of STAGES. Where the
  game leaves the hero open, its hero choice ($82:EC73) comes first. It always runs as stage $14 and CHOSEN leaves it
  afterwards: running it as stage $18, or entering $18 from it, crashes. $34 needs lives for the other hero ($0992).
  The chosen stage starts with the helpers of every icon in the stages before it (ICONS; stage 1 with none). The game selects
  the first one itself at every stage start ($81:A651); in $34 it makes X = $10 the selected one and its count $FFFF.

AI (runs in the swapped state: "me" = $0B3B, player 1 = P2): nearest living enemy on the screen (depth counts double); walk up
to it, face it, tap Y. He stays on that enemy until it is knocked down, dead or KEEP away, so the game's 4-hit combo (about 20
frames a punch) runs to its end; $27 bit $0400 only means "being hit", such an enemy can be hit again. He goes on to the
next enemy without a pause (the user's rule). Else he follows player 1. Pad 1 Select, or
FAR_N frames at another height or far across, brings him over (HEIGHT), blinking and safe for SAFE frames;
while player 1 climbs for AWAY_N frames he leaves and joins again when player 1 stands. After every update he is kept inside the screen.

ENGINE MAP
- $0A0E stage id (even): 02 street, 04 street, 06 rooftop, 08 alley, 0A hall, 0C climb/chase, 0E Times Square, 12 park, 14 street,
  16 The Deep, 18/1A lab, 1C rooftop, 1E/20 park, 22 police, 26 rooftop, 2A Statue of Liberty, 2C/30 street, 32 final, 34 home,
  36-40 secret rooms, 44 the stage-name screen. $0A82 stage flags. $0A10 bit 15 game over, bit 14 stage over.
- Start: $81:80B1 logos and intro ($82:E2B6), $82:F11C -> $82:F120 starts stage $0A0E; for $02 it shows the title first ($85:F6CE,
  START GAME string $84:BEA7, idle countdown $1D44, then a demo). Cheat codes are typed on pad 2 there: five buttons, then
  Select ($85:FA97, lists $80:FE87). Per stage: hero flags $84:C1FD (0/2 fixed, $4000 keep, $8000 choice), comic $84:C23D, name
  $84:C2BC. Text $84:C831: FC col row, chars, FF; 16x16 font, colours $0B30 ($1C00 bright, $1800 dim).
- Main loop $81:8193 (one pass per frame, no lag in the original). Pads: $A2 held, $A4 pressed: B 8000, Y 4000, Select 2000,
  Start 1000, U 0800, D 0400, L 0200, R 0100, A 0080, X 0040, L 0020, R 0010. Data bank $80, D = 0.
- Record: +00 bit 0 in use, bit 14 faces left, bits 9-11 palette; +02 bit 15 on the ground, bit 14 hidden; +04 type ($8000+ enemies,
  $2000/$2002 heroes, $0800+ effects); +06 X, +08 Y, +0A depth (screen X = X + depth - $4E - $100, same for Y with $54);
  +0C/0E/10 moves this frame; +18 frame, +1A frame in video memory; +1F video address, +21 bytes, +3F attribute; +23/+25 state;
  +27 bit $4000 knocked down (can't be hit), $0400 being hit; +41 HP (full $30); +45 slot index.
- Globals: $0990 lives, $0992 the other hero's, $0996 blinking, $09A8 0 Spider-Man / 2 Venom, $19CD/$19CF starting HP/lives.
  Hero states: 28 stand, 50 jump, 68 punch, 80 swing, A0 web, D8 dying. $4E/$54 camera.
- Helpers: nine counts $0B18+X (words, at most 9), selected X in $0B0E ($FFFF none); X = 0 Black Cat, 2 Cloak, 4 Dagger,
  6 Morbius, 8 Firestar, $0A Captain America, $0C Iron Fist, $0E Deathlok, $10 the other hero. Icons are objects of type $1C + X,
  worth 2 each ($82:CE90); Shriek ($8040, stage $26): Morbius and Iron Fist do nothing to her, Firestar
  nearly all; R calls ($82:D35B: stages $0E-$34 without $18/$1A/$2A), L changes. New game clears them ($84:E17D).
- Spawn scripts ($81:CA47, bank $85, pointer $1C5A): type word ($2000: an HP word, $4000: a word with the item it drops), place kind
  $B9xx with 0-3 words; $80xx are commands.
- Video slots $1B84 (32 units of 16 tiles), OBJ palettes $1BEC (8 words). HUD sprites $7F:AC10 (OAM 0-31); OAM $00FC, index $70.
Tests: tools/mcarnage/play.lua (any stage from power-on + a scenario; pad 2 needs "RightPort": 1 in the bsnes
settings of the work dir's config.ini), rules.lua (PASS/FAIL of the partner's rules), trace.lua + list.py (code listing), owned.lua.
"""
import os
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'tools', 'common'))
from asm65816 import assemble  # noqa: E402

ROM = 'Spider-Man - Venom - Maximum Carnage (USA).sfc'
NAME = 'Spider-Man - Venom - Maximum Carnage - AI Co-op.sfc'
ROM_CRC = 0x7EF2BB0C
ORG = 0xC08000

P1, P2, REC, G2, MARK = 0x0B3B, 0x15A7, 0x74, 0x7EF800, 0xF7C0
# hero state outside the record, swapped with the partner's copy at G2: (address, bytes)
GLOBALS = [(0x0094, 4), (0x0950, 0x16), (0x0970, 6), (0x097A, 4), (0x0990, 4), (0x0996, 2), (0x099C, 4), (0x09A0, 0x0A),
           (0x0A0A, 4), (0x0A72, 2), (0x0AFE, 2), (0x0B08, 4), (0x19FC, 2), (0x1A1E, 6), (0x1A44, 2), (0x1A4E, 2),
           (0x1AA4, 4), (0x1AAC, 0x0C), (0x1C02, 2)]


def copy_of(addr):
    o = 0
    for a, n in GLOBALS:
        if a <= addr < a + n:
            return G2 + o + addr - a
        o += n
    raise KeyError(hex(addr))


VARS = ['INP2', 'HUMAN', 'LIVES2', 'HP2', 'OUT', 'PADT', 'RAWT', 'SA2', 'SA4', 'S10', 'S94', 'S96', 'S9A', 'TGT', 'MX',
        'FOLLOW', 'FAR', 'TELEREQ', 'BTN', 'LASTX', 'LASTZ', 'STUCK', 'SIDE', 'BAR', 'AWAY', 'STSEL', 'REPT', 'PEND', 'FLOOR', 'M950']
SYM = {v: 0x7EF700 + 2 * i for i, v in enumerate(VARS)}
LONG = set(VARS) | {'G990', 'G950', 'G996'}
SYM.update(G990=copy_of(0x0990), G950=copy_of(0x0950), G996=copy_of(0x0996), SAFE=120, LISTA=0xF740, LISTB=0xF770, P1=P1, P2=P2, FAR_N=150, AWAY_N=240, HIT_X=0x2E, HIT_Z=8, NEAR_X=0x26, KEEP=0x60, LO=0x28, HI=0x3A)

# title screen: (stage id, hero: 0 Spider-Man, 2 Venom, $8000 the game's hero choice screen, name on two lines)
ASK = 0x8000
STAGES = [(0x02, 0, 'NEW YORK', 'STREET'), (0x04, 0, 'CLIMB', ''), (0x06, 0, 'ROOFTOP', ''), (0x08, 0, 'ALLEYWAY', ''),
          (0x0A, 0, 'THE HALL', ''), (0x0C, 0, 'CHASE', ''), (0x0E, 0, 'TIMES SQUARE', ''), (0x10, 2, 'SAN FRANCISCO', ''),
          (0x12, 2, 'CENTRAL PARK', ''), (0x14, ASK, 'NEW YORK', 'STREET 2'), (0x16, ASK, 'THE DEEP', ''),
          (0x18, ASK, 'FANTASTIC 4 HQ', ''), (0x1A, ASK, 'FANTASTIC 4 LAB', ''), (0x1C, ASK, 'ROOFTOP 2', ''),
          (0x1E, ASK, 'PROSPECT PARK', ''), (0x20, ASK, 'PROSPECT PARK 2', ''), (0x22, 0, 'POLICE STATION', ''),
          (0x26, 0, 'MANHATTAN', 'ROOFTOP'), (0x2A, 2, 'STATUE', 'OF LIBERTY'), (0x2C, 0, 'MANHATTAN', 'STREET 1'),
          (0x30, ASK, 'MANHATTAN', 'STREET 2'), (0x34, 0, 'RUINED', 'BOYS HOME')]
SYM['STEND'] = 2 * len(STAGES)
# helper icons in each stage, lying there or dropped by an enemy (read from the spawn scripts); numbers = helper / 2
ICONS = {0x0E: [1], 0x16: [1, 0, 0], 0x1C: [8, 0, 4], 0x1E: [3], 0x20: [7, 4, 0], 0x26: [3, 6], 0x2A: [2, 5, 7], 0x2C: [4, 7, 5],
         0x30: [2, 6]}


def stages():
    """The tables of the title's stage select: ids, heroes and three lines of 20 bytes for each stage."""
    def glyph(c):
        n = ' ABCDEFGHIJKLMNOPQRSTUVWXYZ'.find(c) if not c.isdigit() else 32 + int(c)
        assert n >= 0, c
        return (n & 7) * 2 + (n >> 3) * 0x20

    def line(row, text):
        assert len(text) <= 16
        return [0xFC, 0, row] + [glyph(c) for c in text.center(16)] + [0xFF]

    out = ['STID: .dw ' + ', '.join('$%04X' % s[0] for s in STAGES), 'STHERO: .dw ' + ', '.join('$%04X' % s[1] for s in STAGES),
           'STPTR: .dw ' + ', '.join('STTXT+%d' % (60 * i) for i in range(len(STAGES))), 'STTXT:']
    for i, (_, _, a, b) in enumerate(STAGES):
        for ln in (line(6, 'STAGE %d' % (i + 1)), line(7, a), line(8, b)):
            out.append(' .db ' + ', '.join('$%02X' % v for v in ln))
    out += ['STHPTR: .dw ' + ', '.join('%d' % (9 * i) for i in range(len(STAGES))), 'STHELP:']  # nine counts for each stage
    have = []
    for s in STAGES:
        out.append(' .db ' + ', '.join('%d' % min(9, 2 * have.count(i)) for i in range(9)))
        have += ICONS.get(s[0], [])
    return '\n'.join(out) + '\n'


def words():
    for a, n in GLOBALS:
        yield from range(a, a + n, 2)


def swap():
    """Exchanges both; data bank $7E so that every operand is 16 bits. D must stay 0: the NMI handler relies on it."""
    pairs = [(P1 + o, P2 + o) for o in range(0, REC, 2)] + [(a, copy_of(a) & 0xFFFF) for a in words()]
    s = ['LDX $%04X\n LDA $%04X\n STA $%04X\n STX $%04X' % (a, b, a, b) for a, b in pairs]
    return 'SWAP: PEA $807E\n PLB\n' + '\n'.join(s) + '\n PLB\n RTS\n'


def marks():
    """Exchanges the "already hit" bits of all enemies with the other hero's (MARK, one word per slot) and lists the changed
    words (LISTA, LISTB, MX = 2 * their number)."""
    s = ['MARKS: PEA $807E', 'PLB', 'LDY #$0000']
    for i, a in enumerate(range(P1 + 3 * REC + 2, P2, REC)):
        m = MARK + 2 * i
        s += ['LDA $%04X' % a, 'EOR $%04X' % m, 'AND #$0800', 'BEQ mk_%d' % i, 'TAX', 'EOR $%04X' % a, 'STA $%04X' % a,
              'TXA', 'EOR $%04X' % m, 'STA $%04X' % m, 'LDA #$%04X' % a, 'STA LISTA,Y', 'LDA #$%04X' % m, 'STA LISTB,Y',
              'INY', 'INY', 'mk_%d:' % i]
    return '\n'.join(s) + '\n PLB\n TYA\n STA.l MX\n RTS\n'


def sprites():
    """SPR replaces the game's loops at $82:C18E and $82:C2A2 (one frame's pieces -> OAM; right side up, facing right and
    left). Same result; the high-table bits are collected in $76 for 8 sprites at a time and the loop is unrolled."""
    out = []
    for f in 'NF':                      # not flipped, flipped
        out.append('sp_%s:' % f)
        for i in range(4):
            d = 8 * i
            n = 'sp_%s%d' % (f, i + 1)
            t = 'sp_%s%d' % (f, i)
            x = (['LDA $%04X,Y' % (d + 2), 'CLC', 'ADC $62'] if f == 'N' else
                 ['ORA #$FFF7', 'EOR #$000F', 'CLC', 'SBC $%04X,Y' % (d + 2), 'CLC', 'ADC $62'])
            tile = ['LDA $%04X,Y' % (d + 6), 'CLC', 'ADC $6C', 'EOR $6A', 'STA $FE,X']
            out += [t + ':', 'LDA $%04X,Y' % d, 'BPL %s_a' % t, 'JMP sp_end', t + '_a:'] + x
            out += ['CMP #$0100', 'BCS %s_l' % t, 'STA $66', 'LDA $%04X,Y' % (d + 4), 'ADC $68', 'CMP #$00E0', 'BCC %s_y' % t,
                    'CMP #$FFE0', 'BCC %s' % n, 'AND #$00FF', t + '_y:', 'XBA', 'ORA $66', 'STA $FC,X'] + tile
            out += [t + '_z:', 'LDA $%04X,Y' % d, 'BIT #$0080', 'BNE %s_b' % t, 'LDA $76', 'AND.l SPT,X', 'STA $76', t + '_b:',
                    'INX', 'INX', 'INX', 'INX', 'TXA', 'BIT #$001F', 'BNE %s' % n, 'JSR sp_word', 'BCS sp_full%s%d' % (f, i),
                    'BRA %s' % n, 'sp_full%s%d:' % (f, i), 'JMP sp_out']
            out += [t + '_l:', 'CMP #$FFC0', 'BCC %s' % n, 'AND #$00FF', 'STA $66', 'LDA $%04X,Y' % (d + 4), 'CLC', 'ADC $68',
                    'CMP #$00E0', 'BCC %s_m' % t, 'CMP #$FFE0', 'BCC %s' % n, 'AND #$00FF', t + '_m:', 'XBA', 'ORA $66',
                    'STA $FC,X'] + tile + ['LDA $76', 'ORA.l SPT+2,X', 'STA $76', 'BRA %s_z' % t]
        out += ['sp_%s4:' % f, 'TYA', 'CLC', 'ADC #$0020', 'TAY', 'JMP sp_%s0' % f]
    tab = ['SPT:'] + ['.dw $%04X, $%04X' % (0xFFFF ^ (2 << 2 * (k % 8)), 1 << 2 * (k % 8)) for k in range(128)]
    tab += ['SPS:'] + ['.dw $%04X, 0' % (0xAAAA & ~((1 << 2 * k) - 1)) for k in range(8)]
    tab += ['SPE:'] + ['.dw $%04X, 0' % ((1 << 2 * k) - 1) for k in range(8)]
    return '\n'.join(' ' + ln if not ln.endswith(':') else ln for ln in out) + '\n' + '\n'.join(tab) + '\n'


def ginit():
    """The partner's globals when he joins: player 1's, except who he is, lives, nothing held and no timers."""
    s = []
    for a in words():
        if a in (0x94, 0x96, 0x99C, 0x99E, 0x954, 0x956, 0x1A4E):
            v = 'LDA #$FFFF'
        elif a == 0x9A8:
            v = 'LDA $09A8\n EOR #$0002'
        elif a == 0x990:
            v = 'LDA LIVES2'
        elif a == 0x996:
            v = 'LDA #$003C'
        elif a == 0x992 or 0x1A1E <= a < 0x1A46:
            v = 'LDA #$0000'
        else:
            v = 'LDA $%04X' % a
        s.append('%s\n STA $%06X' % (v, copy_of(a)))
    return 'GINIT:\n' + '\n'.join(s) + '\n RTS\n'


CODE = """
.a16
.i16
; ---- hooks
NEWGAME: LDA $19CF            ; a new game or a continue: starting lives
         STA $0990
         STA LIVES2
         LDA $19CD
         STA HP2
         LDA #$0000
         STA OUT
         STA INP2
         STA TELEREQ
         RTL

STAGE:   LDA OUT              ; a stage is set up: a partner who was out is back
         BEQ st_hp
         JSR FRESH
st_hp:   LDA $19CD            ; player 1 starts it with full health: he too
         CMP $0AA0
         BNE st_ok
         STA HP2
st_ok:   JML $81BB1D

FRESH:   LDA $19CF            ; new lives, full health
         STA LIVES2
         LDA $19CD
         STA HP2
         LDA #$0000
         STA OUT
         RTS

LOSE:    JSL $81997F          ; a hero dies: one life less
         JSR BORROW
         LDA $0990            ; Z for the game: no life left
         RTL
LOSE2:   DEC $0990            ; the same where a death starts the stage again
         JSR BORROW
         LDA $0990
         BEQ lo_over
         JML $819843
lo_over: JML $819867

BORROW:  LDA $0990            ; player 1's last life: he takes one of the partner's, unless that is his last too
         BNE bo_rts
         LDA INP2
         ORA $0992
         BNE bo_rts
         LDA $0A0E            ; the final battle has its own second hero
         CMP #$0032
         BEQ bo_rts
         CMP #$0034
         BEQ bo_rts
         LDA LIVES2
         BMI bo_rts
         CMP #$0002
         BCC bo_rts
         DEC
         STA LIVES2
         STA G990             ; his own copy while he plays
         LDA #$0001
         STA $0990
bo_rts:  RTS

GRABCHK: LDA INP2             ; $81:B48F walking into an enemy, $81:B44C Y beside a thing: grabs it, not for the partner
         BNE gc_no
         BIT $96
         BPL gc_no
         RTL
gc_no:   PLA                  ; return as "nothing to grab"
         SEP #$20
         PLA
         REP #$20
         SEC
         JML $81B4E8

FRAME:   JSL $8181DA          ; player 1's hero, as the original
         JSR PAD2
         LDA $A4
         AND #$2000
         BEQ fr_sel
         STA TELEREQ
         LDA OUT              ; Select: back in the game when he is out
         BEQ fr_sel
         JSR FRESH
fr_sel:  LDA P2
         LSR
         BCS fr_p2
         JSR JOIN
         BRA fr_go
fr_p2:   LDA $0992            ; the game brought the other hero itself
         BEQ fr_h
         JSR LEAVE
         BRA fr_go
fr_h:    LDA $0B16            ; a helper hero uses his video memory: hide meanwhile
         ORA $0B2A
         BMI fr_hide
         LDA $E0              ; a scripted scene
         BMI fr_go
         LDA P2+$02
         BIT #$4000
         BEQ fr_up
         AND #$BFFF
         STA P2+$02
         STZ P2+$1A
fr_up:   JSR UPDATE2
         BRA fr_go
fr_hide: LDA P2+$02
         ORA #$4000
         STA P2+$02
         LDA P2+$18
         STA P2+$1A
fr_go:   JSR FREE
         JSL $81AA03
         RTL

; An enemy who holds player 1 ($94 him, $96 player 1) is hit by the partner: he forgets his grip, and player 1 would hang in
; the air. Set him down where he stood.
FREE:    LDA $96
         CMP #P1
         BEQ fe_held
         LDA #$0000
         BIT $0B3D
         BPL fe_set
         LDA $0B43
fe_set:  STA FLOOR            ; his height on the ground, 0 in the air
fe_rts:  RTS
fe_held: LDX $94
         BMI fe_go
         LDA $00,X
         LSR
         BCC fe_go
         LDA $41,X
         BEQ fe_go
         BMI fe_go
         LDA $27,X
         BIT #$4400
         BEQ fe_rts
fe_go:   LDA #$FFFF
         STA $94
         STA $96
         LDA FLOOR
         BEQ fe_fall
         STA $0B43
         LDA #$0028
         BRA fe_st
fe_fall: LDA #$00C0           ; grabbed in the air: he falls
fe_st:   JSL $81A0DF
         RTS

PAD2:    LDA $421A            ; Start on pad 2: computer / human
         BIT #$000F
         BEQ p2_ok
         LDA #$0000
p2_ok:   STA $2C
         EOR RAWT
         AND $2C
         TAX
         LDA $2C
         STA RAWT
         TXA
         AND #$1000
         BEQ p2_rts
         LDA HUMAN
         EOR #$0001
         STA HUMAN
p2_rts:  RTS

; ---- the partner's frame
UPDATE2: LDA $A2
         STA SA2
         LDA $A4
         STA SA4
         LDA $0A10
         STA S10
         LDA $94
         STA S94
         LDA $96
         STA S96
         LDA $9A
         STA S9A
         LDA #$0001
         STA INP2
         JSR MARKIN
         JSR SWAP
         JSR HEIGHT
         LDA HUMAN
         BEQ up_ai
         LDA RAWT
         AND #$CF40           ; no Start, Select, L, R; no A (web shots know only player 1 as their owner)
         BRA up_btn
up_ai:   LDA $0B7C
         BEQ up_btn           ; dying: hands off (A = 0)
         LDA $A0              ; he thinks on even frames, HITS2 has the odd ones
         LSR
         BCS up_same
         JSR AI
         JSR UNSTICK
up_same: LDA BTN
up_btn:  STA $A2
         EOR PADT
         AND $A2
         STA $A4
         LDA $A2
         STA PADT
         JSL $8181DA
         JSR HITS2
         JSR KEEPIN
         STZ $1A44            ; he can't move the camera; his revival waits until it has moved
         STZ $1A1E
         LDA $0990
         STA LIVES2
         LDA $0B7C
         STA HP2
         JSR MARKOUT
         JSR SWAP
         LDA #$0000
         STA INP2
         LDA SA2
         STA $A2
         LDA SA4
         STA $A4
         LDA S9A
         STA $9A
         LDA $0A10
         TAX
         LDA S10
         STA $0A10
         TXA
         EOR S10
         BPL up_away
         LDA #$0001           ; his last life is gone
         STA OUT
         BRA up_lv
up_away: LDA AWAY
         BEQ up_rts
up_lv:   LDA #$0000
         STA AWAY
         JSR LEAVE
up_rts:  RTS

; during his update the "already hit" marks are his own, not player 1's
MARKIN:  LDA G950
         STA M950
         ORA $0950
         BNE mi_go
         STA MX
         RTS
mi_go:   JMP MARKS
MARKOUT: LDA $0950            ; no new hit or attack of his: undo only what MARKIN changed
         CMP M950
         BEQ mo_go
         JMP MARKS
mo_go:   PEA $807E
         PLB
         LDA MX
         BEQ mo_x
         TAY
mo_l:    DEY
         DEY
         LDX LISTA,Y
         JSR mo_flip
         LDX LISTB,Y
         JSR mo_flip
         CPY #$0000
         BNE mo_l
mo_x:    PLB
         RTS
mo_flip: LDA $0000,X
         EOR #$0800
         STA $0000,X
         RTS

LEAVE:   STZ P2
         STZ P2+$04
         STZ $1BFA
         RTS

; each enemy's attack against the partner ($81:C7BC tests $0B3B; it works on every other frame by $9A/$A0)
HITS2:   LDA $A0
         LSR
         BCS hi_go
         RTS
hi_go:   LDX #$0C97
hi_l:    LDA $00,X
         LSR
         BCC hi_n
         LDA $04,X
         BPL hi_n
         LDA $41,X
         BEQ hi_n
         BMI hi_n
         TXA
         CMP S94
         BEQ hi_n
         CMP S96
         BEQ hi_n
         LDA $A0
         INC
         STA $9A
         PHX
         PHK
         PEA hi_r-1
         PEA $81DC            ; its RTS lands on the RTL at $81:81DD
         JML $81C7BC
hi_r:    PLX
hi_n:    TXA
         CLC
         ADC #$0074
         TAX
         CPX #P2
         BCC hi_l
         RTS

; keep him on the screen
KEEPIN:  LDA $0B41
         CLC
         ADC $0B45
         SEC
         SBC $4E
         SEC
         SBC #$0100
         BMI ki_l
         CMP #$000C
         BCC ki_l
         CMP #$00F5
         BCC ki_rts
         SEC
         SBC #$00F4
         BRA ki_fix
ki_l:    SEC
         SBC #$000C
ki_fix:  STA $2C
         LDA $0B41
         SEC
         SBC $2C
         STA $0B41
ki_rts:  RTS

; Select, or too long at another height than player 1: come over
HEIGHT:  LDA P2+$08
         SEC
         SBC $0B43
         BPL he_a
         EOR #$FFFF
         INC
he_a:    CMP #$0018
         BCS he_far
         LDA TGT
         ORA HUMAN            ; a human may walk where he likes
         BNE he_near
         LDA P2+$06
         CLC
         ADC P2+$0A
         SEC
         SBC $0B41
         SEC
         SBC $0B45
         JSR ABS
         CMP #$0060
         BCS he_far
he_near: LDA #$0000
         BRA he_set
he_far:  LDA FAR
         INC
he_set:  STA FAR
         CMP #FAR_N
         BCS he_tele
         LDA TELEREQ
         BEQ he_rts
he_tele: LDA P2+$02           ; only while player 1 stands on something
         BMI he_on
         LDA FAR              ; he is climbing: wait outside until he stands again (JOIN)
         CMP #AWAY_N
         BCC he_rts
         LDA #$0001
         STA AWAY
         RTS
he_on:
         LDA $0B7C
         BEQ he_rts
         LDA P2+$06
         SEC
         SBC #$0018
         STA $0B41
         LDA P2+$08
         STA $0B43
         LDA P2+$0A
         STA $0B45
         LDA #$0000
         STA TELEREQ
         STA FAR
         LDA #SAFE
         STA $0996
         LDA #$8000
         TSB $0B3D
         LDA #$0028
         JSL $81A0DF
he_rts:  RTS

; ---- joining
JOIN:    LDA OUT
         ORA $0992
         BNE jo_no
         LDA $E0
         ORA $0B16
         ORA $0B2A
         BMI jo_no
         LDA $0B3D            ; player 1 on the ground and standing or walking
         BPL jo_no
         LDA $0B60
         CMP #$0028
         BCC jo_no
         CMP #$0050
         BCS jo_no
         LDA $96
         BPL jo_no
         LDX #$0C23           ; a hero the game controls is here
jo_l:    LDA $00,X
         LSR
         BCC jo_n
         LDA $04,X
         CMP #$0838
         BEQ jo_no
jo_n:    TXA
         CLC
         ADC #$0074
         TAX
         CPX #P2
         BCC jo_l
         BRA jo_yes
jo_no:   RTS
jo_yes:  LDX #$0072
jo_cpy:  LDA P1,X
         STA P2,X
         DEX
         DEX
         BPL jo_cpy
         LDA #$0A00
         STA P2+$1F
         LDA #$00A0
         STA P2+$3F
         LDA #$FFFF
         STA P2+$45
         STA $1BFA
         STZ P2+$1A
         LDA P2
         ORA #$0E00
         STA P2
         LDA P2+$04
         EOR #$0002
         STA P2+$04
         LDA HP2
         BNE jo_hp
         LDA $19CD
jo_hp:   STA P2+$41
         LDA P2+$06
         SEC
         SBC #$0020
         STA P2+$06
         LDA LIVES2
         BNE jo_lv
         LDA $19CF
         STA LIVES2
jo_lv:   LDA #$00E0           ; his colours: OBJ palette 7
         STA $0344
         LDX #$0530
         LDY #$05B0
         LDA $09A8
         BEQ jo_v
         LDY #$05AE
jo_v:    LDA #$0000
         JSL $8280B2
         LDA #$0004
         TSB $9E
         JSR GINIT
         LDA #SAFE            ; blinks and can't be hit for 2 seconds
         STA G996
         LDA #$0000
         STA PADT
         STA TGT
         STA FAR
         STA STUCK
         STA SIDE
         STA AWAY
         STA TELEREQ
         JSR SWAP
         LDA #$0028
         JSL $81A0DF
         JSR SWAP
         RTS

; ---- the computer player: BTN = held buttons. Runs every second frame (so the counts here are in 1/30 s)
AI:      LDA #$0000
         STA BTN
         LDA $0B41
         CLC
         ADC $0B45
         STA $2C              ; my place across the screen
         LDA $4E
         CLC
         ADC #$0108
         STA $30              ; left edge of the screen
         LDA TGT              ; the enemy I am fighting
         BEQ ai_find
         TAX
         LDA $00,X
         LSR
         BCC ai_find
         LDA $41,X
         BEQ ai_find
         BMI ai_find
         LDA $27,X            ; still up and close: stay on him, a hit or two is not the end of it
         BIT #$4000
         BNE ai_find
         LDA $06,X
         CLC
         ADC $0A,X
         SEC
         SBC $30
         CMP #$00F0
         BCS ai_find
         JSR DIST
         LDA $36
         JSR ABS
         ASL
         STA $2E
         LDA $32
         JSR ABS
         CLC
         ADC $2E
         CMP #KEEP
         BCS ai_find
         JMP ai_go2
ai_find: LDA #$0000
         STA TGT
         LDA #$7FFF
         STA $34
         LDX #$0C97
ai_l:    LDA $00,X
         LSR
         BCC ai_n
         LDA $04,X
         CMP #$8034           ; less: things, not enemies
         BCC ai_n
         LDA $41,X
         BEQ ai_n
         BMI ai_n
         LDA $27,X
         BIT #$4000           ; not $0400: that is only "being hit", and he can be hit again
         BNE ai_n
         LDA $06,X
         CLC
         ADC $0A,X
         STA $36
         SEC
         SBC $30
         CMP #$00F0
         BCS ai_n
         LDA $36
         SEC
         SBC $2C
         BPL ai_p1
         EOR #$FFFF
         INC
ai_p1:   STA $2E
         LDA $0A,X
         SEC
         SBC $0B45
         BPL ai_p2
         EOR #$FFFF
         INC
ai_p2:   ASL
         CLC
         ADC $2E
         CMP $34
         BCS ai_n
         STA $34
         TXA
         STA TGT
ai_n:    TXA
         CLC
         ADC #$0074
         TAX
         CPX #P2
         BCC ai_l
         LDA TGT
         BNE ai_go
         JMP FOLL

ai_go:   TAX                  ; fight it: $32 = distance across, $36 = depth
         JSR DIST
ai_go2:  LDA $36
         JSR ABS
         CMP #HIT_Z
         BCS ai_walk
         LDA $32
         JSR ABS
         CMP #HIT_X
         BCS ai_walk
         LDA $32              ; in reach: face it, then tap Y
         EOR $0B3B            ; wrong way when bit 15 of the distance differs from bit 14 of the facing
         AND #$8000
         STA $2E
         LDA $0B3B
         ASL
         EOR $32
         BPL ai_hit
         LDA #$0100
         BIT $32
         BPL ai_turn
         LDA #$0200
ai_turn: STA BTN
         RTS
ai_hit:  LDA $08,X            ; well above me: jump at it
         CLC
         ADC #$0038
         CMP $0B43
         BCS ai_y
         LDA $A0
         AND #$001F
         CMP #$0004
         BCS ai_y
         LDA #$8000
         STA BTN
         RTS
ai_y:    LDA $A0
         AND #$0007
         CMP #$0003
         BCS ai_rts
         LDA #$4000
         STA BTN
ai_rts:  RTS
ai_walk: LDA #NEAR_X
         STA $2E
         LDA #$0004
         STA $30
         JMP GO

; follow player 1: start beyond HI, stop inside LO
FOLL:    LDX #P2
         JSR DIST
         LDA #HI
         STA $2E
         LDA FOLLOW
         BEQ fo_1
         LDA #LO
         STA $2E
fo_1:    LDA #$000A
         STA $30
         JSR GO
         LDA BTN
         AND #$0300
         STA FOLLOW
         RTS

; walk by $32/$36 until within $2E across and $30 in depth
GO:      LDA $32
         JSR ABS
         CMP $2E
         BCC go_z
         LDA #$0100
         BIT $32
         BPL go_x
         LDA #$0200
go_x:    STA BTN
go_z:    LDA $36
         JSR ABS
         CMP $30
         BCC go_rts
         LDA #$0400
         BIT $36
         BPL go_y
         LDA #$0800
go_y:    ORA BTN
         STA BTN
go_rts:  RTS

DIST:    LDA $06,X            ; object X minus me: $32 across, $36 depth
         CLC
         ADC $0A,X
         SEC
         SBC $2C
         STA $32
         LDA $0A,X
         SEC
         SBC $0B45
         STA $36
         RTS

ABS:     BIT #$8000
         BEQ ab_r
         EOR #$FFFF
         INC
ab_r:    RTS

; walking against something for half a second: leave the enemy, step aside
UNSTICK: LDA SIDE
         BEQ un_1
         DEC
         STA SIDE
         LDA #$0800
         STA BTN
         LDA $A0
         AND #$0040
         BEQ un_rts
         LDA #$0400
         STA BTN
un_rts:  RTS
un_1:    LDA BTN
         AND #$0F00
         BEQ un_0
         LDA $0B41
         CMP LASTX
         BNE un_0
         LDA $0B45
         CMP LASTZ
         BNE un_0
         LDA STUCK
         INC
         STA STUCK
         CMP #15
         BCC un_rts
         LDA #12
         STA SIDE
         LDA #45
         LDA #$0000
         STA TGT
         BRA un_z
un_0:    LDA $0B41
         STA LASTX
         LDA $0B45
         STA LASTZ
         LDA #$0000
un_z:    STA STUCK
         RTS

; ---- drawing: $82:C13E, one object's pieces. $2C/$2E its list, $62/$68 place, $6A flips, $6C tile, $70/$72 next sprite
SPR:     LDX $70
         CPX #$0200
         BCS sp_ret
         BIT $6A
         BPL sp_go
         JML $82C143          ; upside down: the game's own loop
sp_ret:  JML $82C187
sp_go:   SEP #$20
         PHB
         LDA $2E
         PHA
         PLB
         REP #$20
         LDY $2C
         TXA
         AND #$001F
         PHX
         TAX
         LDA.l SPS,X
         STA $76
         PLX
         LDA $0004,Y
         CLC
         ADC $68
         STA $68
         BIT $6A
         BVS sp_fl
         LDA $0000,Y
         CLC
         ADC $62
         STA $62
         CLC                  ; 256 pixels or more off the screen: nothing to draw
         ADC #$0100
         CMP #$0300
         BCS sp_far
         TYA
         CLC
         ADC #$000B
         TAY
         JMP sp_N
sp_far:  PLB
         JML $82C187
sp_fl:   LDA $0002,Y
         CLC
         ADC $62
         STA $62
         CLC
         ADC #$0100
         CMP #$0300
         BCS sp_far
         TYA
         CLC
         ADC #$000B
         TAY
         JMP sp_F
sp_end:  TXA                  ; the last, partly used word of the high table
         AND #$001F
         BEQ sp_out
         PHX
         TAX
         LDA.l SPE,X
         AND $76
         STA $76
         PLA
         PHA
         LSR
         LSR
         LSR
         LSR
         AND #$FFFE
         TAX
         LDA $76
         ORA $02FC,X
         STA $02FC,X
         PLX
sp_out:  STX $70
         TXA
         LSR
         LSR
         STA $72
         PLB
         JML $82C187
sp_word: PHX                  ; a full word; C = OAM is full
         TXA
         SEC
         SBC #$0004
         LSR
         LSR
         LSR
         LSR
         AND #$FFFE
         TAX
         LDA $76
         ORA $02FC,X
         STA $02FC,X
         LDA #$AAAA
         STA $76
         PLX
         CPX #$0200
         RTS

; ---- his health bar and lives under player 1's: OAM sprites 33-40 ($0180-$019F, high bits $0304/$0306)
HUD2:    LDA P2
         LSR
         BCS hu_go
         LDA OUT              ; out of lives: the empty bar and a 0 stay, during play
         BEQ hu_none
         LDA P1
         LSR
         BCC hu_none
         LDA $0A0E
         CMP #$0042
         BCC hu_go
hu_none: LDA BAR
         BNE hu_hide
         JML $85D1CA
hu_hide:
         LDA #$0000
         STA BAR
         LDX #$001C
         LDA #$E020
hu_off:  STA $0180,X
         DEX
         DEX
         DEX
         DEX
         BPL hu_off
         JML $85D1CA
hu_go:   LDA #$0001
         STA BAR
         STZ $0304
         LDA OUT
         BNE hu_0
         LDA P2+$41
         BMI hu_0
         CMP #$0030
         BCC hu_v
         LDA #$002F
         BRA hu_v
hu_0:    LDA #$0000
hu_v:    STA $29
         CLC
         ADC #$2229           ; the end cap, over the bar
         LDY $29
         BNE hu_cap
         LDA #$E029           ; empty: it would cover the lives
hu_cap:  STA $0180
         LDA #$3203
         STA $0182
         LDA $29
         LSR
         LSR
         LSR
         STA $2C              ; full cells
         STZ $2E
         LDX #$0000
hu_l:    LDA $2E
         ASL
         ASL
         ASL
         CLC
         ADC #$2230
         STA $0184,X
         LDA #$3202
         LDY $2E
         CPY $2C
         BCC hu_c
         LDA #$3212
         CPY #$0005
         BNE hu_c
         LDA #$3213
hu_c:    STA $0186,X
         INX
         INX
         INX
         INX
         INC $2E
         LDA $2E
         CMP #$0006
         BCC hu_l
         LDA #$2224
         STA $019C
         LDA LIVES2
         CMP #$000A
         BCC hu_d
         LDA #$0009
hu_d:    ASL
         TAX
         LDA $80B6C8,X
         ORA #$3200
         STA $019E
         JML $85D1CA

; ---- stage select on the title. STSEL = 2 * the line of STAGES
MENU:    PHA                  ; the START GAME menu opens
         PHX
         JSR STDRAW
         PLX
         PLA
         JML $82FA56

STDRAW:  LDA STSEL
         CMP #STEND
         BCC sd_ok
         LDA #$0000
         STA STSEL
sd_ok:   TAX
         LDA.l STPTR,X
         PHA
         SEP #$20
         LDA $D9              ; bank of the text
         XBA
         LDA #$C0
         STA $D9
         REP #$20
         PLX
         PHA
         LDA #$1C00           ; bright
         STA $0B30
         JSR sd_line
         LDA #$1800           ; dim
         STA $0B30
         JSR sd_line
         JSR sd_line
         PLA
         XBA
         SEP #$20
         STA $D9
         REP #$20
         RTS
sd_line: PHX
         TXA
         JSL $84C831          ; waits for the vertical blank, writes one line
         PLA
         CLC
         ADC #20
         TAX
         RTS

KEYS:    JSL $85FA97          ; the game's cheat codes (pad 2)
         LDA $A2
         EOR $0B04            ; pad 1 only
         AND #$1300
         BIT #$1000
         BNE ke_no
         BIT #$0100
         BNE ke_r
         BIT #$0200
         BNE ke_l
ke_no:   RTL
ke_r:    LDA STSEL
         TAX
         INX
         INX
         CPX #STEND
         BCC ke_set
         LDX #$0000
         BRA ke_set
ke_l:    LDA STSEL
         TAX
         DEX
         DEX
         BPL ke_set
         LDX #STEND-2
ke_set:  TXA
         STA STSEL
         JSR STDRAW
         LDA #$0708           ; the demo's countdown starts again
         STA $1D44
ke_wait: JSL $82AD2F          ; held: again after 16 frames, then every 4
         LDA $A2
         EOR $0B04
         AND #$0300
         BEQ ke_up
         LDA REPT
         INC
         STA REPT
         CMP #16
         BCC ke_wait
         LDA #12
         BRA ke_rep
ke_up:   LDA #$0000
ke_rep:  STA REPT
         PLA                  ; back into the menu's loop
         SEP #$20
         PLA
         REP #$20
         JML $82FAAC

TITLE:   JSL $85F6CE          ; the title; back when START GAME was chosen
         LDA STSEL
         BNE ti_go
         RTL                  ; stage 1: with the comic, as the original
ti_go:   PLA
         SEP #$20
         PLA
         REP #$20
         JSL $82AC97          ; fade out
         JSL $82F085          ; clear the title's objects
         LDA STSEL
         TAX
         STZ $0A8A
         LDA.l STID,X
         STA $0A0E
         CMP #$0034
         BNE ti_hero
         LDA $0990            ; the last battle has both heroes: lives for the other
         STA $0992
ti_hero: PHX
         LDA.l STHPTR,X       ; the helpers of all the icons before this stage
         TAX
         LDY #$0000
ti_help: LDA.l STHELP,X
         AND #$00FF
         STA $0B18,Y
         INX
         INY
         INY
         CPY #$0012
         BNE ti_help
         PLX
         LDA.l STHERO,X
         BMI ti_ask
         STA $09A8
         JML $82EA9B          ; as after a finished stage
ti_ask:  LDA $0A0E            ; the game's hero choice, shown as stage $14, its usual place ($18 crashes it)
         STA PEND
         LDA #$0014
         STA $0A0E
         JML $82EC73

CHOSEN:  LDA PEND             ; $82:EE24 a hero was chosen
         BEQ ch_org
         STA $0A0E            ; leave the screen (our JSL and its JSR), start the stage like after another one
         LDA #$0000
         STA PEND
         PLA
         PLA
         SEP #$20
         PLA
         REP #$20
         JSL $82AC97
         JSL $82F085
         JML $82EA9B
ch_org:  PHK
         PEA ch_end-1
         PEA $F11E            ; its RTS lands on the RTL at $82:F11F
         JML $82EC83
ch_end:  LDA $09A8
         RTL
"""


def longs(src):
    """The assembler picks the shortest operand it can read off the text: our bank $7E variables need .l."""
    out = []
    for ln in src.split('\n'):
        w = ln.split(';')[0].split()
        for i, t in enumerate(w[:-1]):
            if w[i + 1] in LONG:
                ln = ln.replace('%s %s' % (t, w[i + 1]), '%s.l %s' % (t, w[i + 1]), 1)
        out.append(ln)
    return '\n'.join(out)


HOOKS = [  # address, original bytes, our routine, NOPs after the JSL
    (0x8181A3, '20 DE 81 20 07 AA', 'FRAME', 2),
    (0x82BD09, '22 CA D1 85', 'HUD2', 0),
    (0x82C13E, 'A6 70 E0 00 02', 'SPR', 1),
    (0x85CC4D, '22 1D BB 81', 'STAGE', 0),
    (0x85CBBB, 'AD CF 19 8D 90 09', 'NEWGAME', 2),
    (0x81B48F, '24 96 10 54', 'GRABCHK', 0),
    (0x81B44C, '24 96 10 3D', 'GRABCHK', 0),
    (0x8198EE, '22 7F 99 81', 'LOSE', 0),
    (0x81983E, 'CE 90 09 F0 24', 'LOSE2', 1),
    (0x82F139, '22 CE F6 85', 'TITLE', 0),
    (0x85F76A, '22 56 FA 82', 'MENU', 0),
    (0x82FA8F, '22 97 FA 85', 'KEYS', 0),
    (0x82EE24, '20 83 EC AD A8 09', 'CHOSEN', 2),
]


def build(rom):
    if zlib.crc32(rom) != ROM_CRC:
        sys.exit('Expected Spider-Man - Venom - Maximum Carnage (USA), 2 MiB without header, CRC32 7EF2BB0C.')
    d = bytearray(rom) + bytearray(b'\xff' * len(rom))
    code, lab = assemble(longs(CODE + ginit()) + swap() + marks() + sprites() + stages(), org=ORG, symbols=SYM, m=0, x=0)
    assert len(code) <= 0x8000
    d[0x200000:0x200000 + len(code)] = code
    for pc, old, name, nops in HOOKS:
        o, old, t = ((pc >> 16) & 0x7F) * 0x8000 + (pc & 0x7FFF), bytes.fromhex(old), lab[name]
        assert d[o:o + len(old)] == old, 'unexpected bytes at %06X' % pc
        new = (b'\x5C' if name in ('SPR', 'LOSE2') else b'\x22') + t.to_bytes(3, 'little') + b'\xEA' * nops
        assert len(new) == len(old)
        d[o:o + len(new)] = new
    o = 0x4 * 0x8000 + 0x3EA7              # $84:BEA7 START GAME: from row 6 to 5, above the stage
    assert d[o:o + 5] == bytes.fromhex('FC 03 06 46 48')
    d[o + 2] = 5
    o = 0x2 * 0x8000 + 0x3D36              # $82:BD36 first sprite of the objects: 41 instead of 40
    assert d[o:o + 10] == bytes.fromhex('A9 A0 00 85 70 A9 28 00 85 72')
    d[o + 1], d[o + 6] = 0xA4, 0x29
    d[0x7FD7] = 0x0C                       # header: 4 MiB
    d[0x7FDC:0x7FE0] = b'\xff\xff\x00\x00'
    c = sum(d) & 0xFFFF
    d[0x7FDC:0x7FE0] = (c ^ 0xFFFF).to_bytes(2, 'little') + c.to_bytes(2, 'little')
    print('%d bytes of code' % len(code))
    return bytes(d)


if __name__ == '__main__':
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, ROM)
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, NAME)
    data = build(open(src, 'rb').read())
    with open(out, 'wb') as f:
        f.write(data)
    print('Wrote', out)
