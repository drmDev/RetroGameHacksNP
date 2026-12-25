"""Build the SA-1 version of Super Star Wars (USA) (Rev 1).sfc.

Usage: python make_ssw_sa1.py "<Super Star Wars (USA) (Rev 1).sfc>" [output.sfc] [--fastrom]

--stage=n (tests): the title's stage select starts at stage n.
--fastrom keeps the game's 3.58 MHz ROM access (MEMSEL) for emulator equivalence tests: with the
same S-CPU timing as the original, RAM must match the original frame for frame
(tools/ssw/trace/equiv.lua / equiv.py).

Goal: run the game logic on the cartridge's SA-1 CPU (10.74 MHz) to remove the slowdown.
The work goes in milestones (see SA1_PLAN.md); this script holds the ones done so far.

Also a title stage select: Left/Right on the title menu pick the stage to start at (see
stage_select below: hooks $81D6FB and $809DEA, code at $A0:E000, choice in I-RAM $31C0).

Milestone 1, SA-1 shell: the cartridge becomes an SA-1 board, the game still runs entirely on
the S-CPU and the SA-1 CPU is held in reset. The game must play exactly as before.

ROM: LoROM, 1 MiB, map mode $30 (FastROM), no SRAM. Code runs in banks $80-$9F (reset at
$00:8002 jumps to $80:801C). File offset of SNES address a = (a >> 16 & 0x7F) * 0x8000 + (a & 0x7FFF).

SA-1 mapping: the Super MMC registers choose which 1 MiB block of ROM appears in each LoROM
quarter: CXB $2220 -> banks $00-$1F, DXB $2221 -> $20-$3F, EXB $2222 -> $80-$9F, FXB $2223 ->
$A0-$BF (bits 0-2 = block, bit 7 = 1: the LoROM quarter uses that block; 0: the quarter shows
its default block 0/1/2/3). At power-on $80-$9F show block 2, so the game's own banks need
EXB = $80 before the reset code's JML $80801C. The ROM grows to 2 MiB; block 1 (file
$100000-$1FFFFF) holds new code, at $20:8000 (default DXB) and $A0:8000 (FXB = $81).

Patches:
  file $100000-$1FFFFF  new, filled with $FF; BOOT at $20:8000 (file $100000).
  $7FD5  30 -> 23     map mode: SA-1, slow ROM (the S-CPU may not use 3.58 MHz ROM access on
                      an SA-1 board, per nocash fullsnes)
  $7FD6  00 -> 34     cartridge type: ROM + SA-1 + RAM
  $7FD7  0A -> 0B     ROM size 2 MiB
  $7FD8  00 -> 07     BW-RAM 128 KiB (room for an image of WRAM $7E/$7F in later milestones)
  $7FDC  checksum recomputed.
  $00:8002  78 D8 18 FB (SEI CLD CLC XCE) -> 5C 00 80 20 (JML BOOT). BOOT does SEI CLD CLC XCE,
            waits ~5000 cycles (BizHawk 2.9.1's bsnes core crashes on SA-1 register or I-RAM
            writes right after power-on), sets CXB=$80 DXB=$81 EXB=$80 FXB=$81, keeps the SA-1
            in reset (CCNT $2200 = $20), clears BW-RAM $40:0000-$41:FFFF (the game's RAM from
            milestone 2 on: emulators save BW-RAM to a file and reload it at power-on, and the
            warm-reset signature $0100 = $D342 left there made the game skip its title set-up;
            a soft Reset now replays the intro too)
            and returns to $00:8006 (REP #$30, the rest of the
            original reset, which sets every register it needs).
  $00:81CE  A9 01 -> A9 00  (LDA #$01 / STA $420D: MEMSEL stays 0, slow ROM access).
"""
import os
import sys
import zlib
import hashlib

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools', 'common'))
from asm65816 import assemble  # noqa: E402

ORIG_SIZE = 0x100000
ORIG_CRC = 0xBE47F6C6
NEW_SIZE = 0x200000
BOOT = 0x208000


def off(a):
    return ((a >> 16) & 0x7F) * 0x8000 + (a & 0x7FFF)


def patch(rom, addr, old, new, file_offset=False):
    o = addr if file_offset else off(addr)
    if rom[o:o + len(old)] != old:
        raise SystemExit(f'{addr:06X}: expected {old.hex(" ")}, found {rom[o:o + len(old)].hex(" ")} '
                         '(wrong ROM revision?)')
    rom[o:o + len(new)] = new


BOOT_SRC = '''
; reset: native mode, map the game's banks, keep the SA-1 in reset, back to the original reset
        SEI
        CLD
        CLC
        XCE
        REP #$30
        LDX #$0400      ; BizHawk 2.9.1 (bsnes core) crashes on an SA-1 register or I-RAM write
dly:    DEX             ; in the first ~1000 cycles after power-on; wait ~5000 cycles first
        BNE dly
        SEP #$30
        LDA #$80
        STA $2220       ; CXB: $00-$1F = block 0
        STA $2222       ; EXB: $80-$9F = block 0 (the game's FastROM banks)
        LDA #$81
        STA $2221       ; DXB: $20-$3F = block 1 (new code)
        STA $2223       ; FXB: $A0-$BF = block 1
        LDA #$80
        STA $2226       ; SBWE: S-CPU may write BW-RAM
        STZ $2224       ; BMAPS: $6000-$7FFF = BW-RAM block 0
        LDA #$FF
        STA $2229       ; SIWP: S-CPU may write all of I-RAM
        LDX #$3F
clr:    STZ $3100,X     ; mailboxes
        DEX
        BPL clr
        LDA #START_STAGE
        STA $31C0       ; title stage select: stage 1 (see STAGE_SEL; --stage=n for tests)
        STZ $31C1
        LDA #$01
        STA $3000       ; I-RAM[0] = 1: what the SA-1 reads at $00:0000 (CPU id)
        LDA #$00
        STA $7E0000     ; WRAM[0] = 0: what the S-CPU reads there
        LDA #$5C
        STA $3010       ; SA-1 reset vector -> $3010: JML sa1_entry
        LDA #<SA1_ENTRY
        STA $3011
        LDA #>SA1_ENTRY
        STA $3012
        LDA #^SA1_ENTRY
        STA $3013
        LDA #$10
        STA $2203       ; CRV
        LDA #$30
        STA $2204
        LDA #$14
        STA $2205       ; CNV: SA-1 NMI -> $3014 (only the --sample build enables it)
        LDA #$30
        STA $2206
        REP #$30
        LDA #$003F      ; copy the S-CPU's wait loop to WRAM (milestone 3)
        LDX #!WW_ROM
        LDY #!WW_RAM
        MVN ^WW_ROM,^WW_RAM
        SEP #$20        ; clear BW-RAM $40-$41 (the game's RAM since milestone 2): emulators keep
        LDA #$00        ; it in a save file, and the game takes $0100 = $D342 left there for a
        STA $400000     ; warm reset (skips its title set-up). A console's WRAM never holds that
        STA $410000     ; at power-on.
        REP #$20
        LDA #$FFFE
        LDX #$0000
        LDY #$0001
        MVN $40,$40
        LDA #$FFFE
        LDX #$0000
        LDY #$0001
        MVN $41,$41
        SEP #$30
        LDA #$00
        PHA
        PLB             ; DB = 0 again (MVN set it)
        LDA #SA1_CCNT
        STA $2200       ; CCNT: start the SA-1 (or keep it in reset)
        JML $008006     ; REP #$30 / LDA #$1FFF / TCS ... as before
'''


# ---------------------------------------------------------------------------------------------
# Milestone 2: WRAM -> BW-RAM. Phase AB: WRAM $7E:2000-$FFFF -> BW-RAM $40:2000-$FFFF and
# $7F:0000-$FFFF -> $41:0000-$FFFF; WRAM $0000-$1FFF stays where it is until phase C.

# long operands (opcode + 3-byte address, bank byte at pc+3): every one in the code map is
# $7E:2000+ or $7F
LONG_SITES = """
    808272 808283 808294 808395 8083AC 808404 80841B 80F2F1 80F2FA 80F303
    819A73 819A77 819A7B 819A7F 819A83 819A87 819A8B 819A8F 819A93 819A97
    819A9B 819A9F 819B1D 819B21 819B26 819B2E 819BA1 819BA5 819BAA 819BB2
    819C25 819C29 819C2E 819C36 819CA5 819CA9 819CAE 819CB6 81AF68 81BC36
    81BC48 81BC51 81BC5D 81BC78 81BCD2 81BCDF 81BCE7 81BD31 81BD9D 81BDA4
    81BDBB 81BDD2 81BDDD 81C25D 81C273 81C27F 81C28F 81C2AE 81C2B4 81C2C3
    81C2D3 81C2DE 81C2E8 81C2F2 81C311 81C317 81C320 81C328 81C330 81C372
    81C43C 81C446 81C4F2 81C55D 81CD33 81CD3D 81CD47 81CD51 81CD5B 81CD65
    81CD6F 81CD79 81CD83 81CD8D 81CD97 81CDA1 81CDAB 81CDB5 81CDBF 81CDC9
    81CE12 81CE1F 81CE2C 81CE39 81CE46 81CE53 81CE60 81CE6D 81CE7A 81CE87
    81CE94 81CEA1 81CEAE 81CEBB 81CEC8 81CED5 81E81E 81E82A 81E919 81E92A
    81E937 81E93D 828201 828205 828273 82829F 828474 82847C 82867C 828694
""".split()

# immediates that are WRAM bank bytes (pointer banks, DMA/HDMA source banks): pc:original bytes;
# each 7E/7F byte of the immediate is a bank. Not banks (left alone): $808948 (MVN count $7F), $809A4A/$809A66
# (APU command $7F01), $80AA49, $80EE58, $80F480, $81C243/$81C257/$81C3BD/$81C47C/$81C4BF/
# $81C57A (index $7E), $81E683, $82D43F, $82D68C, every AND/ADC/SBC/ORA #$7F.. and every CMP #$7F..
# except $81BC4C (CMP #$007F: the sprite cache drops entries in bank $7F above a new region
# start, $81BC3F; missed, stale sprites in stage 12 recursed in the sprite builder $81C024
# until the stack ran over RAM)
BANK_IMM = """
    808909:a27e  808923:a27e  80893D:a27e  80896C:a27e  808986:a27e
    8089A0:a27e  8089BA:a27e  8089D4:a27e  8089EE:a27e  809EC5:a97e
    80F76A:a97f00  80F7B1:a97f00  80F859:a97f00  80F89A:a97f00  80F9D5:a97e00
    818896:a97f  8188A4:a97f00  81949F:a97f00  81968A:a97f  81969A:a97f
    819EBC:a97e  819ED1:a97f  819F22:a97f  81AA0D:a97e00  81AA42:a97e00
    81AA7D:a97e00  81AC13:a97e  81AC21:a97e  81AF93:a97f  81AFB7:a07e7f
    81AFE2:a97f  81AFF8:a07e7f  81B00A:a07e7f  81B01A:a97e  81B0D7:a97f
    81B0E3:a97f00  81B8C4:a97e  81B9E0:a97e  81BA95:a97f00  81BABF:a97f00
    81BAF1:a97f00  81BB13:a97f  81BB41:a97f00  81C4BA:a9007e  81C82D:a9007e
    81BC4C:c97f00  81CB7D:a97f  81CBA5:a97f00  81CBD3:a97f  81CCEE:a97f  81CDE1:a97f00  81D311:a97f
    81D0D7:a97f  81DE1F:a97f  81DE3C:a97f00  82810B:a97e  828129:a97e
    828210:a07e00  82821E:a07e00  828542:a27e00  8285A6:a27e00  828900:a97e
    828911:a27e00  9FCA33:a27e  9FC9D6:a97e00
""".split()

# ROM data holding WRAM banks: (address, original bytes, new bytes)
DATA = [(0x81BC0A, '7E 00 7F 00', '40 00 41 00')]   # banks of the two map buffers ($81BD93)

# block moves (MVN op dst src): phase AB maps bank $7E -> $40; phase C also the system banks of
# moves whose X/Y are low WRAM addresses ($80:1D9F player data, $0000-$1F81 clears, OAM buffer
# $0124, $00:1DBF) -> $40. (pc, original, phase AB, phase C)
MOVES = [(0x808951, '54 7E 80', '54 40 80', '54 40 80'),   # HDMA tables from ROM
         (0x808A15, '54 7E 80', '54 40 80', '54 40 80'),
         (0x80EE8A, '54 7E 80', '54 40 80', '54 40 40'),
         (0x80EED9, '54 80 7E', '54 80 40', '54 40 40'),
         (0x80F243, '54 7E 80', '54 40 80', '54 40 40'),
         (0x80F295, '54 7E 80', '54 40 80', '54 40 40'),
         (0x80F371, '54 80 7E', '54 80 40', '54 40 40'),
         (0x81D553, '54 7E 80', '54 40 80', '54 40 40'),
         (0x80EE98, '54 00 90', '54 00 90', '54 40 90')]   # ROM -> $00:1DBF

# Phase C: WRAM $0000-$1FFF -> BW-RAM $40:0000-$1FFF, seen in every system bank at $6000-$7FFF.
# Absolute operands < $2000 get +$6000 (list in sa1_lowram.txt), the direct page moves to $6000
# and the stack to $7FFF. Pointer values into low WRAM are left as they are (a pointer can't
# tell): the sites that use 16-bit pointers to low WRAM run with DB = $40 instead.
DP = 0x3200        # the direct page ($0000-$00FF): I-RAM, fast for the SA-1 (both CPUs see it)
LOWRAM_LIST = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sa1_lowram.txt')
PHASE_C = [
    # MVN $80,80 moves within low WRAM with no PLB after them (MVN leaves DB = its destination
    # bank, so they keep bank $80 and their X/Y addresses get +$6000 instead)
    (0x809BDD, 'A2 00 00', 'A2 00 32'),     # direct page clear: X = $0000 (-> I-RAM $3200)
    (0x809BE0, 'A0 01 00', 'A0 01 32'),     #                    Y = $0001
    (0x809BEC, 'A2 24 01', 'A2 24 61'),     # RAM clear: X = $0124
    (0x809BEF, 'A0 25 01', 'A0 25 61'),     #            Y = $0125
    (0x80E078, '69 24 01', '69 24 61'),     # OAM buffer move: X = $0124 + n, Y = X + 4
    # DMA sources in low WRAM, bank $00: address +$6000
    (0x80DEA4, 'A9 24 01', 'A9 24 61'),     # NMI OAM DMA from $0124
    (0x80F420, 'A9 9F 1D', 'A9 9F 7D'),     # CGRAM DMA from $1D9F (palette)
    (0x80F444, 'A9 9F 1E', 'A9 9F 7E'),     # CGRAM DMA from $1E9F
    (0x819544, 'A9 34 00', 'A9 34 32'),     # DMA from $0034 (direct page: I-RAM $3234)
    (0x819574, 'A9 35 00', 'A9 35 32'),     # DMA from $0035
    (0x008008, 'A9 FF 1F', 'A9 FF 7F'),     # reset: stack $1FFF -> $7FFF
    (0x00800C, 'A9 00 00', 'A9 00 32'),     # reset: D = $3200 (I-RAM, see DP below)
    (0x809EEA, 'A9 FF 1F', 'A9 FF 7F'),     # main loop: stack reset
]
# script commands reading/writing low WRAM through a 16-bit pointer at $4E: the instructions
# move into stubs that set DB = $40 around the access (pc, original bytes, stub source; M=16)
# (pointers below $0100 are direct page variables, now in I-RAM at DP: those take $00:DP + ptr)
SETDB = 'PHB\n PEA $4040\n PLB\n PLB\n'


def dp_guard(n, dp_text, ram_text):
    """stub body: dp_text when the pointer at $4E is below $0100 (X = the pointer, saved),
    else ram_text; C is kept (the test uses AND)."""
    return (f'LDA $4E\n AND #$FF00\n BNE g{n}_r\n PHX\n LDX $4E\n {dp_text}\n BRA g{n}_e\n'
            f'g{n}_r: {ram_text}\ng{n}_e:')


DB_STUBS = [
    (0x80DB67, 'B2 4E 85 F4', dp_guard(0, f'LDA ${DP:06X},X\n PLX\n STA $F4\n ORA #$0000',
                                       SETDB + 'LDA ($4E)\n PLB\n STA $F4\n ORA #$0000')),
    (0x80DB76, 'A5 F4 92 4E', dp_guard(1, f'LDA $F4\n STA ${DP:06X},X\n PLX\n ORA #$0000',
                                       'LDA $F4\n ' + SETDB + 'STA ($4E)\n PLB\n ORA #$0000')),
    (0x80DB9D, 'B2 4E 25 F4 85 F4', dp_guard(2, f'LDA ${DP:06X},X\n PLX\n AND $F4\n STA $F4',
                                             SETDB + 'LDA ($4E)\n PLB\n AND $F4\n STA $F4')),
    (0x81931D, 'A5 F4 92 4E', dp_guard(3, f'LDA $F4\n STA ${DP:06X},X\n PLX\n ORA #$0000',
                                       'LDA $F4\n ' + SETDB + 'STA ($4E)\n PLB\n ORA #$0000')),
    # option/title menu controls: the routine at $81D914 reads the button setting through a
    # pointer at $51 ($0104-$010A)
    (0x81D91B, 'B2 51 C9 80 00', SETDB + 'LDA ($51)\n PLB\n CMP #$0080'),
    # VRAM fill: TSX / INX / STA $4302 with A = $0009 (the DMA mode): the fixed source byte is
    # $00:0009 (as the original does; it looks meant to be the pushed value at S+1) -> $00:3209
    (0x809BC7, 'E8 8D 02 43', 'INX\n CLC\n ADC #$3200\n STA $4302'),
]

# routines rewritten whole in block 1: the ROM address gets JML to the new code, which leaves
# with its own JML. (pc, original bytes, new code; M=X=16)
# $81DF12: the title and option menus step a setting up or down (Up/Down, Left/Right) through
# the pointer A: $050A (title cursor: START GAME / OPTION MENU), $0102-$011C, $0868-$08FB,
# $0985 (stage), $0A79, $0034 (direct page). With DB = $80 its LDA/STA ($4E) reached WRAM, not
# the relocated RAM, so the title cursor never moved. The copy uses DB = $40, or $00 with the
# pointer + DP for a direct page variable, and puts $4E back.
JML_STUBS = [
    (0x81DF12, '85 4E 86 95', f'''
        STA $4E
        STX $95
        STY $97
        LDA $6522
        BNE mn_go
        LDA $6524
        BNE mn_go
        JML $81DF22     ; RTS
mn_go:  PHB
        LDA $4E
        PHA
        AND #$FF00
        BNE mn_hi
        LDA $4E
        CLC
        ADC #${DP:04X}
        STA $4E
        PEA $0000
        BRA mn_db
mn_hi:  PEA $4040
mn_db:  PLB
        PLB
        LDA $006522
        BNE mn_dec
        LDA ($4E)       ; $0524 pressed: up, wrapping to X at Y
        INC
        CMP $97
        BCC mn_st
        LDA $95
        BRA mn_st
mn_dec: LDA ($4E)       ; $0522 pressed: down, wrapping to Y - 1 below 0 or X
        DEC
        BMI mn_wr
        CMP $95
        BCS mn_st
mn_wr:  LDA $97
        DEC
mn_st:  STA ($4E)
        PLA
        STA $4E
        PLB
        JML $81DF3C     ; STZ $086C / sound / RTS
'''),
]

# pointer banks read from script data: the instructions are moved into a stub that maps the
# bank (JSR XBANK) before storing it. (pc, original bytes, stub source)
DATA_BANKS = [
    (0x80D560, 'B7 4B 85 40', 'LDA [$4B],Y\n JSR xbank\n STA $40'),
    (0x818486, 'B7 4B 85 40', 'LDA [$4B],Y\n JSR xbank\n STA $40'),
    (0x819279, 'B7 4B 85 40', 'LDA [$4B],Y\n JSR xbank\n STA $40'),
    (0x81AEB1, 'B7 51 9D BA 03', 'LDA [$51],Y\n JSR xbank\n STA $03BA,X'),
    (0x81AF52, 'B7 51 9D BA 03', 'LDA [$51],Y\n JSR xbank\n STA $03BA,X'),
    (0x81B086, 'B7 51 9D BA 03', 'LDA [$51],Y\n JSR xbank\n STA $03BA,X'),
    (0x81B0B9, 'B7 51 9D BA 03', 'LDA [$51],Y\n JSR xbank\n STA $03BA,X'),
]
STUBS = 0xA08100    # block 1, after BOOT

XBANK_SRC = '''
; A low byte $7E -> $40, $7F -> $41; any M width; A's other byte and the flags are kept (the
; caller just loaded A, and the new bank is nonzero like the old one)
xbank:  PHP
        SEP #$20
        CMP #$7E
        BCC xb_end
        CMP #$80
        BCS xb_end
        SBC #$3D        ; C = 0 here: A - $3E
xb_end: PLP
        RTS
'''


def lift(rom, start, end, m=0, x=0):
    """Assembler text of the straight-line code start..end (as the ROM is now): for copies of
    original code that one CPU runs from the new bank."""
    import d65
    d65.ROM = bytes(rom)
    lines, a = [], start
    while a < end:
        out = []
        d65.dis(a, 1, m, x, out=out.append)
        f = out[0].split()
        n = len(bytes.fromhex(out[0][8:20].strip()))
        name = out[0][21:39].split()[0]
        assert name not in ('JSR', 'JMP', 'BRA', 'BRL', 'RTS', 'RTL') and not name.startswith('B') or \
            name in ('BIT',), f'{a:06X}: {name} in lifted code'
        lines.append('        ' + out[0][21:39].strip())
        m, x = int(f[-2][1]), int(f[-1][1])
        if name == 'REP':
            v = rom[off(a) + 1]
            m, x = (0 if v & 0x20 else m), (0 if v & 0x10 else x)
        if name == 'SEP':
            v = rom[off(a) + 1]
            m, x = (1 if v & 0x20 else m), (1 if v & 0x10 else x)
        a += n
    assert a == end
    return '\n'.join(lines)


def relocate(rom, phase='c'):
    for t in LONG_SITES:
        a = int(t, 16)
        o = off(a)
        if rom[o] not in (0xAF, 0xBF, 0x8F, 0x9F, 0x0F, 0x1F, 0x2F, 0x3F, 0x4F, 0x5F, 0x6F, 0x7F,
                          0xCF, 0xDF, 0xEF, 0xFF) or rom[o + 3] not in (0x7E, 0x7F):
            raise SystemExit(f'{a:06X}: not a long WRAM operand: {rom[o:o + 4].hex(" ")}')
        if rom[o + 3] == 0x7E and rom[o + 2] < 0x20:
            raise SystemExit(f'{a:06X}: low WRAM long operand')
        rom[o + 3] -= 0x3E
    for t in BANK_IMM:
        a, old = t.split(':')
        old = bytes.fromhex(old)
        new = old[:1] + bytes(b - 0x3E if b in (0x7E, 0x7F) else b for b in old[1:])
        if old[0] not in (0xA9, 0xA2, 0xA0, 0xC9) or new == old:
            raise SystemExit(f'{a}: not a bank immediate: {old.hex(" ")}')
        patch(rom, int(a, 16), old, new)
    for a, old, new in DATA:
        patch(rom, a, bytes.fromhex(old), bytes.fromhex(new))
    for a, old, ab, c in MOVES:
        patch(rom, a, bytes.fromhex(old), bytes.fromhex(c if phase == 'c' else ab))
    stubs = list(DATA_BANKS)
    if phase == 'c':
        stubs = [(a, old, body.replace('$03BA', '$63BA')) for a, old, body in stubs] + DB_STUBS
        moved = {a + k for a, old, _ in stubs for k in range(len(bytes.fromhex(old)))}
        for line in open(LOWRAM_LIST):
            if line.startswith('#') or not line.strip():
                continue
            t = line.split()
            a, old = int(t[0], 16), bytes.fromhex(''.join(t[1:4]))
            v = int.from_bytes(old[1:], 'little')
            assert v < 0x2000
            if a in moved:      # moved into a stub, which has the new operand
                continue
            patch(rom, a, old, old[:1] + (v + (DP if v < 0x100 else 0x6000)).to_bytes(2, 'little'))
        for a, old, new in PHASE_C:
            patch(rom, a, bytes.fromhex(old), bytes.fromhex(new))
    jml = JML_STUBS if phase == 'c' else []
    src = XBANK_SRC
    for i, (a, old, body) in enumerate(stubs):
        src += f' .a16\n .i16\nstub{i}: {body}\n RTL\n'
    for i, (a, old, body) in enumerate(jml):
        src += f' .a16\n .i16\njstub{i}: {body}\n'
    code, syms = assemble(src, STUBS, m=0, x=0)
    patch(rom, STUBS, b'\xFF' * len(code), code)
    for i, (a, old, body) in enumerate(stubs):
        old = bytes.fromhex(old)
        s = syms[f'stub{i}']
        patch(rom, a, old, bytes([0x22, s & 0xFF, (s >> 8) & 0xFF, s >> 16]) + b'\xEA' * (len(old) - 4))
    for i, (a, old, body) in enumerate(jml):
        s = syms[f'jstub{i}']
        patch(rom, a, bytes.fromhex(old), bytes([0x5C, s & 0xFF, (s >> 8) & 0xFF, s >> 16]))


# ---------------------------------------------------------------------------------------------
# Milestone 3: the gameplay frame routine runs on the SA-1.
#
# The S-CPU keeps the boot, the main loop, the NMI/IRQ and every mode except gameplay. The main
# loop's call of the mode's frame routine (JSR ($9D38,X) at $809F3D) goes through FRAME_STUB:
# for the modes in OFFLOAD it asks the SA-1 to make the call and waits (serving the SA-1's own
# requests meanwhile); otherwise it calls the routine itself. All game RAM is BW-RAM since
# milestone 2, at the same addresses for both CPUs.
#
# Calls between the CPUs go through a mailbox in I-RAM ($3100, the same address for both):
#   +0 request, +2 done, +4 target (24 bits), +7 kind (0: ends in RTS, 1: RTL),
#   +8 A, +A X, +C Y, +E P, +F DB.     $3100: S-CPU -> SA-1, $3110: SA-1 -> S-CPU.
# The executor pushes a return chain (its RTL return, then for an RTS routine the address of an
# RTL in the routine's bank), loads the registers and JMLs to the target; the registers it ends
# with go back to the caller.
#
# Inside the gameplay frame routine ($808DEE) the demos touch these I/O registers
# (tools/ssw/trace/iotree.lua); the SA-1 can't reach them, so each routine checks which CPU
# runs it ($00:0000 reads I-RAM[0] = 1 on the SA-1, WRAM[0] = 0 on the S-CPU) and, on the
# SA-1, has the S-CPU run it (REMOTE) or uses the SA-1's multiplier ($80CBEB):
#   $809977 APU command (waits on $2142), $80AA9E 16x16 multiply, $80AB31 16/8 divide,
#   $80DE7D random number from the H/V counters, $80CBEB 8x8 multiply (218k calls: native).
# NMI: the S-CPU stops the SA-1 (CCNT $2200 bit 6) from NMI entry to exit, so the NMI never
# runs alongside game logic, as on the original.
M3 = 0xA08400
OFFLOAD = {4, 8, 14, 16}   # $04DA values (main loop mode index) whose frame routine runs on the SA-1
OFFLOAD_PRE = {14}         # ... whose routine from $81AB4B (before the frame routine, $81AC4F) does
WRAM_WAIT = 0x7E8000    # the S-CPU's wait loop, copied to WRAM at boot (WRAM is free since milestone 2)
WRAM_WAIT_ROM = 0xA0F000
WRAM_WAIT_LEN = 0x40
MB_S2A, MB_A2S = 0x3100, 0x3110
SCRATCH = 0x3140        # SA-1 scratch in I-RAM: $3140 divisor, $3142 dividend, $3144 quotient, ...
# Frame cap of the Mode 7 stages (mode 14): the original waits for one NMI per frame and was
# too slow to run under 2-3 vblanks a frame (20-30 fps; demo 2: 2 vblanks 173 times, 3 114,
# 1 once). Its movement is per frame, so at 60 fps the landspeeder ran twice as fast and its
# pace jumped between 1 and 2 vblanks. m7_head now also waits until M7_VBLANKS NMIs have
# passed since the last frame's ($04DC count kept in I-RAM at M7_LAST): a steady 30 fps.
# The X-wing stage (level $14) runs at M7_VBLANKS_XWING (original: 3-4 vblanks, 3.9 on average
# with the fire button held; uncapped here 2.35). The trench (mode 16, original 1-2 vblanks,
# 1.76 on average; uncapped 1.36) waits in frame_stub for TRENCH_VBLANKS, same counter.
M7_VBLANKS = 2
M7_VBLANKS_XWING = 3
XWING_LEVEL = 0x14
TRENCH_MODE = 16
TRENCH_VBLANKS = 2
M7_LAST = 0x0031B0
RTL_IN = {0x80: 0x808001, 0x81: 0x81805E, 0x82: 0x8286F0, 0x9F: 0x9FB62C}
RTS_IN = {0x80: 0x808000, 0x81: 0x818002, 0x82: 0x82813A, 0x9F: 0x9F888C}
RTS80 = RTS_IN[0x80]

# Hooks: (address, bytes there (after the RAM relocation), S-CPU text, SA-1 text).
# Each address becomes JML hk_<address>; the hook checks which CPU runs it ($00:0000 reads
# I-RAM[0] = 1 on the SA-1, WRAM[0] = 0 on the S-CPU) and runs the S-CPU text (the displaced
# instructions, then a JML back) or the SA-1 text. Both texts start with the widths of the hook
# point (.a16 .i16 ...). An SA-1 text is native code, remote(...) (the S-CPU runs the routine
# from the hook address on and the SA-1 waits) or reg_write(...) (the S-CPU does one register
# store). tools/ssw/trace/iosites.py lists the I/O reachable from the offloaded frame routines.


def remote(addr, kind):
    """SA-1: have the S-CPU run addr (a hook address, so the S-CPU takes the original code), then
    return as the routine does: kind 'rts' (in addr's bank) or 'rtl'."""
    bank = addr >> 16
    end = f'JML ${RTS_IN[bank]:06X}' if kind == 'rts' else 'RTL'
    return f'''
        PHP
        PHB
        REP #$30
{save_src(MB_A2S)}
        LDA #${addr & 0xFFFF:04X}
        STA ${MB_A2S + 4:04X}
        LDA #${bank | (0x100 if kind == 'rtl' else 0):04X}
        STA ${MB_A2S + 6:04X}
        JSR wait_s
{load_src(MB_A2S)}
        {end}
'''


def call_s(target):
    """SA-1: have the S-CPU run target (an RTL routine in this bank) with the current registers."""
    return f'''
        PHP
        PHB
        REP #$30
{save_src(MB_A2S)}
        LDA #!{target}
        STA ${MB_A2S + 4:04X}
        LDA #^{target}
        ORA #$0100
        STA ${MB_A2S + 6:04X}
        JSR wait_s
{load_src(MB_A2S)}
'''


def m7_loops():
    """SA-1 version of $819AAA-$819CC9: per line (count $58), q = $08AF / $72 ($71 += $08AD after
    the divisor is read; q = $FFFF when $72 = 0), $08B1 = q, A1 = q * $89.lo >> 8,
    A2 = q * $85.lo >> 8; A2 negated when $87 < 0; s = A1, negated when $8B < 0; at $56 (+4 per
    line): $2C00 = $2F82 = A2, $2C02 = s, $2F80 = -s (tables in $40, was $7E). The scratch $2B-$30
    and Y end as the original's last line leaves them. A dividend >= $8000 (the SA-1 divides
    signed) goes to the S-CPU."""
    return f'''
        .a16
        .i8
        REP #$30
        LDA $68AF
        BPL m7_go
        SEP #$10
{remote(0x819AAA, 'rts')}
m7_go:
        .a16
        .i16
        LDA #$0000
        BIT $87
        BPL m7_f1
        DEC A
m7_f1:  STA $3154
        LDA #$0000
        BIT $8B
        BPL m7_f2
        DEC A
m7_f2:  STA $3156
m7_lp:  LDA #$0001
        STA $2250       ; divide
        LDA $68AF
        STA $2251
        LDA $72
        AND #$00FF
        BNE m7_nz
        JMP m7_dz
m7_nz:  STA $2253
        CLC
        LDA $71
        ADC $68AD
        STA $71
        LDA $2306
        STA $68B1
        STZ $2250       ; multiply
        STA $2251
        LDA $89
        AND #$00FF
        STA $2253
        NOP
        LDA $2307
        STA $3152
        LDA $68B1
        STA $2251
        LDA $85
        AND #$00FF
        STA $2253
        NOP
        LDA $2307
m7_st:  EOR $3154
        SEC
        SBC $3154
        LDX $56
        STA $402C00,X
        STA $402F82,X
        LDA $3152
        EOR $3156
        SEC
        SBC $3156
        STA $402C02,X
        EOR #$FFFF
        INC A
        STA $402F80,X
        TXA
        CLC
        ADC #$0004
        STA $56
        DEC $58
        BNE m7_lp
        ; scratch as the last line leaves it: a = q.lo * $89.lo, b = q.lo * $85.lo
        STZ $2250
        LDA $68B1
        AND #$00FF
        STA $2251
        LDA $89
        AND #$00FF
        STA $2253
        NOP
        LDA $2306
        STA $3152
        LDA $68B1
        AND #$00FF
        STA $2251
        LDA $85
        AND #$00FF
        STA $2253
        NOP
        LDA $2306       ; b
        LDX $3154
        BNE m7_v24
        LDX $3156
        BNE m7_v24
        STA $2F         ; $8B >= 0, $87 >= 0 ($819AC2): words
        LDA $3152
        STA $2B
        JML ${RTS_IN[0x81]:06X}
m7_v24: XBA             ; others: high bytes; Y = b >> 8
        AND #$00FF
        TAY
        SEP #$20
        STA $2E
        LDA $3153
        STA $2C
        REP #$20
        JML ${RTS_IN[0x81]:06X}
m7_dz:  CLC
        LDA $71
        ADC $68AD
        STA $71
        LDA #$FFFF
        STA $68B1
        LDA $89
        JSR m7_ff
        STA $3152
        LDA $85
        JSR m7_ff
        JMP m7_st
m7_ff:  AND #$00FF      ; ($FFFF * m) >> 8
        BEQ m7_ff0
        XBA
        DEC A
m7_ff0: RTS
'''


def native_math():
    return {
        # $80AA9E: $91.l = $95 * $97 (16x16 unsigned); A = $92, X = $97, Y = $96 (8-bit index)
        0x80AA9E: '''
        .a16
        .i16
        PHP
        REP #$20
        SEP #$10
        STZ $91
        STZ $93
        LDA $95
        BEQ n9e_z
        LDA $97
        BEQ n9e_z
        LDA #$0000
        STA $002250     ; MCNT: multiply (signed 16x16)
        LDA $95
        STA $002251
        LDA $97
        STA $002253     ; starts
        NOP
        LDA $002306
        STA $91
        LDA $002308
        BIT $95         ; unsigned: + b << 16 if a < 0, + a << 16 if b < 0
        BPL n9e_1
        CLC
        ADC $97
n9e_1:  BIT $97
        BPL n9e_2
        CLC
        ADC $95
n9e_2:  STA $93
        LDX $97
        LDY $96
        LDA $92
n9e_z:  PLP
        JML $808000
''',
        # $80AAFA: A = A(8) * X(8)
        0x80AAFA: '''
        .a16
        .i16
        SEP #$30
        PHA
        LDA #$00
        STA $002250
        STA $002252
        PLA
        STA $002251
        TXA
        STA $002253
        LDA #$00
        STA $002254
        REP #$30
        NOP
        LDA $002306
        JML $808000
''',
        # $80AB10: A = A / X(8)
        0x80AB10: '''
        .a16
        .i16
        REP #$20
        SEP #$10
        STA $003142
        TXA
        STA $003140
        JSR udiv
        LDA $003144
        REP #$30
        JML $808000
''',
        # $80AB31: $95 = ($91.l / X), both normalized to 16/8 bits, quotient shifted back
        0x80AB31: '''
        .a16
        .i16
        REP #$30
        PHX
        LDX #$0000
        LDA $93
        BEQ nb_45
nb_3b:  INX
        LSR A
        BEQ nb_43
        ROR $91
        BRA nb_3b
nb_43:  ROR $91
nb_45:  LDA $91
        STA $003142
        PLA
nb_4b:  CMP #$0100
        BCC nb_54
        DEX
        LSR A
        BRA nb_4b
nb_54:  STA $003140
        JSR udiv
        STZ $97
        TXA
        BMI nb_70
        BEQ nb_7a
        LDA $003144
nb_68:  ASL A
        ROL $97
        DEX
        BNE nb_68
        BRA nb_77
nb_70:  LDA $003144
nb_73:  LSR A
        INX
        BNE nb_73
nb_77:  STA $95
        JML $808000
nb_7a:  LDA $003144
        STA $95
        JML $808000
''',
        # $818A35 (inside $818A05, RTL): the divide and the rest of the routine
        0x818A35: '''
        .a16
        .i16
        XBA
        STA $003142
        LDA $91
        LDX #$0000
n8a_3e: CMP #$0100
        BCC n8a_47
        INX
        LSR A
        BRA n8a_3e
n8a_47: STA $003140
        JSR udiv
        LDA $003144
        TXY
        BEQ n8a_5f
n8a_5b: LSR A
        DEX
        BNE n8a_5b
n8a_5f: CMP #$0100
        BCC n8a_67
        LDA #$00FF
n8a_67: ASL A
        TAX
        LDA $8AFDF4,X
        STA $97
        JSL $80AA9A
        LDA $93
        LSR A
        CLC
        ADC $95
        RTL
''',
        # $80DE7D: random number from the H counter: the SA-1's own (HCR $2302)
        0x80DE7D: '''
        .a16
        SEP #$20
        LDA $002302
        STA $28
        LDA $002303
        AND #$01
        STA $29
        REP #$20
        LDA $28
        JML $808000
''',
        # $8090CC (mode 16): BG3 vertical scroll $2110 = $34/$35, written by the S-CPU
        0x8090CC: f'''
        .a16
        .i16
        REP #$20
        LDA $34
{call_s('w_2110_2')}
        JML $8090DA
''',
        # $8198FC (mode 14 Mode 7 floor, from $81997E): the S-CPU waits for the NMI and sets the
        # Mode 7 registers (m7_head, as $8198FE-$819975), then the SA-1 builds the tables
        0x8198FC: f'''
        .a16
        .i16
        REP #$30
{call_s('m7_head')}
        JML $819976
''',
        # $819AAA (in $819A20): the 224-line loops of the Mode 7 matrix tables, natively
        0x819AAA: m7_loops(),
        # $81CB15 (stage 12 section switch, from object scripts in the mode 4 frame): nothing to
        # do while $0848 holds A; a new section (graphics DMA between vblank waits) goes to the S-CPU
        0x81CB15: f'''
        .a16
        .i16
        CMP $6848
        BNE hcb15_new
        RTL
hcb15_new:
{remote(0x81CB15, 'rtl')}
''',
    }


HOOKS = [
    # math, native on the SA-1
    (0x80AA9E, '08 C2 20 E2 10', '.a16\n.i16\n PHP\n REP #$20\n SEP #$10\n JML $80AAA3', None),
    (0x80AAFA, 'E2 30 8D 02 42', '.a16\n.i16\n SEP #$30\n STA $4202\n JML $80AAFF', None),
    (0x80AB10, 'C2 20 E2 10', '.a16\n.i16\n REP #$20\n SEP #$10\n JML $80AB14', None),
    (0x80AB31, 'C2 30 DA A2 00 00', '.a16\n.i16\n REP #$30\n PHX\n LDX #$0000\n JML $80AB37', None),
    (0x818A35, 'EB 8D 04 42', '.a16\n.i16\n XBA\n STA $4204\n JML $818A39', None),
    (0x80DE7D, 'E2 20 AD 37 21', '.a16\n SEP #$20\n LDA $2137\n JML $80DE82', None),
    (0x8090CC, 'E2 20 A5 34 8D 10 21 A5 35 8D 10 21 C2 20',
     '.a16\n.i16\n SEP #$20\n LDA $34\n STA $2110\n LDA $35\n STA $2110\n REP #$20\n JML $8090DA', None),
    (0x8198FC, 'C2 30 22 BE A2 80', '.a16\n.i16\n REP #$30\n JSL $80A2BE\n JML $819902', None),
    (0x819AAA, '24 8B 30 0A', '.a16\n.i8\n BIT $8B\n BMI hk819AAA_s1\n JML $819AAE\nhk819AAA_s1:\n JML $819AB8', None),
    # whole routines run by the S-CPU
    (0x809977, '08 E2 20 C2 10', '.a16\n.i16\n PHP\n SEP #$20\n REP #$10\n JML $80997C', 'rts'),   # APU command
    (0x80999C, 'C2 30 A9 0E 00', '.a16\n.i16\n REP #$30\n LDA #$000E\n JML $8099A1', 'rts'),  # APU upload
    (0x8099F1, 'C2 30 AD 03 69', '.a16\n.i16\n REP #$30\n LDA $6903\n JML $8099F6', 'rts'),  # music change
    (0x80A3A8, 'A9 1A 00 20 BE 99', '.a16\n.i16\n LDA #$001A\n PEA $A3AD\n JML $8099BE', 'rts'),  # pause
    (0x809C3B, 'AD 93 79 89 00 20', '.a16\n.i16\n LDA $7993\n BIT #$2000\n JML $809C41', 'rts'),  # debug
    (0x809C01, 'AD 93 79 29 00 10', '.a16\n.i16\n LDA $7993\n AND #$1000\n JML $809C07', 'rts'),  # debug
    (0x81D546, '8D 08 65 8B', '.a16\n.i16\n STA $6508\n PHB\n JML $81D54A', 'rtl'),          # sub-screen
    (0x819CCA, 'C2 30 A5 7F', '.a16\n.i16\n REP #$30\n LDA $7F\n JML $819CCE', 'rtl'),         # mode 8 math
    (0x81B895, 'AD 66 63 48', '.a16\n.i16\n LDA $6366\n PHA\n JML $81B899', 'rts'),
    (0x8288AD, '22 BE A2 80', '.a16\n.i16\n JSL $80A2BE\n JML $8288B1', 'rtl'),
    (0x80F37A, 'A9 20 00 8D AB 79', '.a16\n.i16\n LDA #$0020\n STA $79AB\n JML $80F380', 'rts'),
    # reached from offloaded frames (object script ops at $80D554/$80D571): window and
    # colour-math registers off (also in the landspeeder), the end-of-stage switch $80EBF2
    # (vblank wait, mode 4 clean-up with register writes, then JMP $809E66), and the stage 12
    # section switch $81CB15 (graphics DMA between $4212 polls, which hung the SA-1; native
    # while the section is unchanged). The JSRs to bank $80/$82 return through an RTS there
    # followed by an RTL. Mode inits called from frames come through JMP $809E66 (handled).
    (0x8286B8, '20 BC 86 6B', '.a16\n.i16\n PEA $86EF\n JML $8286BC', 'rtl'),
    (0x80EBF2, '20 C2 A2 22 3C CF 81', '.a16\n.i16\n PHK\n PEA hk80EBF2_r-1\n PEA $8000\n JML $80A2C2\n'
     'hk80EBF2_r:\n JSL $81CF3C\n JML $80EBF9', 'rts'),
    # graphics uploads that wait for vblank on $4212 (which the SA-1 cannot see: it spins
    # forever) and start DMA: whoever calls them, the S-CPU runs them. $81CC30 (a section's
    # graphics, called straight from an object script when the stage 4 boss dies) also turns the
    # screen off and on around the upload.
    # stage 6 Bantha arena (object script natives): its start ($9FCA49) sets up the IRQ split
    # that shows the ground under the Bantha's BG and ends with CLI, which must happen on the
    # S-CPU (on the SA-1 the IRQ never came: no ground); its end ($9FCA40) runs the split
    # routine $80A1F1 directly, which waits on $4212
    (0x9FCA49, '22 78 C4 81', '.a16\n.i16\n JSL $81C478\n JML $9FCA4D', 'rtl'),
    (0x9FCA40, '22 AF CC 81', '.a16\n.i16\n JSL $81CCAF\n JML $9FCA44', 'rtl'),
    (0x81CC30, '22 C9 9F 80', '.a16\n.i16\n JSL $809FC9\n JML $81CC34', 'rtl'),
    (0x809B6B, '20 6F 9B 6B', '.a16\n.i16\n PEA $8000\n JML $809B6F', 'rtl'),
    (0x8194FD, 'BD 7A 63 F0 27', '.a16\n.i16\n LDA $637A,X\n BNE hk8194FD_n\n JML $819529\n'
     'hk8194FD_n:\n JML $819502', 'rts'),
    # stage 13 tractor beam boss: object script natives (op $23) that set the BG2 tilemap
    # base ($2108) after a section switch and a frame wait; the S-CPU runs them.
    (0x9FD25E, 'A9 F2 00 22 59 CE 80', '.a16\n.i16\n LDA #$00F2\n JSL $80CE59\n JML $9FD265', 'rtl'),
    (0x9FC7F3, 'E2 20 A9 0B', '.a16\n.i16\n SEP #$20\n LDA #$0B\n JML $9FC7F7', 'rtl'),
    (0x81CB15, 'CD 48 68 D0 01 6B', '.a16\n.i16\n CMP $6848\n BNE hk81CB15_n\n RTL\nhk81CB15_n:\n JML $81CB1B', None),
    # single register stores: (address, bytes, displaced, next instruction(s), resume, register)
]
REG_WRITES = [
    (0x81E94D, '8D 2C 21 C2 20', 'REP #$20', 0x81E952, 0x212C),
    (0x808F81, '8D 2C 21 C2 20', 'REP #$20', 0x808F86, 0x212C),
    (0x808F2C, '8D 2C 21 85 5E', 'STA $5E', 0x808F31, 0x212C),
    (0x808FDD, '8D 2C 21 C2 20', 'REP #$20', 0x808FE2, 0x212C),
]


def serve_src(n, b):
    """Executor for mailbox b: called with JSR, REP #$30, DB a system bank."""
    r = '\n'.join(f'        LDX #${(a - 1) & 0xFFFF:04X}\n        CMP #${k:04X}\n        BEQ sv{n}_push'
                  for k, a in RTL_IN.items())
    return f'''
serve_{n}:
        PHB
        PHK
        PEA sv{n}_back-1
        LDA ${b + 6:04X}
        AND #$FF00
        BNE sv{n}_go
        LDA ${b + 6:04X}
        AND #$00FF
{r}
sv{n}_push:
        PHX
sv{n}_go:
        SEP #$20
        PHP             ; the caller's P, but this CPU's I flag
        PLA
        EOR ${b + 0xE:04X}
        AND #$04
        EOR ${b + 0xE:04X}
        PHA
        LDA ${b + 0xF:04X}
        PHA
        PLB
        REP #$30
        LDA ${b + 0xA:06X}
        TAX
        LDA ${b + 0xC:06X}
        TAY
        LDA ${b + 8:06X}
        PLP
        JML [${b + 4:04X}]
sv{n}_back:
        PHP
        REP #$30
        STA ${b + 8:06X}
        TXA
        STA ${b + 0xA:06X}
        TYA
        STA ${b + 0xC:06X}
        SEP #$20
        PLA
        STA ${b + 0xE:06X}
        PHB
        PLA
        STA ${b + 0xF:06X}
        REP #$30
        PLB
        RTS
'''


def save_src(b):
    """Caller's P, DB pushed (in that order), REP #$30 done: store A/X/Y/DB/P in mailbox b."""
    return f'''
        PHA
        PHK
        PLB
        PLA
        STA ${b + 8:04X}
        STX ${b + 0xA:04X}
        STY ${b + 0xC:04X}
        SEP #$20
        PLA
        STA ${b + 0xF:04X}
        PLA
        STA ${b + 0xE:04X}
        REP #$20
'''


def load_src(b):
    """Registers back from mailbox b (DB = $A0 on entry); P last, keeping this CPU's I flag."""
    return f'''
        SEP #$20
        PHP
        PLA
        EOR ${b + 0xE:04X}
        AND #$04
        EOR ${b + 0xE:04X}
        PHA
        LDA ${b + 0xF:04X}
        PHA
        REP #$30
        LDA ${b + 0xA:04X}
        TAX
        LDA ${b + 0xC:04X}
        TAY
        LDA ${b + 8:04X}
        PLB
        PLP
'''


def offload_stub(name, table, modes, end, cap=None):
    """S-CPU: call the mode's routine from table (JSR (table,X), X = $04DA): on the SA-1 when the
    mode is in modes (the S-CPU waits, serving the SA-1's requests), else here. cap = (mode,
    vblanks): that mode's frames start at least that many NMIs apart (count at M7_LAST)."""
    bank = table >> 16
    capsrc = '' if cap is None else f'''        LDA $64DA
        CMP #{cap[0]}
        BNE {name}_nocap
{name}_cap:
        LDA $64DC
        SEC
        SBC ${M7_LAST:04X}
        CMP #{cap[1]}
        BCS {name}_capok
        JSL $80A2BE     ; wait for the next NMI
        BRA {name}_cap
{name}_capok:
        LDA $64DC
        STA ${M7_LAST:04X}
{name}_nocap:
'''
    return f'''
; ---------------- JSR (${table & 0xFFFF:04X},X) in bank ${bank:02X}, X = $04DA
{name}:
        REP #$30
{capsrc}        LDX $64DA
        LDA.l {name}_off,X
        BEQ {name}_local
        PHP
        PHB
        REP #$30
{save_src(MB_S2A)}
        LDA ${table:06X},X
        STA ${MB_S2A + 4:04X}
        LDA #${bank:04X}
        STA ${MB_S2A + 6:04X}
        JSR wait_a
{load_src(MB_S2A)}
        {end}
{name}_local:
        PHK
        PEA {name}_back-1
        PEA ${(RTL_IN[bank] - 1) & 0xFFFF:04X}
        LDA ${table:06X},X
        STA $3120
        LDA #${bank:04X}
        STA $3122
        JML [$3120]
{name}_back:
        {end}
{name}_off:
        .dw {', '.join('1' if i in modes else '0' for i in range(0, 0x12, 2))}
        .dw {', '.join('0' for i in range(9))}
'''


# --sample (debugging only): the S-CPU's NMI exit sends the SA-1 an NMI every frame, whose
# handler records where the SA-1 was (I-RAM $31E0: count, PC, PB, S, then 8 stack bytes): a
# hung SA-1 shows its loop there (BizHawk shows no SA-1 registers).
SAMPLE = False
SAMPLE_ON = """
        LDA #$5C
        STA $3014       ; SA-1 NMI vector $3014: JML sa1_nmi
        LDA #<sa1_nmi
        STA $3015
        LDA #>sa1_nmi
        STA $3016
        LDA #^sa1_nmi
        STA $3017
        LDA #$10
        STA $220A       ; CIE: SA-1 NMI on"""
SAMPLE_SRC = """
sa1_nmi:
        PHP
        REP #$30
        PHA
        LDA $0031E0
        INC
        STA $0031E0
        LDA $06,S
        STA $0031E2     ; PC
        LDA $08,S
        STA $0031E4     ; PB
        TSC
        CLC
        ADC #$0008
        STA $0031E6     ; S before the NMI
        LDA $09,S
        STA $0031E8     ; the 8 bytes above it: return addresses
        LDA $0B,S
        STA $0031EA
        LDA $0D,S
        STA $0031EC
        LDA $0F,S
        STA $0031EE
        SEP #$20
        LDA #$10
        STA $00220B     ; CIC: NMI acknowledged
        REP #$20
        PLA
        PLP
        RTI
"""


def m3_src(rom):
    s = f'''
; ---------------- SA-1 side: reset entry and idle loop
sa1_entry:
        SEI
        CLC
        XCE
        REP #$30
        LDA #$07FF      ; SA-1 stack in I-RAM
        TCS
        LDA #${DP:04X}      ; direct page in I-RAM, as on the S-CPU
        TCD
        SEP #$30
        LDA #$80
        STA $2227       ; CBWE: SA-1 may write BW-RAM
        STZ $2225       ; BMAP: $6000-$7FFF = BW-RAM block 0
        LDA #$FF
        STA $222A       ; CIWP: SA-1 may write all of I-RAM
        STZ $220A       ; CIE: no SA-1 interrupts{SAMPLE_ON if SAMPLE else ''}
        LDA #$80
        PHA
        PLB
        REP #$30
        CLI             ; no interrupts come (CIE = 0); P goes to the S-CPU with remote calls
sa1_idle:
        INC $3130       ; idle-loop counter (profiling: tools/ssw/profile/sa1busy.lua)
        LDA ${MB_S2A:04X}
        BEQ sa1_idle
        STZ ${MB_S2A:04X}{('''
        SEP #$20''' + SAMPLE_ON + '''
        REP #$20''') if SAMPLE else ''}
        JSR serve_a
        LDA #$0001
        STA ${MB_S2A + 2:04X}
        BRA sa1_idle
{serve_src('a', MB_S2A)}
{serve_src('s', MB_A2S)}

; ---------------- requests (JSR, REP #$30, DB = $A0)
wait_a:                 ; S-CPU asks the SA-1, then waits in WRAM (no ROM/I-RAM bus
        STZ ${MB_S2A + 2:04X}  ; conflicts with the SA-1), serving the SA-1's requests
        LDA #$0001
        STA ${MB_S2A:04X}
        JSL ${WRAM_WAIT:06X}
        RTS
serve_s_l:
        JSR serve_s
        RTL
wait_s:                 ; SA-1 asks the S-CPU
        STZ ${MB_A2S + 2:04X}
        LDA #$0001
        STA ${MB_A2S:04X}
ws_loop:
        LDA ${MB_A2S + 2:04X}
        BEQ ws_loop
        RTS

{offload_stub('frame_stub', 0x809D38, OFFLOAD, 'RTL', (TRENCH_MODE, TRENCH_VBLANKS))}
{offload_stub('pre_stub', 0x81AB4B, OFFLOAD_PRE, 'JML $809F38')}
'''
    nat = native_math()
    for r, old, s_text, kind in HOOKS:
        a_text = nat[r] if kind is None else remote(r, kind)
        s += f'''
hk_{r:06X}:
        PHP
        SEP #$20
        PHA
        LDA $000000
        BNE hk_{r:06X}_a
        PLA
        PLP
{s_text}
hk_{r:06X}_a:
        PLA
        PLP
{a_text}
'''
    for r, old, nxt, resume, reg in REG_WRITES:
        s += f'''
hk_{r:06X}:
        .a8
        .i16
        PHP
        SEP #$20
        PHA
        LDA $000000
        BNE hk_{r:06X}_a
        PLA
        PLP
        STA ${reg:04X}
        {nxt}
        JML ${resume:06X}
hk_{r:06X}_a:
        PLA
        PLP
{call_s(f'w_{reg:04X}')}
        {nxt}
        JML ${resume:06X}
'''
    for reg in sorted({w[4] for w in REG_WRITES}):
        s += f'''
w_{reg:04X}:            ; S-CPU, A 8-bit
        STA ${reg:06X}
        RTL
'''
    s += f'''
m7_head:                ; S-CPU: as $8198FE-$819975 (wait for the NMI, Mode 7 registers)
        .a16
        .i16
m7_wait: JSL $80A2BE    ; a fresh NMI (the Mode 7 registers go in right after it) ...
        LDA $0064DC     ; ... and at least M7_VBLANKS since the last frame's (frame cap)
        SEC
        SBC ${M7_LAST:06X}
        TAX
        LDA $006368
        CMP #${XWING_LEVEL:04X}
        BEQ m7_xw
        CPX #{M7_VBLANKS}
        BCC m7_wait
        BRA m7_cap_ok
m7_xw:  CPX #{M7_VBLANKS_XWING}
        BCC m7_wait
m7_cap_ok:
        LDA $0064DC
        STA ${M7_LAST:06X}
{lift(rom, 0x819902, 0x819976)}
        RTL
'''
    s += '''
w_2110_2:               ; S-CPU: $2110 = A low, then A high
        SEP #$20
        STA $002110
        XBA
        STA $002110
        REP #$20
        RTL
'''
    s += f'''
; ---------------- SA-1: unsigned $3142 / ($3140 & $FF) -> $3144, as the S-CPU's divider
; (quotient $FFFF for 0); the SA-1's divider takes a signed dividend: one bit less, then fixed up.
; Keeps X and Y; leaves MCNT = divide.
udiv:
        PHP
        REP #$20
        LDA $003140
        AND #$00FF
        BEQ ud_0
        STA $003148
        LDA #$0001
        STA $002250
        LDA $003142
        BMI ud_big
        STA $002251
        LDA $003148
        STA $002253
        NOP
        LDA $002306
        STA $003144
        PLP
        RTS
ud_big: LSR A
        STA $002251
        LDA $003148
        STA $002253
        NOP
        LDA $002306
        ASL A
        STA $003144
        LDA $003142
        AND #$0001
        STA $00314A
        LDA $002308
        ASL A
        ORA $00314A
        CMP $003148
        BCC ud_ok
        LDA $003144
        INC A
        STA $003144
ud_ok:  PLP
        RTS
ud_0:   LDA #$FFFF
        STA $003144
        PLP
        RTS

; ---------------- $809E66 mode start. The S-CPU restarts the SA-1 (it may be waiting on a call
; that the mode change abandons) and clears the mailboxes; on the SA-1 (a mode change inside an
; offloaded frame routine) the S-CPU takes over the jump, and this SA-1 never returns.
hk_809E66:
        .a16
        .i16
        PHP
        SEP #$20
        PHA
        LDA $000000
        BNE hk_809E66_a
        PLA
        PLP
        REP #$30
        PHA
        SEP #$20
        LDA #$20
        STA $002200     ; CCNT: SA-1 reset
        REP #$20
        LDA #$0000
        STA ${MB_S2A:06X}
        STA ${MB_S2A + 2:06X}
        STA ${MB_A2S:06X}
        STA ${MB_A2S + 2:06X}
        SEP #$20
        LDA #$00
        STA $002200     ; SA-1 restarts at sa1_entry
        REP #$30
        PLA
        PHA
        SEI
        JML $809E6A
hk_809E66_a:
        PLA
        PLP
{remote(0x809E66, 'rts')}
'''
    s += f'''
; ---------------- $80CBEB: A(8) * $04D0(8) + Y + $1B (replaces SEP .. ADC $4216; BRA to STA $15)
mul_cbeb:
        SEP #$20
        PHA
        LDA $000000
        BNE mc_sa1
        PLA
        STA $4202
        LDA $64D0
        STA $4203
        REP #$20
        TYA
        CLC
        ADC $1B
        ADC $4216
        RTL
mc_sa1:
        .a8
        LDA #$00
        STA $002250     ; MCNT: multiply
        STA $002252
        STA $002254
        PLA
        STA $002251
        LDA $64D0
        STA $002253
        LDA #$00
        STA $002254     ; start
        REP #$20
        TYA
        CLC
        ADC $1B
        ADC $002306
        RTL

; ---------------- $808E42 LDA $0997 / BNE (wait for the NMI's OAM DMA), counting
spin_0997:
        INC $3132       ; spin counter (profiling)
        LDA $6997
        BNE spin_0997
        RTL

; ---------------- NMI: hold the SA-1 while the NMI runs
nmi_in:
        PHP
        REP #$30
        PHA
        SEP #$20
        LDA #$40
        STA $002200     ; CCNT: SA-1 wait
        REP #$20
        JML $00A034
nmi_out:
        PLB
        PLD
        PLY
        PLX
        PHP
        SEP #$20
        LDA #${0x10 if SAMPLE else 0:02X}
        STA $002200     ; CCNT: SA-1 runs ({'and takes an NMI: --sample' if SAMPLE else 'no NMI'})
        PLP
        JML $80A09D
'''
    if SAMPLE:
        s += SAMPLE_SRC
    return s


def wram_wait_src(serve_s_l):
    return f'''
; S-CPU, REP #$30, DB = $A0: poll the mailboxes every ~100 cycles, run from WRAM
ww_loop:
        LDX #$0010
ww_dly: DEX
        BNE ww_dly
        LDA ${MB_A2S:04X}
        BEQ ww_chk
        STZ ${MB_A2S:04X}
        JSL ${serve_s_l:06X}
        LDA #$0001
        STA ${MB_A2S + 2:04X}
ww_chk:
        LDA ${MB_S2A + 2:04X}
        BEQ ww_loop
        RTL
'''


def sa1_core(rom):
    code, syms = assemble(m3_src(rom), M3, m=0, x=0)
    patch(rom, M3, b'\xFF' * len(code), code)
    ww, _ = assemble(wram_wait_src(syms['serve_s_l']), WRAM_WAIT, m=0, x=0)
    assert len(ww) <= WRAM_WAIT_LEN
    patch(rom, WRAM_WAIT_ROM, b'\xFF' * len(ww), ww)

    def jml(a):
        return bytes([0x5C, a & 0xFF, (a >> 8) & 0xFF, a >> 16])
    patch(rom, 0x809F38, bytes.fromhex('C2 30 AE DA 64 FC 38 9D'),
          bytes([0x22]) + jml(syms['frame_stub'])[1:] + b'\xEA' * 4)
    patch(rom, 0x81AC4A, bytes.fromhex('C2 30 AE DA 64 FC 4B AB'), jml(syms['pre_stub']) + b'\xEA' * 4)
    for a in RTS_IN.values():
        assert rom[off(a)] == 0x60, f'{a:06X} is not RTS'
    for a in RTL_IN.values():
        assert rom[off(a)] == 0x6B, f'{a:06X} is not RTL'
    for r, old, *_ in HOOKS + REG_WRITES + [(0x809E66, 'C2 30 48 78')]:
        old = bytes.fromhex(old)
        for a in list(RTS_IN.values()) + list(RTL_IN.values()):
            assert not r <= a < r + len(old), f'hook {r:06X} covers the return byte {a:06X}'
        patch(rom, r, old, jml(syms[f'hk_{r:06X}']) + b'\xEA' * (len(old) - 4))
    # $80CBEB-$80CBFE: JSL mul_cbeb / BRA $80CBFF
    old = bytes.fromhex('E2 20 8D 02 42 AD D0 64 8D 03 42 C2 20 98 18 65 1B 6D 16 42')
    new = bytes([0x22]) + jml(syms['mul_cbeb'])[1:] + bytes([0x80, 0x0E]) + b'\xEA' * 14
    patch(rom, 0x80CBEB, old, new)
    patch(rom, 0x808E42, bytes.fromhex('AD 97 69 D0 FB'), bytes([0x22]) + jml(syms['spin_0997'])[1:] + b'\xEA')
    patch(rom, 0x00A030, bytes.fromhex('08 C2 30 48'), jml(syms['nmi_in']))
    patch(rom, 0x80A099, bytes.fromhex('AB 2B 7A FA'), jml(syms['nmi_out']))
    return syms


# ---------------------------------------------------------------------------------------------
# --selftest: at power-on, before the game starts, the S-CPU runs each SA-1-native routine (and
# a remote one) on random inputs, first itself, then by asking the SA-1, and compares registers
# and four 256-byte pages of RAM (the direct page in I-RAM, $40:0800, $40:2C00, $40:2F00).
# Results: I-RAM $3300 + 2t = mismatches of test t (tools/ssw/trace/selftest.lua prints them),
# $3400 + 32t = the first failing case's input registers (A X Y), +8 the S-CPU's A X Y P after it,
# +$10 the SA-1's; BW-RAM $41:8000 + $400t = that case's input pages.
SELFTEST = 0xA0C000
ST_N = 400      # cases per test
ST_ONLY = set()  # --selftest=t,t,...: only these tests
# (name, routine, 'rts'/'rtl', entry P, DB, inputs: (A/X/Y or RAM address in $40, mask), registers compared)
ST_TESTS = [
    ('mul16 $80AA9E', 0x80AA9E, 'rts', 0x00, 0x80, [(0x95, 0xFFFF), (0x97, 0xFFFF), ('A', 0xFFFF), ('X', 0xFFFF), ('Y', 0xFFFF)], 'AXYP'),
    ('mul8 $80AAFA', 0x80AAFA, 'rts', 0x00, 0x80, [('A', 0xFFFF), ('X', 0xFFFF), ('Y', 0xFFFF)], 'AXYP'),
    ('div $80AB10', 0x80AB10, 'rts', 0x00, 0x80, [('A', 0xFFFF), ('X', 0xFFFF), ('Y', 0xFFFF)], 'AXYP'),
    ('div32 $80AB31', 0x80AB31, 'rts', 0x00, 0x80, [(0x91, 0xFFFF), (0x93, 0xFFFF), (0x97, 0xFFFF), ('X', 0xFFFF), ('Y', 0xFFFF)], 'AXYP'),
    ('atan? $818A05', 0x818A05, 'rtl', 0x00, 0x80, [('X', 0xFFFF), ('Y', 0xFFFF), ('A', 0xFFFF)], 'AXYP'),
    ('mode 7 lines $819AAA', 0x819AAA, 'rts', 0x10, 0x81, [(0x85, 0xFFFF), (0x87, 0xFFFF), (0x89, 0xFFFF), (0x8B, 0xFFFF),
     (0x71, 0xFFFF), (0x58, 0x0007, 1), (0x56, 0x0000), (0x2A, 0xFFFF), (0x2C, 0), (0x2E, 0), (0x30, 0),   # $2C-$31 = 0 as the head leaves them
    
     (0x08AF, 0xFFFF), (0x08AD, 0xFFFF)], ''),
    ('mul8 $80CBEB', 'mul_cbeb', 'rtl', 0x00, 0x80, [('A', 0xFFFF), ('Y', 0xFFFF), (0x04D0, 0x00FF), (0x1B, 0xFFFF)], 'AXYP'),
]


def selftest_src(syms):
    s = f'''
        .a8
        .i8
st_entry:
        REP #$30
        PHD
        PHB
        LDA #${DP:04X}
        TCD
        LDA #$ACE1
        STA $3170       ; random seed
        LDX #$0000
st_z:   STZ $3300,X
        INX
        INX
        CPX #$0020
        BNE st_z
'''
    for t, (name, r, kind, p, db, ins, regs) in enumerate(ST_TESTS):
        if ST_ONLY and t not in ST_ONLY:
            continue
        tgt = syms[r] if isinstance(r, str) else r
        bank = tgt >> 16
        gen = ''
        for dst, mask, *orv in ins:
            store = ({'A': 'STA $3180', 'X': 'STA $3182', 'Y': 'STA $3184'}[dst] if isinstance(dst, str) else
                     f'STA $00{DP + dst:04X}' if dst < 0x100 else f'STA $40{dst:04X}')
            gen += f'''
        JSR st_rnd
        AND #${mask:04X}
        ORA #${orv[0] if orv else 0:04X}
        {store}'''
        ret = f'PEA ${(RTL_IN[bank] - 1) & 0xFFFF:04X}' if kind == 'rts' else ''
        cmp = ''
        for k, reg in enumerate('AXYP'):
            if reg in regs:
                m = 0x00FB if reg == 'P' else 0xFFFF    # P: each CPU keeps its own I flag
                cmp += f'''
        LDA $319{2 * k:X}
        EOR $31A{2 * k:X}
        AND #${m:04X}
        BNE st{t}_bad'''
        s += f'''
; ---- test {t}: {name}
        LDA #{ST_N}
        STA $3168
st{t}_lp:
        JSR st_raw
        STA $3186       ; sparse zeros: inputs drawn while this is < $2000 become 0
{gen}
        LDY #$E000
        JSR st_save
        LDA #$0001
        STA $3166       ; step (debug)
        ; S-CPU
        PHK
        PEA st{t}_sb-1
        {ret}
        LDA #!{tgt}
        STA $3120
        LDA #${bank:04X}
        STA $3122
        SEP #$20
        LDA #${db:02X}
        PHA
        PLB
        LDA #${p | 4:02X}
        PHA
        REP #$20
        LDA $3180
        LDX $3182
        LDY $3184
        PLP
        JML [$3120]
st{t}_sb:
        PHP
        REP #$30
        STA $3190
        STX $3192
        STY $3194
        SEP #$20
        PLA
        STA $3196
        REP #$20
        PHK
        PLB
        LDA #$0002
        STA $3166
        LDY #$E400
        JSR st_save
        LDX #$E000
        JSR st_load
        ; SA-1
        LDA $3180
        STA ${MB_S2A + 8:04X}
        LDA $3182
        STA ${MB_S2A + 0xA:04X}
        LDA $3184
        STA ${MB_S2A + 0xC:04X}
        LDA #${(db << 8) | p:04X}
        STA ${MB_S2A + 0xE:04X}
        LDA #!{tgt}
        STA ${MB_S2A + 4:04X}
        LDA #${bank | (0x100 if kind == 'rtl' else 0):04X}
        STA ${MB_S2A + 6:04X}
        LDA #$0003
        STA $3166
        JSR st_wait_a
        LDA #$0004
        STA $3166
        LDA ${MB_S2A + 8:04X}
        STA $31A0
        LDA ${MB_S2A + 0xA:04X}
        STA $31A2
        LDA ${MB_S2A + 0xC:04X}
        STA $31A4
        LDA ${MB_S2A + 0xE:04X}
        STA $31A6
        LDY #$E800
        JSR st_save
        JSR st_cmp
        BNE st{t}_bad
{cmp}
        BRA st{t}_nx
st{t}_bad:
        LDA $3300+{2 * t}
        BNE st{t}_inc
        LDX #$0000
st{t}_cp:
        LDA $3180,X     ; inputs, S-CPU's and SA-1's registers
        STA $3400+{32 * t},X
        LDA $3190,X
        STA $3408+{32 * t},X
        LDA $31A0,X
        STA $3410+{32 * t},X
        INX
        INX
        CPX #$0008
        BNE st{t}_cp
        LDX #$E000      ; first failing inputs
        LDY #${0x8000 + 0x400 * t:04X}
        LDA #$03FF
        PHB
        MVN $41,$41
        PLB
st{t}_inc:
        LDA $3300+{2 * t}
        INC A
        STA $3300+{2 * t}
st{t}_nx:
        LDA $3168
        DEC A
        STA $3168
        BEQ st{t}_end
        JMP st{t}_lp
st{t}_end:
'''
    s += f'''
        LDA #$5A5A
        STA $316E       ; done
        PLB
        PLD
        SEP #$30
        JML $008006

        .a16
        .i16
st_rnd:                 ; xorshift16 in $3170; zero (sparse) when $3186 < $2000
        JSR st_raw
        PHA
        LDA $3186
        CMP #$2000
        PLA
        BCS st_r1
        LDA #$0000
st_r1:  RTS
st_raw:
        LDA $3170
        ASL A
        ASL A
        ASL A
        ASL A
        ASL A
        ASL A
        ASL A
        EOR $3170
        STA $3170
        LSR A
        LSR A
        LSR A
        LSR A
        LSR A
        LSR A
        LSR A
        LSR A
        LSR A
        EOR $3170
        STA $3170
        XBA
        AND #$FF00
        EOR $3170
        STA $3170
        RTS

st_save:                ; pages -> $41:Y (1 KiB)
        PHB
        LDX #${DP:04X}
        LDA #$00FF
        MVN $00,$41
        LDX #$0800
        LDA #$00FF
        MVN $40,$41
        LDX #$2C00
        LDA #$00FF
        MVN $40,$41
        LDX #$2F00
        LDA #$00FF
        MVN $40,$41
        PLB
        RTS
st_load:                ; $41:X (1 KiB) -> pages
        PHB
        LDY #${DP:04X}
        LDA #$00FF
        MVN $41,$00
        LDY #$0800
        LDA #$00FF
        MVN $41,$40
        LDY #$2C00
        LDA #$00FF
        MVN $41,$40
        LDY #$2F00
        LDA #$00FF
        MVN $41,$40
        PLB
        RTS
st_cmp:                 ; Z = results equal
        LDX #$0000
st_c1:  LDA $41E400,X
        CMP $41E800,X
        BNE st_c2
        INX
        INX
        CPX #$0400
        BNE st_c1
st_c2:  RTS
st_wait_a:
        STZ ${MB_S2A + 2:04X}
        LDA #$0001
        STA ${MB_S2A:04X}
        JSL ${WRAM_WAIT:06X}
        RTS
'''
    return s


# ---------------------------------------------------------------------------------------------
# Title stage select. On the title menu Left/Right choose the stage the game starts at; the
# START GAME line shows "STAGE n" (n = 2-15; stage 1 keeps START GAME). The choice is kept in
# I-RAM at STAGE_SEL (0-14; zeroed at power-on, kept across games).
# - $81D6FB (title loop, input part; runs while no choice has been made, $086E = 0):
#   LDA $1991 / AND #$0800 -> JSL ss_title (Left/Right, the menu's move sound $18, restarts the
#   demo timer $086C like the menu's own moves; draws the line into the title's BG map buffer
#   [$12] + $0416, row 16 col 11), then the displaced instructions.
# - $809DEA (the scene dispatcher: table $809D4A of (mode $04DA, level $0368) -> next (mode,
#   level), $FF = any): SEP #$20 / REP #$10 -> JML ss_go. When the title ($0A, $20) ends a real
#   game (demo number $0903 = 0) with a stage chosen, it goes on from the table entry of the stage
#   before, as if that stage had just been cleared: the scenes in between (stage intros,
#   character select) play, then the stage. New game init ($81D753) has already run.
STAGE_SEL = 0x31C0
SS_CODE = 0xA0E000
# the 15 stages in the order the dispatcher table plays them (mode, level), as in the game's
# unused debug menu table $81E247; between them scenes in mode $0A, and mode 8 level 8 (a short
# scene before the X-wing stage). Stages 9-13 open with the hero select (mode $0C).
STAGES = [(0x04, 0x10), (0x0E, 0x04), (0x04, 0x0B), (0x04, 0x01), (0x04, 0x09), (0x04, 0x0A),
          (0x0E, 0x05), (0x04, 0x0D), (0x04, 0x0C), (0x04, 0x0E), (0x04, 0x00), (0x04, 0x11),
          (0x04, 0x12), (0x0E, 0x14), (0x10, 0x06)]
SCENE_TABLE = 0x809D4A


def long_op(op, a):
    return bytes([op, a & 0xFF, (a >> 8) & 0xFF, a >> 16])


def scene_table(rom):
    t, a = [], SCENE_TABLE
    while rom[off(a)] != 0xFF:
        t.append(tuple(rom[off(a):off(a) + 4]))
        a += 4
    return t


def stage_select(rom):
    t = scene_table(rom)
    # check STAGES against the table: from each stage, the entries go through scenes only to
    # the next stage
    entries = [0]
    for i, (m, l) in enumerate(STAGES[:-1]):
        k = [j for j, e in enumerate(t) if e[:2] == (m, l)]
        assert len(k) == 1, f'stage {m:02X} {l:02X}: {len(k)} entries'
        entries.append(k[0] * 4)
        nxt = t[k[0]][2:]
        while nxt != STAGES[i + 1]:
            assert nxt[0] == 0x0A or nxt == (0x08, 0x08), f'after stage {i + 1}: {nxt}'
            nxt = [e for e in t if e[:2] == nxt][0][2:]

    def tiles(text):    # the title font: A-Z $299A+, 0-9 $29B4+ (O shares 0), space $21DC
        return b''.join((0x21DC if ch == ' ' else 0x29B4 + int(ch) if ch.isdigit()
                         else 0x299A + ord(ch) - 65).to_bytes(2, 'little') for ch in text)
    names = b''.join(tiles(('START GAME' if n == 0 else f'STAGE {n + 1}').ljust(10)) for n in range(len(STAGES)))
    n = len(STAGES)
    src = f"""
ss_title: .a16
        .i16
        LDA $686E       ; a choice made (Start flashing): no more input
        BNE ss_draw
        LDA $7991       ; buttons pressed this frame
        AND #$0300
        BEQ ss_draw
        AND #$0100      ; Right: next stage
        BEQ ss_left
        LDA ${STAGE_SEL:04X}
        INC
        CMP #{n}
        BCC ss_set
        LDA #$0000
        BRA ss_set
ss_left: LDA ${STAGE_SEL:04X}
        DEC
        BPL ss_set
        LDA #{n - 1}
ss_set: STA ${STAGE_SEL:04X}
        STZ $686C       ; demo timer
        LDA #$0018      ; the menu's move sound
        JSL $8099BA
ss_draw: LDA ${STAGE_SEL:04X}
        CMP #{n}
        BCC ss_ok
        LDA #$0000
        STA ${STAGE_SEL:04X}
ss_ok:  ASL
        ASL
        STA $3E
        ASL
        ASL
        ADC $3E         ; n * 20
        TAX
        LDY #$0416      ; row 16, column 11
ss_put: LDA.l ss_names,X
        STA [$12],Y
        INX
        INX
        INY
        INY
        CPY #$042A
        BCC ss_put
        LDA $7991       ; displaced
        AND #$0800
        RTL

ss_go:  PHP
        REP #$30
        LDA $0064DA     ; mode
        CMP #$000A
        BNE ss_no
        LDA $006368     ; scene: the title
        CMP #$0020
        BNE ss_no
        LDA $006903     ; demo
        BNE ss_no
        LDA $00{STAGE_SEL:04X}
        BEQ ss_no
        CMP #{n}
        BCS ss_no
        ASL
        TAX
        LDA.l ss_entry,X
        TAX
        PLP
        JML $809E0F     ; the dispatcher with X = that entry
ss_no:  PLP
        SEP #$20        ; displaced
        REP #$10
        JML $809DEE
ss_entry: .dw {', '.join(f'${e:04X}' for e in entries)}
ss_names: .dw {', '.join(f'${int.from_bytes(names[i:i + 2], 'little'):04X}' for i in range(0, len(names), 2))}
"""
    code, syms = assemble(src, SS_CODE, m=0, x=0)
    patch(rom, SS_CODE, b'\xFF' * len(code), code)
    patch(rom, 0x81D6FB, bytes.fromhex('AD 91 79 29 00 08'), long_op(0x22, syms['ss_title']) + b'\xEA\xEA')
    patch(rom, 0x809DEA, bytes.fromhex('E2 20 C2 10'), long_op(0x5C, syms['ss_go']))


# VRAM upload queue ($8196AB adds, NMI $8195BB sends): a ring of 4 entries (bank $09B9, source
# $09C1, length $09C9, VRAM address $09D1; write index $09B7, read index $09B5, 2 per entry) that
# the NMI drains 2 entries a vblank; $8196D7 waits for a vblank whenever the ring fills. Boss
# fights such as the stage 4 Lava Beast add 4 entries ($80-$1C0 bytes) almost every frame, which
# capped them at ~40 fps once the SA-1 had made the frames short. The ring now holds 8 entries in
# I-RAM ($3580-$35BF, both CPUs; the SA-1 stack grows down from $37FF) and the NMI sends 2 a vblank, up to 4 if they fit.
UPQ_MORE = 0xA0E800     # free ROM after the stage select code
UPQ_LAST_LINE = 248
UPQ = {0x09B9: 0x3580, 0x09C1: 0x3590, 0x09C9: 0x35A0, 0x09D1: 0x35B0}


def upload_queue(rom):
    for a in (0x819598, 0x8195E7, 0x8196B1, 0x8196D2):
        patch(rom, a, bytes.fromhex('29 07 00'), bytes.fromhex('29 0F 00'))
    for a, op, var in ((0x81959C, 0xBD, 0x09C1), (0x8195A5, 0xBD, 0x09B9), (0x8195EB, 0xB9, 0x09C1),
                       (0x8195F1, 0xB9, 0x09D1), (0x8195F7, 0xB9, 0x09C9), (0x8195FD, 0xBE, 0x09B9),
                       (0x8196B7, 0x99, 0x09C1), (0x8196BF, 0x99, 0x09B9), (0x8196C3, 0x99, 0x09C9),
                       (0x8196C8, 0x99, 0x09D1)):
        patch(rom, a, bytes([op]) + (var + 0x6000).to_bytes(2, 'little'),
              bytes([op]) + UPQ[var].to_bytes(2, 'little'))
    old = bytes.fromhex('AD B5 69 CD B7 69 F0 0E 20 E7 95 AD B5 69 CD B7 69 F0 03 20 E7 95')
    # The original's two uploads always go; a third and fourth only if they end before the
    # picture starts (UPQ_LAST_LINE). The trench queues 2 KiB entries (13 lines each): four of
    # them ran ~20 lines into the picture, which stayed black there while HDMA started late.
    more, _ = assemble(f'''
        LDA $69B5       ; carry set = do one more ($04,S = uploads left)
        CMP $69B7
        BEQ upq_no
        LDA $04,S
        DEC
        STA $04,S
        BMI upq_no
        CMP #$0002
        BCS upq_yes
        LDA $69B5
        AND #$000F
        TAY
        LDA $35A0,Y     ; bytes / 128: a little over the lines it takes (165 bytes a line)
        LSR
        LSR
        LSR
        LSR
        LSR
        LSR
        LSR
        PHA
        SEP #$20
        LDA $2137       ; latch the V counter, as $80DE64 does later in this NMI
        LDA $213F
        LDA $213D
        XBA
        LDA $213D
        AND #$01
        XBA
        REP #$20
        CMP #$00E1
        BCC upq_late    ; already in the picture
        CLC
        ADC $01,S
        CMP #{UPQ_LAST_LINE + 1}
        BCS upq_late
        PLA
upq_yes: LDA $69B5      ; $8195E7 takes the read index in A
        SEC
        RTL
upq_late: PLA
upq_no: CLC
        RTL
''', UPQ_MORE, m=0, x=1)
    patch(rom, UPQ_MORE, b'\xFF' * len(more), more)
    new, _ = assemble(f'''
        LDA #$0004
        PHA
upq_l:  JSL ${UPQ_MORE:06X}
        BCC upq_x
        JSR $95E7
        BRA upq_l
upq_x:  PLA
        NOP
        NOP
        NOP
        NOP
        NOP
        NOP
''', 0x8195CE, m=0, x=1)
    assert len(new) == len(old), len(new)
    patch(rom, 0x8195CE, old, new)


def build(src, fastrom=False, phase='c', sa1=True, selftest=False, stage=1):
    rom = bytearray(open(src, 'rb').read())
    if len(rom) != ORIG_SIZE or zlib.crc32(rom) != ORIG_CRC:
        raise SystemExit(f'expected Super Star Wars (USA) (Rev 1), 1 MiB, CRC32 {ORIG_CRC:08X}')
    rom += b'\xFF' * (NEW_SIZE - ORIG_SIZE)

    patch(rom, 0x7FD5, b'\x30\x00\x0A\x00', b'\x23\x34\x0B\x07', file_offset=True)
    boot_syms = {'SA1_ENTRY': M3, 'SA1_CCNT': 0x00 if sa1 and phase == 'c' else 0x20,
                 'WW_ROM': WRAM_WAIT_ROM, 'WW_RAM': WRAM_WAIT, 'START_STAGE': stage - 1}
    code, _ = assemble(BOOT_SRC, BOOT, boot_syms)
    patch(rom, BOOT, b'\xFF' * len(code), code)
    patch(rom, 0x008002, b'\x78\xD8\x18\xFB', bytes([0x5C, BOOT & 0xFF, (BOOT >> 8) & 0xFF, BOOT >> 16]))
    if not fastrom:
        patch(rom, 0x0081CE, b'\xA9\x01\x8D\x0D\x42', b'\xA9\x00\x8D\x0D\x42')
    relocate(rom, phase)
    if phase == 'c':
        stage_select(rom)
        upload_queue(rom)
    if sa1 and phase == 'c':
        syms = sa1_core(rom)
        if selftest:
            code, _ = assemble(selftest_src(syms), SELFTEST, m=1, x=1)
            patch(rom, SELFTEST, b'\xFF' * len(code), code)
            j = BOOT + len(assemble(BOOT_SRC, BOOT, boot_syms)[0]) - 4
            patch(rom, j, bytes.fromhex('5C 06 80 00'), bytes([0x5C, SELFTEST & 0xFF, (SELFTEST >> 8) & 0xFF, SELFTEST >> 16]))

    rom[0x7FDC:0x7FE0] = b'\xFF\xFF\x00\x00'
    s = sum(rom) & 0xFFFF
    rom[0x7FDC:0x7FDE] = (s ^ 0xFFFF).to_bytes(2, 'little')
    rom[0x7FDE:0x7FE0] = s.to_bytes(2, 'little')
    return rom


def main():
    global SAMPLE
    SAMPLE = '--sample' in sys.argv
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    for a in sys.argv:
        if a.startswith('--selftest='):
            ST_ONLY.update(int(t) for t in a.split('=')[1].split(','))
    if not args:
        raise SystemExit(__doc__)
    src = args[0]
    dst = args[1] if len(args) > 1 else os.path.join(os.path.dirname(os.path.abspath(src)),
                                                            'Super Star Wars (SA-1).sfc')
    rom = build(src, fastrom='--fastrom' in sys.argv, phase='ab' if '--phase-ab' in sys.argv else 'c',
                sa1='--no-sa1' not in sys.argv, selftest=any(a.startswith('--selftest') for a in sys.argv),
                stage=int(next((a.split('=')[1] for a in sys.argv if a.startswith('--stage=')), 1)))
    open(dst, 'wb').write(rom)
    print(f'wrote {dst}: {len(rom)} bytes, CRC32 {zlib.crc32(rom):08X}, MD5 {hashlib.md5(rom).hexdigest()}')


if __name__ == '__main__':
    main()
