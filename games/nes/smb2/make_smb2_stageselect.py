"""Build the 'Stage Select' hack of Super Mario Bros. 2 (USA) (Rev 1).nes.

Usage: python make_smb2_stageselect.py "<Super Mario Bros. 2 (USA) (Rev 1).nes>" [output.nes]

On the "PLEASE SELECT PLAYER" screen (shown before every stage) a "WORLD x-y" line now shows the
stage about to be played:
  Up      next stage (7-2 wraps to 1-1)
  Down    previous stage (1-1 wraps to 7-2)
  Select  first stage of the next world (7-x wraps to 1-1)
Left/Right/A pick the character as before. Leaving the stage untouched keeps the original
behaviour exactly.

ROM: iNES, mapper 4 (MMC3), 128 KiB PRG + 128 KiB CHR. $E000-$FFFF is fixed to the last 8 KiB
PRG bank: file offset of CPU address a = 0x10 + 0x1E000 + (a - 0xE000).

What the original does (all in the fixed bank):
  $E419  start of a world: $0531 (stage, 0-19 over the whole game) = $E012[$0635 (world 0-6)],
         $04E7 = same; JSR $E288 (character select), JSR $E1FA (stage start: clears the area,
         entry page and transition variables), JSR $E228 (the "WORLD x-y" title card).
  $E824  next stage of the same world (after the bonus chance): $0635 recomputed from $0531,
         $04E7 = $0531, $04E8/$04E9 (area/page) = $0532/$0533, $04E6/$0534/$04EA = 0, then
         $E435: character select and title card, without $E1FA.
  A lost life goes straight back to the title card: no character select.
  The next stage comes from the finished stage's exit pointer ($F6A1: $0531/$0532 from the
  $051D table), and a world ends when $0531 is the last stage of world $0635 ($E808), so a
  stage picked here carries on normally.
  $E012  first stage of each world: 00 03 06 09 0C 0F 12 14 (world 7 has 2 stages, 20 total).
  $E288  character select. Entry draws the screen, then $E2E5 JMP $E311 (draw the cursor).
         Loop $E2E8: $F5 = buttons pressed this frame (A B Sel St U D L R from bit 7);
         Left/Right move the cursor ($8F) and redraw, otherwise $E2EE JMP $E3A2:
         JSR $EAAD (wait for the NMI, which writes the PPU buffer at $0301) then A confirms
         ($E3B3 JSR $E198 recomputes the stage-in-world $0629 from $0635/$0531) or loop.
  $0301  PPU write buffer: hi, lo, length, bytes..., 0 to end.
  $0602  sound effect queue: 4 = the cursor sound.
  Text tiles: digits $D0-$D9, letters $DA + (c - 'A'), '-' $F4 ($F3 on the title card's CHR bank), blank $FB.

Patches (fixed bank):
  $E2E5  4C 11 E3 -> 4C SS_ENTRY: draw the WORLD line, wait a frame, then JMP $E311.
  $E2EE  4C A2 E3 -> 4C SS_INPUT: Up/Down/Select change the stage: $0531 and $04E7 set, $0635 =
         its world, area/page/transition ($0532-$0534, $04E6, $04E8-$04EA) cleared so the stage
         starts at its beginning (what $E824 leaves for a stage entered at area 0), cursor sound,
         redraw the WORLD line, then JMP $E3A2 as before.
  $ED60  FF... (unused filler $ED53-$EFFF) -> SS_ENTRY / SS_INPUT / SS_DRAW.
The WORLD line is nametable row 7, columns 11-19 ($20EB), the black area above "PLEASE SELECT".
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools', 'common'))
from asm6502 import assemble  # noqa: E402

PRG_SIZE = 0x20000
FIXED = 0x10 + PRG_SIZE - 0x2000  # file offset of $E000
CODE_ORG = 0xED60
CODE_END = 0xF000
NT_ADDR = 0x20EB  # row 7, column 11

SYMBOLS = {
    'STAGE': 0x0531, 'STAGE_INIT': 0x04E7, 'WORLD': 0x0635, 'PRESSED': 0xF5,
    'SFX': 0x0602, 'PPUBUF': 0x0301, 'WORLD_START': 0xE012,
    'WAIT_FRAME': 0xEAB1, 'DRAW_CURSOR': 0xE311, 'SEL_LOOP_END': 0xE3A2,
}

CODE = f"""
SS_ENTRY:
    JSR SS_DRAW
    JSR WAIT_FRAME          ; NMI writes the buffer
    JMP DRAW_CURSOR

SS_INPUT:
    LDA PRESSED
    AND #$2C                ; Select, Up, Down
    BNE ss_change
    JMP SEL_LOOP_END
ss_change:
    LDX STAGE
    LDY WORLD
    LSR A
    LSR A
    LSR A                   ; C = Down, A = Select<<2 | Up
    BCC ss_not_down
    DEX
    BPL ss_set
    LDX #19
    BNE ss_set
ss_not_down:
    LSR A                   ; C = Up
    BCC ss_select
    INX
    CPX #20
    BCC ss_set
    LDX #0
    BEQ ss_set
ss_select:
    LDX WORLD_START+1,Y     ; next world's first stage
    CPX #20
    BCC ss_set
    LDX #0
ss_set:
    STX STAGE
    STX STAGE_INIT
    LDY #0                  ; world = last one whose first stage <= X
ss_world:
    TXA
    CMP WORLD_START+1,Y
    BCC ss_world_done
    INY
    BNE ss_world
ss_world_done:
    STY WORLD
    LDA #0                  ; enter the stage at area 0, page 0
    STA $0532
    STA $0533
    STA $0534
    STA $04E6
    STA $04E8
    STA $04E9
    STA $04EA
    LDA #$04
    STA SFX
    JSR SS_DRAW
    JMP SEL_LOOP_END

SS_DRAW:                    ; "WORLD w-s" into the PPU buffer
    LDX #0
ss_copy:
    LDA ss_text,X
    STA PPUBUF,X
    INX
    CPX #13
    BNE ss_copy
    LDY WORLD
    TYA
    CLC
    ADC #$D1
    STA PPUBUF+9            ; world digit
    LDA STAGE
    SEC
    SBC WORLD_START,Y
    CLC
    ADC #$D1
    STA PPUBUF+11           ; stage digit
    RTS
ss_text:
    .db ${NT_ADDR >> 8:02X}, ${NT_ADDR & 0xFF:02X}, 9
    .db $F0, $E8, $EB, $E5, $DD, $FB, $D1, $F4, $D1   ; WORLD 1-1
    .db $00
"""

PATCHES = [  # (CPU address, original bytes, symbol to jump to)
    (0xE2E5, bytes.fromhex('4C 11 E3'), 'SS_ENTRY'),
    (0xE2EE, bytes.fromhex('4C A2 E3'), 'SS_INPUT'),
]


def off(addr):
    return FIXED + addr - 0xE000


def main():
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(
        os.path.dirname(src) or '.', 'Super Mario Bros. 2 (Stage Select).nes')
    rom = bytearray(open(src, 'rb').read())
    if len(rom) != 0x10 + PRG_SIZE + 0x20000 or rom[:4] != b'NES\x1a' or rom[4:6] != b'\x08\x10':
        sys.exit('Expected the 262,160-byte Super Mario Bros. 2 (USA) (Rev 1) iNES ROM.')

    code, sym = assemble(CODE, CODE_ORG, SYMBOLS)
    if CODE_ORG + len(code) > CODE_END:
        sys.exit(f'code too big: {len(code)} bytes')
    if rom[off(0xE012):off(0xE01A)] != bytes([0, 3, 6, 9, 12, 15, 18, 20]):
        sys.exit('world start table $E012 differs (wrong ROM revision?)')

    edits = [(a, old, bytes([0x4C, sym[n] & 0xFF, sym[n] >> 8])) for a, old, n in PATCHES]
    edits.append((CODE_ORG, b'\xFF' * len(code), code))
    for addr, old, new in edits:
        o = off(addr)
        if rom[o:o + len(old)] != old:
            sys.exit(f'${addr:04X}: expected {old.hex(" ")}, found '
                     f'{rom[o:o + len(old)].hex(" ")} (wrong ROM revision?)')
        rom[o:o + len(new)] = new

    open(dst, 'wb').write(rom)
    print(f'{dst}: code {len(code)} bytes at ${CODE_ORG:04X}-${CODE_ORG + len(code) - 1:04X}')


if __name__ == '__main__':
    main()
