"""Speed-ups of Bad Dudes (USA) game code, applied by make_baddudes_twiceasbad.py: the same game in half the CPU time.

WHAT COST THE TIME. Of 216,000 frames of recorded play (co-op, stages 1-7, version 1.1 of the hack) 4.8 % were lost: the game's work wasn't done
when the next picture began, and the last one was shown twice. In the frames that took more than 27,000 cycles (a picture has 29,781), before
and after; a line includes what it calls:

  drawing the sprites     8400 -> 3900   sprites.py   every piece of a picture on its own -> each picture is code that writes all of it
  floor look-ups          4500 ->  800   floor.py     750 cycles for each place asked about -> tables, 70 cycles
  the 9 enemies           3200 -> 2300   helpers.py   empty slots and bank switches (the enemies' own code is as it was)
  who hits whom           2600 ->  950   collide.py   four edges worked out for each pair of boxes -> up and down first, tables
  second player's look    1300 ->  400   sprites.py   the hack's search for a CHR register, his red health bar
  bank switches           1100 ->  450               45 -> 19 of them; they are in the lines above, too
  all of a heavy frame   32500 -> 18400

  New screens (players change floors in stages 4, 6 and 7): four pictures for each two rows -> one, picture.py.
  Score, multiplications, timers: helpers.py.
Lost now: 0.10 %, nearly all of it stages being loaded, fades and texts. By stage, 1-7: 4.2 3.4 6.2 5.8 3.3 7.3 3.0 % -> 0.06 0.06 0.27 0.09 0.05
0.02 0.13 %.

WHAT HAS TO STAY. The same RAM (but for scratch), the same requests and writes to the chips, the same sprites. What is different on purpose:
the slots of the sprites (PLAYERS FIRST in the build script, THIN PIECES LAST in sprites.py). A bank switch must not keep the HUD's interrupt
waiting (BLOCKED in sprites.py). The last byte of each program bank is its number: the NMI reads it to put the bank back.

MEMORY. The program grows from 128 to 512 KiB: a fighter's picture as code takes 25 bytes a piece, in both directions and mirrored. Banks 0-13
keep their numbers, the two fixed ones are 62 and 63 now, 14 has floor.py's code, 15 and up sprites.py's.

PATCHES ($C000 and up: fixed banks).
  bank 12  $A105-$A208, $BF51-$BFEC: the enemies' drawing loop, now only for pictures that aren't whole on the screen (below)
  bank 8   $90E1-$94C0 the collision pass; $9978-$9FFE (free) its tables: collide.py
  bank 13  $86CA  20 2C 98 (JSR: one step of the player) -> JSR WALK (STUBS_SRC)
  $F766-$F7E7 the floor look-up -> STUBS_SRC
  $C8A9  JSR to the sprite build $FCE8 -> JSR SPRITES (STUBS_SRC)
  $FCE8-$FECE the old sprite build -> code of picture.py and helpers.py
  $CDD5-$CDED, $CEBF-$CFE8 new tiles for the level: picture.py
  $EEA6-$EEFB, $EF6C-$EFA6 the enemies' loop; $F596 multiply, $D433 digits, $F49C timers (JMPs): helpers.py

ENEMY DRAW (bank 12 $A000 -> $A003 per enemy; for pictures at the edge of the screen, or if the slots run out). The setup ($A003-
$A104: on-screen test, frame tables, CHR bank request, flip bits $0507, palette/mode $0508, base
Y $0505 and X $0503/$0504) is the game's. The per-sprite loop took ~245 cycles per
sprite: it re-tested both flip bits, negated the offsets as 16-bit values and pushed flags
for every sprite. Here the setup turns each axis into a window once per enemy: a sprite piece
with offset byte b is drawn iff (b & $FE) ^ c - LO < WID (c = $80, or $7F when flipped: this
is b's offset biased by 128, negated when flipped), and its screen position is then that
difference + ADD. That is exactly the original test "0 <= base + offset < limit" (Y limit $D1,
X 256) for the offsets in the game's tables (-80..72; the one offset where they would differ,
$80/$81, doesn't occur). ~140 cycles per sprite.
Zero page used: $E0-$E4, $F6, $F7, $F9-$FF (written only inside the sprite build; nothing
reads them after it before writing them, and the NMI/IRQ never touch them).
PLAYER DRAW: the same for the players, PLAYER_SRC; it is part of sprites.py's bank.

TESTS. `python tools/common/nesim.py bad-dudes <mode>`, a simulator of the console; the game's facts for it are in tools/bad-dudes/nesim.txt.
`lock` (all recorded frames, version 1.1 and this one side by side), `fuzz` (the same with random enemies, players and moments; also CROWD=1),
`call` (one routine with random values) and `play` (whole games, power-on to the ending, by a bot) must say 0 differences, `lock` also that no
frame got slower; `nest` (interrupts at random instructions; also IRQ=1) no other trouble than for 1.1; `bench` counts the lost frames.
Known difference: on the roof of stage 7 1.1 could take scratch for a floor (floor.py); `lock` ends such a recording there and says so.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools', 'common'))
from asm6502 import assemble  # noqa: E402
import collide  # noqa: E402
import floor  # noqa: E402
import helpers  # noqa: E402
import picture  # noqa: E402
import sprites  # noqa: E402

ZP = {
    'YMASK': 0xE0, 'YLO': 0xE1, 'YWID': 0xE2, 'YADD': 0xE3,
    'XMASK': 0xE4, 'XLO': 0xF6, 'XWID': 0xF7, 'XADD': 0xF9,
    'ABASE': 0xFA, 'MODE': 0xFB, 'XEND': 0xFC, 'XSTEP': 0xFD, 'SLOT': 0xFE, 'ATMP': 0xFF,
    'YB': 0xF4, 'XB': 0xF5, 'TIDX': 0xC3, 'PIDX': 0xC4, 'TILES': 0xF0, 'POS': 0xF2,
}

# --- enemy draw, bank 12 ---------------------------------------------------------------------
# State at $A105 (both paths of $A0E6 arrive with Y = 0): X = enemy slot, $0505 base Y, $0503/
# $0504 base X (16-bit, already -8 when flipped), $0507 attr (bit 7 V flip, bit 6 H flip,
# palette ORed in mode 1), $0508 = 1: tile bytes as they are, 0: tile | $80 and palette 2/3 by
# the tile's bit 7. $C3 = 4 (tile list index). ($F2),1.. = (dy, dx) pairs ending in $FF.
ENEMY_ORG, ENEMY_END = 0xA105, 0xA209
ENEMY_SRC = """
    JMP ESETUP
DIRSET:
    LDX XSTEP           ; OAM index
    LDA $0502           ; direction: 0 forward (+4, full after $FC), 1 backward
    BNE bw
    LDA #$FC
    LDY #4
    BNE fw
bw: LDA #0
    LDY #$FC
fw: STA XEND
    STY XSTEP
    LDY #1
    JMP LOOP
full:
    LDX #$FF
done:
    STX $0501
NONE:
    LDX SLOT
    RTS
LOOP:
    LDA (POS),Y
    CMP #$FF
    BEQ done
    STA YB
    AND #$FE
    EOR YMASK
    SEC
    SBC YLO
    CMP YWID
    BCS skipy
    ADC YADD
    STA $0700,X
    INY
    LDA (POS),Y
    STA XB
    AND #$FE
    EOR XMASK
    SEC
    SBC XLO
    CMP XWID
    BCS skipx
    ADC XADD
    STA $0703,X
    INY
    STY PIDX
    LDA YB
    LSR A
    LDA ABASE
    BCC a1
    EOR #$80
a1: LSR XB
    BCC a2
    EOR #$40
a2: LDY TIDX
    BIT MODE
    BPL mode0
    STA $0702,X
    LDA (TILES),Y
    STA $0701,X
next:
    INC TIDX
    LDY PIDX
    CPX XEND
    BEQ full
    TXA
    CLC
    ADC XSTEP
    TAX
    JMP LOOP
mode0:                  ; palette 2 or 3 by the tile's bit 7, tile | $80
    AND #$FC
    STA ATMP
    LDA (TILES),Y
    BMI t3
    ORA #$80
    STA $0701,X
    LDA ATMP
    ORA #2
    STA $0702,X
    JMP next
t3: STA $0701,X
    LDA ATMP
    ORA #3
    STA $0702,X
    JMP next
skipy:
    INY
skipx:
    INY
    INC TIDX
    JMP LOOP
"""

# window setup, in free space at the end of bank 12
ESETUP_ORG, ESETUP_END = 0xBF51, 0xBFFF
ESETUP_SRC = """
    STX SLOT
    LDY $0501
    CPY #$FF
    BNE ok
    RTS                 ; OAM buffer full ($0501 stays $FF)
ok:
    STY XSTEP           ; (temp) OAM index
; attr base, mode
    LDA $0507
    STA ABASE
    LDA $0508
    LSR A
    ROR MODE            ; bit 7: tiles as they are
; ---- Y window: base $0505 (0-255); valid iff 0 <= base + dy < $D1
    LDX #$80
    LDA ABASE
    BPL ny
    DEX                 ; V flip: $7F
ny: STX YMASK
    TXA
    SEC
    SBC $0505           ; t = c - base
    BCS ypos
    ; t < 0: LO = 0, WID = t + $D1 (none if < 0), ADD = -t
    TAX
    CLC
    ADC #$D1
    BCS yh
    JMP NONE
yh: STA YWID
    LDA #0
    STA YLO
    TXA
    EOR #$FF
    ADC #0              ; C = 1 here: -t
    STA YADD
    JMP yok
ypos:                   ; t >= 0: LO = t, WID = min($D1, 256 - t), ADD = 0
    STA YLO
    EOR #$FF
    ADC #0              ; 256 - t (C = 1); t = 0 gives 0
    BEQ yd1
    CMP #$D1
    BCC yw
yd1:LDA #$D1
yw: STA YWID
    LDA #0
    STA YADD
yok:
; ---- X window: base $0503/$0504 (signed 16-bit); valid iff 0 <= base + dx < 256
    LDX #$80
    BIT ABASE
    BVC nx
    DEX                 ; H flip: $7F
nx: STX XMASK
    TXA
    SEC
    SBC $0503
    TAX                 ; t low
    LDA #0
    SBC $0504           ; t high
    BMI xneg
    BEQ xp
    JMP NONE            ; t >= 256
xp:
    STX XLO             ; LO = t, WID = 256 - t (255 for t = 0), ADD = 0
    TXA
    EOR #$FF
    CLC
    ADC #1
    BNE xw
    LDA #$FF
xw: STA XWID
    LDA #0
    STA XADD
    JMP xok
xneg:
    CMP #$FF
    BEQ xn
    JMP NONE            ; t < -256
xn:
    STX XWID            ; LO = 0, WID = 256 + t, ADD = -t
    LDA #0
    STA XLO
    TXA
    EOR #$FF
    CLC
    ADC #1
    STA XADD
xok:
    JMP DIRSET
"""

# --- player draw (sprites.py puts it into its own bank, GENERAL) ---------------------------------
# The game's (bank 13 $98D8-$9A21): pose $02B9 -> 4-byte entry at $9A22 (tile list: R2 bank, tiles from index 1; position
# list: (dy, dx) pairs from index 1, ending in $FF; [0] = V-flip height). $0507 = $02B8 & $C0
# (+1: palette 1 when $02B8 bit 5), $0503 = $02A6 - $0202 (-8 when H flipped), $0505 = $02A4 -
# $0200 (V flip: -$10 + height). Per sprite (~180 cycles): Y = base + dy mod 256, drawn if < $D1;
# X = base + dx, drawn if 0 <= base + dx < 256 (signed dx); attr toggles from the low bits of dy
# and dx; on stage 3 ($02C0 = 2) pieces at Y >= $A1 go behind the background (bit 5).
# Here ~120 cycles: Y is ((dy & $FE) ^ c) + (base - c) mod 256 (exact), X uses the enemy draw's
# window (exact for the table's dx -28..36).
PLAYER_SRC = """
    LDA $0501
    CMP #$FF
    BNE p_go
    RTS
p_go:
    LDY $02B9
    DEY
    TYA
    ASL A
    ASL A
    TAY
    LDA $9A22,Y
    STA TILES
    LDA $9A23,Y
    STA TILES+1
    LDA $9A24,Y
    STA POS
    LDA $9A25,Y
    STA POS+1
    LDY #0
    LDA (TILES),Y
    ORA #$80
    STA $0111
    LDA $02B8
    AND #$C0
    STA ABASE
    LDA $02B8
    AND #$20
    BEQ p_pal
    INC ABASE           ; palette 1
p_pal:
    LDA ABASE
    STA $0507
; X: base, window (base 0-255 unsigned)
    LDX #$80
    LDA $02A6
    SEC
    SBC $0202
    BIT ABASE
    BVC p_nh
    DEX                 ; H flip: c = $7F, base - 8
    SEC
    SBC #8
p_nh:
    STA $0503
    STX XMASK
    STA XB
    TXA
    SEC
    SBC XB              ; t = c - base
    BCC p_xneg
    STA XLO             ; t >= 0: LO = t, WID = 256 - t (t = 0: 255), ADD = 0
    EOR #$FF
    ADC #0
    BNE p_xw
    LDA #$FF
p_xw:
    STA XWID
    LDA #0
    STA XADD
    BEQ p_xok
p_xneg:                 ; t < 0: LO = 0, WID = 256 + t, ADD = -t
    STA XWID
    EOR #$FF
    ADC #1              ; C = 0
    STA XADD
    LDA #0
    STA XLO
p_xok:
; Y: base, ADD = base - c
    LDX #$80
    LDA $02A4
    SEC
    SBC $0200
    BIT ABASE
    BPL p_nv
    DEX
    SEC
    SBC #$10
    CLC
    LDY #0
    ADC (POS),Y
p_nv:
    STA $0505
    STX YMASK
    SEC
    SBC YMASK
    STA YADD
; stage 3: priority by height
    LDA #0
    LDY $02C0
    CPY #2
    BNE p_np
    LDA #$80
p_np:
    STA MODE            ; bit 7: stage 3
    LDX $0501
    LDA $0502
    BNE p_bw
    LDA #$FC
    LDY #4
    BNE p_fw
p_bw:
    LDA #0
    LDY #$FC
p_fw:
    STA XEND
    STY XSTEP
    LDY #1
    STY TIDX
    JMP P_LOOP
p_full:
    LDX #$FF
p_done:
    STX $0501
    RTS
P_LOOP:
    LDA (POS),Y
    CMP #$FF
    BEQ p_done
    STA YB
    AND #$FE
    EOR YMASK
    CLC
    ADC YADD
    CMP #$D1
    BCS p_skipy
    STA $0700,X
    INY
    LDA (POS),Y
    STA XB
    AND #$FE
    EOR XMASK
    SEC
    SBC XLO
    CMP XWID
    BCS p_skipx
    ADC XADD
    STA $0703,X
    INY
    STY PIDX
    LDA YB
    LSR A
    LDA ABASE
    BCC p_a1
    EOR #$80
p_a1:
    LSR XB
    BCC p_a2
    EOR #$40
p_a2:
    BIT MODE
    BMI p_st3
p_a3:
    STA $0702,X
    LDY TIDX
    LDA (TILES),Y
    STA $0701,X
    INC TIDX
    LDY PIDX
    CPX XEND
    BEQ p_full
    TXA
    CLC
    ADC XSTEP
    TAX
    JMP P_LOOP
p_st3:
    LDY $0700,X
    CPY #$A1
    BCC p_lo
    ORA #$20
p_lo:
    JMP p_a3
p_skipy:
    INY
p_skipx:
    INY
    INC TIDX
    JMP P_LOOP
"""

# --- the grown ROM: 512 KB of program ----------------------------------------------------------------
# Banks 0-13 keep their numbers, the two fixed ones move to the end (62, 63), 14-61 are new. Every bank's last byte is its number
# (the NMI puts banks back by reading it).
FLOOR = 14
BANKS = 64


def grow(rom):
    """128 -> 512 KB of program."""
    assert rom[4] == 8
    prg, chr_ = rom[16:16 + 0x20000], rom[16 + 0x20000:]
    new = b''.join(b'\xFF' * 0x1FFF + bytes([n]) for n in range(14, BANKS - 2))
    rom = bytearray(rom[:16] + prg[:14 * 0x2000] + new + prg[14 * 0x2000:] + chr_)
    rom[4] = BANKS // 2
    return rom


def big_off(bank, addr):
    """file offset in the grown ROM ($C000-$FFFF: always the fixed banks)"""
    if addr >= 0xC000:
        bank = BANKS - 2 + (addr >= 0xE000)
    return 16 + bank * 0x2000 + (addr & 0x1FFF)


# fixed bank, in the place of the game's floor look-up $F766-$F7E7
STUBS_ORG, STUBS_END = 0xF766, 0xF7E8
STUBS_SRC = """
    LDA $BFFF               ; what is at Y $0252/3, X $0254/5? (floor.py)
    PHA
    LDA $9FFF
    PHA
    LDX #7
    LDY #FLOOR
    JSR $F758
    JSR $A003
    LDX #6
    PLA
    TAY
    JSR $F758
    LDX #7
    PLA
    TAY
    JMP $F758
WALK:                       ; bank 13 $86CA: one step of the player
    LDA $04D5
    BNE wa_roof
    LDX #7
    LDY #FLOOR
    JSR $F758
    JSR $A000
    LDX #7
    LDY #7
    JMP $F758
wa_roof:
    JMP $982C
SPRITES:                    ; $C8A9: the sprite page (sprites.py)
    LDX #6
    LDY #SPRB
    JSR $F758
    JSR $8000
    LDX #6                  ; the banks as the game's builder leaves them
    LDY #13
    JSR $F758
    LDX #7
    LDY #7
    JMP $F758
"""


def apply_big(rom, ram):
    """Patch the grown rom in place; returns {name: (bytes used, room)}."""
    sizes = {}

    def bank_of(n):
        o = big_off(n, 0) if n < 14 else big_off(0, 0xC000 + (n - 14) * 0x2000)
        return bytes(rom[o:o + 0x2000])

    def put(bank, addr, old, new):
        write(rom, big_off(bank, addr), old, new)

    data, _, sizes['floor'] = floor.build(bank_of, assemble, FLOOR)
    put(FLOOR, 0xA000, b'\xFF' * 0x1FFF + bytes([FLOOR]), data)
    code, syms = assemble(STUBS_SRC, STUBS_ORG, dict(FLOOR=FLOOR, SPRB=sprites.SPRB))
    room = STUBS_END - STUBS_ORG
    if len(code) > room:
        raise SystemExit(f'stubs: {len(code)} bytes, room for {room}')
    o = big_off(0, STUBS_ORG)
    assert rom[o:o + 5] == bytes.fromhex('AD CD 04 D0 FB')
    rom[o:o + room] = code + b'\xFF' * (room - len(code))
    sizes['stubs'] = (len(code), room)
    put(13, 0x86CA, bytes.fromhex('20 2C 98'), jsr(syms['WALK']))

    tiles = 0x10 + rom[4] * 0x4000

    def tile_pixels(bank, tile):
        o = tiles + bank * 0x400 + (tile & 0x3F) * 16
        return sum(bin(rom[o + i] | rom[o + i + 8]).count('1') for i in range(8))
    banks, _, more = sprites.build(bank_of, tile_pixels, assemble, ram, PLAYER_SRC, ZP, BANKS - 4)  # (61: partner.py)
    for n, data in banks.items():
        put(n, 0xA000, b'\xFF' * 0x1FFF + bytes([n]), data)
    sizes.update(more)
    o = big_off(0, 0xC8A9)
    assert rom[o] == 0x20
    rom[o:o + 3] = jsr(syms['SPRITES'])

    def fixed(addr, room, head, code):
        o = big_off(0, addr)
        if rom[o:o + len(head)] != head:
            raise SystemExit(f'${addr:04X}: not what is expected there')
        rom[o:o + room] = code + b'\xFF' * (room - len(code))
    sizes.update(picture.build(fixed, assemble))
    sizes.update(helpers.build(fixed, assemble))
    sizes.update(collide.build(bank_of(8), put, assemble))
    return sizes


def jsr(a, op=0x20):
    return bytes([op, a & 0xFF, a >> 8])


def write(rom, off, old, new):
    if rom[off:off + len(old)] != old:
        raise SystemExit(f'offset ${off:05X}: expected {old.hex(" ")}, found {rom[off:off + len(old)].hex(" ")}')
    rom[off:off + len(new)] = new


def prg_off(bank, addr):
    return 0x10 + bank * 0x2000 + (addr & 0x1FFF)


def apply(rom):
    """Patch rom (bytearray, original PRG layout) in place; returns {name: (bytes used, room)}."""
    sizes = {}
    _, syms = assemble(ENEMY_SRC, ENEMY_ORG, dict(ZP, ESETUP=ESETUP_ORG))
    setup, _ = assemble(ESETUP_SRC, ESETUP_ORG, dict(ZP, LOOP=syms['LOOP'], NONE=syms['NONE'], DIRSET=syms['DIRSET']))
    if ESETUP_ORG + len(setup) > ESETUP_END:
        raise SystemExit(f'enemy draw setup: {len(setup)} bytes, room for {ESETUP_END - ESETUP_ORG}')
    o = prg_off(12, ESETUP_ORG)
    write(rom, o, b'\xFF' * len(setup), setup)
    sizes['enemy setup'] = (len(setup), ESETUP_END - ESETUP_ORG)
    code, _ = assemble(ENEMY_SRC, ENEMY_ORG, dict(ZP, ESETUP=ESETUP_ORG))
    room = ENEMY_END - ENEMY_ORG
    if len(code) > room:
        raise SystemExit(f'enemy draw: {len(code)} bytes, room for {room}')
    o = prg_off(12, ENEMY_ORG)
    old = bytes(rom[o:o + room])
    assert old[:4] == bytes.fromhex('C8 84 C4 8A'), old[:4].hex()   # INY / STY $C4 / TXA
    write(rom, o, old, code + b'\xFF' * (room - len(code)))
    sizes['enemy draw'] = (len(code), room)

    return sizes


if __name__ == '__main__':
    rom = bytearray(open(sys.argv[1], 'rb').read())
    print(apply(rom))
    open(sys.argv[2], 'wb').write(rom)
