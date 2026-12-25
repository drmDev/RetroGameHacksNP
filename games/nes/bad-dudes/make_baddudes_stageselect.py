"""Build the 'Stage Select' hack of Bad Dudes (USA).nes.

Usage: python make_baddudes_stageselect.py "<Bad Dudes (USA).nes>" [output.nes]

The title screen's 1 PLAYER / 2 PLAYER menu gets a "STAGE n" line below it:
  Right   next stage (7 wraps to 1)
  Left    previous stage (1 wraps to 7)
  Select  1 or 2 players (as before)
  Start   start the game at that stage (as before)
Leaving it at STAGE 1 plays exactly like the original.

ROM: iNES, mapper 4 (MMC3), 128 KiB PRG (sixteen 8 KiB banks) + 128 KiB CHR. $C000-$FFFF is
fixed to banks 14-15. The game maps banks with $F758 (X = MMC3 register 6/7, Y = bank; waits
for $04CD = 0). Every bank's last byte holds its own number: the NMI saves the mapped banks by
reading $9FFF/$BFFF and restores them afterwards, so code may switch banks at any time if it
puts the old ones back.

What the original does:
  Title (bank 6 at $A000, called from the main loop via $C22F, screen state in $02C0):
  $A46D  "PUSH START" stage of the title: on Start ($0225 bit 4) it clears the stage $0109
         ($A4A2), $0108 and moves on to the menu.
  $A4A6  the 1 PLAYER / 2 PLAYER menu, every frame: Start -> $A4D8 ($023F = players, $02C0 =
         $0D = character select, and $0109 is clamped to 0 if >= 7: so $0109 is the stage the
         game starts in); Select toggles the cursor ($A51E). Then two controller-2 cheat checks
         ($AE9D) that busy-wait until any controller-1 button is pressed, so the menu only runs
         once per press. Up/Down/Left/Right are not used.
  The menu text is 8x16 sprites from CHR bank $58 (R5, tiles $C1-$FF, palette 3); the bank has
  every glyph needed: S $E5, T $E3, A $D1, G $E7, E $D5, digits 1 $DB, 2 $DD, 3 $EB, 4 $ED,
  5 $EF, 6 $F1, 7 $F5. OAM buffer $0700; the title uses slots up to $DC, $E0-$FC are free.
  OAM is copied in the NMI only while $0220 is 1-$7F (the menu writes $C0, changes OAM, then
  $40 and waits for the NMI to clear it, $A51E).
  Gameplay starts at stage $0109 (0-6), copied to $02C0 at $C902.

Pads: $0225 = newly pressed buttons of controller 1, ORed in by the NMI and cleared by whoever
uses them (bits: A $80, B $40, Select $20, Start $10, Up $08, Down $04, Left $02, Right $01).

Patches:
  bank 6 $A4B1  AD 25 02 (LDA $0225) -> 20 STAGE_STUB: run the stage menu, then LDA $0225 as
         before (the menu then tests Start as usual).
  fixed $FEDB-$FF2F  FF filler -> FAR (call a routine in bank 9, mapped at $A000 with MMC3
         register 7, and put the old $A000 bank back; works from bank-6 code at $A000 because
         FAR itself is in the fixed bank) and STAGE_STUB.
  bank 9 $B9C3-$BFFE ($A000 mapping of free filler at bank offset $19C3) -> DISPATCH (jump
         table) and STAGE_MENU: Left/Right change
         $0109 (0-6, wrapping) and are cleared from $0225; "STAGE n" is written to OAM slots
         $E0-$F4 at y 175, x 176 (right of the fighters; that row has only 2 other sprites, so 8 per line) and
         copied to the PPU the same way the menu's cursor is.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools', 'common'))
from asm6502 import assemble  # noqa: E402

PRG_SIZE = 0x20000
CHR_SIZE = 0x20000
FIXED_ORG, FIXED_END = 0xFEDB, 0xFF30      # free in bank 15
FAR_BANK = 9
FAR_ORG, FAR_END = 0xB9C3, 0xBFFF          # free in bank 9 when mapped at $A000

SYMBOLS = {
    'STAGE': 0x0109, 'PRESSED': 0x0225, 'OAM_FLAG': 0x0220, 'OAM': 0x0700,
    'SET_BANK': 0xF758, 'BANKA_ID': 0xBFFF,
}

STAGE_Y = 175
STAGE_X = 176
GLYPHS = {'S': 0xE5, 'T': 0xE3, 'A': 0xD1, 'G': 0xE7, 'E': 0xD5}
DIGITS = [0xDB, 0xDD, 0xEB, 0xED, 0xEF, 0xF1, 0xF5]  # '1'-'7'

FIXED_CODE = """
FAR:                        ; A = routine number in bank 9's DISPATCH table
    TAX
    LDA BANKA_ID            ; bank now at $A000
    PHA
    TXA
    PHA
    LDX #7
    LDY #FAR_BANK
    JSR SET_BANK
    PLA
    JSR DISPATCH
    PLA
    TAY
    LDX #7
    JMP SET_BANK

STAGE_STUB:                 ; bank 6 $A4B1, was LDA $0225
    LDA #0
    JSR FAR
    LDA PRESSED
    RTS
"""


def far_code(routines=(), menu_hook=''):
    oam = []
    for i, ch in enumerate('STAGE'):
        oam.append((STAGE_Y, GLYPHS[ch], 3, STAGE_X + 8 * i))
    oam_bytes = ', '.join(f'${b:02X}' for s in oam for b in s)
    digits = ', '.join(f'${d:02X}' for d in DIGITS)
    table = '\n'.join(f'    .db <{r}-1, >{r}-1' for r in ('STAGE_MENU',) + tuple(routines))
    hook = f'\n    JSR {menu_hook}' if menu_hook else ''
    return f"""
DISPATCH:                   ; A = routine number
    ASL A
    TAX
    LDA far_table+1,X
    PHA
    LDA far_table,X
    PHA
    RTS
far_table:
{table}

STAGE_MENU:{hook}
    LDA PRESSED
    AND #$01                ; Right
    BEQ sm_left
    INC STAGE
sm_left:
    LDA PRESSED
    AND #$02                ; Left
    BEQ sm_wrap
    DEC STAGE
sm_wrap:
    LDA STAGE
    BPL sm_hi
    LDA #6                  ; below 1 -> 7
sm_hi:
    CMP #7
    BCC sm_store
    LDA #0                  ; above 7 -> 1
sm_store:
    STA STAGE
    LDA PRESSED
    AND #$FC                ; Left/Right used
    STA PRESSED

    LDA #$C0                ; no OAM copy while it changes
    STA OAM_FLAG
    LDX #0
sm_copy:
    LDA sm_oam,X
    STA OAM+$E0,X
    INX
    CPX #20
    BNE sm_copy
    LDA #{STAGE_Y}
    STA OAM+$F4
    LDX STAGE
    LDA sm_digits,X
    STA OAM+$F5
    LDA #3
    STA OAM+$F6
    LDA #{STAGE_X + 48}
    STA OAM+$F7
    LDA #$40                ; copy OAM at the next NMI and wait for it
    STA OAM_FLAG
sm_wait:
    LDA OAM_FLAG
    BNE sm_wait
    RTS
sm_oam:
    .db {oam_bytes}
sm_digits:
    .db {digits}
"""


# (bank, CPU address, original bytes, new bytes or a symbol to JSR to)
PATCHES = [
    (6, 0xA4B1, bytes.fromhex('AD 25 02'), 'STAGE_STUB'),
]


def off(bank, addr):
    if addr >= 0xC000:
        return 0x10 + 0x1C000 + (addr & 0x3FFF)
    return 0x10 + bank * 0x2000 + (addr & 0x1FFF)


def check_rom(rom):
    if len(rom) != 0x10 + PRG_SIZE + CHR_SIZE or rom[:4] != b'NES\x1a' or rom[4:6] != b'\x08\x10' \
            or (rom[6] >> 4 | rom[7] & 0xF0) != 4:
        sys.exit('Expected the 262,160-byte Bad Dudes (USA) iNES ROM (mapper 4).')


def write(rom, bank, addr, old, new):
    o = off(bank, addr)
    if rom[o:o + len(old)] != old:
        sys.exit(f'bank {bank} ${addr:04X}: expected {old.hex(" ")}, found '
                 f'{rom[o:o + len(old)].hex(" ")} (wrong ROM revision?)')
    rom[o:o + len(new)] = new


def apply(rom, far_extra='', routines=(), fixed_extra=(), patches=(), symbols=None, fixed_tail='',
          far=(FAR_BANK, FAR_ORG, FAR_END), menu_hook=''):
    """Patch rom (bytearray) in place.

    The co-op hack builds on this: far_extra is more bank-9 code (assembled after STAGE_MENU),
    routines names its entry points (FAR numbers 1, 2, ... in that order), fixed_tail is more
    code after FAR in the $FEDB region, fixed_extra is a list of (org, end, original bytes,
    source) for other fixed-bank regions (assembled in that order, each seeing the symbols of
    the ones before it, so later regions may call earlier ones), patches are
    more (bank, addr, old, new) edits, symbols more RAM/ROM names. Returns all symbols and the
    code sizes. far = (bank, org, end) moves the bank-switched code ($A000-$BFFF bank: its
    last byte must be its own number, which the NMI reads to restore it). menu_hook names a
    routine STAGE_MENU calls first, every title-menu frame.
    """
    far_bank, far_org, far_end = far
    syms = dict(SYMBOLS, FAR_BANK=far_bank, **(symbols or {}))
    # bank 9 first: the fixed code calls DISPATCH
    far, far_syms = assemble(far_code(routines, menu_hook) + far_extra, far_org, syms)
    if far_org + len(far) > far_end:
        sys.exit(f'bank {far_bank} code too big: {len(far)} bytes')
    syms['DISPATCH'] = far_syms['DISPATCH']
    extra_sizes = []
    fixed_src = FIXED_CODE + fixed_tail
    _, extra_syms = assemble(FIXED_CODE, FIXED_ORG, syms)  # FAR etc.: same address with a tail
    for org, end, old, src in fixed_extra:
        code, more = assemble(src, org, dict(syms, **extra_syms))
        if org + len(code) > end:
            sys.exit(f'fixed-bank code at ${org:04X} too big: {len(code)} bytes')
        write(rom, 14 if org < 0xE000 else 15, org, old[:len(code)], code)
        extra_syms.update(more)
        extra_sizes.append(len(code))
    fixed, fixed_syms = assemble(fixed_src, FIXED_ORG, dict(syms, **extra_syms))
    if FIXED_ORG + len(fixed) > FIXED_END:
        sys.exit(f'fixed-bank code too big: {len(fixed)} bytes')
    all_syms = {**far_syms, **extra_syms, **fixed_syms}
    sizes = [len(fixed), len(far)] + extra_sizes

    write(rom, far_bank, far_org, b'\xFF' * len(far), far)
    write(rom, 15, FIXED_ORG, b'\xFF' * len(fixed), fixed)
    for bank, addr, old, new in list(PATCHES) + list(patches):
        if isinstance(new, str):  # 'NAME' = JSR NAME, 'JMP NAME' = JMP NAME
            op, name = (0x4C, new[4:]) if new.startswith('JMP ') else (0x20, new)
            t = all_syms[name]
            new = bytes([op, t & 0xFF, t >> 8]) + b'\xEA' * (len(old) - 3)
        write(rom, bank, addr, old, new)
    return all_syms, sizes


def main():
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(
        os.path.dirname(src) or '.', 'Bad Dudes (Stage Select).nes')
    rom = bytearray(open(src, 'rb').read())
    check_rom(rom)
    _, (nfixed, nfar) = apply(rom)
    open(dst, 'wb').write(rom)
    print(f'{dst}: {nfixed} bytes at ${FIXED_ORG:04X}, {nfar} bytes in bank {FAR_BANK} at ${FAR_ORG:04X}')


if __name__ == '__main__':
    main()
