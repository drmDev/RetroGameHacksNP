"""Tecmo Super Bowl (USA) (NES) -> "Co-op": two people on the same team against the computer.

    python make_tsb_coop.py "Tecmo Super Bowl (USA).nes" [output.nes]

Needs the original iNES ROM: 393,232 bytes, CRC32 1F7C5660 (headerless 179A0D57). MMC3, 256 KiB PRG
(32 x 8 KiB, numbered from 0 here) + 128 KiB CHR. The original bytes are checked before every patch.
Names and addresses come from github.com/bruddog/Tecmo_Super_Bowl_NES_Disassembly, which rebuilds this ROM.

WHAT IT DOES
- Pad 2 joins a game against the computer: any button at the line of scrimmage, Start drops out.
- Offense: player 1 is the quarterback and snaps as before. Player 2 picks a back, receiver or
  lineman with A (next) / B (previous). His man runs his route or block until player 2 touches the
  D-pad, then he is player 2's for the rest of the play. A receiver only blocks on a pass play once
  player 2 presses B; linemen always do, and everybody does on a run play.
- Defense: both pick a defender with A/B, never the same one. Any change by either player restarts
  the computer's 40 frame snap timer.
- Whoever controls the man with the ball runs with him; otherwise player 1 gets him, as before.
- Player 2's man has a marker of his own, a filled "2" in his team's colors (at the edge of the screen
  while he is outside it). The computer's "2" stays on its ball carrier/defender as in the original.
  If player 2's man is also the man with the ball the "1" is hidden.
- Kicks (kickoff, punt, field goal, extra point) and games without pad 2 are untouched.

GAME INTERNALS USED
- Pads: $35/$36 held, $38/$39 pressed. $75 control types (high nibble P1, low P2: 0 MAN, 1 COA,
  2 COM, 3 SKP); the human team is always the P1 side. $70 possession (bit 6 P2 has the ball,
  bits 3-4 kick plays), $71 play status (bit 2 snapped, bit 7 over), $72 ball status (bits 3-7
  intercepted/tipped/caught/fumbled/recovered), $78 P1's play call (0-3 run, 4-7 pass),
  $7A/$7B pointer to the 11 player scripts ($A400 + 22 * play), $84/$85 and $86/$87 the P1/P2
  controlled man, $44 snap timer and $45 P1's defender in the pre-snap loop of the defense.
- Players: 32 bytes each, P1 side from $039F, P2 side from $04FF. +0 collision flags ($20 grappling,
  $10 on the ground, $08 jumping), +1 movement ($40 man controlled, $20 ball carrier, $10 chop
  block, $08 dive), +2 frames until the next step (0 = paused), +3/+4 where to resume (address - 1),
  +8 position (0 QB 1-2 RB 3-4 WR 5 TE 6-10 line; defense 0-10; bit 7 = P2 side), +9/+A script.
- A script byte $E4 hands the player to the pad; $8018 (bank 20) is a script that is just that.
- Player logic runs in its own task with banks 20/21 mapped, all 22 players and then the markers, so
  T_FRAME can redirect a player safely: nobody is halfway through a step.

NEW RAM (CO_HI is a leftover byte the game clears before every play, so player 2 has no man until he
picks one at the line; $06F7-$06FC are used by nothing else)
- $065F/$06F7 CO_HI/CO_LO player 2's man   $06F8 CO_ON ($A5 = joined)   $06F9/$06FA last pick on
  offense/defense   $06FB CO_CTRL taken over in this play   $06FC CO_LOCK backs due the ball

PATCHES (bank:address, file offset; old bytes -> new)
- 18:$953F and 18:$9450: JSR $CC9A (wait a frame) in the pre-snap loops of offense and defense
  -> JSR T_OFF / T_DEF, which also run player 2's selection.
- 18: the two JSR $98B6 (speed boost of P1's defender when the play passes the line) -> JSR T_BOOST,
  which boosts player 2's defender too.
- 17:$A0E9: STA $76 / JSR $A236 (start of a game, A = 0) -> STA $76 / JSR T_GAME, clears CO_ON.
- 21:$A0FC and 21:$A108 (held / pressed buttons of the current player): JMP to versions that give
  player 2's man pad 2.
- 30:$DC78: STY $0206 (last write of the "2" marker, every frame) -> JSR T_FRAME: marker and take-over.
- 21:$B712: CPX #$30 -> CPX #$2C, the pool of extra sprites for divers (OAM slots 4-11) loses its last
  one, slot 11 = player 2's marker (a low slot, so it doesn't vanish in a crowd).
- 22:$9143: STA $0200,Y (hides a sprite when its 16 lines already have 8) -> JSR NO_HIDE, never the marker.
- CHR bank $1D tiles $3E-$3F (plain white, never drawn): the marker, sprite tile $FE while the field is up
  (8x16 sprites with an even tile read the background's half of CHR, whose last 1 KiB is $1D there).
  Only there: the score and the stands above (screen splits, table 23:GAME_FIELD_IRQ_SPLITS) have other
  banks without a free tile, and tile $33 of the sprite banks is the game's off-screen arrow. So for a
  man near the top sideline (marker above Y 60, FIELD_Y) it sits under him, turned by 180 degrees.
- Free space: 22:$8F32 (NO_HIDE), 21:$BF34 (CO_LOOP, pad routing), 26:$A8C0 (everything else), 31:$FF80 (trampolines).

Notes:
User's choice: player 2 is a picked back, receiver or lineman. Not done: kicks, player 2's name in the banner,
free switching. Season, playoffs and Pro Bowl need no code: the game always puts the MAN team on the P1 side.
Testing: ROMs unknown to BizHawk's database boot with other timing than the original, so compare against an
original with one free byte changed. Extra CPU time shifts the random numbers, so solo RAM traces drift. Any press
by a defender restarts the computer's 40 frame snap timer: test input must pause at the line. Name test ROMs
differently from the real one: BizHawk keeps the season in NES/SaveRAM/<rom name>.SaveRAM.
"""
import os
import sys
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools', 'common'))
from asm6502 import assemble  # noqa: E402

CRC = 0x1F7C5660
CODE_BANK = 26
N_PLAYS = 0x5C          # offensive play index 0-$5B

SYM = {
    'HELD2': 0x36, 'PRESS1': 0x38, 'PRESS2': 0x39, 'PTR': 0x3E, 'TIMER': 0x44, 'P1DEF': 0x45,
    'SCROLL': 0x54, 'POSS': 0x70, 'PLAY': 0x71, 'BALL': 0x72, 'TYPES': 0x75, 'P1CALL': 0x78,
    'OFFPLAY': 0x7A, 'P1MAN': 0x84, 'BALLCOL': 0x8E, 'CUR': 0xAE, 'TARGET': 0xE6,
    'CO_HI': 0x065F, 'CO_LO': 0x06F7, 'CO_ON': 0x06F8, 'CO_OFF': 0x06F9, 'CO_DEF': 0x06FA,
    'CO_CTRL': 0x06FB, 'CO_LOCK': 0x06FC, 'MARK_Y': 0x022C, 'MARK_TILE': 0xFE, 'FIELD_Y': 60,
    'GET_ADDR': 0xDD7C, 'WAIT_PLAYER': 0xDACB, 'DELAY': 0xCC9A, 'SWAP_A000': 0xD8E3,
}

# Where a player may be interrupted: resume addresses (as stored, address - 1) of plain script
# moves, blocks, coverage and waits. Everything else (snap, handoff, catch, jump, dive, grapple,
# tumble, celebration, the man control loops themselves) must run to its end.
FREE_RANGES = [(0x7FFF, 0x7FFF), (0x87AC, 0x8A57), (0x8ABC, 0x8C4A), (0x8D5B, 0x90D4),
               (0x95FF, 0x9682), (0x96FC, 0x97C9), (0xA310, 0xA49C)]

MARK_CHR = 0x1D * 0x400 + 0x3E0
# Player 2's marker, 8x16: . transparent, 1 dark, 3 the color of the "1". The digit has to look the
# same turned by 180 degrees (see MARKER)
MARK = """
........
........
.333333.
33333333
31111133
33333113
33333113
33111133
31133333
31133333
33111113
33333333
.333333.
..3333..
...33...
........
""".split()

BANK21 = """
RAW:                        ; held buttons of the current player
    JSR IS_CO
    BCS raw2
    LDA $35
    RTS
raw2:
    LDA $36
    RTS
PRESS:                      ; pressed buttons of the current player
    JSR IS_CO
    BCS press2
    LDA $38
    RTS
press2:
    LDA $39
    RTS
IS_CO:                      ; carry set = this player listens to pad 2
    LDY #8
    LDA (CUR),Y
    BMI is_yes
    LDA CO_HI
    CMP CUR+1
    BNE is_no
    LDA CO_LO
    CMP CUR
    BEQ is_yes
is_no:
    CLC
    RTS
is_yes:
    SEC
    RTS

CO_LOOP:                    ; player 2's man on offense, without the ball
    LDA #$FF
    LDY #$1F
    STA (CUR),Y             ; no direction read yet
    JSR $91FA               ; man controlled
    LDY #8
    LDA (CUR),Y
    CMP #6                  ; linemen block
    BCS cl_block
    LDA P1CALL
    CMP #4                  ; and so does everybody on a run play
    BCS cl_loop
cl_block:
    JSR $B10C               ; can collide with and block everybody
cl_loop:
    LDA #1
    JSR WAIT_PLAYER
    JSR $91CF               ; D-pad to direction and speed
    LDY #1
    LDA (CUR),Y
    AND #$20
    BNE cl_ball
    JSR PRESS
    AND #$40
    BNE cl_block
    BEQ cl_loop
cl_ball:
    JMP $90DE               ; he has the ball: the game's own loop
"""

FREE22 = 0x8F32
BANK22 = """
NO_HIDE:                    ; sprite Y/4 is one too many on its lines
    CPY #<MARK_Y
    BNE nh_hide
    LDX MARK_Y+1
    CPX #MARK_TILE
    BEQ nh_exit
nh_hide:
    STA $0200,Y
nh_exit:
    RTS
"""

FIXED = """
T_FRAME:
    STY $0206
    LDY #0
    LDA CO_HI
    BNE FAR                 ; player 2 has a man
    LDA MARK_Y+1            ; he has none: no marker
    CMP #MARK_TILE
    BNE tf_exit
    LDA #$F0
    STA MARK_Y
tf_exit:
    RTS
T_OFF:
    JSR DELAY
    LDY #1
    BNE FAR
T_DEF:
    JSR DELAY
    LDY #2
    BNE FAR
T_BOOST:
    JSR $98B6
    LDY #3
FAR:                        ; routine Y in CODE_BANK, then the caller's $A000 bank back
    LDA $2F
    PHA
    LDX #CODE_BANK
    JSR SWAP_A000
    JSR ENTRY
    PLA
    TAX
    JMP SWAP_A000
T_GAME:                     ; A = 0
    STA CO_ON
    JMP $A236
"""

BANK26 = """
ENTRY:
    CPY #1
    BCC to_frame
    BEQ PRE_OFF
    CPY #2
    BEQ to_def
    JMP BOOST
to_frame:
    JMP FRAME
to_def:
    JMP PRE_DEF

; ---- at the line, offense ----
PRE_OFF:
    JSR ELIGIBLE
    BCS po_exit
    LDX CO_OFF
    LDA CO_HI
    BNE po_buttons
    JSR GET_LOCK
    LDX CO_OFF
    BEQ po_first
    CPX #11
    BCC po_set
po_first:
    LDX #1
    BNE po_set
po_buttons:
    BIT PRESS2
    BMI po_next
    BVC po_exit
    DEX
    BNE po_set
    LDX #10
    BNE po_set
po_next:
    INX
    CPX #11
    BCC po_set
    LDX #1
po_set:
    STX CO_OFF
    TXA
SET_MAN:                    ; A = position
    JSR GET_ADDR
    LDA PTR
    STA CO_LO
    LDA PTR+1
    STA CO_HI
po_exit:
    RTS

; ---- at the line, defense ----
PRE_DEF:
    JSR ELIGIBLE
    BCS po_exit
    LDX CO_DEF
    LDA CO_HI
    BNE pd_buttons
    CPX #11
    BCC pd_first
    LDX #4
pd_first:
    CPX P1DEF
    BNE pd_set
    BEQ pd_next
pd_buttons:
    BIT PRESS2
    BMI pd_next
    BVC pd_p1
pd_prev:
    DEX
    BPL pd_prev2
    LDX #10
pd_prev2:
    CPX P1DEF
    BEQ pd_prev
    BNE pd_set
pd_next:
    INX
    CPX #11
    BCC pd_next2
    LDX #0
pd_next2:
    CPX P1DEF
    BEQ pd_next
pd_set:
    STX CO_DEF
    TXA
    JSR SET_MAN
    LDA #$28
    STA TIMER
pd_p1:                      ; player 1 is about to step: let him skip player 2's man
    LDX P1DEF
    BIT PRESS1
    BMI pd_p1next
    BVC pd_exit
    DEX
    BPL pd_p1prev
    LDX #10
pd_p1prev:
    CPX CO_DEF
    BNE pd_exit
    STX P1DEF
    RTS
pd_p1next:
    INX
    CPX #11
    BCC pd_p1next2
    LDX #0
pd_p1next2:
    CPX CO_DEF
    BNE pd_exit
    STX P1DEF
pd_exit:
    RTS

ELIGIBLE:                   ; carry clear = player 2 is in and this is a normal play
    LDA POSS                ; no extra points (bit 3 or 4 alone may be left from the kick before)
    AND #$1C
    CMP #$14
    BEQ el_no
    LDX #0                  ; no punts or field goals: play call 8 of the team with the ball
    BIT POSS
    BVC el_call
    INX
el_call:
    LDA P1CALL,X
    CMP #8
    BCS el_no
    LDA TYPES
    CMP #2                  ; P1 MAN against COM or SKP
    BCC el_no
    CMP #$10
    BCS el_no
    LDA CO_ON
    CMP #$A5
    BEQ el_joined
    LDA PRESS2
    BEQ el_no
    LDA #$A5                ; joins: first man on both sides
    STA CO_ON
    LDA #1
    STA CO_OFF
    LDA #4
    STA CO_DEF
    BNE el_yes
el_joined:
    LDA PRESS2
    AND #$10
    BEQ el_yes
    LDA #0                  ; Start: out
    STA CO_ON
    STA CO_HI
el_no:
    SEC
    RTS
el_yes:
    LDA #0
    STA CO_CTRL
    STA CO_LOCK
    LDA CO_HI
    BEQ el_ok
    LDA POSS
    AND #$40
    BNE el_ok
    JSR GET_LOCK
el_ok:
    CLC
    RTS

GET_LOCK:                   ; CO_LOCK = backs who get a handoff or pitch in this play
    LDA OFFPLAY
    STA PTR
    LDA OFFPLAY+1
    SEC
    SBC #$A4
    STA PTR+1
    LDX #0
gl_div:
    LDA PTR
    SEC
    SBC #22
    STA PTR
    BCS gl_next
    LDA PTR+1
    BEQ gl_done
    DEC PTR+1
gl_next:
    INX
    CPX #N_PLAYS
    BCC gl_div
    RTS
gl_done:
    LDA LOCKS,X
    STA CO_LOCK
    RTS

; ---- the play passes the line: same speed boost as player 1's defender ----
BOOST:
    JSR PUSH_PTR
    BCS bo_exit
    LDY #1
    LDA (PTR),Y
    AND #$40
    BEQ bo_pop
    LDY #$12
    LDA (PTR),Y
    CLC
    ADC #5
    STA (PTR),Y
bo_pop:
    JMP POP_PTR
bo_exit:
    RTS

PUSH_PTR:                   ; carry clear: PTR = player 2's man, old PTR kept on the stack
    LDA CO_HI
    CMP #3
    BCC pp_no
    CMP #7
    BCS pp_no
    PLA
    TAX
    PLA
    TAY
    LDA PTR
    PHA
    LDA PTR+1
    PHA
    TYA
    PHA
    TXA
    PHA
    LDA CO_LO
    STA PTR
    LDA CO_HI
    STA PTR+1
    CLC
    RTS
pp_no:
    SEC
    RTS
POP_PTR:                    ; JMP here instead of RTS
    PLA
    STA PTR+1
    PLA
    STA PTR
    RTS

; ---- every frame of a play ----
FRAME:
    JSR PUSH_PTR
    BCS bo_exit
    JSR MARKER
    JSR TAKE
    JMP POP_PTR

MARKER:                     ; as $DC30-$DC78, for player 2's man
    LDY #0
    LDA (PTR),Y
    AND #$08
    ORA #$10
    STA $45
    LDY #$17
    LDA (PTR),Y
    SEC
    SBC $45
    LDX #0
    CMP #FIELD_Y
    BCS mk_y
    LDA (PTR),Y             ; the stands have other tiles: under him, turned upside down
    ADC #$10
    LDX #$C0
    CMP #FIELD_Y
    BCS mk_y
    LDA #FIELD_Y            ; he ran into the stands
mk_y:
    STA MARK_Y
    STX MARK_Y+2
    LDY #$14
    LDA (PTR),Y
    SEC
    SBC #4
    TAX
    INY
    LDA (PTR),Y
    SBC #0
    TAY
    TXA
    SEC
    SBC SCROLL
    TAX
    TYA
    SBC SCROLL+1
    BEQ mk_save
    LDX #8                  ; outside the screen: at its edge
    BCC mk_save
    LDX #$F0
mk_save:
    STX MARK_Y+3
    LDA #MARK_TILE
    STA MARK_Y+1
    LDA PTR                 ; one man, one marker
    CMP P1MAN
    BNE mk_exit
    LDA PTR+1
    CMP P1MAN+1
    BNE mk_exit
    LDA #$F0
    STA $0200
mk_exit:
    RTS

TAKE:                       ; give player 2 his man
    LDA PLAY
    BMI mk_exit             ; play over
    AND #$04
    BEQ mk_exit             ; not snapped
    LDA BALL
    AND #$10
    BNE mk_exit             ; loose ball: everybody goes for it
    LDY #0
    LDA (PTR),Y
    AND #$38
    BNE mk_exit
    INY
    LDA (PTR),Y
    AND #$18
    BNE mk_exit
    INY
    LDA (PTR),Y
    BEQ mk_exit             ; paused
    BIT BALLCOL
    BPL tk_side
    LDA PTR                 ; the pass is coming to him: the game runs him under it
    CMP TARGET
    BNE tk_side
    LDA PTR+1
    CMP TARGET+1
    BEQ mk_exit
tk_side:
    LDA CO_CTRL
    BNE tk_range
    BIT POSS
    BVS tk_now              ; defense: his from the snap
    LDA HELD2
    AND #$0F
    BEQ mk_exit
tk_range:
    LDY #3
    LDA (PTR),Y
    STA $45
    INY
    LDA (PTR),Y
    TAY                     ; Y:$45 = where he resumes
    LDX #N_RANGES4
tk_next:
    LDA $45
    CMP RANGES,X
    TYA
    SBC RANGES+1,X
    BCC tk_skip             ; below the range
    LDA RANGES+2,X
    CMP $45
    LDA RANGES+3,X
    STY $44
    SBC $44
    BCS tk_ok
tk_skip:
    DEX
    DEX
    DEX
    DEX
    BPL tk_next
tk_exit:
    RTS
tk_ok:
    BIT POSS
    BVS tk_now
    LDY #1                  ; somebody runs with the ball under pad control: no handoff left
    LDA (P1MAN),Y
    AND #$60
    CMP #$60
    BNE tk_lock
    LDA #0
    STA CO_LOCK
tk_lock:
    LDY #8                  ; a back who is part of the handoff stays on his path until then
    LDA (PTR),Y
    CMP #6
    BCS tk_now
    TAX
    LDA CO_LOCK
    AND BITS,X
    BNE tk_exit
tk_now:
    LDA #1
    STA CO_CTRL
    LDY #2
    STA (PTR),Y
    LDY #1
    LDA (PTR),Y
    AND #$20
    BNE tk_script
    BIT POSS
    BVS tk_script
    LDY #3
    LDA #<CO_LOOP-1
    STA (PTR),Y
    INY
    LDA #>CO_LOOP-1
    STA (PTR),Y
    RTS
tk_script:                  ; defender or ball carrier: script $8018 from its start
    LDY #9
    LDA #$18
    STA (PTR),Y
    INY
    LDA #$80
    STA (PTR),Y
    LDY #3
    LDA #$FF
    STA (PTR),Y
    INY
    LDA #$7F
    STA (PTR),Y
    RTS
BITS:
    .db $01, $02, $04, $08, $10, $20
"""


def prg(bank, addr):
    return 16 + bank * 0x2000 + (addr & 0x1FFF)


def scan(rom, play, pos):
    """The first thing a player's script does with the ball: 'snap', a position (handoff or pitch), None."""
    lens = rom[prg(20, 0x8760):][:12]
    lens1 = rom[prg(20, 0x876C):][:64]
    o = prg(2, 0xA400) + play * 22 + pos * 2
    p, seen = rom[o] | rom[o + 1] << 8, set()
    while p not in seen and 0xA000 <= p < 0xC000:
        seen.add(p)
        q = prg(4, p)
        c = rom[q]
        if c == 0xFF:                       # jump
            p = rom[q + 1] | rom[q + 2] << 8
        elif c in (0xD4, 0xD5) and pos:     # takes the snap himself (D4/D5 is what the QB starts with)
            return 'snap'
        elif c in (0xE4, 0xFE):             # runs with it himself / end of the script
            return None
        elif c >= 0xC0:
            p += lens1[c - 0xC0] or 1
        elif c >> 4 in (5, 7):              # handoff, pitch
            return c & 15
        elif lens[c >> 4] == 0xFF:          # pass
            return None
        else:
            p += lens[c >> 4]
    return None


def carriers(rom, play):
    """Bit mask of the backs/receivers who are handed the ball by a script (reverses: both of them)
    or take a direct snap."""
    mask, pos = 0, 0
    while True:
        pos = scan(rom, play, pos)
        if pos is None or not 1 <= pos <= 5 or mask >> pos & 1:
            break
        mask |= 1 << pos
    for pos in range(1, 6):
        if scan(rom, play, pos) == 'snap':
            mask |= 1 << pos
    return mask


def mark_tiles():
    plane = [[sum(1 << (7 - x) for x, c in enumerate(row) if c in digits) for row in MARK]
             for digits in ('13', '3')]     # low bit, high bit of the color
    return bytes(plane[0][:8] + plane[1][:8] + plane[0][8:] + plane[1][8:])


def build(rom):
    if zlib.crc32(rom) != CRC:
        sys.exit(f'Expected Tecmo Super Bowl (USA), CRC32 {CRC:08X}, found {zlib.crc32(rom):08X}.')
    rom = bytearray(rom)
    sym = dict(SYM, CODE_BANK=CODE_BANK, N_PLAYS=N_PLAYS, ENTRY=0xA8C0,
               N_RANGES4=(len(FREE_RANGES) - 1) * 4)
    b21, l21 = assemble(BANK21, 0xBF34, sym)
    sym['CO_LOOP'] = l21['CO_LOOP']
    # tables sit in front of the space after the code; assemble twice to know its size
    sym.update(RANGES=0xB000, LOCKS=0xB100)
    n = len(assemble(BANK26, 0xA8C0, sym)[0])
    ranges = b''.join(v.to_bytes(2, 'little') for r in FREE_RANGES for v in r)
    locks = bytes(carriers(rom, i) for i in range(N_PLAYS))
    sym['RANGES'] = 0xA8C0 + n
    sym['LOCKS'] = sym['RANGES'] + len(ranges)
    b26, l26 = assemble(BANK26, 0xA8C0, sym)
    assert len(b26) == n
    b26 = bytes(b26) + ranges + locks
    b22, l22 = assemble(BANK22, FREE22, sym)
    fixed, lf = assemble(FIXED, 0xFF80, sym)

    def jsr(name):
        return bytes([0x20, lf[name] & 0xFF, lf[name] >> 8])

    def jmp(a):
        return bytes([0x4C, a & 0xFF, a >> 8])

    edits = [
        (18, 0x953F, '20 9A CC', jsr('T_OFF')),
        (18, 0x9450, '20 9A CC', jsr('T_DEF')),
        (17, 0xA0E7, 'A9 00 85 76 20 36 A2', bytes.fromhex('A9 00 85 76') + jsr('T_GAME')),
        (21, 0xA0FC, 'A0 08 B1 AE 30 03 A5 35 60 A5 36 60', jmp(l21['RAW'])),
        (21, 0xA108, 'A0 08 B1 AE 30 03 A5 38 60 A5 39 60', jmp(l21['PRESS'])),
        (30, 0xDC78, '8C 06 02', jsr('T_FRAME')),
        (22, 0x9143, '99 00 02', b'\x20' + l22['NO_HIDE'].to_bytes(2, 'little')),
        (22, FREE22, 'FF' * len(b22), bytes(b22)),
        (21, 0xB712, 'E0 30', b'\xE0\x2C'),
        (21, 0xBF34, 'FF' * len(b21), bytes(b21)),
        (26, 0xA8C0, 'FF' * len(b26), b26),
        (31, 0xFF80, 'FF' * len(fixed), bytes(fixed)),
    ]
    assert 0xBF34 + len(b21) <= 0xC000 and len(b26) <= 4416 and len(fixed) <= 0x70
    start, call = prg(18, 0x8000), bytes.fromhex('20 B6 98')
    sites = [i for i in range(start, start + 0x2000) if rom[i:i + 3] == call]
    if len(sites) != 2:
        sys.exit(f'expected 2 calls of $98B6, found {len(sites)}')
    edits += [(18, 0x8000 + i - start, call.hex(), jsr('T_BOOST')) for i in sites]
    for bank, addr, old, new in edits:
        o, old = prg(bank, addr), bytes.fromhex(old)
        if rom[o:o + len(old)] != old:
            sys.exit(f'{bank}:${addr:04X}: expected {old.hex(" ")}, found {rom[o:o + len(old)].hex(" ")}')
        rom[o:o + len(new)] = new
        if '-v' in sys.argv:
            print(f'{bank}:${addr:04X} file ${o:05X} {len(new)} bytes')
    o = 16 + 0x40000 + MARK_CHR
    if rom[o:o + 32] != b'\xFF' * 32:
        sys.exit('CHR bank $1D: tiles $3E-$3F are not the plain white ones')
    rom[o:o + 32] = mark_tiles()
    if '-v' in sys.argv:
        print({k: hex(v) for d in (l21, lf, l26) for k, v in d.items() if k.isupper()})
        print('locks', locks.hex(' '))
    print(f'bank 21 {len(b21)}/204, bank 26 {len(b26)}/4416, fixed {len(fixed)}/112')
    return bytes(rom)


def main():
    args = [a for a in sys.argv[1:] if a != '-v']
    if not args:
        sys.exit(__doc__)
    dst = args[1] if len(args) > 1 else os.path.join(
        os.path.dirname(args[0]) or '.', 'Tecmo Super Bowl (Co-op).nes')
    with open(args[0], 'rb') as f:
        rom = build(f.read())
    with open(dst, 'wb') as f:
        f.write(rom)
    print(f'{dst}: CRC32 {zlib.crc32(rom):08X}')


if __name__ == '__main__':
    main()
