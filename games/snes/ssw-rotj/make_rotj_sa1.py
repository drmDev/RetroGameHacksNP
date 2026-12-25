"""Build the SA-1 version of Super Star Wars - Return of the Jedi (USA) (Rev 1).sfc.

Usage: python make_rotj_sa1.py "<Super Star Wars - Return of the Jedi (USA) (Rev 1).sfc>" [output.sfc] [--fastrom] [--stage=n]
       [--no-sa1] [--sample] [--selftest[=test,test...]]

--fastrom keeps the game's 3.58 MHz ROM access (MEMSEL) for emulator equivalence tests: with the
same S-CPU timing as the original, RAM must match the original frame for frame
(tools/rotj/trace/equiv.lua / equiv.py).
--stage=n (tests): the title's stage select starts at stage n.
--no-sa1 (tests): the SA-1 stays in reset and the S-CPU runs everything, as in milestone 2. Lua sees only the
S-CPU, so miss.lua, ioframe.lua and other code hooks need this build.
--sample (tests): the S-CPU keeps sending the SA-1 an NMI that stores its PC, bank, S and stack bytes at
I-RAM $31E0: shows where a hung SA-1 is.
--selftest (tests): at power-on, compares the SA-1's arithmetic with the original routines (selftest.lua).

Goal: run the game logic on the cartridge's SA-1 CPU (10.74 MHz) to remove the slowdown, as
games/snes/ssw-original/make_ssw_sa1.py and games/snes/ssw-esb/make_esb_sa1.py did for the first two games (method:
games/snes/ssw-original/SA1_PORTING.md). The work goes in milestones (see SA1_PLAN.md); this script holds
the ones done so far.

Milestone 1, SA-1 shell: the cartridge becomes an SA-1 board, the game still runs entirely on the
S-CPU and the SA-1 CPU is held in reset. The game must play exactly as before.

ROM: LoROM, 2 MiB, map mode $30 (FastROM), no SRAM. Reset at $00:801A, NMI vector $0100 and IRQ
vector $0104 (JMLs in WRAM, written by $83:8ED8; the Falcon engine writes its own at $88:F4EF).

SA-1 mapping: the Super MMC registers choose which 1 MiB block of ROM appears in each LoROM
quarter: CXB $2220 -> banks $00-$1F, DXB $2221 -> $20-$3F, EXB $2222 -> $80-$9F, FXB $2223 ->
$A0-$BF (bits 0-2 = block, bit 7 = 1: the quarter uses that block; 0: its default block 0/1/2/3).
The game fills blocks 0 and 1 and needs them at $80-$9F and $A0-$BF. The ROM grows to 4 MiB and
new code goes in block 2 (file $200000-$2FFFFF), mapped at $20-$3F, where the original has a
mirror of block 1 (SA1_PLAN.md: how that was checked). Block 3 stays empty ($FF).

Patches:
  file $200000-$3FFFFF  new, filled with $FF; BOOT at file $200000.
  $7FD5  30 -> 23     map mode: SA-1, slow ROM (the S-CPU may not use 3.58 MHz ROM access on
                      an SA-1 board, per nocash fullsnes)
  $7FD6  00 -> 34     cartridge type: ROM + SA-1 + RAM
  $7FD7  0B -> 0C     ROM size 4 MiB
  $7FD8  00 -> 07     BW-RAM 128 KiB (room for WRAM $7E/$7F in milestone 2)
  $7FDC  checksum recomputed.
  $01:FE56  free ($FF, 426 bytes) -> BOOT0. Block 0 is at $00-$1F at power-on everywhere; block 2 is
            not: the hardware default shows it at $80-$9F, but snes9x shows block 0 there.
  $00:801A  78 D8 18 FB (SEI CLD CLC XCE) -> 5C 56 FE 01 (JML BOOT0). BOOT0 does SEI CLD CLC XCE,
            waits ~5000 cycles (BizHawk 2.9.1's bsnes core crashes on SA-1 register or I-RAM
            writes right after power-on), sets CXB = $80, DXB = $82, EXB = $80, FXB = $81 and jumps to BOOT at
            $20:8000. BOOT keeps the SA-1 in reset (CCNT $2200 = $20), clears BW-RAM
            $40:0000-$41:FFFF (emulators save it to a file and reload it at power-on) and
            returns to $00:801E (REP #$30, the rest of the reset).
  $88:F7AE  A9 01 -> A9 00  (LDA #$01 / STA $420D: MEMSEL stays 0, slow ROM access).
  $80:8874  A9 01 -> A9 00  (LDA #$01 / STA $0C8B,X with X = $3582: the same register, hidden).
  $83:8EBD  A9 01 -> A9 00  (the same, STA $19F0,X at $83:8EBF).

Milestone 2, game RAM in BW-RAM (relocate below; every table there says what it holds). The SA-1 can
not see WRAM, so all of it moves; the game still runs on the S-CPU:
  $7E/$7F -> $40/$41; $0000-$1FFF -> $6000-$7FFF (the same bytes as $40:0000-$1FFF); D = $6000; stack
  $7FFF; the NMI and IRQ JMLs the vectors point to, $0100/$0104 -> $6100/$6104.
  About 9,700 absolute operands (sa1_lowram.txt), 290 long operands, 72 bank immediates, 12 block moves,
  50 stack/direct-page immediates, plus pointers, DMA sources, an HDMA table and tables of banks.
  The Falcon engine's run-length decoder wrote through the WRAM port $2180, which only reaches real
  WRAM: rewritten ($87:F3DF).

Milestone 3, the game logic on the SA-1 (from OFFLOAD down; every patch is in HOOKS, sa1_core and
falcon_patches with its original bytes):
  Modes 4, $0C, $12, $14: the main loop's two table calls, pre-frame $81:A89B (table $81:A79A) and frame
  $80:88DC (table $80:8611), go through stubs that pass the routine and the registers to the SA-1 through a
  mailbox in I-RAM ($3100, answers and requests back at $3110). The S-CPU waits in a loop in WRAM (no bus
  conflicts with the SA-1) and serves requests. Other modes run on the S-CPU as before.
  HOOKS: every routine those frames reach that touches the S-CPU's I/O. Arithmetic is rewritten for the SA-1
  (NATIVE), the rest (sound, DMA, PPU writes) is sent to the S-CPU. Each hook first reads $00:0000, 0 on the
  S-CPU (WRAM) and 1 on the SA-1 (I-RAM), so the S-CPU still runs the original.
  NMI: the SA-1 is held (CCNT bit 6) during the handler, as the handler used to stop the main program.
  Falcon (mode $0A): see falcon_src.
  FRAME_CAPS, FALCON_VB: the least vblanks per game frame in the stages that always lagged; movement there is
  per frame, so full speed plays too fast. The values are the original's most common or best frame times.

Title stage select (stage_select below): Left/Right on the title menu pick the stage the game
starts at; the START GAME line shows "STAGE n" (n = 2-20; stage 1 keeps START GAME). The choice
lives in I-RAM STAGE_SEL $31C0 (0-19; set at power-on by BOOT, kept across games). It only acts
on START GAME (cursor $0731 = 0), not on a password.
  $81:DB9E  AD DF 64 89 00 30 (LDA $64DF, $04DF before the relocation, / BIT #$3000) -> JSL ss_title / NOP NOP. Title loop,
            input part, runs while no choice is made ($0AA3 = 0), after $81E752 has read the
            pads into $04DF (cleared while anything was held the frame before, so a press
            counts once). ss_title: Right ($0100) / Left ($0200) step STAGE_SEL with wrap, play
            the menu's move sound ($0C via $8388B8) and restart the demo timer $0AA1 like
            Up/Down ($81E72B); draws the label into the title's BG map buffer [$1B] + $0396
            (row 14, column 11; font: A-Z $291A+, 0-9 $2934+ ('O' is the '0' tile), space
            $215C), then the displaced instructions.
  $80:86FA  E2 20 C2 10 (SEP #$20 / REP #$10, scene dispatcher: table $80:8627 of (mode $01BE,
            level $01C0) -> next) -> JML ss_go. When the title ($06, $15) ends a real game
            (demo $023B = 0, cursor $0731 = 0) with a stage chosen, the dispatcher goes on from
            the table entry of the stage before ($80871C with X = that entry), as if that stage
            had just been cleared: the scenes in between play, then the stage. It first calls
            $85B6EE, which the password loader ($81DDA5) uses for every platform stage: all 5
            Force powers ($0231-$0239 = 1).
"""
import hashlib
import os
import sys
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools', 'common'))
from asm65816 import assemble  # noqa: E402

ORIG_SIZE = 0x200000
ORIG_CRC = 0x4A5F30D8
NEW_SIZE = 0x400000
BOOT0 = 0x01FE56        # file $FE56, first step (block 0)
BOOT = 0x208000         # file $200000 (block 2)
OUT_NAME = 'Super Return of the Jedi (SA-1).sfc'


def off(a):
    """File offset of a SNES address, with the Super MMC set as BOOT leaves it."""
    bank = a >> 16
    if 0x20 <= bank < 0x40:                 # DXB = $82: block 2
        return 0x200000 + (bank - 0x20) * 0x8000 + (a & 0x7FFF)
    return (bank & 0x7F) * 0x8000 + (a & 0x7FFF) if bank >= 0x80 else bank * 0x8000 + (a & 0x7FFF)


def patch(rom, addr, old, new, file_offset=False):
    o = addr if file_offset else off(addr)
    if rom[o:o + len(old)] != old:
        raise SystemExit(f'{addr:06X}: expected {old.hex(" ")}, found {rom[o:o + len(old)].hex(" ")} '
                         '(wrong ROM revision?)')
    rom[o:o + len(new)] = new


def long_op(op, a):
    return bytes([op, a & 0xFF, (a >> 8) & 0xFF, a >> 16])


BOOT0_SRC = '''
; reset, in bank $01: native mode, map the ROM
        SEI
        CLD
        CLC
        XCE
        REP #$30
        LDX #$0400      ; BizHawk 2.9.1 (bsnes core) crashes on an SA-1 register or I-RAM write
dly:    DEX             ; in the first ~1000 cycles after power-on; wait ~5000 cycles first
        BNE dly
        SEP #$30
        LDA #$00
        PHA
        PLB
        LDA #$80
        STA $2220       ; CXB: $00-$1F = block 0
        STA $2222       ; EXB: $80-$9F = block 0
        INC
        STA $2223       ; FXB: $A0-$BF = block 1
        INC
        STA $2221       ; DXB: $20-$3F = block 2 (new code)
        JML BOOT
'''

BOOT_SRC = '''
; the rest of the set-up, then back to the game's reset (M = X = 1, DB = 0)
        LDA #$20
        STA $2200       ; CCNT: SA-1 in reset
        LDA #$80
        STA $2226       ; SBWE: S-CPU may write BW-RAM
        STZ $2224       ; BMAPS: $6000-$7FFF = BW-RAM block 0
        LDA #$FF
        STA $2229       ; SIWP: S-CPU may write all of I-RAM
        LDA #$00        ; clear BW-RAM $40-$41
        STA $400000
        STA $410000
        REP #$30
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
        LDX #$3F
clr:    STZ $3100,X     ; mailboxes (milestone 3)
        DEX
        BPL clr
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
        LDA #$007F      ; copy the S-CPU's wait loops to WRAM
        LDX #!WW_ROM
        LDY #!WW_RAM
        MVN ^WW_ROM,^WW_RAM
        SEP #$30
        LDA #$00
        PHA
        PLB
        LDA #START_STAGE
        STA $31C0       ; title stage select (STAGE_SEL)
        STZ $31C1
        LDA #SA1_CCNT
        STA $2200       ; CCNT: start the SA-1 (or keep it in reset: --no-sa1)
        JML $00801E     ; REP #$30 / LDA #$1FFF / TCS ... as before
'''


# ---------------------------------------------------------------------------------------------
# Milestone 2: RAM relocation (see the docstring). Everything the game keeps in WRAM moves to
# BW-RAM: $7E/$7F -> $40/$41 and $0000-$1FFF -> $6000-$7FFF (BW-RAM block 0 = $40:0000-$1FFF).
# Sources: the code map (tools/rotj/trace/codemap.py over the demo, stage, menu and play traces;
# games/snes/ssw-rotj/prof/codemap.tsv) and sa1_lowram.txt (tools/rotj/trace/lowsites.py).
RAMOFF = 0x6000
LOWRAM_LIST = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sa1_lowram.txt')

# long operands in bank $7E/$7F (bank byte at pc+3): -> $40/$41
LONG_SITES = """
    808548 808578 80858C 809D73 80CEA2 80EAA0 80EABC 80EAF4 80EB25 80EB2E 80EB37 80EB40 80EB49 80EB52
    80EB5B 80EB89 80EC30 80EC3B 80EC75 80EC7C 80EC89 80ECAA 80ECAE 80EE33 80EE41 80EE49 80EE50 8188E3
    8188E8 8188ED 8188F5 818909 81890F 81891C 818923 81892A 81894B 818953 81895E 818975 81897D 81898A
    818990 818999 81899F 8189A7 8189AD 8189BF 8189C5 8189D2 8189D8 8189E0 8189F5 8189F9 818A07 818A12
    818A19 818A1D 818A63 818A6B 81AC74 81B851 81B855 81B930 81B93C 81B948 81B964 81B9DF 81B9EC 81B9F2
    81BA5B 81BAE4 81BAEB 81BAFA 81BB01 81BB1B 81BB2E 81BB45 81BB50 81C348 81C35B 81C371 81C37D 81C38D
    81C3AC 81C3B2 81C3C1 81C3D1 81C3DC 81C3E6 81C3F0 81C40F 81C415 81C41E 81C426 81C42E 81C484 81C4F1
    81C4FA 81C502 81C518 81C522 81C530 81C56A 81C576 81C580 81C5BD 81C5C6 81C5CE 81C5E6 81C601 81C60A
    81C629 81C637 81C640 81C65C 81C6C7 81C6D8 81C6F1 81C6FF 81D153 81D15D 81D167 81D171 81D17B 81D185
    81D18F 81D199 81D1A3 81D1AD 81D1B7 81D1C1 81D1CB 81D1D5 81D1DF 81D1E9 81D235 81D242 81D24F 81D25C
    81D269 81D276 81D283 81D290 81D29D 81D2AA 81D2B7 81D2C4 81D2D1 81D2DE 81D2EB 81D2F8 81E37B 81E382
    81E395 81E39C 81F396 81F39A 81F39E 81F3A2 81F3A6 81F3AC 81F3B0 81F3B4 81F3B8 81F3BC 81F3CC 81F3D0
    81F3D6 81F3DA 81F3E0 81F3E4 81F3E8 838317 83834C 838355 838395 83839E 8383C9 8383EF 8383FA 838408
    83840F 838415 838431 83843D 83844C 83845F 838464 83847E 838653 83865F 838674 83867C 838685 839142
    839150 8391F6 839207 839218 83972B 83973C 839742 839748 83974E 83B286 83F701 83F70E 83F712 858FC4
    858FCB 858FD2 858FD9 858FE0 858FE7 858FEE 858FF5 858FFF 859006 85900D 859014 85901B 859022 859029
    859030 859097 8590A3 8590AF 8590BB 8590C2 859225 859243 85BC73 85BCAC 85BCE5 85BF90 85BF94 85BFA5
    85BFB6 85BFBA 85BFFD 85C105 85C10B 85C12C 85C132 85C3E4 85C3EB 85C3F9 85C400 85C459 85C471 85C5AD
    85C5B8 85C5F5 85D948 85D973 85D995 85D9B7 85D9C6 85F33A 85F33F 85F343 85F347 85F34B 85F34F 85F353
    85F357 85F35B 85F35F 85F363 85F367 85F36B 85F36F 85F373 85F378 87F66D 87F9A1 87F9D0 87F9EC 87FA12
    87FA36 87FA5C 87FA78 87FA9E 87FAC2 88F3AA 88F3B2 88F3BF 88F3E8 89EFFF
""".split()

# long operands in bank $00 below $2000 (pc: original bytes): address + $6000
LONG_LOW = """
    82F15E:8f701200 82F165:8f981200 82F19B:9f000f00 82F2B2:8f701200 82F2B9:8f981200 82F2DB:9f000f00
    83984F:8f000f00 83B8B0:ff500f00 83B8C1:7f500f00 83B90A:9f500f00 83B9A3:bf500f00 83BAE3:9f780f00
    83C949:bf370500 83FEE7:9f780f00 83FEF2:9f000f00 85D050:bf000f00 85D08C:bf000f00 85D0BF:af000f00
    85D0ED:af000f00 85D22D:7f000f00 85D231:9f000f00 85D41C:ef000f00 85DB7E:ff000f00 85ECB8:8fa30200
    85EE03:9f280100 85EE0A:9f2a0100 85EE38:bfa30200 85EF6E:9fa30200 85EFA1:9fa30200 85EFA8:9fa30200
    85EFC4:bfa30200 85EFD4:9fa30200 85EFDD:9fa30200 85F1E5:9f280100 85F206:9f500100 85F2A4:bf280100
    85F2A8:9f2c0100 85F2B3:bf1e0100 85F2B7:9f1f0100 85F2CD:bf500100 85F2D1:9f570100 86FB8D:8f720d00
    86FB96:8f720d00 86FBE8:8f740d00 86FC75:8f740d00 86FCCC:8f720d00 86FCD5:8f720d00 86FD41:8f740d00
    86FDD2:8f740d00
""".split()

# immediates holding a WRAM bank: pointer banks, DMA/HDMA source banks, DB loads. Each $7E/$7F
# byte of the operand -> $40/$41. Left alone (not banks): $808759 ($0AC9), $808F34 ($0AED),
# $80ED1B/$83953F/$85C4EF (counts, window values), $81B8A3 (offset $037E), $81C340/$81C4EA/
# $81C5B6/$81C5FA/$81C626/$81C6E5 (index $7E), $81E378/$81E392/$81EA9A/$8396D4/$85DE6C/$88EEC4/
# $88EEC9/$88EEE2/$87EB04/$8399CD (colours and values), $83C7A4 ($DC), $84B629, $85D3BE, $85D8B8,
# $87DB93, $838147, $819D09 (numbers), $88F550/$88F622/$88F67F/$88F739 (stacks, below).
BANK_IMM = """
    8081BF:a97f 808823:a97e 808829:a97f 80ECC0:a97e 80ECEA:a97e 818156:a97f 8189E6:a97f 818A02:a97f00
    81904B:a97e 819059:a97e00 819D86:a97f 819D94:a97f00 819F9B:a97f 819FDA:a97e 81A61D:a07e 81A656:a07e
    81A867:a97f 81A875:a97e 81AC9F:a97f 81ACC3:a07e7f 81ACEE:a97f 81AD04:a07e7f 81AD16:a07e7f
    81AD26:a97e 81ADF3:a97f 81AE02:a97f00 81B79D:a97f 81BB0D:a27e00 81BB5A:a27e00 81C621:a9007e
    81CAD1:a9007e 81CF10:a97e 81CF38:a97e00 81CF6C:a97e 81D114:a97e 81D201:a97f00 81D766:a97f
    81E605:a97f 81E622:a97f00 81F2F8:a97e 82F0F0:a97f 82F100:a97f00 82F22F:a97f 82F23F:a97f00
    83C176:a97e00 83F814:a97e00 83F880:a97e00 83F942:a97e00 858F3A:a27e 858F58:a27e 858F72:a27e
    858F8C:a27e 858FA6:a27e 859072:a27e 8591CF:a27e 85BE87:a97e 85BEA5:a97e 85BFC5:a07e00 85BFD3:a07e00
    85C0C4:a97e 85C227:a27e00 85C29C:a27e00 85C327:a27e00 85C818:a97e 85CB43:a97f00 85CB59:a97f
    85E514:a97f 87D8A6:a97f00 87FF85:a97f 87FFBB:a97f 88F457:a97f 89F2C1:a97f
""".split()

# block moves (pc: original MVN bytes, new): banks $7E/$7F -> $40/$41
MOVES = [
    (0x80EA82, '54 7F 7E', '54 41 40'), (0x80EADA, '54 7F 7E', '54 41 40'),
    (0x80EBD1, '54 7E 7F', '54 40 41'), (0x81D9A0, '54 7F 7E', '54 41 40'),
    (0x84B52F, '54 7E AF', '54 40 AF'), (0x84C5DE, '54 7E AF', '54 40 AF'),
    (0x858FBA, '54 7E 85', '54 40 85'), (0x8597FA, '54 7E AF', '54 40 AF'),
    (0x85C00B, '54 7E 7E', '54 40 40'), (0x85C272, '54 7E 7E', '54 40 40'),
    (0x85C2FD, '54 7E 7E', '54 40 40'), (0x85C84E, '54 7E 7E', '54 40 40'),
]

# stack and direct page immediates: LDA #n / TCS or TCD, PEA $0000 / PLD: + $6000. The Falcon
# engine runs about 20 coroutines, each with its own stack ($88F54D-$88F77A; switch $89FCE6 keeps
# S in $0354,X), and points D at $037C or at the frame of the running function (TSC / TCD).
STACK_DP = [
    (0x008020, 'A9 FF 1F', 'A9 FF 7F'), (0x008024, 'A9 00 00', 'A9 00 60'),
    (0x808793, 'A9 FF 1F', 'A9 FF 7F'), (0x80887B, 'A9 FF 1F', 'A9 FF 7F'),
    (0x80D6A7, 'A9 96 07', 'A9 96 67'), (0x83967B, 'A9 00 00', 'A9 00 60'),
    (0x87D986, 'F4 00 00', 'F4 00 60'), (0x87DF42, 'F4 00 00', 'F4 00 60'),
    (0x87E054, 'F4 00 00', 'F4 00 60'), (0x87E8D0, 'F4 00 00', 'F4 00 60'),
    (0x87EA2A, 'F4 00 00', 'F4 00 60'), (0x87EB61, 'F4 00 00', 'F4 00 60'),
    (0x87EC1D, 'F4 00 00', 'F4 00 60'), (0x87EE13, 'F4 00 00', 'F4 00 60'),
    (0x87EF16, 'F4 00 00', 'F4 00 60'), (0x87F02D, 'F4 00 00', 'F4 00 60'),
    (0x87F05D, 'F4 00 00', 'F4 00 60'), (0x87F0D7, 'F4 00 00', 'F4 00 60'),
    (0x87F0E6, 'F4 00 00', 'F4 00 60'), (0x87F117, 'F4 00 00', 'F4 00 60'),
    (0x88F3F1, 'A9 7C 03', 'A9 7C 63'), (0x88F523, 'F4 00 00', 'F4 00 60'),
    (0x88F550, 'A9 7F 1F', 'A9 7F 7F'), (0x88F568, 'A9 BF 1E', 'A9 BF 7E'),
    (0x88F587, 'A9 FF 1D', 'A9 FF 7D'), (0x88F5A6, 'A9 3F 1D', 'A9 3F 7D'),
    (0x88F5C5, 'A9 BF 1B', 'A9 BF 7B'), (0x88F5E4, 'A9 FF 1A', 'A9 FF 7A'),
    (0x88F603, 'A9 3F 1A', 'A9 3F 7A'), (0x88F622, 'A9 7F 19', 'A9 7F 79'),
    (0x88F641, 'A9 BF 18', 'A9 BF 78'), (0x88F660, 'A9 3F 17', 'A9 3F 77'),
    (0x88F67F, 'A9 7F 16', 'A9 7F 76'), (0x88F69E, 'A9 FF 14', 'A9 FF 74'),
    (0x88F6BD, 'A9 3F 14', 'A9 3F 74'), (0x88F6DC, 'A9 BF 12', 'A9 BF 72'),
    (0x88F6FB, 'A9 FF 11', 'A9 FF 71'), (0x88F71A, 'A9 3F 11', 'A9 3F 71'),
    (0x88F739, 'A9 7F 10', 'A9 7F 70'), (0x88F758, 'A9 BF 0F', 'A9 BF 6F'),
    (0x88F777, 'A9 FF 0E', 'A9 FF 6E'), (0x88F8BD, 'F4 00 00', 'F4 00 60'),
    (0x88F95C, 'F4 00 00', 'F4 00 60'), (0x88F98E, 'F4 00 00', 'F4 00 60'),
    (0x88F9B0, 'F4 00 00', 'F4 00 60'), (0x88FCED, 'F4 00 00', 'F4 00 60'),
    (0x89F2D4, 'A9 7C 03', 'A9 7C 63'), (0x89F550, 'A9 7C 03', 'A9 7C 63'),
    (0x89FCCF, 'A9 7C 03', 'A9 7C 63'),
]

# other immediates and data (pc, original bytes, new bytes)
FIXES = [
    # MVN within low RAM in bank $80 (it leaves DB = $80, which the code after it uses): the bank
    # stays, X/Y get +$6000
    (0x808372, 'A2 00 00 A0 01 00', 'A2 00 60 A0 01 60'),   # clear $0000-$00FF
    (0x808381, 'A2 98 01 A0 99 01', 'A2 98 61 A0 99 61'),   # clear $0198-$1F80
    (0x80D9A6, '69 BB 02', '69 BB 62'),     # OAM buffer fill: X = $02BB + n, Y = X + 4
    # VRAM upload queue, built with S as its write pointer from $0796 up ($15 = its end)
    (0x809C5F, 'A9 96 07', 'A9 96 67'),
    (0x80D06D, 'E9 96 0A', 'E9 96 6A'),
    (0x80D697, 'C9 91 0A', 'C9 91 6A'),
    (0x80D69C, 'A9 96 07', 'A9 96 67'),
    # DMA sources in low RAM, bank $00
    (0x808358, 'A9 53 00', 'A9 53 60'),     # VRAM fill
    (0x80D7BD, 'A9 BB 02', 'A9 BB 62'),     # OAM
    (0x819CA5, 'A9 53 00', 'A9 53 60'),     # VRAM fill, low and high bytes
    (0x819CD5, 'A9 54 00', 'A9 54 60'),
    # HDMA table (indirect, data bank $00): pointers to $0AAB-$0AB3
    (0x8591A4, '1C AB 0A 23 AD 0A 38 AF 0A 08 B1 0A 23 B3 0A 00',
               '1C AB 6A 23 AD 6A 38 AF 6A 08 B1 6A 23 B3 6A 00'),
    (0x81B81F, '7F 00 7E 00', '41 00 40 00'),   # bank table of the two map buffers ($81BADD)
    (0x81B937, 'C9 7E 00', 'C9 40 00'),     # ... compared with the stored bank ($7E5868,X)
    (0x81AC69, '09 7E 00', '09 40 00'),     # pointer bank $75
    (0x81E7A2, '1B 1F', '1B 7F'),           # text table $81E770, entry 25: the password ($81E571)
    # Falcon: loops over the object records with D = $037C-$0B6A (+$46), and D = $037C + n
    (0x88F436, 'C9 B0 0B', 'C9 B0 6B'),
    (0x89F545, 'C9 B0 0B', 'C9 B0 6B'),
    (0x89F57C, 'C9 B0 0B', 'C9 B0 6B'),
    (0x89FCDC, 'C9 B0 0B', 'C9 B0 6B'),
    (0x88EF8F, '69 7C 03', '69 7C 63'),
    # name entry / high scores: text from $00:02A3 and $00:0150 + n ($85F1B6: [$5D] = X, Y)
    (0x85ED40, '69 50 01', '69 50 61'),
    (0x85ED56, 'A2 A3 02', 'A2 A3 62'),
    (0x85EFE3, 'A2 A3 02', 'A2 A3 62'),
    # object lists $1C0C-$1C1A: tail and head pointers, used through ($3D) and ($3F)
    (0x80A421, 'A9 0E 1C', 'A9 0E 7C'),
    (0x80A424, 'A0 0C 1C', 'A0 0C 7C'),
    (0x80A429, 'A9 12 1C', 'A9 12 7C'),
    (0x80A42C, 'A0 10 1C', 'A0 10 7C'),
    (0x80A431, 'A9 16 1C', 'A9 16 7C'),
    (0x80A434, 'A0 14 1C', 'A0 14 7C'),
    (0x80A439, 'A9 1A 1C', 'A9 1A 7C'),
    (0x80A43C, 'A0 18 1C', 'A0 18 7C'),
]
# sa1_lowram.txt sites that keep their operand in --fastrom builds: MEMSEL writes through X
# ($420D = 1). Relocated they hit ROM and do nothing.
FASTROM_LOW = {0x808876, 0x838EBF}
SKIP_LOW = set()

# 16-bit pointers to low RAM used with DB = a system bank: the pointer gets +$6000 where it is
# made (A < $2000 -> A + $6000; C = 0 after the CMP when it adds).
_n = [0]


def LOWPTR_():
    _n[0] += 1
    return f'CMP #$2000\n BCS lp{_n[0]}\n ADC #$6000\nlp{_n[0]}:'


# (pc, original bytes, stub body; M = X = 16): the bytes become JSL stub (+ NOPs)
JSL_STUBS = [
    # script ops reading/writing a variable through the pointer at $6D (from the script)
    (0x80CD09, 'B7 6A 85 6D', 'LDA [$6A],Y\n ' + LOWPTR_() + '\n STA $6D'),
    (0x80CD16, 'B7 6A 85 6D', 'LDA [$6A],Y\n ' + LOWPTR_() + '\n STA $6D'),
    (0x80CD24, 'B7 6A 65 B0 85 6D', 'LDA [$6A],Y\n ADC $B0\n ' + LOWPTR_() + '\n STA $6D'),
    (0x80CD47, 'B7 6A 85 6D', 'LDA [$6A],Y\n ' + LOWPTR_() + '\n STA $6D'),
    (0x8199F9, 'B7 6A 85 6D', 'LDA [$6A],Y\n ' + LOWPTR_() + '\n STA $6D'),
    # camera zone table $82:($0B13): with no table (0) the game searches low RAM through $82:0000
    (0x81939C, 'AD 13 0B 85 6A', 'LDA $6B13\n ' + LOWPTR_() + '\n STA $6A'),
    # stage 15 (Death Star surface): distance shade table $B1:FC5C, read past its end ($B2:0000 up
    # mirrors low RAM): $00:5C5C + X = $6000 + the same offset
    (0x85DA6D, 'BF 5C FC B1', 'CPX #$03A4\n BCC shd1\n CPX #$23A4\n BCS shd1\n LDA $005C5C,X\n RTL\n'
                              'shd1: LDA $B1FC5C,X'),
]
# (pc, original bytes, stub body ending in JML)
JML_STUBS = [
    # menu helpers called with a pointer to RAM in A: step a setting, read a setting
    (0x81E6FD, '85 6D 86 A1', LOWPTR_() + '\n STA $6D\n STX $A1\n JML $81E701'),
    (0x81DF04, '84 57 85 70', 'STY $57\n ' + LOWPTR_() + '\n STA $70\n JML $81DF08'),
    # Falcon: run-length decoder writing $7F:03A0+n through the WRAM port $2180 (which only
    # reaches real WRAM): rewritten to store to $41:03A0+n. A = n (16-bit); [$05] = source,
    # $14 = high nibble of every byte; source byte: count (0 = 16) << 4 | low nibble, 0 = end.
    (0x87F3DF, '18 69 A0 03', """CLC
 ADC #$03A0
 TAY
 PHB
 SEP #$20
 .a8
 LDA #$41
 PHA
 PLB
 LDA #$00
 XBA
rle1: LDA [$05]
 BEQ rle9
 INC $05
 BNE rle2
 INC $06
rle2: PHA
 AND #$F0
 LSR
 LSR
 LSR
 TAX
 PLA
 AND #$0F
 ORA $14
 JMP (rletab,X)
""" + ''.join(f'rle_{k}: STA $0000,Y\n INY\n' for k in range(16, 0, -1)) + """ BRA rle1
rle9: PLB
 JML $87F45B
rletab: .dw rle_16, """ + ', '.join(f'rle_{k}' for k in range(1, 16)) + '\n .a16'),
]
STUBS = 0x20A000        # file $202000

# native NMI and IRQ vectors ($FFEA, $FFEE): the game's JMLs, written at $0100/$0104 by
# $838ED8 and by the Falcon engine ($88F4EF), are now at $6100/$6104
VECTORS = [(0x7FEA, '00 01', '00 61'), (0x7FEE, '04 01', '04 61')]

LONG_OPS = {0xAF, 0xBF, 0x8F, 0x9F, 0x0F, 0x1F, 0x2F, 0x3F, 0x4F, 0x5F, 0x6F, 0x7F, 0xCF, 0xDF, 0xEF, 0xFF}


def relocate(rom, fastrom=False):
    for t in LONG_SITES:
        a = int(t, 16)
        o = off(a)
        if rom[o] not in LONG_OPS or rom[o + 3] not in (0x7E, 0x7F):
            raise SystemExit(f'{a:06X}: not a long WRAM operand: {rom[o:o + 4].hex(" ")}')
        rom[o + 3] -= 0x3E
    for t in LONG_LOW:
        a, old = t.split(':')
        old = bytes.fromhex(old)
        v = int.from_bytes(old[1:3], 'little')
        assert v < 0x2000 and old[3] in (0x00, 0x80), t
        patch(rom, int(a, 16), old, old[:1] + (v + RAMOFF).to_bytes(2, 'little') + old[3:])
    for t in BANK_IMM:
        a, old = t.split(':')
        old = bytes.fromhex(old)
        new = old[:1] + bytes(b - 0x3E if b in (0x7E, 0x7F) else b for b in old[1:])
        if old[0] not in (0xA9, 0xA2, 0xA0, 0xF4) or new == old:
            raise SystemExit(f'{a}: not a bank immediate: {old.hex(" ")}')
        patch(rom, int(a, 16), old, new)
    for a, old, new in MOVES + STACK_DP + FIXES:
        patch(rom, a, bytes.fromhex(old), bytes.fromhex(new))
    for a, old, new in VECTORS:
        patch(rom, a, bytes.fromhex(old), bytes.fromhex(new), file_offset=True)
    src = ''
    for i, (a, old, body) in enumerate(JSL_STUBS):
        src += f' .a16\n .i16\nstub{i}: {body}\n RTL\n'
    for i, (a, old, body) in enumerate(JML_STUBS):
        src += f' .a16\n .i16\njstub{i}: {body}\n'
    code, syms = assemble(src, STUBS, m=0, x=0)
    patch(rom, STUBS, b'\xFF' * len(code), code)
    moved = set()
    for op, name, stubs in ((0x22, 'stub', JSL_STUBS), (0x5C, 'jstub', JML_STUBS)):
        for i, (a, old, body) in enumerate(stubs):
            old = bytes.fromhex(old)
            patch(rom, a, old, long_op(op, syms[f'{name}{i}']) + b'\xEA' * (len(old) - 4))
            moved |= set(range(a, a + len(old)))
    for line in open(LOWRAM_LIST):
        if line.startswith('#') or not line.strip():
            continue
        t = line.split()
        a, old = int(t[0], 16), bytes.fromhex(''.join(t[1:4]))
        v = int.from_bytes(old[1:], 'little')
        assert v < 0x2000
        if a in moved or a in SKIP_LOW or (fastrom and a in FASTROM_LOW):
            continue
        patch(rom, a, old, old[:1] + (v + RAMOFF).to_bytes(2, 'little'))


# ---------------------------------------------------------------------------------------------
# Title stage select (see the docstring).
STAGE_SEL = 0x31C0
SS_CODE = 0x209000      # file $201000, after BOOT
SCENE_TABLE = 0x808627
# the 20 gameplay scenes in play order (tools/rotj/trace/stage_rom.py)
STAGES = [(0x14, 0x12), (0x04, 0x02), (0x04, 0x07), (0x04, 0x01), (0x04, 0x08), (0x04, 0x05),
          (0x04, 0x06), (0x12, 0x11), (0x04, 0x0A), (0x04, 0x0B), (0x04, 0x03), (0x0C, 0x10),
          (0x04, 0x09), (0x04, 0x0F), (0x14, 0x13), (0x04, 0x0E), (0x04, 0x0C), (0x04, 0x0D),
          (0x0A, 0x01), (0x0A, 0x02)]


def scene_table(rom):
    t, a = [], SCENE_TABLE
    while rom[off(a)] != 0xFF:
        t.append(tuple(rom[off(a):off(a) + 4]))
        a += 4
    return t


def stage_select(rom):
    r = lambda a: f'${a + RAMOFF:04X}'      # game RAM below $2000
    t = scene_table(rom)
    assert t[0] == (0x06, 0x15, 0x00, 0x00), t[0]
    # each stage's entry; from it the table goes through scenes ($06) only to the next stage
    entries = [0]
    for i, (m, l) in enumerate(STAGES[:-1]):
        k = [j for j, e in enumerate(t) if e[:2] == (m, l)]
        assert len(k) == 1, f'stage {m:02X} {l:02X}: {len(k)} entries'
        entries.append(k[0] * 4)
        nxt = t[k[0]][2:]
        while nxt != STAGES[i + 1]:
            assert nxt[0] == 0x06, f'after stage {i + 1}: {nxt}'
            nxt = [e for e in t if e[:2] == nxt][0][2:]

    def tiles(text):
        return [0x215C if ch == ' ' else 0x2934 + int(ch) if ch.isdigit() else
                0x2934 if ch == 'O' else 0x291A + ord(ch) - 65 for ch in text]
    names = [w for n in range(len(STAGES)) for w in tiles(('START GAME' if n == 0 else f'STAGE {n + 1}').ljust(10))]
    n = len(STAGES)
    src = f"""
ss_title: .a16
        .i16
        LDA {r(0x04DF)}       ; buttons pressed (title: once per press)
        AND #$0300
        BEQ ss_draw
        AND #$0100      ; Right: next stage
        BEQ ss_left
        LDA.l ${STAGE_SEL:06X}
        INC
        CMP #{n}
        BCC ss_set
        LDA #$0000
        BRA ss_set
ss_left: LDA.l ${STAGE_SEL:06X}
        DEC
        BPL ss_set
        LDA #{n - 1}
ss_set: STA.l ${STAGE_SEL:06X}
        STZ {r(0x0AA1)}       ; demo timer
        LDA #$000C      ; the menu's move sound
        JSL $8388B8
        REP #$30
ss_draw: LDA.l ${STAGE_SEL:06X}
        CMP #{n}
        BCC ss_ok
        LDA #$0000
        STA.l ${STAGE_SEL:06X}
ss_ok:  ASL
        TAX
        LDA.l ss_off,X
        TAX
        LDY #$0396      ; row 14, column 11
ss_put: LDA.l ss_names,X
        STA [$1B],Y
        INX
        INX
        INY
        INY
        CPY #$03AA
        BCC ss_put
        LDA {r(0x04DF)}       ; displaced
        BIT #$3000
        RTL

ss_go:  PHP
        REP #$30
        LDA {r(0x01BE)}       ; mode
        CMP #$0006
        BNE ss_no
        LDA {r(0x01C0)}       ; scene: the title
        CMP #$0015
        BNE ss_no
        LDA {r(0x023B)}       ; demo
        BNE ss_no
        LDA {r(0x0731)}       ; title cursor: START GAME
        BNE ss_no
        LDA.l ${STAGE_SEL:06X}
        BEQ ss_no
        CMP #{n}
        BCS ss_no
        PHA
        JSL $85B6EE     ; all Force powers, as a password gives them
        REP #$30
        PLA
        ASL
        TAX
        LDA.l ss_entry,X
        TAX
        PLP
        JML $80871C     ; the dispatcher with X = that entry
ss_no:  LDX #$0000      ; (as $8086F7 set it)
        PLP
        SEP #$20        ; displaced
        REP #$10
        JML $8086FE
ss_entry: .dw {', '.join(f'${e:04X}' for e in entries)}
ss_off: .dw {', '.join(f'${i * 20:04X}' for i in range(n))}
ss_names: .dw {', '.join(f'${w:04X}' for w in names)}
"""
    code, syms = assemble(src, SS_CODE, m=0, x=0)
    patch(rom, SS_CODE, b'\xFF' * len(code), code)
    patch(rom, 0x81DB9E, bytes.fromhex('AD DF 64 89 00 30'), long_op(0x22, syms['ss_title']) + b'\xEA\xEA')
    patch(rom, 0x8086FA, bytes.fromhex('E2 20 C2 10'), long_op(0x5C, syms['ss_go']))


# ---------------------------------------------------------------------------------------------
# Milestone 3: the heavy part of the game frame runs on the SA-1 (see the docstring). The method
# and most of the code are Empire's (games/snes/ssw-esb/make_esb_sa1.py).
#
# Mailboxes in I-RAM (both CPUs see it at $3000-$37FF in every system bank): $3100 S-CPU -> SA-1,
# $3110 SA-1 -> S-CPU. +0 request flag, +2 done flag, +4 address, +6 bank ($0100 set: an RTL
# routine), +8 A, +A X, +C Y, +E P, +F DB. The executor pushes a return chain (its RTL return,
# then for an RTS routine the address of an RTL in the routine's bank), loads the registers and
# JMLs to the target; the registers it ends with go back to the caller.
# The S-CPU waits in a loop in WRAM (no ROM/BW-RAM bus conflicts with the SA-1), serving the
# SA-1's requests. NMI: the S-CPU stops the SA-1 (CCNT $2200 bit 6) from NMI entry to exit, so
# the NMI never runs alongside game logic, as on the original.
M3 = 0x218000           # file $208000
# modes ($01BE) whose frame routine (table $80:8611) and pre-frame routine (table $81:A79A: scrolling,
# Mode 7 floors) run on the SA-1: 4 platform stages, $0C Falcon in space, $12 speeder bikes,
# $14 speeder and Death Star surface
OFFLOAD = {4, 0x0C, 0x12, 0x14}
WRAM_WAIT = 0x7E8000    # the S-CPU's wait loop, copied to WRAM at boot (free since milestone 2)
WRAM_WAIT_ROM = 0x21F000
WRAM_WAIT2 = 0x7E8040   # the Falcon handler's wait for the SA-1's frame work
WRAM_WAIT_LEN = 0x40    # each
MB_S2A, MB_A2S = 0x3100, 0x3110
# Frame caps: level ($01C0) -> at least that many vblanks a game frame. Movement is per frame, so a stage
# that lagged all the time plays too fast at full speed.
FRAME_CAPS = {0x12: 2, 0x13: 3}
M7_LAST = 0x0031B0      # NMI count at the capped mode's last frame
# an RTL and an RTS in each code bank (return chain of the remote calls)
RTL_IN = {0x80: 0x808553, 0x81: 0x818052, 0x82: 0x82AB15, 0x83: 0x83845E, 0x84: 0x84A80D, 0x85: 0x858047}
RTS_IN = {0x80: 0x808018, 0x81: 0x818133, 0x82: 0x82EDF6, 0x83: 0x8380EA, 0x84: 0x84B536, 0x85: 0x858084}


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


NATIVE = {
    # $808F41: $9D.l = signed $A1 * signed 8-bit $A3 (was the PPU multiplier); $A0 = 0
    0x808F41: '''
        .a16
        REP #$20
        PHA
        LDA #$0000
        STA $002250     ; MCNT: multiply
        LDA $A1
        STA $002251
        LDA $A3
        AND #$00FF
        BIT #$0080
        BEQ n70_p
        ORA #$FF00
n70_p:  STA $002253
        NOP
        LDA $002306
        STA $9D
        LDA $002308
        AND #$00FF
        STA $9F
        PLA
        SEP #$20
        LDA $9F
        REP #$20
        JML $808018
''',
    # $808F93: $9D.l = $A1 * $A3 (16x16 unsigned); A = $9E, X = $A3, Y = $A2 (8-bit index)
    0x808F93: '''
        .a16
        .i16
        PHP
        REP #$20
        SEP #$10
        STZ $9D
        STZ $9F
        LDA $A1
        BEQ n8c_z
        LDA $A3
        BEQ n8c_z
        JSR mulu
        LDX $A3
        LDY $A2
        LDA $9E
n8c_z:  PLP
        JML $808018
''',
    # $808FEF: $9D.l = $A1 * $A3 signed, by absolute values (left in $A1/$A3) and a sign flag
    # $A5 = $00FF; the original's sign logic is kept (it also flags $8000 * negative)
    0x808FEF: '''
        .a16
        .i16
        PHP
        REP #$20
        SEP #$10
        STZ $A5
        LDA $A1
        BPL n9s_3f
        EOR #$FFFF
        INC A
        STA $A1
        LDA $A3
        BPL n9s_49
        EOR #$FFFF
        INC A
        STA $A3
        BPL n9s_4d
n9s_3f: LDA $A3
        BPL n9s_4d
        EOR #$FFFF
        INC A
        STA $A3
n9s_49: LDX #$FF
        STX $A5
n9s_4d: JSR mulu
        LDY $A2
        LDX $A5
        BPL n9s_p
        LDA $9D
        EOR #$FFFF
        CLC
        ADC #$0001
        STA $9D
        LDA $9F
        EOR #$FFFF
        ADC #$0000
        STA $9F
        PLP
        JML $808018
n9s_p:  LDA $9E
        PLP
        JML $808018
''',
    # $809078: A = A(8) * X(8)
    0x809078: '''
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
        JML $808018
''',
    # $8090A9: A = A / X(8) (remainder kept at $3146 for $8090E1)
    0x8090A9: '''
        .a16
        .i16
        STA $003142
        TXA
        STA $003140
        JSR udiv
        LDA $003144
        JML $808018
''',
    # $8090E1: the remainder of the $8090A9 divide just before (inside $8090C4, 24 / 8 bits)
    0x8090E1: '''
        .a16
        LDA $003146
        AND #$00FF
        JML $8090E7
''',
    # $809146: $A1.l = $9D.l / X, both normalized to 16/8 bits, quotient shifted back
    0x809146: '''
        .a16
        .i16
        REP #$30
        PHX
        LDX #$0000
        LDA $9F
        BEQ nb_45
nb_3b:  INX
        LSR A
        BEQ nb_43
        ROR $9D
        BRA nb_3b
nb_43:  ROR $9D
nb_45:  LDA $9D
        STA $003142
        PLA
nb_4b:  CMP #$0100
        BCC nb_54
        DEX
        LSR A
        BRA nb_4b
nb_54:  STA $003140
        JSR udiv
        STZ $A3
        TXA
        BMI nb_70
        BEQ nb_7a
        LDA $003144
nb_68:  ASL A
        ROL $A3
        DEX
        BNE nb_68
        BRA nb_77
nb_70:  LDA $003144
nb_73:  LSR A
        INX
        BNE nb_73
nb_77:  STA $A1
        JML $808018
nb_7a:  LDA $003144
        STA $A1
        JML $808018
''',
    # $80D6E0: V counter in A (then clamped to 261, -> $3B): the SA-1's own (reading HCR $2302 latches)
    0x80D6E0: '''
        .a16
        SEP #$20
        LDA $002302
        LDA $002305
        AND #$01
        XBA
        LDA $002304
        REP #$20
        JML $80D6F5
''',
    # $80D700: random number from the H counter
    0x80D700: '''
        .a16
        SEP #$20
        LDA $002302
        STA $3B
        LDA $002303
        AND #$01
        STA $3C
        REP #$20
        LDA $3B
        JML $808018
''',
    # $81A760 (in $81A756): A(8) * map width $0701 + Y; $23 copied to $26 and $69
    0x81A760: '''
        .a16
        .i16
        SEP #$20
        PHA
        LDA #$00
        STA $002250
        STA $002252
        STA $002254
        PLA
        STA $002251
        LDA $6701
        STA $002253
        LDA #$00
        STA $002254
        LDA $23
        STA $26
        STA $69
        REP #$20
        TYA
        CLC
        ADC $002306
        JML $81A778
''',
    # $81FAB4: A = A(8) * X(8), X kept
    0x81FAB4: '''
        .a16
        .i16
        REP #$30
        AND #$00FF
        STA $003142
        LDA #$0000
        STA $002250
        LDA $003142
        STA $002251
        TXA
        AND #$00FF
        STA $002253
        NOP
        LDA $002306
        JML $81FACC
''',
    # $81FBE3: A = A / X(8)
    0x81FBE3: '''
        .a16
        .i16
        STA $003142
        TXA
        STA $003140
        JSR udiv
        LDA $003144
        JML $81FBF9
''',
    # $85E637 (in $85E62C): A = A / Y(8)
    0x85E637: '''
        .a16
        .i16
        STA $003142
        TYA
        STA $003140
        JSR udiv
        LDA $003144
        JML $85E64C
''',
    # $85E657 (in $85E62C): the same for a negative dividend
    0x85E657: '''
        .a16
        .i16
        STA $003142
        TYA
        STA $003140
        JSR udiv
        LDA $003144
        JML $85E66C
''',
    # $89FB67 (Falcon): signed 8.8 multiply, both factors rounded to multiples of $40; arguments and result
    # on the stack (D = S: $08, $0A -> $0C). (n * $40) * (m * $40) >> 14 = n * m / 4. SEI: the Falcon's frame
    # work interrupts the main thread on the SA-1 and multiplies too.
    0x89FB67: '''
        .a16
        .i16
        PHD
        PHA
        TSC
        TCD
        PHP
        SEI
        STZ $01
        LDA $08
        CLC
        ADC #$0020
        AND #$FFC0
        STA $08
        ASL A
        ROL $01
        ASL A
        ROL $01
        LDA $0A
        CLC
        ADC #$0020
        AND #$FFC0
        STA $0A
        ASL A
        ROL $01
        ASL A
        ROL $01
        ASL $01
        LDX $01         ; (the original leaves its jump-table index in X and A)
        LDA #$0000
        STA $002250     ; MCNT: multiply
        LDA $08
        STA $002251
        LDA $0A
        STA $002253
        NOP
        LDA $002306
        ASL A
        STA $0C
        LDA $002308
        ROL A
        ASL $0C
        ROL A
        STA $0C
        PLP
        PLA
        PLD
        RTL
''',
}

# Hooks: (address, bytes there after the RAM relocation (whole instructions, position
# independent: the S-CPU runs a copy of them and goes on after them), SA-1 side: None = NATIVE,
# 'rts'/'rtl' = the S-CPU runs the whole routine while the SA-1 waits, 'step' = the S-CPU runs
# only these bytes, for the SA-1 too).
HOOKS = [
    (0x808F41, 'E2 20 A5 A1', None),
    (0x808F93, '08 C2 20 E2 10', None),
    (0x808FEF, '08 C2 20 E2 10', None),
    (0x809078, 'E2 30 8D 02 42', None),
    (0x8090A9, '8D 04 42 8A', None),
    (0x8090E1, 'AD 16 42 29 FF 00', None),
    (0x809146, 'C2 30 DA A2 00 00', None),
    (0x80D6E0, 'E2 20 AD 37 21', None),
    (0x80D700, 'E2 20 AD 37 21', None),
    (0x81A760, 'E2 20 8D 02 42', None),
    (0x81FAB4, 'C2 30 E2 20', None),
    (0x81FBE3, '8D 04 42 8A', None),
    (0x85E637, '8D 04 42 98', None),
    (0x85E657, '8D 04 42 98', None),
    (0x89FB67, '0B 48 3B 5B', None),
    # sound: commands and music uploads to the APU
    (0x8381C8, '08 E2 20 C2 10', 'rts'),
    (0x83888E, 'E2 20 C2 10', 'rtl'),
    (0x8381F3, 'C2 30 8D F4 61', 'rtl'),
    # rare branches (tools/rotj/trace/iosites.py over the frame routines, every object AI and every
    # script native)
    (0x808BCF, 'E2 30 A2 01', 'rts'),       # joypad read ($4016), from the pause loop $808C5C
    (0x81D98F, '8D 2F 67 22 42 8E 85', 'rtl'),  # pause menu and sub-screens: DMA, own loop, SEI
    (0x858E42, 'E2 20 64 7F', 'rtl'),       # HDMA off
    (0x85C5C7, '22 8C C5 85', 'rtl'),       # end of a life: colour effects off
    (0x81CE92, 'AE BE 7C DD C2 7C', 'rtl'), # section graphics on a BG
    (0x81CFEA, 'E2 20 AC BE 7C', 'rtl'),    # BG tilemap base $2107+n
    (0x80FB1A, '8D 0F 67 E2 20', 'rts'),    # arms an IRQ split: $4211, CLI
    (0x83CD93, 'E2 30 AD 0B 67', 'rtl'),    # mosaic
    (0x85A109, 'E2 20 A9 13', 'rtl'),       # $212C
    (0x82F09F, 'A2 00 00 22 F5 8A 80', 'rtl'),  # BG fills with the screen off
    (0x82F286, 'A2 00 00 22 F5 8A 80', 'rtl'),
    (0x83C8BF, 'AD 81 62 0A', 'rts'),       # PPU multiply + divide
    # object script natives found by scripts.py (not in the traces): the walk reaches their I/O
    # (iogroup.sh: VRAM and HDMA/DMA writes, the vblank poll of $81D094 / $81D014)
    (0x83B067, '22 75 ED 80', 'rtl'),       # object 12E: $80ED75, then $8086EF
    (0x83CA88, '9C BE 7C 22 94 D0 81', 'rtl'),  # object 11C: $1CBE, $81D094
    (0x83CAFC, '9C BE 7C 22 14 D0 81', 'rtl'),  # object 11C: $1CBE, $81D014, $858E4E
]


# inline uses of the S-CPU's multiplier/divider whose result is read later (site, read):
MUL7 = [(0x82F0D8, 0x82F0F6), (0x82F217, 0x82F235), (0x85CB24, 0x85CB36)]      # A(8) * 7
MUL128 = [(0x82F111, 0x82F11E), (0x82F250, 0x82F25D)]                          # A(8) * $80
DIV50 = [(0x82F7E1, 0x82F802), (0x82F831, 0x82F85B), (0x82F9FB, 0x82FA0F), (0x82FB98, 0x82FBAC),
         (0x82FBC1, 0x82FBD5)]                                                  # A / $50


def serve_src(n, b):
    """Executor for mailbox b: called with JSR, REP #$30, DB a system bank."""
    r = '\n'.join(f'        LDX #${(a - 1) & 0xFFFF:04X}\n        CMP #${k:04X}\n        BEQ sv{n}_push'
                  for k, a in RTL_IN.items() if a)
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


def offload_stub(name, table, end, caps=None):
    """S-CPU: call the mode's routine from table (JSR (table,X), X = $01BE): on the SA-1 when the
    mode is in OFFLOAD (the S-CPU waits, serving the SA-1's requests), else here. caps = {level:
    vblanks}: that level's frames start at least that many NMIs apart (count at M7_LAST)."""
    bank = table >> 16
    capsrc = '' if not caps else f'''        LDX $61C0
        CPX #$0020
        BCS {name}_nocap
        LDA.l {name}_caps,X
        AND #$00FF
        BEQ {name}_nocap
        STA $3124
{name}_cap:
        LDA $6709
        SEC
        SBC ${M7_LAST:04X}
        CMP $3124
        BCS {name}_capok
        JSL $808B0B     ; wait for the next NMI
        BRA {name}_cap
{name}_capok:
        LDA $6709
        STA ${M7_LAST:04X}
{name}_nocap:
        LDX $61BE
'''
    captab = '' if not caps else f'''{name}_caps:
        .db {', '.join(str(caps.get(i, 0)) for i in range(0x20))}
'''
    return f'''
; ---------------- JSR (${table & 0xFFFF:04X},X) in bank ${bank:02X}, X = $01BE
{name}:
        REP #$30
        LDX $61BE
        LDA.l {name}_off,X
        BEQ {name}_local
{capsrc}        PHP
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
        .dw {', '.join('1' if i in OFFLOAD else '0' for i in range(0, 0x16, 2))}
{captab}'''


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
        LDA $05,S
        STA $0031E2     ; PC
        LDA $07,S
        STA $0031E4     ; PB
        TSC
        CLC
        ADC #$0007
        STA $0031E6     ; S before the NMI
        LDA $08,S
        STA $0031E8     ; the 8 bytes above it: return addresses
        LDA $0A,S
        STA $0031EA
        LDA $0C,S
        STA $0031EC
        LDA $0E,S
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
        LDA #$6000      ; direct page, as on the S-CPU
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

{offload_stub('pre_stub', 0x81A79A, 'RTL', FRAME_CAPS)}
{offload_stub('frame_stub', 0x808611, 'RTL')}
'''
    for r, old, kind in HOOKS:
        old = bytes.fromhex(old)
        if kind == 'step':
            a_text = call_s(f'st_{r:06X}') + f'        JML ${r + len(old):06X}'
            s += f'''
st_{r:06X}:
        .db {', '.join(f'${b:02X}' for b in old)}
        RTL
'''
        else:
            a_text = NATIVE[r] if kind is None else remote(r, kind)
        s += f'''
hk_{r:06X}:
        PHP
        SEP #$20
        PHA
        LDA $000000
        BNE hk_{r:06X}_a
        PLA
        PLP
        .db {', '.join(f'${b:02X}' for b in old)}
        JML ${r + len(old):06X}
hk_{r:06X}_a:
        PLA
        PLP
        .a16
        .i16
{a_text}
'''
    s += f'''
; ---------------- SA-1: unsigned $3142 / ($3140 & $FF) -> $3144, as the S-CPU's divider
; (quotient $FFFF for 0); the SA-1's divider takes a signed dividend: one bit less, then fixed up.
; Remainder -> $3146. Keeps X and Y; leaves MCNT = divide.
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
        LDA $002308
        STA $003146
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
        STA $003146
        CMP $003148
        BCC ud_ok
        SBC $003148     ; C = 1
        STA $003146
        LDA $003144
        INC A
        STA $003144
ud_ok:  PLP
        RTS
ud_0:   LDA $003142
        STA $003146
        LDA #$FFFF
        STA $003144
        PLP
        RTS


; ---------------- SA-1: $92.l = $96 * $98 unsigned (JSR, A 16-bit; A changed)
mulu:
        LDA #$0000
        STA $002250     ; MCNT: multiply (signed 16x16)
        LDA $A1
        STA $002251
        LDA $A3
        STA $002253     ; starts
        NOP
        LDA $002306
        STA $9D
        LDA $002308
        BIT $A1         ; unsigned: + b << 16 if a < 0, + a << 16 if b < 0
        BPL mu_1
        CLC
        ADC $A3
mu_1:   BIT $A3
        BPL mu_2
        CLC
        ADC $A1
mu_2:   STA $9F
        RTS

; ---------------- $808790 mode start. The S-CPU restarts the SA-1 (it may be waiting on a call
; that the mode change abandons) and clears the mailboxes; on the SA-1 (a mode change inside an
; offloaded routine) the S-CPU takes over the jump, and this SA-1 frame never returns.
hk_808790:
        .a16
        .i16
        PHP
        SEP #$20
        PHA
        LDA $000000
        BNE hk_808790_a
        PLA
        PLP
        REP #$30
        PHA
        JSR sa1_reset
        PLA
        TAX             ; displaced
        LDA #$7FFF
        JML $808796
hk_808790_a:
        PLA
        PLP
{remote(0x808790, 'rts')}

sa1_reset:              ; S-CPU, A changed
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
        RTS

; ---------------- $80B832: A(8) * $0701(8) + Y (replaces SEP .. ADC $4216; BRA to ASL)
mul_b832:
        SEP #$20
        PHA
        LDA $000000
        BNE mc_sa1
        PLA
        STA $4202
        LDA $6701
        STA $4203
        REP #$20
        TYA
        CLC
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
        LDA $6701
        STA $002253
        LDA #$00
        STA $002254     ; start
        REP #$20
        TYA
        CLC
        ADC $002306
        RTL

; ---------------- either CPU: A(8) * 7 -> $314C (replaces the writes to $4202/$4203; the code
; reads $314C where it read $4216)
mul7:
        .a16
        REP #$20
        AND #$00FF
        STA $314C
        ASL A
        ASL A
        ASL A
        SEC
        SBC $314C
        STA $314C
        RTL
; ---------------- either CPU, M = 1: A(8) * $80 -> $314C, then REP #$20
mul128:
        .a8
        STZ $314C
        LSR A
        STA $314D
        ROR $314C
        REP #$20
        RTL
; ---------------- either CPU: A / $50 -> $314C, at most 8 (every caller limits it to 4-6)
div50:
        .a16
        STZ $314C
d5_1:   CMP #$0050
        BCC d5_2
        SBC #$0050
        INC $314C
        PHA
        LDA $314C
        CMP #$0008
        PLA
        BCC d5_1
d5_2:   RTL

{falcon_src()}
; ---------------- NMI: hold the SA-1 while the NMI runs
nmi_in:
        REP #$30
        PHA
        PHX
        SEP #$20
        LDA #$40
        STA $002200     ; CCNT: SA-1 wait
        REP #$20
        JML $8089ED
nmi_out:
        SEP #$20
        LDA $004210     ; displaced
        LDA #${0x10 if SAMPLE else 0:02X}
        STA $002200     ; CCNT: SA-1 runs ({'and takes an NMI: --sample' if SAMPLE else 'no NMI'})
        JML $808A65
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


# Falcon (mode $0A, stages 19 and 20): its own engine. The main thread ($88F7BC: a loop over about 20
# coroutines, each with its own stack) runs on the SA-1 for the whole stage; the S-CPU sits in the
# WRAM wait loop, takes the V-IRQs and serves the main thread's sound calls. The frame work the
# original does inside its vblank IRQ ($88FA58-$88FADB: object physics, polygons) is an IRQ on the
# SA-1 too, raised by the S-CPU's handler: it interrupts the main thread as before, and the main thread's
# SEI/CLI sections keep protecting what they protected. While the S-CPU's handler does its short parts
# (DMA, the sound tick, the pause) the SA-1 is held (CCNT bit 6), as the handler used to stop the main thread.
# $6302 counts the vblanks to skip after a frame's work: the original's constant 2, plus the work's own
# time. FALCON_VB = vblanks from one frame's work to the next at best, by level $01C0 (the skip stays >= 2, so
# the main thread gets its share).
FALCON_VB = {1: 3, 2: 4}
HOLD_N = 0x3126         # S-CPU: nested holds (handlers can interrupt each other)
FALCON_DONE = 0x3128    # SA-1 -> S-CPU: frame work done


T_89FB67 = '''
; ---------------- --selftest: $89FB67 with its stack arguments from A and X; result -> A, its X -> Y
t_89FB67:
        PEA $0000
        PHA
        PHX
        JSL $89FB67
        TXY
        PLX
        PLA
        PLA
        RTL

'''
W2_SAMPLE = '''
w2_smp: SEP #$20
        LDA #$10
        STA $002200     ; SA-1 NMI: sample its PC
        REP #$20
        BRA w2_loop
'''


def falcon_src():
    return f'''
; ---------------- S-CPU (JSR, M = X = 16, DB a system bank): stop / resume the SA-1
hold:   SEP #$20
        INC ${HOLD_N:04X}
        LDA #$40
        STA $2200
        REP #$20
        RTS
release:
        SEP #$20
        DEC ${HOLD_N:04X}
        BNE rel_1
        STZ $2200
rel_1:  REP #$20
        RTS

; ---------------- $88F7B5: the engine is set up: hand the main thread over to the SA-1
falcon_start:
        STZ $6350       ; displaced
        STZ $6352
        TSC
        STA $3120
        TDC
        STA $3122
        STZ ${HOLD_N:04X}
        LDA #$6000      ; what the sound routines need when they run here
        TCD
        LDA #$1FFF      ; the S-CPU's stack: WRAM, unused since milestone 2
        TCS
        LDA #$3018
        STA $2207       ; CIV (an S-CPU register) -> $3018: JML sa1_irq
        LDA #!sa1_falcon
        STA ${MB_S2A + 4:04X}
        LDA #^sa1_falcon
        ORA #$0100
        STA ${MB_S2A + 6:04X}
        STZ ${MB_S2A + 0xE:04X}
        STZ ${MB_S2A + 2:04X}
        LDA #$0001
        STA ${MB_S2A:04X}
        CLI
        JML ${WRAM_WAIT:06X}

; ---------------- SA-1: the main thread, and the frame work as an IRQ
sa1_falcon:
        REP #$30
        SEI
        LDA $3122
        TCD
        LDA $3120
        TCS
        PEA $8080
        PLB
        PLB
        LDA #!sa1_irq
        STA $3019
        SEP #$20
        LDA #$5C
        STA $3018
        LDA #^sa1_irq
        STA $301B
        LDA #$80
        STA $220B       ; CIC: nothing pending
        LDA #{0x90 if SAMPLE else 0x80}
        STA $220A       ; CIE: IRQ from the S-CPU
        REP #$20
        CLI
        JML $88F7BC
sa1_irq:
        REP #$30
        PHA
        PHX
        PHY
        PHB
        PEA $0000
        PLB
        PLB
        SEP #$20
        LDA #$80
        STA $220B       ; CIC: acknowledged
        REP #$20
        JML $88FA58
sa1_irq_end:            ; from $88FADC
        LDA #$0001
        STA ${FALCON_DONE:04X}
        PLB
        PLY
        PLX
        PLA
        RTI

; ---------------- $88FA4F: S-CPU, vblank handler, uploads done, SA-1 held: write the Mode 7 and
; colour registers, then have the SA-1 do the frame work
falcon_work:
        CLI
        JSL $87FE61
        JSL $87FEC6
        SEI
        STZ ${FALCON_DONE:04X}
        SEP #$20
        DEC ${HOLD_N:04X}
        LDA #$80
        STA $2200       ; CCNT: SA-1 runs, IRQ
        REP #$20
        CLI
        JSL ${WRAM_WAIT2:06X}
        SEI
        LDX $61C0
        LDA.l falcon_vb,X
        AND #$00FF
        SEC             ; + $6302 + 1: that is -1 at the start of the work, one less per vblank it took
        ADC $6302
        BMI fw_min
        CMP #$0002
        BCS fw_set
fw_min: LDA #$0002
fw_set: STA $6302
        JML $88FAE3
falcon_vb:
        .db {', '.join(str(FALCON_VB.get(i, 2)) for i in range(16))}

; ---------------- the parts of the S-CPU's handlers that hold the SA-1
tick_in:                ; $88F957: sound tick
        INC $6304
        JSR hold
        CLI
        JML $88F95B
tick_out:               ; $88F965
        SEI
        STZ $6304
        JSR release
        JML $88F969
pause_in:               ; $88F983: pause (loops here until Start is pressed again)
        INC $6306
        JSR hold
        CLI
        JML $88F987
pause_out:              ; $88F9BF
        SEI
        STZ $6306
        JSR release
        JML $88F9C3
vbl_in:                 ; $88FA00: vblank uploads
        DEC $6302
        JSR hold
        CLI
        JML $88FA04

; ---------------- $88F53F: the engine ends (main thread). On the SA-1: the S-CPU takes over its stack and
; goes on; this SA-1 never returns
hk_88F53F:
        PHP
        SEP #$20
        PHA
        LDA $000000
        BNE fe_a
        PLA
        PLP
        SEI             ; displaced
        SEP #$20
        STZ $4200
        JML $88F545
fe_a:   PLA
        PLP
        SEI
        TSC
        STA $003120
        TDC
        STA $003122
{call_s('falcon_end')}
falcon_end:
        SEI
        JSR sa1_reset
        LDA $003120
        TCS
        LDA $003122
        TCD
        SEP #$20
        LDA #$80        ; DB as in the engine's main thread
        PHA
        PLB
        STZ $4200
        JML $88F545

{T_89FB67 if any(a.startswith('--selftest') for a in sys.argv) else ''}; ---------------- SA-1: multiplicand for the palette fade $87F953
mul_a:  STZ $2250       ; (16 bits: clears $2251 too)
        STA $2251
        STZ $2253       ; (low bytes of 0 are harmless)
        RTL
'''


def falcon_patches(rom, syms, jml, jsl):
    for a, old, name in (
            (0x88F7B5, '9C 50 63 9C 52 63 58', 'falcon_start'), (0x88FA4F, '58 22 61 FE 87 22 C6 FE 87', 'falcon_work'),
            (0x88FADC, '78 A9 02 00', 'sa1_irq_end'), (0x88F957, 'EE 04 63 58', 'tick_in'),
            (0x88F965, '78 9C 04 63', 'tick_out'), (0x88F983, 'EE 06 63 58', 'pause_in'),
            (0x88F9BF, '78 9C 06 63', 'pause_out'), (0x88FA00, 'CE 02 63 58', 'vbl_in'),
            (0x88F53F, '78 E2 20 9C 00 42', 'hk_88F53F')):
        old = bytes.fromhex(old)
        patch(rom, a, old, jml(syms[name]) + b'\xEA' * (len(old) - 4))
    # palette fade $87F953 (only runs on the SA-1): $4202/$4203/$4217 -> the SA-1's multiplier
    patch(rom, 0x87F9C4, bytes.fromhex('E2 20 8D 02 42 C2 20'), jsl(syms['mul_a']) + b'\xEA' * 3)
    patch(rom, 0x87FA4E, bytes.fromhex('E2 20 49 FF 8D 02 42 C2 20'), b'\x49\xFF\x00' + jsl(syms['mul_a']) + b'\xEA' * 2)
    for a in (0x87F9D7, 0x87F9F8, 0x87FA1C, 0x87FA63, 0x87FA84, 0x87FAA8):
        patch(rom, a, bytes.fromhex('E2 20 8D 03 42 C2 20 A9 00 00 E2 20 AD 17 42'),
              bytes.fromhex('8D 53 22 EA EA EA EA A9 00 00 E2 20 AD 07 23'))


def sa1_core(rom):
    code, syms = assemble(m3_src(rom), M3, m=0, x=0)
    assert M3 + len(code) <= WRAM_WAIT_ROM
    patch(rom, M3, b'\xFF' * len(code), code)
    ww, _ = assemble(wram_wait_src(syms['serve_s_l']), WRAM_WAIT, m=0, x=0)
    assert len(ww) <= WRAM_WAIT_LEN
    patch(rom, WRAM_WAIT_ROM, b'\xFF' * len(ww), ww)

    ww, _ = assemble(f'''
        .a16
        .i16
w2_loop:
        LDX #$0008
w2_dly: DEX
        BNE w2_dly
        LDA.l ${FALCON_DONE:06X}
        BEQ {'w2_smp' if SAMPLE else 'w2_loop'}
        RTL
{W2_SAMPLE if SAMPLE else ''}''', WRAM_WAIT2, m=0, x=0)
    assert len(ww) <= WRAM_WAIT_LEN
    patch(rom, WRAM_WAIT_ROM + WRAM_WAIT_LEN, b'\xFF' * len(ww), ww)

    def jml(a):
        return long_op(0x5C, a)

    def jsl(a):
        return long_op(0x22, a)
    # $8088DC / $81A89B REP #$30 / LDX $01BE / JSR (table,X): the frame and pre-frame routines
    patch(rom, 0x8088DC, bytes.fromhex('C2 30 AE BE 61 FC 11 86'), jsl(syms['frame_stub']) + b'\xEA' * 4)
    patch(rom, 0x81A89B, bytes.fromhex('C2 30 AE BE 61 FC 9A A7'), jsl(syms['pre_stub']) + b'\xEA' * 4)
    for a in RTS_IN.values():
        assert rom[off(a)] == 0x60, f'{a:06X} is not RTS'
    for a in RTL_IN.values():
        assert rom[off(a)] == 0x6B, f'{a:06X} is not RTL'
    for r, old, *_ in HOOKS + [(0x808790, 'C2 30 AA A9 FF 7F')]:
        old = bytes.fromhex(old)
        for a in list(RTS_IN.values()) + list(RTL_IN.values()):
            assert not r <= a < r + len(old), f'hook {r:06X} covers the return byte {a:06X}'
        patch(rom, r, old, jml(syms[f'hk_{r:06X}']) + b'\xEA' * (len(old) - 4))
    # $80B832-$80B843: JSL mul_b832 / BRA $80B844
    old = bytes.fromhex('E2 20 8D 02 42 AD 01 67 8D 03 42 C2 20 98 18 6D 16 42')
    patch(rom, 0x80B832, old, jsl(syms['mul_b832']) + b'\x80\x0C' + b'\xEA' * 12)
    for a, rd in MUL7:
        patch(rom, a, bytes.fromhex('E2 20 8D 02 42 A9 07 8D 03 42 C2 20'), jsl(syms['mul7']) + b'\xEA' * 8)
        patch(rom, rd, bytes.fromhex('AD 16 42'), bytes.fromhex('AD 4C 31'))
    for a, rd in MUL128:
        patch(rom, a, bytes.fromhex('8D 02 42 A9 80 8D 03 42 C2 20'), jsl(syms['mul128']) + b'\xEA' * 6)
        patch(rom, rd, bytes.fromhex('AD 16 42'), bytes.fromhex('AD 4C 31'))
    for a, rd in DIV50:
        patch(rom, a, bytes.fromhex('8D 04 42 E2 20 A9 50 8D 06 42 C2 20'), jsl(syms['div50']) + b'\xEA' * 8)
        patch(rom, rd, bytes.fromhex('AD 14 42'), bytes.fromhex('AD 4C 31'))
    falcon_patches(rom, syms, jml, jsl)
    # NMI entry and exit (IRQs leave through $808A65, after the hooked part)
    patch(rom, 0x8089E9, bytes.fromhex('C2 30 48 DA'), jml(syms['nmi_in']))
    patch(rom, 0x808A60, bytes.fromhex('E2 20 AD 10 42'), jml(syms['nmi_out']) + b'\xEA')
    return syms


# ---------------------------------------------------------------------------------------------
# --selftest: at power-on, before the game starts, the S-CPU runs each SA-1-native routine on
# random inputs, first itself, then by asking the SA-1, and compares registers and four 256-byte
# pages of RAM ($40:0000 direct page, $0800, $0700, $1B00). Results: I-RAM $3300 + 2t =
# mismatches of test t (tools/rotj/trace/selftest.lua prints them), $3400 + 32t = the first
# failing case's input registers (A X Y), +8 the S-CPU's A X Y P after it, +$10 the SA-1's;
# BW-RAM $41:8000 + $400t = that case's input pages.
SELFTEST = 0x228000
ST_N = 500      # cases per test
ST_ONLY = set()  # --selftest=t,t,...: only these tests
# (name, routine, 'rts'/'rtl', entry P, DB, inputs: (A/X/Y or RAM address in $40, mask), registers compared)
_R, _96, _98 = [('A', 0xFFFF), ('X', 0xFFFF), ('Y', 0xFFFF)], (0xA1, 0xFFFF), (0xA3, 0xFFFF)
ST_TESTS = [
    ('mul 16x8 signed $808F41', 0x808F41, 'rts', 0x00, 0x80, [_96, _98] + _R, 'AXYP'),
    ('mul16 $808F93', 0x808F93, 'rts', 0x00, 0x80, [_96, _98] + _R, 'AXYP'),
    ('mul16 signed $808FEF', 0x808FEF, 'rts', 0x00, 0x80, [_96, _98] + _R, 'AXYP'),
    ('mul16 signed, $8000', 0x808FEF, 'rts', 0x00, 0x80, [(0xA1, 0x8003, 0x8000), (0xA3, 0x8001)] + _R, 'AXYP'),
    ('mul8 $809078', 0x809078, 'rts', 0x00, 0x80, _R, 'AXYP'),
    ('div $8090A9', 0x8090A9, 'rts', 0x00, 0x80, _R, 'AXYP'),
    ('div 24/8 $8090C4', 0x8090C4, 'rts', 0x00, 0x80, [(0x9D, 0xFFFF), (0x9F, 0xFFFF), _96] + _R, 'AXYP'),
    ('div32 $809146', 0x809146, 'rts', 0x00, 0x80, [(0x9D, 0xFFFF), (0x9F, 0xFFFF), _98] + _R, 'AXYP'),
    ('mul8 $81FAB4', 0x81FAB4, 'rts', 0x00, 0x81, _R, 'AXYP'),
    ('mul8 $80B832', 'mul_b832', 'rtl', 0x00, 0x80, _R + [(0x0701, 0x00FF)], 'AXYP'),
    ('div $81FBE3', 0x81FBE3, 'rts', 0x00, 0x81, _R, 'AXYP'),
    ('div $85E62C', 0x85E62C, 'rtl', 0x00, 0x85, _R, 'AXYP'),
    ('Falcon mul $89FB67', 't_89FB67', 'rtl', 0x00, 0x80, _R, 'AXY'),
]


def selftest_src(syms):
    s = f'''
        .a8
        .i8
st_entry:
        REP #$30
        PHD
        PHB
        LDA #$6000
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
                     f'STA $40{dst:04X}')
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
        JML $00801E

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
        LDX #$0000
        LDA #$00FF
        MVN $40,$41
        LDX #$0800
        LDA #$00FF
        MVN $40,$41
        LDX #$0700
        LDA #$00FF
        MVN $40,$41
        LDX #$1B00
        LDA #$00FF
        MVN $40,$41
        PLB
        RTS
st_load:                ; $41:X (1 KiB) -> pages
        PHB
        LDY #$0000
        LDA #$00FF
        MVN $41,$40
        LDY #$0800
        LDA #$00FF
        MVN $41,$40
        LDY #$0700
        LDA #$00FF
        MVN $41,$40
        LDY #$1B00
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


def build(src, fastrom=False, stage=1, sa1=True, selftest=False):
    rom = bytearray(open(src, 'rb').read())
    if len(rom) != ORIG_SIZE or zlib.crc32(rom) != ORIG_CRC:
        raise SystemExit('expected Super Star Wars - Return of the Jedi (USA) (Rev 1), 2 MiB, '
                         f'CRC32 {ORIG_CRC:08X}')
    if not 1 <= stage <= len(STAGES):
        raise SystemExit(f'--stage: 1-{len(STAGES)}')
    rom += b'\xFF' * (NEW_SIZE - ORIG_SIZE)

    patch(rom, 0x7FD5, b'\x30\x00\x0B\x00', b'\x23\x34\x0C\x07', file_offset=True)
    boot_code, _ = assemble(BOOT_SRC, BOOT, {'SA1_CCNT': 0x00 if sa1 else 0x20, 'START_STAGE': stage - 1,
                                       'SA1_ENTRY': M3, 'WW_ROM': WRAM_WAIT_ROM, 'WW_RAM': WRAM_WAIT})
    patch(rom, BOOT, b'\xFF' * len(boot_code), boot_code)
    boot0, _ = assemble(BOOT0_SRC, BOOT0, {'BOOT': BOOT})
    patch(rom, BOOT0, b'\xFF' * len(boot0), boot0)
    patch(rom, 0x00801A, b'\x78\xD8\x18\xFB', long_op(0x5C, BOOT0))
    if not fastrom:
        patch(rom, 0x88F7AE, b'\xA9\x01\x8D\x0D\x42', b'\xA9\x00\x8D\x0D\x42')
        patch(rom, 0x808874, bytes.fromhex('A9 01 9D 8B 0C'), bytes.fromhex('A9 00 9D 8B 0C'))
        patch(rom, 0x838EBD, bytes.fromhex('A9 01 9D F0 19'), bytes.fromhex('A9 00 9D F0 19'))
    relocate(rom, fastrom)
    stage_select(rom)
    if sa1:
        syms = sa1_core(rom)
        if selftest:
            code, _ = assemble(selftest_src(syms), SELFTEST, m=1, x=1)
            patch(rom, SELFTEST, b'\xFF' * len(code), code)
            patch(rom, BOOT + len(boot_code) - 4, long_op(0x5C, 0x00801E), long_op(0x5C, SELFTEST))
        print(f"frame_stub_off at ${syms['frame_stub_off']:06X}, pre_stub_off at ${syms['pre_stub_off']:06X}")

    rom[0x7FDC:0x7FE0] = b'\xFF\xFF\x00\x00'
    s = sum(rom) & 0xFFFF
    rom[0x7FDC:0x7FDE] = (s ^ 0xFFFF).to_bytes(2, 'little')
    rom[0x7FDE:0x7FE0] = s.to_bytes(2, 'little')
    return rom


def main():
    global SAMPLE
    SAMPLE = '--sample' in sys.argv
    for a in sys.argv:
        if a.startswith('--selftest='):
            ST_ONLY.update(int(t) for t in a.split('=')[1].split(','))
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if not args:
        raise SystemExit(__doc__)
    src = args[0]
    dst = args[1] if len(args) > 1 else os.path.join(os.path.dirname(os.path.abspath(src)), OUT_NAME)
    rom = build(src, fastrom='--fastrom' in sys.argv, sa1='--no-sa1' not in sys.argv,
                selftest=any(a.startswith('--selftest') for a in sys.argv),
                stage=int(next((a.split('=')[1] for a in sys.argv if a.startswith('--stage=')), 1)))
    open(dst, 'wb').write(rom)
    print(f'wrote {dst}: {len(rom)} bytes, CRC32 {zlib.crc32(rom):08X}, MD5 {hashlib.md5(rom).hexdigest()}')


if __name__ == '__main__':
    main()
