"""Bad Dudes: who hits whom (bank 8 $8003 -> $90E1), rewritten (used by speedup.py): the same hits, in a third of the time.

Runs once per player and frame (co-op: a second time with the records exchanged). Pass 1: the player's blow ($02AF, bit 7: there is one)
against what can be hit of the enemies ($0331,X); pass 2: the enemies' blows ($0332,X) against the player ($02AE). The game looked at one enemy
at a time through eight small routines, worked out all four edges of its box and only then compared them.
- A box: four signed offsets (y1, y2, x1, x2), added to the place on the screen and held in 0-255; mirrored ($0333,X bit 1, the player's
  $02A3 bit 7) x1 = -x2 and x2 = -x1. Here TY1 ... TM2 have these offsets for every box, 0-$7F what can be hit ($9633, 4 bytes each), $80-$FF
  blows ($94C1, 5 bytes each: the fifth is the damage, TDM). The numbers begin at 1, but $0331 = $80 (box 0) occurs: explosions ($26) and
  $2F of stage 7. The game takes the four bytes at $972F for it, $FF in the original: a single pixel, which gives a spark and a sound when
  it is hit, nothing else. Version 1.1 of the hack had code there, a box that is hardly ever hit: kept (BOX0). Nothing else behind the
  tables is ever used, it counts as $FF here.
- Up and down is looked at first; most enemies are out of reach there.
- An enemy counts up to 15 pixels outside the screen, his x is 0 or $FF then.
- After pass 1 or 2 has hit: as the game (HIT1, HIT2). Kick $42 turns into $43 when it hits, and pass 1 begins again. $02A3 bit 6 (the player
  has been hit) set before pass 2: only the first enemy is looked at.
- $0418 (damage), $0419-$041C (the player's box), $041D-$0420 (the enemy's), $03E3 (the enemy's number, no longer used here): scratch.
"""

CODE_ORG, CODE_END = 0x90E1, 0x94C1                         # up to the table of the blows
TABLES = ('TY1', 'TY2', 'TX1', 'TX2', 'TM1', 'TM2')         # a page each; the last byte is the bank's number (box $7F: there is none)
TABLE_ORG, TDM = 0x9A00, 0x9978
HURT, BLOW, GAME_END = 0x9633, 0x94C1, 0x9697               # the game has nothing in this bank from GAME_END on
BOX0 = (0xCA, 0xCA, 0xCA, 0xAC)

ADD = """
    BMI {n}n
    CLC
    ADC {base}
    BCC {n}o
    LDA #$FF
    BNE {n}o
{n}n:
    CLC
    ADC {base}
    BCS {n}o
    LDA #0
{n}o:
"""

HEAD = """
    LDX #2                  ; the sparks' time is over?
sp_1:
    LDA $050B,X
    CMP #$19
    BCS sp_2
    ASL A
    TAY
    LDA $03E6,Y
    BNE sp_2
    STA $050C,X
sp_2:
    DEX
    DEX
    BPL sp_1
PASS1:
    LDA $02A3
    AND #$0E
    BNE p1_x
    LDY $02AF
    BMI p1_go
p1_x:
    JMP PASS2
p1_go:
    JSR BOX
    LDA TDM-128,Y
    STA $0418
    LDA $0108
    AND #8
    BEQ p1_1
    ASL $0418
p1_1:
    CPY #$C3                ; this kick reaches the edge of the screen
    BNE p1_s
    LDA $041C
    CMP $041B
    BCC p1_2
    LDA $02A3
    BPL p1_s
    LDA $041B
    CMP $041C
    BCC p1_s
p1_2:
    LDA $02A3
    BMI p1_3
    LDA #$FF
    STA $041C
    BNE p1_s
p1_3:
    LDA #0
    STA $041B
p1_s:
"""

SLOT1 = """
    LDA $0327+{o}
    BPL a{o}
    LDA $0331+{o}
    BPL a{o}
    LDX #{o}
    JSR TEST1
a{o}:
"""
MIDDLE = """
PASS2:
    LDA $02AE
    BMI p2_go
    RTS
p2_go:
    AND #$7F
    TAY
    JSR BOX
    BIT $02A3
    BVC p2_all
    LDA $0327
    BPL p2_x
    LDY $0332
    BPL p2_x
    LDX #0
    JMP TEST
p2_all:
"""
SLOT2 = """
    LDA $0327+{o}
    BPL b{o}
    LDY $0332+{o}
    BPL b{o}
    LDX #{o}
    JSR TEST
b{o}:
"""
TAIL = """
p2_x:
    RTS

; the player's box Y -> $0419-$041C
BOX:
    SEC
    LDA $02A6
    SBC $0202
    STA $0503
    LDA TY1,Y
{y1}
    STA $0419
    LDA TY2,Y
{y2}
    STA $041A
    LDA $02A3
    BMI bo_m
    LDA TX1,Y
    JSR ADDX
    STA $041B
    LDA TX2,Y
    JMP bo_1
bo_m:
    LDA TM1,Y
    JSR ADDX
    STA $041B
    LDA TM2,Y
bo_1:
    JSR ADDX
    STA $041C
    RTS
ADDX:
{x}
    RTS

TEST1:
    AND #$7F
    TAY
TEST:                       ; box Y of the enemy X against the player's: no: RTS, yes: HIT1 (Y < $80) or HIT2
    SEC
    LDA $032A,X
    SBC $0202
    STA $0503
    LDA $032B,X
    SBC $0203
    BNE te_far
te_1:
    LDA TY2,Y
{t2}
    CMP $0419
    BCC te_no
    STA $041E
    LDA TY1,Y
{t1}
    STA $041D
    LDA $041A
    CMP $041D
    BCC te_no
    LDA $0333,X
    AND #2
    BNE te_m
    LDA TX1,Y
    JSR ADDX
    STA $041F
    LDA $041C
    CMP $041F
    BCC te_no
    LDA TX2,Y
    JMP te_2
te_m:
    LDA TM1,Y
    JSR ADDX
    STA $041F
    LDA $041C
    CMP $041F
    BCC te_no
    LDA TM2,Y
te_2:
    JSR ADDX
    STA $0420
    CMP $041B
    BCC te_no
    TYA
    BMI HIT2
    BPL HIT1
te_far:
    BMI te_l
    LDA $0503
    CMP #$10
    BCS te_no
    LDA #$FF
    BNE te_3
te_l:
    LDA $0503
    CMP #$F0
    BCC te_no
    LDA #0
te_3:
    STA $0503
    JMP te_1
te_no:
    RTS

HIT1:                       ; the player has hit the enemy X; RTS: go on with the next one
    LDA $02A3
    LSR A
    LDA $0326,X
    BPL h1_1
    BCC te_no
    AND #7
    ASL A
    ORA #$10
    ORA $02A3
    STA $02A3
    LDA $0326,X
    AND #$BF
    STA $0326,X
    PLA
    PLA
    JMP PASS2
h1_1:
    BCS te_no
    LDA $02AF
    AND #$7F
    CMP #$42
    BNE h1_2
    LDA $02AC
    ORA #$80
    STA $02AC
    LDA #$C3
    STA $02AF
    PLA
    PLA
    JMP PASS1
h1_2:
    LDA $0333,X
    ORA #$10
    STA $0333,X
    LDA $0418
    STA $0330,X
    LDA $02AF               ; a spark in the middle of the player's box
    CMP #$C3
    BEQ h2_2
    LDX #0
    JSR MID
    STA $0510
    LDX #2
    JSR MID
    STA $050F
    LDA #3
    JSR $C045               ; its sound
    LDA #$80
    STA $050C
    LDA $050B
SPARK:                      ; for $20 pictures
    LDX #0
    STX $03E4
    LDX #$20
    STX $03E5
    JMP $C006

HIT2:                       ; the enemy X has hit the player: the pass is over
    LDA TDM-128,Y
    STA $0418
    STA $02AD
    LDA $02A3
    ORA #$40
    TAY
    LDA $02A3
    STY $02A3
    AND #$40
    BNE h2_1                ; (called from the first enemy only)
    PLA
    PLA
h2_1:
    LDA $0333,X
    ORA #$20
    STA $0333,X
    LDA $02A6               ; $02AC bits 1 and 2: from which side
    CMP $032A,X
    BEQ h2_3
    LDA #2
    BCS h2_4
    LDA #4
    BCC h2_4
h2_3:
    LDA #0
h2_4:
    STA $0418
    LDA $02AC
    AND #$F9
    ORA $0418
    STA $02AC
    LDA $0327,X
    AND #$7F
    CMP #$22
    BEQ h2_2
    CMP #$25
    BEQ h2_2
    LDX #4                  ; a spark in the middle of the enemy's box
    JSR MID
    STA $0512
    LDX #6
    JSR MID
    STA $0511
    LDA #$80
    STA $050E
    LDA $050D
    JMP SPARK
h2_2:
    RTS

MID:
    LDA $041A,X
    SEC
    SBC $0419,X
    LSR A
    SEC
    SBC #8
    CLC
    ADC $0419,X
    RTS
"""


def source():
    add = lambda n, base: ADD.format(n=n, base=base)
    tail = TAIL
    for k, v in (('y1', add('q', '$02A4')), ('y2', add('r', '$02A4')), ('x', add('s', '$0503')), ('t2', add('t', '$0328,X')),
                 ('t1', add('u', '$0328,X'))):
        tail = tail.replace('{' + k + '}', v)
    slots = [21 * i for i in range(9)]
    return '\n'.join([HEAD] + [SLOT1.format(o=o) for o in slots] + [MIDDLE] + [SLOT2.format(o=o) for o in slots] + [tail])


def tables(bank):
    """bank: 8 KB as the game (with the hack in it) has them"""
    at = lambda a: bank[a & 0x1FFF] if a < GAME_END else 0xFF
    t = {k: bytearray(256) for k in TABLES}
    damage = bytearray(128)
    for i in range(256):
        n = ((i & 0x7F) - 1) & 0xFF
        a = BLOW + 5 * n if i & 0x80 else (HURT & 0xFF00) + (HURT & 0xFF) + (4 * n & 0xFF)
        b = [at(a + k) for k in range(4)] if i else list(BOX0)
        for k, v in zip(TABLES, b + [-b[3] & 0xFF, -b[2] & 0xFF]):
            t[k][i] = v
        if i & 0x80:
            damage[i & 0x7F] = at(a + 4)
    return t, damage


def build(bank, patch, assemble):
    """patch(bank, addr, old, new)"""
    t, damage = tables(bank)
    syms = {k: TABLE_ORG + 256 * i for i, k in enumerate(TABLES)}
    code, _ = assemble(source(), CODE_ORG, dict(syms, TDM=TDM), far=True)
    if len(code) > CODE_END - CODE_ORG:
        raise SystemExit(f'collisions: {len(code)} bytes, room for {CODE_END - CODE_ORG}')
    at = lambda a, n: bytes(bank[a & 0x1FFF:(a & 0x1FFF) + n])
    room = CODE_END - CODE_ORG
    assert at(CODE_ORG, 7) == bytes.fromhex('AD 0B 05 20 0C C0 C9')
    patch(8, CODE_ORG, at(CODE_ORG, room), code + b'\xFF' * (room - len(code)))
    data = b''.join(bytes(t[k]) for k in TABLES)[:-1]
    patch(8, TABLE_ORG, b'\xFF' * len(data), data)
    patch(8, TDM, b'\xFF' * 128, bytes(damage))
    return {'collisions': (len(code), room)}
