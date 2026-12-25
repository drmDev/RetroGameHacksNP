"""Build the 'Stage Select' hack of Teenage Mutant Ninja Turtles (USA).nes.

Usage: python make_tmnt_stageselect.py "<Teenage Mutant Ninja Turtles (USA).nes>" [output.nes]

The PUSH START title screen gets an "AREA n" line under PUSH START:
  Up/Right/Select  next area (6 wraps to 1)
  Down/Left        previous area (1 wraps to 6)
  Start            start the game in that area (as before)
Changing the area also restarts the title screen's idle timer, so the demo doesn't kick in while
choosing. Leaving it at AREA 1 plays exactly like the original.

ROM: iNES, mapper 1 (MMC1), 128 KiB PRG (eight 16 KiB banks) + 128 KiB CHR. $C000-$FFFF is fixed
to bank 7; $8000-$BFFF is switched by $CEA5 (A = bank, kept in $21). File offset of CPU address a
in bank b = 0x10 + b * 0x4000 + (a & 0x3FFF).

What the original does (all in the fixed bank; game logic runs inside the NMI, $C3F9):
  $C551  state dispatch on $1B (state) / $1C (substate). State 0 = intro text + title,
         1 = demo, 2 = $C65C, 3 = $C669 (new game), 4 = $CB07 (play).
  $C5B8  title init (substate 1): JSR $C6D2 clears $30-$DF (except $C8-$CA), so the world is 0.
  $C5E1  title, substate 2: JSR $C6A8 (16-bit idle timer $3A/$3B, 0 -> demo), Start ($F5 bit 4,
         pressed this frame) -> substate 3: PUSH START blinks $80 frames, then state 2.
  $C65C  state 2: JSR $C6D2 (clears $30-$DF again), $25 = $26, state 3.
  $C669  state 3: JSR $C6D6 (clears $48-$DF, $0400-$07FF, $03C0-$03FF), 3 continues, full
         energy, state 4, which starts the area in $48 (world 0-5).
  $CD70  Game Over CONTINUE: saves $48, JSR $C6D6, restores $48. The play state sets up any area
         from $48 alone (world 5 = Technodrome: $5C = 1, $5D = 0; others $5D = $48), so starting
         a new game with $48 = n is the same as continuing in area n+1.
  $C6B9  idle timer = 256 frames. $0300 PPU buffer: len, hi, lo, bytes...; next free index $22,
         terminated by the NMI ($C402). Font: space $00, digits '1'-'9' $01-$09, 'A' $10 + n.

Patches:
  $C5E1  20 A8 C6 -> 20 TITLE_HOOK (bank 7): switch in bank 6, JSR SS_TITLE (Up/Right/Select
         +1, Down/Left -1 on $48 mod 6, restart idle timer; append "AREA n" at $230D, row 24
         cols 13-18, under PUSH START at $22CB), restore the bank, JMP $C6A8 as before.
  $C65C  20 D2 C6 -> 20 KEEP2 (bank 7): JSR $C6D2 with $48 saved and restored.
  $C6D7  48 -> 49: $C6D6 clears from $49, so state 3 keeps $48 (the CONTINUE caller restores
         $48 anyway, so it is unaffected).
  $FED7  FF... (unused filler $FED7-$FEFF; $FED6 is the end mark of the list at $FED0) ->
         TITLE_HOOK, KEEP2.
  $BDA0  FF... in bank 6 (unused filler $BD92-$BFD7) -> SS_TITLE and its text.

Notes:
The idle loop $C395 mixes the RNG $45, so any extra NMI work shifts random values.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools', 'common'))
from asm6502 import assemble  # noqa: E402

PRG_SIZE = 0x20000
CODE_BANK = 6
FIXED_ORG, FIXED_END = 0xFED7, 0xFF00
BANK_ORG, BANK_END = 0xBDA0, 0xBFD8
NT_ADDR = 0x230D  # row 24, column 13

SYMBOLS = {
    'WORLD': 0x48, 'PRESSED': 0xF5, 'CUR_BANK': 0x21, 'BUF_IDX': 0x22, 'PPUBUF': 0x0300,
    'SET_BANK': 0xCEA5, 'IDLE_TICK': 0xC6A8, 'IDLE_RESET': 0xC6B9, 'CLEAR_30': 0xC6D2,
    'CODE_BANK': CODE_BANK,
}

FIXED_CODE = """
TITLE_HOOK:                 ; title screen, every frame (was JSR IDLE_TICK)
    LDA CUR_BANK
    PHA
    LDA #CODE_BANK
    JSR SET_BANK
    JSR SS_TITLE
    PLA
    JSR SET_BANK
    JMP IDLE_TICK           ; its result (Z = timer ran out) goes back to the title code

KEEP2:                      ; state 2 RAM clear, keeping the chosen world
    LDA WORLD
    PHA
    JSR CLEAR_30
    PLA
    STA WORLD
    RTS
"""

BANK_CODE = f"""
SS_TITLE:
    LDX WORLD
    LDA PRESSED
    AND #$2F                ; Select, Up, Down, Left, Right
    BEQ ss_draw
    AND #$06                ; Down or Left: +5 = -1 mod 6
    BEQ ss_inc
    INX
    INX
    INX
    INX
ss_inc:
    INX
    CPX #6
    BCC ss_set
    TXA
    SBC #6                  ; C = 1 from the CPX
    TAX
ss_set:
    STX WORLD
    JSR IDLE_RESET
ss_draw:                    ; "AREA n" into the PPU buffer
    LDX BUF_IDX
    LDY #0
ss_copy:
    LDA ss_text,Y
    STA PPUBUF,X
    INX
    INY
    CPY #9
    BNE ss_copy
    LDA WORLD
    CLC
    ADC #$01                ; digit '1' + world
    STA PPUBUF-1,X
    STX BUF_IDX
    RTS
ss_text:
    .db 6, ${NT_ADDR >> 8:02X}, ${NT_ADDR & 0xFF:02X}
    .db $10, $21, $14, $10, $00, $01   ; AREA 1
"""

PATCHES = [  # (bank, CPU address, original bytes, new bytes or symbol for a JSR)
    (7, 0xC5E1, bytes.fromhex('20 A8 C6'), 'TITLE_HOOK'),
    (7, 0xC65C, bytes.fromhex('20 D2 C6'), 'KEEP2'),
    (7, 0xC6D6, bytes.fromhex('A2 48'), bytes.fromhex('A2 49')),
]


def off(bank, addr):
    return 0x10 + bank * 0x4000 + (addr & 0x3FFF)


def main():
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(
        os.path.dirname(src) or '.', 'Teenage Mutant Ninja Turtles (Stage Select).nes')
    rom = bytearray(open(src, 'rb').read())
    if len(rom) != 0x10 + PRG_SIZE + 0x20000 or rom[:4] != b'NES\x1a' or rom[4:7] != b'\x08\x10\x10':
        sys.exit('Expected the 262,160-byte Teenage Mutant Ninja Turtles (USA) iNES ROM.')

    bank_code, bsym = assemble(BANK_CODE, BANK_ORG, SYMBOLS)
    fixed_code, fsym = assemble(FIXED_CODE, FIXED_ORG, {**SYMBOLS, 'SS_TITLE': bsym['SS_TITLE']})
    if FIXED_ORG + len(fixed_code) > FIXED_END or BANK_ORG + len(bank_code) > BANK_END:
        sys.exit(f'code too big: {len(fixed_code)} + {len(bank_code)} bytes')
    if rom[off(7, 0xFED0):off(7, 0xFED7)] != bytes.fromhex('01 17 01 16 01 15 FF'):
        sys.exit('list at $FED0 differs (wrong ROM revision?)')

    edits = []
    for bank, addr, old, new in PATCHES:
        if isinstance(new, str):
            new = bytes([0x20, fsym[new] & 0xFF, fsym[new] >> 8])
        edits.append((bank, addr, old, new))
    edits.append((7, FIXED_ORG, b'\xFF' * len(fixed_code), fixed_code))
    edits.append((CODE_BANK, BANK_ORG, b'\xFF' * len(bank_code), bank_code))
    for bank, addr, old, new in edits:
        o = off(bank, addr)
        if rom[o:o + len(old)] != old:
            sys.exit(f'bank {bank} ${addr:04X}: expected {old.hex(" ")}, found '
                     f'{rom[o:o + len(old)].hex(" ")} (wrong ROM revision?)')
        rom[o:o + len(new)] = new

    open(dst, 'wb').write(rom)
    print(f'{dst}: fixed code {len(fixed_code)} bytes at ${FIXED_ORG:04X}, '
          f'bank {CODE_BANK} code {len(bank_code)} bytes at ${BANK_ORG:04X}')


if __name__ == '__main__':
    main()
