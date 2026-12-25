"""Bad Dudes: the sprite builder, rewritten (used by speedup.py): same sprites in the same slots, in a third of the time.

The game rebuilds all 64 sprites in every frame. A picture is a list of 8x16 pieces (dy, dx) with a list of tiles; the game (and the
earlier, faster loops of speedup.py) worked through it piece by piece, 130-140 cycles each, after 400 cycles of preparations for each
fighter. Here every picture is turned into code of its own that writes the whole of it, 25 cycles a piece: once as it is and once mirrored,
each for both directions in which the sprite page gets filled (SHAPES, banks 16 and up, at $A000).

A shape's code: X = index of the first slot, OX/OY = where the picture's origin is on the screen (OX with the 8 that mirroring takes off),
ABASE = a player's attributes. Enemies: the request for their CHR bank ($010D + 2 * register) first, as the game does it even for pictures
that aren't visible. Are there enough slots, is all of it inside the screen? Then X, Y, attributes and tiles, equal values together, each
reached from the last one with an ADC; C = 0, X = next slot. If not: C = 1 and nothing written. Then the old loops draw the picture with
its missing pieces (enemies: bank 12 $A000; players: PLAYER_SRC of speedup.py, GENERAL here).

BUILD (bank SPRB at $8000, called by SPR_HOOK in the place of $FCE8 and of the hack's own work after it) is the whole build:
- $0500 & 7 -> one of four orders: slots filled forward ($0502 = 0) or backward, enemies from the first slot on or from the last.
  Forward: players, enemies; backward: enemies, players (PLAYERS FIRST in make_baddudes_twiceasbad.py). Then the hit sparks ($FE4F) and
  the stage 7 helicopter (bank 7 $A003). The game's third pass over the enemies ($FE1C, types $1E and $1F) never draws: it compares the
  type with bit 7 still set.
- An enemy's picture: list $032C (+1 if $0333 bit 7 and below $2F) of the pointers at $F0CB, entry $032D; $0333 bit 0 upside down, bit 1
  mirrored; $0334 bit 7: second set of pictures.
- Second hit spark, forward: the game forgets to count it, so the next sprite (or the hiding of the rest) goes over it. Kept.
- POST: which CHR register the second player gets (GRAPHICS in make_baddudes_twiceasbad.py). His tiles are moved in one unrolled run.
- HUD: the red sprites over the second player's health.
- The slots that are left: hidden, unrolled (4 cycles instead of 21).

THIN PIECES LAST (flicker). Of more than 8 sprites on a line the picture chip leaves out those in the highest slots. Two players take 6 or 7
of the 8, so the enemies lost whatever their pictures happened to have last: half a body as often as a fist. Here an enemy's picture has two
parts: the pieces with at least SOLID pixels, the fullest in the lowest slot, and the thin ones, which go behind the solid pieces of all
enemies (EDGES: they wait on the stack until those are in; LATERN of them, LATER = 4 * their pieces, so that the page gets full with the
same enemy as before; FLUSH for enemies that the old loops draw). The players stay in front of both. The sprites are the same as before,
only their slots differ. Over 23,000 pictures of play: half as many pixels come and go (1.6 -> 0.8 %), a third less is hidden (4.6 ->
3.0 %). Pictures with pieces on top of each other (OVERLAP) keep the game's order, as do those that the old loops draw.

BLOCKED: a bank switch keeps the HUD's interrupt waiting (SEI ... CLI: that interrupt selects a register at $8000 and doesn't restore it).
CLI works only behind the next instruction, so that one has to be short, as in the game's own $F758 (CLI, LDA #0): with an RTS or JSR there
the interrupt may write its next distance ($C000) after the counter has taken the last one, and that picture is split at a wrong line.
"""
import re

SPRB, FINB = 15, 16                                         # BUILD and its tables, at $8000; FINISH, at $A000
SHAPES = 17                                                 # first bank with shapes
ENEMY_TABLE, PLAYER_TABLE, POSES = 0xA209, 0x9A22, 53
SETS = (157, 144)                                           # pictures in the two sets of enemies, one behind the other
ODD_POSE = 44                                               # from here on poses have tiles outside their own CHR bank

# scratch of the old builder ($47/$48 too: only between $DA75 and its callers)
ZP = dict(SLOT=0x47, R3U=0x48, OX=0xE0, OY=0xE1, FLAG=0xE2, PTR=0xF4, ABASE=0xFA,
          GPOSE=0x056B, GATTR=0x056C, GX=0x056D, GY=0x056E, DIRP=0x056F, LATER=0x0570, LATERN=0x0571, BACK=0x0572)


# --- pictures -> code ---------------------------------------------------------------------------------

ENTRY = 2


def signed(b):
    return (b & 0xFE) - (0x100 if b & 0x80 else 0)


def pieces(bank, tiles, pos, first_pos, first_tile):
    """[(dy byte, dx byte, tile)]"""
    out, i, k = [], first_pos, first_tile
    while bank[(pos + i) & 0x1FFF] != 0xFF:
        out.append((bank[(pos + i) & 0x1FFF], bank[(pos + i + 1) & 0x1FFF], bank[(tiles + k) & 0x1FFF]))
        i += 2
        k += 1
    return out


def window(base, offsets, valid):
    """Source lines that leave (base + the smallest offset) in A, C = 0, or go to `out`. In: C = 0 (carry 0) or 1."""
    ok = [b for b in range(256) if all(valid(b, d) for d in offsets)]
    lo = min(offsets)
    if not ok:
        return None
    n = len(ok)
    # one comparison is enough if the good ones, moved by the smallest offset, are 0 to n - 1
    if sorted((b + lo) & 0xFF for b in ok) == list(range(n)) and n < 256:
        return [f'LDA {base}', f'ADC #{{0}}', f'CMP #{n}', 'BCS out'], lo
    assert ok == list(range(ok[0], ok[0] + n)), offsets
    pre = [f'LDA {base}']
    if ok[0]:
        pre += [f'CMP #{ok[0]}', 'BCC out']
    if ok[-1] < 255:
        pre += [f'CMP #{ok[-1] + 1}', 'BCS out', 'ADC #{1}']
    else:
        pre += ['CLC', 'ADC #{1}']
    return pre + ['CLC'], lo


SOLID = 40                                                  # pixels of 128


def parts(pcs, pixels, backward):
    """[the pieces of an enemy's picture that are drawn first, the later ones]; pixels(tile) = how many of its pixels show"""
    at = [(signed(p[0]), signed(p[1])) for p in pcs]
    if any(abs(a[0] - b[0]) < 16 and abs(a[1] - b[1]) < 8 for i, a in enumerate(at) for b in at[:i]):
        return [pcs, []]                                    # (OVERLAP)
    by = sorted(pcs, key=lambda p: -pixels(p[2]))           # (stable)
    two = [[p for p in by if pixels(p[2]) >= SOLID], [p for p in by if pixels(p[2]) < SOLID]]
    if backward:                                            # the first piece gets the highest slot
        two = [part[::-1] for part in two[::-1]]
    return two if two[0] else two[::-1]


def shape(pcs, mirrored, backward, player, request=None, mode0=False, attr0=0, later=(), second=False):
    """The code (source) for one picture, or None: always left to the old loops. later: pieces that `second` draws in another call."""
    n = len(pcs)
    m = n + len(later)
    if n == 0 or m > 62:
        return None
    ys = [signed(p[0]) for p in pcs]
    xs = [-signed(p[1]) if mirrored else signed(p[1]) for p in pcs]
    all_ys = ys + [signed(p[0]) for p in later]
    all_xs = xs + [-signed(p[1]) if mirrored else signed(p[1]) for p in later]
    src = ['out:', 'SEC', 'RTS']                              # (the code begins behind it: ENTRY)
    if request:
        src += [f'LDA #{request[1]}', f'STA {request[0]}']
    if not player and not second:                           # slots for this one and the pieces that wait
        src += ['TXA', 'SEC', 'SBC LATER', 'BCC out', f'CMP #{4 * m}', 'BCC out'] if backward else \
            ['TXA', 'CLC', 'ADC LATER', 'BCS out', f'CMP #{256 - 4 * m}', 'BCS out']
    elif backward:
        src += [f'CPX #{4 * n}', 'BCC out']                 # C = 1 from here on
    else:
        src += [f'CPX #{256 - 4 * n}', 'BCS out']
    carry = int(backward)
    y_ok = (lambda b, d: (b + d) & 0xFF < 0xD1) if player else (lambda b, d: 0 <= b + d < 0xD1)
    if second:                                              # (the first part has looked)
        yw, xw = (([f'LDA {o}'] + ['ADC #{0}', 'CLC'] * (min(v) != 0 or i == 0), min(v)) for i, (o, v) in enumerate((('OY', ys), ('OX', xs))))
    else:
        yw, xw = window('OY', all_ys, y_ok), window('OX', all_xs, lambda b, d: 0 <= b + d < 256)
    if yw is None or xw is None:
        return None
    src += [s.format(yw[1] - carry & 0xFF, yw[1] & 0xFF) for s in yw[0]] + ['TAY']
    src += [s.format(xw[1] & 0xFF, xw[1] & 0xFF) for s in xw[0]]
    at = lambda k, field: f'STA ${0x700 + (-4 * k if backward else 4 * k) + field:04X},X'
    for name, vals, field in (('x', xs, 3), ('y', ys, 0)):
        if name == 'y':
            src.append('TYA')
        last = (yw if name == 'y' else xw)[1]
        for v in sorted(set(vals)):
            if v != last:
                src.append(f'ADC #{v - last}')
                last = v
            src += [at(k, field) for k in range(n) if vals[k] == v]
    # attributes: bit 0 of dy and dx turn the flips round
    flips = [(0x80 if p[0] & 1 else 0) ^ (0x40 if p[1] & 1 else 0) for p in pcs]
    if player:
        last = 0
        for i, f in enumerate(sorted(set(flips))):
            if i == 0:
                src.append('LDA ABASE')
            if f != last:
                src.append(f'EOR #{f ^ last}')
                last = f
            src += [at(k, 2) for k in range(n) if flips[k] == f]
        tiles = [p[2] for p in pcs]
    else:
        own = 0x40 if mirrored else 0
        if mode0:                                           # palette 2 or 3 by the tile's bit 7
            attrs = [((own ^ f) & 0xFC) | (3 if p[2] & 0x80 else 2) for f, p in zip(flips, pcs)]
            tiles = [p[2] | 0x80 for p in pcs]
        else:
            attrs = [(own | attr0) ^ f for f in flips]
            tiles = [p[2] for p in pcs]
        for v in sorted(set(attrs)):
            src.append(f'LDA #{v}')
            src += [at(k, 2) for k in range(n) if attrs[k] == v]
    for v in sorted(set(tiles)):
        src.append(f'LDA #{v}')
        src += [at(k, 1) for k in range(n) if tiles[k] == v]
    src.append('TXA')
    src += [f'SBC #{4 * n - 1}', 'CLC'] if backward else [f'ADC #{4 * n}']
    src.append('TAX')
    if later:                                               # (compile_all puts in the address)
        src += ['LDA #<SECOND', 'STA PTR', 'LDA #>SECOND', 'STA PTR+1', f'LDA #{4 * len(later)}']
    elif not player and not second:
        src.append('LDA #0')
    src.append('RTS')
    return '\n'.join(src)


def compile_all(rom_bank, tile_pixels, assemble):
    """-> bundles: [(key, [(code, address of the second part in it or None) of the 4 kinds, None: not compiled])],
    key = ('p', pose) or ('e', number in both sets). tile_pixels(1 KB bank, tile)"""
    b12, b13 = rom_bank(12), rom_bank(13)
    w = lambda b, a: b[a & 0x1FFF] | b[(a + 1) & 0x1FFF] << 8
    out = []

    def code(*a, **k):
        s = shape(*a, **k)
        return s and assemble(s, 0xA000, dict(ZP, SECOND=0x1234))[0]

    def enemy(pcs, pixels, m, b, *a):
        first, later = parts(pcs, pixels, b)
        c = code(first, m, b, False, *a, later=later)
        if not c or not later:
            return c and (c, None)
        return c + code(later, m, b, False, None, *a[1:], second=True), len(c)
    kinds = [(m, b) for b in (False, True) for m in (False, True)]                  # number: 2 * backward + mirrored
    for i in range(POSES):
        t, p = w(b13, PLAYER_TABLE + 4 * i), w(b13, PLAYER_TABLE + 4 * i + 2)
        pcs = pieces(b13, t, p, 1, 1)
        assert max(signed(x[0]) for x in pcs) <= 0          # (BEHIND)
        codes = [code(pcs, m, b, True) for m, b in kinds]
        out.append((('p', i + 1), [c and (c, None) for c in codes]))
    for i in range(sum(SETS)):
        t, p = w(b12, ENEMY_TABLE + 4 * i), w(b12, ENEMY_TABLE + 4 * i + 2)
        head, bank, attr = (b12[(t + k) & 0x1FFF] for k in range(3))
        pcs = pieces(b12, t, p, 1, 4)
        assert head & 0x80 or not attr & 0xC0
        req = (f'${0x010D + 2 * (head & 7):04X}', bank | 0x80)
        assert all(p[2] & 1 and (p[2] | (head & 0x80)) >> 6 == (head & 7) - 2 for p in pcs)          # all tiles are in the bank it asks for
        pixels = {p[2]: tile_pixels(bank & 0x7F, p[2] & 0x3E) + tile_pixels(bank & 0x7F, p[2] | 1) for p in pcs}
        out.append((('e', i), [enemy(pcs, pixels.get, m, b, req, bool(head & 0x80), attr) for m, b in kinds]))
    return out


def pack(bundles, first, last):
    """Put the bundles into banks: (banks: {number: bytes}, where: {key: [(bank, address) or None] * 4})"""
    banks, where = {}, {}
    length = lambda codes: sum(len(c[0]) for c in codes if c)
    for key, codes in sorted(bundles, key=lambda x: -length(x[1])):
        size = length(codes)
        n = next(n for n in range(first, last + 1) if len(banks.get(n, b'')) + size <= 0x1FFF)
        b = banks.setdefault(n, bytearray())
        where[key] = []
        for c in codes:
            where[key].append(c and (n, 0xA000 + len(b) + ENTRY))
            if c:
                code, second = bytearray(c[0]), c[1]
                if second:                                  # LDA #<, STA PTR, LDA #>, STA PTR+1, LDA #, RTS: the last 11 bytes of the first part
                    a = 0xA000 + len(b) + second + ENTRY
                    assert code[second - 11] == code[second - 7] == 0xA9 and code[second - 10] == 0x34 and code[second - 6] == 0x12
                    code[second - 10], code[second - 6] = a & 0xFF, a >> 8
                b += code
    return {n: bytes(b) + b'\xFF' * (0x1FFF - len(b)) + bytes([n]) for n, b in banks.items()}, where


# --- the builder --------------------------------------------------------------------------------------

MAP_A = """
    LDX #7                  ; bank A at $A000
    STX SEL_SHADOW
    SEI
    STX $8000
    STA $8001
    CLI
    NOP                     ; (BLOCKED)
"""

MAIN = """
    JMP BUILD
FAIL:
    SEC
    RTS
CALL:
    JMP (PTR)

BUILD:
    LDA $0500
    INC $0500
    AND #7
    TAX
    LDA #0
    STA R3U
    STA LATER
    STA LATERN
    STA BACK+1
    LDY ORDER,X
    BMI bu_back
    STA $0501
    STA $0502
    STA DIRP
    TYA
    PHA
    JSR PLAYERS
    PLA
    BNE bu_1
    JSR ENEMIES_FA
    JMP bu_end
bu_1:
    JSR ENEMIES_FD
    JMP bu_end
bu_back:
    LDA #$FC
    STA $0501
    LDA #1
    STA $0502
    LDA #$80
    STA DIRP
    CPY #$80
    BNE bu_3
    JSR ENEMIES_BA
    JMP bu_4
bu_3:
    JSR ENEMIES_BD
bu_4:
    JSR PLAYERS
bu_end:
    JSR SPARKS
    LDA $02C0
    CMP #6
    BNE bu_5
    LDA #7
{map}
    JSR $A003               ; the helicopter of stage 7
bu_5:
    LDA #FINB
{map}
    JMP $A000

ORDER:                      ; bit 7: backward, bit 0: enemies from the last one on
    .db $00, $01, $80, $81, $00, $01, $00, $81

PLAYERS:
    BIT P2_ON
    BMI pl_two
    JMP DRAW_P1
pl_two:
    LDX $0501
    STX P1_S
    JSR DRAW_P1
    LDX $0501
    STX P2_S
    LDA SAFE_T              ; he blinks while he can't be hurt
    AND #4
    BNE pl_none
    JSR DRAW_P2
    LDX $0501
pl_none:
    STX P2_E
    RTS

; the enemies' thin pieces: bank, address and place of each on the stack
EDGES:
    LDA LATERN
    BEQ ed_x
ed_l:
    PLA
{map}
    PLA
    STA PTR+1
    PLA
    STA PTR
    PLA
    STA OY
    PLA
    STA OX
    LDX $0501
    CPX #$FF
    BEQ ed_n
    JSR CALL
    STX $0501
ed_n:
    DEC LATERN
    BNE ed_l
    LDA BACK+1
    BEQ ed_x
    PHA                     ; (from FLUSH)
    LDA BACK
    PHA
    LDA #0
    STA BACK+1
    STA LATER
ed_x:
    RTS

; before the old loops draw an enemy: they don't leave slots for pieces that wait. Could there be too few? Then those pieces first.
FLUSH:
    LDA LATERN
    BEQ ed_x
    LDA $0501
    LDX $0502
    BNE fl_b
    CLC
    ADC LATER
    BCS fl_go
    CMP #{few}
    BCC ed_x
fl_go:
    PLA
    STA BACK
    PLA
    STA BACK+1
    JMP ed_l
fl_b:
    SEC
    SBC LATER
    BCC fl_go
    CMP #{most}
    BCC fl_go
    RTS

; the two sprites of a hit ($FE4F)
SPARKS:
    LDX $0501
    CPX #$FF
    BEQ sp_x
    LDA $050C
    BEQ sp_2
    LDA $0510
    CMP #$EF
    BCS sp_1
    INC R3U                 ; (their tiles are in R3's quarter)
sp_1:
    STA $0700,X
    LDA #$61
    STA $0701,X
    LDA #1
    STA $0702,X
    LDA $050F
    STA $0703,X
    JSR sp_next
    BCS sp_x
sp_2:
    LDA $050E
    BEQ sp_x
    LDA $0512
    STA $0700,X
    LDA #$5F
    STA $0701,X
    LDA #1
    STA $0702,X
    LDA $0511
    STA $0703,X
    LDY $0502
    BNE sp_3
    CPX #$FC                ; forward: not counted, unless it was the last slot
    BNE sp_x
sp_3:
    LDA $0512
    CMP #$EF
    BCS sp_next
    INC R3U
sp_next:                    ; -> next slot, C = 1: none left
    LDA $0502
    BNE sp_b
    TXA
    CLC
    ADC #4
    BCS sp_full
    TAX
    STX $0501
    RTS
sp_b:
    TXA
    BEQ sp_full
    SEC
    SBC #4
    TAX
    STX $0501
    CLC
    RTS
sp_full:
    LDX #$FF
    STX $0501
    SEC
sp_x:
    RTS

; an enemy's picture number -> A (Z: none), as $DA9F
FRAME:
    LDY $032C,X
    LDA $0333,X
    BPL fr_1
    CPY #$2F
    BCS fr_1
    INY
fr_1:
    LDA ANL,Y
    STA PTR
    LDA ANH,Y
    STA PTR+1
    LDY $032D,X
    LDA (PTR),Y
    RTS

; a player with pieces outside the screen
GENP:
    LDA #13
{map}
    JMP GENERAL

; stage 3: a player's pieces from line $A1 on are behind the background. From slot GPOSE to $0501.
BEHIND:
    LDA OY
    CMP #$A1
    BCC be_x
    LDX GPOSE
    LDA $0501
    CMP #$FF
    BNE be_1
    LDA #0
    LDY $0502
    BEQ be_1
    LDA #$FC
be_1:
    STA GATTR
be_2:
    CPX GATTR
    BEQ be_x
    LDA $0700,X
    CMP #$A1
    BCC be_3
    LDA $0702,X
    ORA #$20
    STA $0702,X
be_3:
    TXA
    LDY $0502
    BNE be_4
    CLC
    ADC #4
    TAX
    JMP be_2
be_4:
    SEC
    SBC #4
    TAX
    JMP be_2
be_x:
    RTS
"""

PLAYER = """
DRAW_{p}:
    LDA {state}
    BPL {p}_v
    AND #8                  ; blinking after he was hit
    BNE {p}_x
    BIT $04CC
    BMI {p}_v
    BIT {ae}
    BMI {p}_v
    LDA {d0}
    CMP #3
    BEQ {p}_v
    LDA $0500
    AND #3
    BNE {p}_v
{p}_x:
    RTS
{p}_v:
    LDX $0501
    CPX #$FF
    BEQ {p}_x
    LDY {pose}
    LDA PBANK,Y
    STA $0111
    CPY #{npose}
    BCS {p}_g
    SEC
    LDA {y}
    SBC $0200
    STA OY
    LDA {attr}
    BMI {p}_g
    ASL A
    ASL A
    BCS {p}_m
    ASL A
    LDA #0
    ROL A
    STA ABASE
    LDA {x}
    SEC
    SBC $0202
    STA OX
    TYA
    BPL {p}_c
{p}_m:
    ASL A
    LDA #$20
    ROL A
    STA ABASE
    LDA {x}
    SEC
    SBC $0202
    SEC
    SBC #8
    STA OX
    TYA
    ORA #$40
{p}_c:
    ORA DIRP
    TAY
    LDA PLO,Y
    STA PTR
    LDA PHI,Y
    STA PTR+1
    LDA PBK,Y
{map}
    LDX $0501
    STX GPOSE
    JSR CALL
    BCS {p}_g
    STX $0501
    LDA $02C0
    CMP #2
    BNE {p}_x
    JMP BEHIND
{p}_g:
    LDA {pose}
    STA GPOSE
    LDA {attr}
    STA GATTR
    LDA {x}
    STA GX
    LDA {y}
    STA GY
    JMP GENP
"""

# {d}: F or B (direction), {o}: A or D (enemies from the first or the last on)
ENEMIES = """
ENEMIES_{d}{o}:
    LDX #{start}
{d}{o}_l:
    STX SLOT
    LDA $0327,X
    BPL {d}{o}_n
    SEC
    LDA $032A,X
    SBC $0202
    STA OX
    LDA $032B,X
    SBC $0203
    BNE {d}{o}_far
    LDA $0329,X
    BNE {d}{o}_g
    SEC
    LDA $0328,X
    SBC $0200
    STA OY
    LDY $032C,X             ; FRAME
    LDA $0333,X
    STA FLAG
    BPL {d}{o}_1
    CPY #$2F
    BCS {d}{o}_1
    INY
{d}{o}_1:
    LDA ANL,Y
    STA PTR
    LDA ANH,Y
    STA PTR+1
    LDY $032D,X
    LDA (PTR),Y
    BEQ {d}{o}_n
    TAY
    LSR FLAG
    BCS {d}{o}_g            ; upside down
    LDA $0334,X
    BMI {d}{o}_2
    LSR FLAG
    BCS {d}{o}_m1
    LDA E1LO{k0},Y
    STA PTR
    LDA E1HI{k0},Y
    STA PTR+1
{d}{o}_b1:
    LDA E1BK,Y
{d}{o}_c:
{map}
    LDX $0501
{full}
    JSR CALL
    BCS {d}{o}_g
    STX $0501
    TAX
    BNE {d}{o}_two
{d}{o}_n:
    LDA SLOT
{step}
    JMP EDGES
{d}{o}_two:                 ; its thin pieces are for EDGES
    ADC LATER
    STA LATER
    INC LATERN
    LDA OX
    PHA
    LDA OY
    PHA
    LDA PTR
    PHA
    LDA PTR+1
    PHA
    LDA $BFFF
    PHA
    JMP {d}{o}_n
{d}{o}_far:                 ; up to 32 pixels outside: the old loops, else nothing
    BPL {d}{o}_r
    LDA OX
    CMP #$E0
    BCC {d}{o}_n
    BCS {d}{o}_g
{d}{o}_r:
    LDA OX
    CMP #$20
    BCS {d}{o}_n
{d}{o}_g:
    LDX SLOT
    JSR FRAME
    BEQ {d}{o}_n
    STA $F0
    JSR FLUSH
    LDA #12
{map}
    LDX SLOT
    JSR $A000
    JMP {d}{o}_n
{d}{o}_m1:
    LDA E1LO{k1},Y
    STA PTR
    LDA E1HI{k1},Y
    STA PTR+1
    LDA OX
    SEC
    SBC #8
    STA OX
    BCS {d}{o}_b1
    BCC {d}{o}_g
{d}{o}_2:
    CPY #{n2}
    BCS {d}{o}_g
    LSR FLAG
    BCS {d}{o}_m2
    LDA E2LO{k0},Y
    STA PTR
    LDA E2HI{k0},Y
    STA PTR+1
{d}{o}_b2:
    LDA E2BK,Y
    JMP {d}{o}_c
{d}{o}_m2:
    LDA E2LO{k1},Y
    STA PTR
    LDA E2HI{k1},Y
    STA PTR+1
    LDA OX
    SEC
    SBC #8
    STA OX
    BCS {d}{o}_b2
    BCC {d}{o}_g
"""

# what is left when all pictures are in the sprite page; in co-op the hack's own work, names as in make_baddudes_twiceasbad.py
FINISH = """
    BIT COOP
    BPL fi_1
    JSR POST
    LDX $0501
    JSR HUD
    JMP HIDE
fi_1:
    LDX $0501
HIDE:                       ; the slots from X on
    CPX #$FF
    BEQ hi_x
    TXA
    LSR A
    LSR A
    TAY
    LDA $0502
    BNE hi_b
    LDA HIDEF_L,Y
    STA PTR
    LDA HIDEF_H,Y
    STA PTR+1
    LDA #$F0
    JMP (PTR)
hi_b:
    LDA HIDEB_L,Y
    STA PTR
    LDA HIDEB_H,Y
    STA PTR+1
    LDA #$F0
    JMP (PTR)
hi_x:
    RTS

POST:                       ; the players' CHR banks: P1CHR (into R2), P2CHR into P2REG
    LDA REQ_R3
    BPL po_nr3
    STA R3_BASE             ; the game's own R3 (items) request
po_nr3:
    LDA #0
    STA P2CHR
    STA P1CHR
    LDA PLAYERS_            ; $023F bit 0: P1 picked Striker; then P1 wears the black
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
    LDA P1_S
    CMP P2_S
    BEQ po_nop1
    LDY PLR_FRAME           ; P2's draw replaced P1's R2 request: put it back
    LDA PBANK,Y
    STA REQ_R2
    BIT STRK
    BPL po_nop1
    STA P1CHR               ; P1 is Striker: bank | $80
po_nop1:
    LDA P2_S
    CMP P2_E
    BEQ po_j                ; Striker drew nothing
    LDY P2BUF+$17
    LDA PBANK,Y
    EOR STRK                ; Striker's bank | $80, Blade's (P1 is Striker) as it is
    STA P2CHR
    LDA P1_S
    CMP P2_S
    BEQ po_r2               ; Blade drew nothing: R2 is free
    LDX #5                  ; a register no other sprite uses this frame: R5, R4 (no enemy
    LDY #$C0                ; asked for them), R3 (no items tile among the sprites)
    LDA REQ_R5
    BPL po_use
    DEX
    LDY #$80
    LDA REQ_R4
    BPL po_use
    LDA REQ_R3
    BMI po_none
    LDA PLR_FRAME
    CMP #{odd}
    BCS po_scan
    LDA P2BUF+$17
    CMP #{odd}
    BCS po_scan
    LDA R3U
    BNE po_none
    BEQ po_r3
po_scan:
    JSR r3_scan
    BCS po_none
po_r3:
    LDX #3
    LDY #$40
po_use:
    STX P2REG
    STY OFFS
    JSR po_range            ; his tiles move to that register's quarter of $1000-$1FFF
    LDA P2BUF+$17
    CMP #{odd}
    BCS po_slow
    LDA MOVE_L,Y
    STA PTR
    LDA MOVE_H,Y
    STA PTR+1
    CLC
    JMP (PTR)
po_none:                    ; all busy: Blade on even frames, Striker (in R2) on odd ones
    LDA FRAME_
    LSR A
    BCC po_hide2
    LDA P1_S
    LDY P2_S
    JSR range
    JSR hide
po_r2:
    LDA #2
    STA P2REG
    BNE po_r3fix
po_hide2:
    JSR po_range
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

po_slow:                    ; a pose with tiles that aren't in his bank: only move the others
    LDA $0701,X
    AND #$C1
    CMP #$01
    BNE ps_1
    LDA $0701,X
    CLC
    ADC OFFS
    STA $0701,X
ps_1:
    INX
    INX
    INX
    INX
    DEY
    BNE po_slow
    JMP po_r3fix

po_range:
    LDA P2_S
    LDY P2_E
range:                      ; slots from A to Y (without Y; $FF: full) in the build's direction -> X = lowest, Y = how many
    LDX $0502
    BNE ra_b
    CPY #$FF
    BNE ra_1
    LDY #0
ra_1:
    TAX
    STY OFFS+3
    LDA OFFS+3
    STX OFFS+3
    SEC
    SBC OFFS+3
    JMP ra_2
ra_b:
    CPY #$FF
    BNE ra_3
    LDY #$FC
ra_3:
    STY OFFS+3
    SEC
    SBC OFFS+3
    PHA
    TYA
    CLC
    ADC #4
    TAX
    PLA
ra_2:
    LSR A
    LSR A
    TAY
    RTS
hide:                       ; Y slots from X up
    TYA
    BEQ hd_x
    LDA #$F8
hd_l:
    STA $0700,X
    INX
    INX
    INX
    INX
    DEY
    BNE hd_l
hd_x:
    RTS
r3_scan:                    ; C = an R3 tile ($41-$7F odd) on screen among the sprites (the rest hidden first)
    LDX $0501
    JSR HIDE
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

; P2's HUD label and health bars in red: a sprite (palette 1, colour 2 = red $16; colour 0
; elsewhere, so the BG glyph's grey edge shows) over each of those row-2 HUD cells, in a free OAM slot (from X on). The glyphs are
; copies of the HUD font in blank tiles of the HUD's BG bank $36, which the HUD IRQ ($D269) maps into R1 above them: 8x16 sprites
; with an even tile number come from $0000-$0FFF. No free slot: the white BG glyph shows. Not while Blade's details are on row 2 (ROLE).
; -> X = next free slot
HUD:
    BIT ROLE
    BMI hs_ret
    LDA P2_ON
    BEQ hs_ret
    CPX #$FF
    BEQ hs_ret
    LDA $0502
    BNE hs_back
"""

HUD_BAR = """
    LDA HUD_ROWS+{cell}
    CMP #$A5
    BEQ {n}_1
    CMP #$A6
    BNE {n}_x
    LDA #$D4
    BNE {n}_2
{n}_1:
    LDA #$D2
"""
HUD_LABEL = """
    LDY HUD_ROWS+{cell}
    LDA GLYPH,Y
    BEQ {n}_x
"""
HUD_CELL = """
{n}_2:
    STA $0701,X
    LDA #$D7                ; row 27 (Y 216)
    STA $0700,X
    LDA #1                  ; palette 1, in front
    STA $0702,X
    LDA #{x}
    STA $0703,X
{step}
{n}_x:
"""
CELLS = [(0x29, 72), (0x2A, 80), (0x2C, 96), (0x2D, 104), (0x2E, 112), (0x2F, 120), (0x30, 128)]      # HUD_ROWS offset, X
GLYPHS = {0x9A: 0xE2, 0x8D: 0xE4, 0x81: 0xF2, 0x82: 0xF4}


def hud():
    src = []
    for d in 'fb':
        step = '    TXA\n    CLC\n    ADC #4\n    TAX\n    BEQ hs_full{0}' if d == 'f' else \
            '    TXA\n    BEQ hs_full{0}\n    SEC\n    SBC #4\n    TAX'
        if d == 'b':
            src.append('hs_back:')
        for i in range(6, -1, -1):
            n = f'h{d}{i}'
            src.append((HUD_LABEL if i < 2 else HUD_BAR).format(cell=CELLS[i][0], n=n))
            src.append(HUD_CELL.format(n=n, x=CELLS[i][1], step=step.format(d + ('' if i > 2 else '2'))))
            if i == 3:
                src.append(f'    JMP hs_{d}m\nhs_full{d}:\n    LDX #$FF\n    RTS\nhs_{d}m:')
        src.append(f'    RTS\nhs_full{d}2:\n    LDX #$FF\n    RTS')
        if d == 'f':
            src.append('hs_ret:\n    RTS')
    return '\n'.join(src) + '\n'


def fill(s, **k):
    return re.sub(r'\{(\w+)\}', lambda m: str(k[m.group(1)]), s)


def build_src(general_src, most):
    """BUILD's source (bank SPRB); most: pieces of the largest enemy"""
    src = [fill(MAIN, map=MAP_A, few=256 - 4 * most, most=4 * most)]
    p2 = lambda a: f'P2BUF+{a - 0x02A2}'
    src.append(fill(PLAYER, p='P1', map=MAP_A, npose=POSES + 1, state='$02BD', ae='$02AE', d0='$0D', pose='$02B9', attr='$02B8',
                    x='$02A6', y='$02A4'))
    src.append(fill(PLAYER, p='P2', map=MAP_A, npose=POSES + 1, state=p2(0x2BD), ae=p2(0x2AE), d0='P2ZP', pose=p2(0x2B9),
                    attr=p2(0x2B8), x=p2(0x2A6), y=p2(0x2A4)))
    for d in 'FB':
        for o in 'AD':
            step = f'    CLC\n    ADC #21\n    TAX\n    CMP #$BD\n    BCS {d}{o}_e\n    JMP {d}{o}_l\n{d}{o}_e:' if o == 'A' else \
                f'    SEC\n    SBC #21\n    TAX\n    BCC {d}{o}_e\n    JMP {d}{o}_l\n{d}{o}_e:'
            src.append(fill(ENEMIES, d=d, o=o, start=0 if o == 'A' else 0xA8, k0=0 if d == 'F' else 2, k1=1 if d == 'F' else 3,
                            n2=SETS[1] + 1, map=MAP_A, step=step,
                            full='' if d == 'F' else f'    CPX #$FF\n    BEQ {d}{o}_g'))
    g = general_src
    for a, b in (('LDY $02B9', 'LDY GPOSE'), ('$02B8', 'GATTR'), ('$02A6', 'GX'), ('$02A4', 'GY'), ('$9A22,Y', '$BA22,Y'),
                 ('$9A24,Y', '$BA24,Y'), ('LDA $9A23,Y', 'LDA $BA23,Y\n    CLC\n    ADC #$20'),
                 ('LDA $9A25,Y', 'LDA $BA25,Y\n    CLC\n    ADC #$20')):
        assert a in g, a
        g = g.replace(a, b)
    return '\n'.join(src + ['GENERAL:', g])


def finish_src():
    """FINISH's source (bank FINB)"""
    src = [fill(FINISH, odd=ODD_POSE).replace('PLAYERS_', 'PLAYERS1').replace('FRAME_', 'FRAMECNT'), hud()]
    # his tiles, moved: entered so that Y pieces are left
    for k in range(17, -1, -1):
        src.append(f'mv_{k + 1}:\n    LDA ${0x701 + 4 * k:04X},X\n    ADC OFFS\n    STA ${0x701 + 4 * k:04X},X')
    src.append('mv_0:\n    JMP po_r3fix')
    src.append('hf_0:' + ''.join(f'\n    STA ${0x700 + 4 * k:04X}' for k in range(64)) + '\n    RTS')
    src.append('hb_0:' + ''.join(f'\n    STA ${0x700 + 4 * k:04X}' for k in range(63, -1, -1)) + '\n    RTS')
    return '\n'.join(src)


def put_tables(pages, syms, end):
    """gives the tables addresses from `end` down; -> the lowest one"""
    pos = end
    for name, data in sorted(pages.items(), key=lambda x: len(x[1])):
        pos -= len(data)
        syms[name] = pos
    return pos


def make_bank(number, org, code, pages, syms, room_end):
    if org + len(code) > room_end:
        raise SystemExit(f'bank {number}: {len(code)} bytes, room for {room_end - org}')
    bank = bytearray(b'\xFF' * 0x1FFF + bytes([number]))
    bank[:len(code)] = code
    for name, data in pages.items():
        bank[syms[name] - org:syms[name] - org + len(data)] = data
    return bytes(bank)


def build(rom_bank, tile_pixels, assemble, ram, general_src, zp_general, last_bank):
    """-> ({bank: 8 KB}, symbols, sizes)"""
    banks, where = pack(compile_all(rom_bank, tile_pixels, assemble), SHAPES, last_bank)
    b12, b13, b15 = rom_bank(12), rom_bank(13), rom_bank(15)
    zp = dict(zp_general)
    assert zp['ABASE'] == ZP['ABASE']
    syms = dict(zp, **ZP)
    syms.update({k: ram[k] for k in ('COOP', 'P2_ON', 'ROLE', 'P1_S', 'P2_S', 'P2_E', 'P2BUF', 'P2ZP', 'SAFE_T', 'P1CHR', 'P2CHR', 'P2REG', 'OFFS',
                                     'STRK', 'R3_BASE', 'R3_BORROW', 'REQ_R2', 'REQ_R3', 'REQ_R4', 'REQ_R5', 'HUD_ROWS', 'SEL_SHADOW',
                                     'PLR_FRAME')}, PLAYERS1=ram['PLAYERS'], FRAMECNT=ram['FRAME'])
    # tables: from the end of the bank down
    fail = 0x8003
    pages = {}
    w = lambda b, a: b[a & 0x1FFF] | b[(a + 1) & 0x1FFF] << 8

    def shapes(name, keys, size):
        """for the 4 kinds: low, high; and the bank"""
        for k in range(4):
            t = [(where[key][k] or (0, fail)) if key in where else (0, fail) for key in keys]
            pages[f'{name}LO{k}'] = bytes(x[1] & 0xFF for x in t)
            pages[f'{name}HI{k}'] = bytes(x[1] >> 8 for x in t)
        pages[f'{name}BK'] = bytes(next((x[0] for x in where.get(key, []) if x), SHAPES) for key in keys)
        assert all(len(pages[f'{name}LO{k}']) == size for k in range(4))
    # set 1 goes on into set 2
    shapes('E1', [('e', i - 1) for i in range(256)], 256)
    shapes('E2', [('e', SETS[0] + i - 1) if i else None for i in range(SETS[1] + 1)], SETS[1] + 1)
    keys = [('p', i & 0x3F) for i in range(256)]            # + $40 mirrored, + $80 backward
    t = [(where[k][i >> 6] or (0, fail)) if k in where else (0, fail) for i, k in enumerate(keys)]
    pages['PLO'], pages['PHI'] = bytes(x[1] & 0xFF for x in t), bytes(x[1] >> 8 for x in t)
    pages['PBK'] = bytes(x[0] or SHAPES for x in t)
    # a pose's CHR bank | $80, for any number (the game only counts to 63)
    pages['PBANK'] = bytes(b13[w(b13, PLAYER_TABLE + (4 * (i - 1) & 0xFF)) & 0x1FFF] | 0x80 for i in range(256))
    lists = [w(b15, 0xF0CB + 2 * ((i - 1) & 0xFF)) for i in range(256)]
    pages['ANL'], pages['ANH'] = bytes(x & 0xFF for x in lists), bytes(x >> 8 for x in lists)
    glyph = bytes(GLYPHS.get(i, 0) for i in range(256))
    top = put_tables(pages, syms, 0x9FFF)
    most = max(len(pieces(b12, w(b12, ENEMY_TABLE + 4 * i), w(b12, ENEMY_TABLE + 4 * i + 2), 1, 4)) for i in range(sum(SETS)))
    code, syms1 = assemble(build_src(general_src, most), 0x8000, dict(syms, FINB=FINB), far=True)
    assert syms1['FAIL'] == fail
    banks[SPRB] = make_bank(SPRB, 0x8000, code, pages, syms1, top)
    sizes = {'sprite builder': (len(code), top - 0x8000)}

    pages2 = dict(PBANK=pages['PBANK'], GLYPH=glyph)
    names = ('HIDEF_L', 'HIDEF_H', 'HIDEB_L', 'HIDEB_H')
    pages2.update({k: bytearray(64) for k in names}, MOVE_L=bytearray(19), MOVE_H=bytearray(19))
    top = put_tables(pages2, syms, 0xBFFF)
    code, syms2 = assemble(finish_src(), 0xA000, syms, far=True)
    for k in range(64):
        for name, a in (('HIDEF', syms2['hf_0'] + 3 * k), ('HIDEB', syms2['hb_0'] + 3 * (63 - k))):
            pages2[name + '_L'][k], pages2[name + '_H'][k] = a & 0xFF, a >> 8
    for n in range(19):
        pages2['MOVE_L'][n], pages2['MOVE_H'][n] = syms2[f'mv_{n}'] & 0xFF, syms2[f'mv_{n}'] >> 8
    banks[FINB] = make_bank(FINB, 0xA000, code, pages2, syms2, top)
    sizes['sprite finish'] = (len(code), top - 0xA000)
    sizes['pictures: banks'] = (len(banks) - 2, last_bank - SHAPES + 1)
    return banks, syms1, sizes
