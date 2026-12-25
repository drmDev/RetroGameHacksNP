"""Build the SA-1 version of Super Star Wars - The Empire Strikes Back (USA) (Rev 1).sfc.

Usage: python make_esb_sa1.py "<Super Star Wars - The Empire Strikes Back (USA) (Rev 1).sfc>" [output.sfc] [--fastrom] [--stage=n]
       [--no-sa1] [--sample] [--selftest[=t,t,...]]

--fastrom keeps the game's 3.58 MHz ROM access (MEMSEL) for emulator equivalence tests: with the
same S-CPU timing as the original, RAM must match the original frame for frame
(tools/esb/trace/equiv.lua / equiv.py).
--stage=n (tests): the title's stage select starts at stage n.
--no-sa1 (tests): the SA-1 stays in reset and every frame runs on the S-CPU (milestone 2's behaviour).
--sample (debugging a hang): the SA-1 records where it is at every NMI (SAMPLE below).
--selftest (tests): compares the SA-1's math routines with the originals (ST_TESTS below;
tools/esb/trace/selftest.lua prints the result).

Goal: run the game logic on the cartridge's SA-1 CPU (10.74 MHz) to remove the slowdown, as
games/snes/ssw-original/make_ssw_sa1.py did for Super Star Wars (method: games/snes/ssw-original/SA1_PORTING.md).
The work goes in milestones (see SA1_PLAN.md); this script holds the ones done so far.

Milestone 1, SA-1 shell: the cartridge becomes an SA-1 board, the game still runs entirely on
the S-CPU and the SA-1 CPU is held in reset (until milestone 3). The game must play exactly as before.

ROM: LoROM, 1.5 MiB (header says 2 MiB), map mode $30 (FastROM), no SRAM. Code runs in banks
$80-$AF (reset at $00:8012 jumps to $80:8044; NMI vector $0100 = a JML $80936D the reset writes
to WRAM, $6100 since milestone 2; IRQ $00:906A). File offset of SNES address a = (a >> 16 & 0x7F) * 0x8000 + (a & 0x7FFF).

SA-1 mapping: the Super MMC registers choose which 1 MiB block of ROM appears in each LoROM
quarter: CXB $2220 -> banks $00-$1F, DXB $2221 -> $20-$3F, EXB $2222 -> $80-$9F, FXB $2223 ->
$A0-$BF (bits 0-2 = block, bit 7 = 1: the quarter uses that block; 0: its default block
0/1/2/3). The game's banks $80-$AF need EXB = $80 and FXB = $81 before the reset code's
JML $808044. The ROM grows to 2 MiB; file $180000-$1FFFFF (block 1's second half) holds new
code: $30:8000 with the power-on DXB, and $B0:8000 once FXB = $81.

Patches:
  file $180000-$1FFFFF  new, filled with $FF; BOOT at $30:8000 (file $180000).
  $7FD5  30 -> 23     map mode: SA-1, slow ROM (the S-CPU may not use 3.58 MHz ROM access on
                      an SA-1 board, per nocash fullsnes)
  $7FD6  00 -> 34     cartridge type: ROM + SA-1 + RAM
  $7FD7  0B           ROM size 2 MiB (unchanged: the header already says 2 MiB)
  $7FD8  00 -> 07     BW-RAM 128 KiB (room for an image of WRAM $7E/$7F in later milestones)
  $7FDC  checksum recomputed.
  $00:8012  78 D8 18 FB (SEI CLD CLC XCE) -> 5C 00 80 30 (JML BOOT). BOOT does SEI CLD CLC XCE,
            waits ~5000 cycles (BizHawk 2.9.1's bsnes core crashes on SA-1 register or I-RAM
            writes right after power-on), sets CXB=$80 DXB=$81 EXB=$80 FXB=$81, keeps the SA-1
            in reset (CCNT $2200 = $20), clears BW-RAM $40:0000-$41:FFFF (the game's RAM from
            milestone 2 on: emulators save BW-RAM to a file and reload it at power-on) and
            returns to $00:8016 (REP #$30, the rest of the original reset, which sets every
            register it needs).
  $85:8137  A9 01 -> A9 00  (LDA #$01 / STA $420D: MEMSEL stays 0, slow ROM access).

Milestone 2, RAM relocation (relocate below): all 128 KiB of WRAM move to BW-RAM, where the SA-1
can reach them; the game still runs on the S-CPU.
  $7E -> $40, $7F -> $41; $0000-$1FFF in a system bank -> $6000-$7FFF (BW-RAM window, block 0).
  Direct page D = $6000 (Falcon $6800), stack $7FFF, NMI trampoline $6100 ($7FEA: 00 01 -> 00 61).
  sa1_lowram.txt  every instruction with an absolute operand below $2000: operand + $6000 (pc and
                  original bytes, checked). Made by tools/esb/trace/codemap.py + lowsites.py.
  LONG_SITES, LONG_LOW, BANK_IMM, MOVES, FIXES  long operands, bank bytes, block moves, pointers
                  and DMA/HDMA sources (each with its original bytes, checked).
  JSL_STUBS, JML_STUBS  16-bit RAM pointers read from ROM data get + $6000 in stubs at $B0:A000.
Checked with tools/esb/trace/miss.lua (PHASE=c LOWRAM="SA1 BWRAM"), which logs any access still
aimed at WRAM.

Milestone 3, game frames on the SA-1 (m3_src and sa1_core below; code at $B1:8000, the S-CPU's
wait loop at $B1:F000, copied to WRAM $7E:8000 by BOOT and run there, off the ROM bus):
  The S-CPU hands the mode's frame routine to the SA-1 and waits. While it waits it serves the
  SA-1's requests for work only the S-CPU can do (PPU, APU, pads, DMA). Mailboxes in I-RAM:
  $3100 S-CPU -> SA-1, $3110 SA-1 -> S-CPU (+0 request, +2 done, +4 address, +8 A X Y P DB).
  Each hook tells the CPUs apart by the byte at $00:0000: I-RAM[0] = 1 on the SA-1, WRAM[0] = 0
  on the S-CPU (BOOT writes both). BOOT also clears the mailboxes, sets the SA-1's reset
  vector to $3010 (JML sa1_entry) and starts it.
  $80:8F9A  C2 30 AE B6 61 FC 3A 8D (REP #$30 / LDX $01B6 / JSR ($8D3A,X): the mode's frame
            routine) -> JSL frame_stub / NOPs. Modes in OFFLOAD (4 platform stages, $0E
            snowspeeder) run on the SA-1, the others here.
  $81:A1A2  C2 30 AE B6 61 FC B2 A0 (same with JSR ($A0B2,X), called earlier in the frame:
            scrolling in mode 4, the Mode 7 floor in mode $0E) -> JSL pre_stub / NOPs. It also holds
            the snowspeeder to one frame per 3 vblanks (FRAME_CAP): the game moves it by a fixed
            step per frame, so at the SA-1's full speed it would fly too fast.
  $82:C19C  03 -> 0F (SPEEDER_MASK): a fourth of the enemy spawns in the side-scrolling snowspeeder section,
            which the SA-1 made about 1.6 times as fast (balance change, asked for after a play test).
  $80:B5CB  A9 20 00 8D 9E 67 (LDA #$0020 / STA $079E, relocated: frames without damage after a hit) ->
            JSL $B09F00 / NOP NOP: SPEEDER_GUARD frames in that section, $20 everywhere else.
  HOOKS     the routines a frame can reach that touch hardware, each -> JML hk_xxxxxx, with
            its original bytes in the table: the math ones have an SA-1 version (NATIVE), the rest
            run on the S-CPU. The list comes from tools/esb/trace/iosites.py (every I/O access
            reachable from the frame routines, object AIs and script natives) and ioframe.lua.
  $80:BEEA  18 bytes from SEP #$20 (8x8 multiply + Y) -> JSL mul_beea / BRA $BEFC.
  $80:8E64  C2 30 48 C9 12 00 (mode start) and $80:EEB9 20 6E E3 4C 32 8F (door inside a level):
            both drop the current frame, so the S-CPU takes them over and restarts the SA-1.
  $80:936D  C2 30 48 DA (NMI entry) -> JML nmi_in, $80:93DB E2 20 AD 10 42 (NMI exit) -> JML
            nmi_out: the SA-1 is held (CCNT bit 6) while the NMI runs, as the game's frame
            code expects not to run then.
  $80:FEBF  4C E0 93 -> 4C DB 93: the snowspeeder's NMI left through the IRQs' exit, past nmi_out.
  The Falcon (mode $12) stays on the S-CPU: it lags 1%.

Title stage select (stage_select below): Left/Right on the title menu pick the stage the game
starts at, as in games/snes/ssw-original/make_ssw_sa1.py; the START GAME line shows "STAGE n" (n = 2-23;
stage 1 keeps START GAME). The choice lives in I-RAM STAGE_SEL $31C0 (0-22; set at power-on by
BOOT, kept across games). It only acts on START GAME (cursor $07BE = 0), not on a password.
  $81:CFFB  AD 88 65 29 00 08 (original AD 88 05 29 00 08, relocated above; LDA $0588 / AND #$0800) -> JSL ss_title / NOP NOP. Title loop,
            input part, runs while no choice is made ($0B24 = 0), after $81DA19 has read the
            pads into $0588 (cleared while anything was held the frame before, so a press counts
            once). ss_title: Right ($0100) / Left ($0200) step STAGE_SEL with wrap, play the
            menu's move sound ($12 via $8086BD) and restart the demo timer $0B22 like Up/Down
            ($81D9E4); draws the label into the title's BG map buffer [$1C] + $0396 (row 14,
            column 11; font: A-Z $2944+, 0-9 $295E+ ('O' is the '0' tile), space $2186), then
            the displaced instructions.
  $80:8E23  E2 20 C2 10 (SEP #$20 / REP #$10, scene dispatcher: table $80:8D4E of (mode $01B6,
            level $01B8) -> next) -> JML ss_go. When the title ($0A, $1B) ends a real game
            (demo $0328 = 0, cursor $07BE = 0) with a stage chosen, the dispatcher goes on from
            the table entry of the stage before ($808E45 with X = that entry), as if that stage
            had just been cleared: the scenes in between play, then the stage. The new game
            init ($81D09A) has already run. For stage 16 (4/$0F, after Dagobah) and later it
            first calls $85D4EF, which the password loader ($81D1A2) uses for those stages: all
            8 Force powers ($0318-$0326 = 1) and a full Force meter ($0314).
"""
import hashlib
import os
import sys
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools', 'common'))
from asm65816 import assemble  # noqa: E402

ORIG_SIZE = 0x180000
ORIG_CRC = 0x1E7EA62C
NEW_SIZE = 0x200000
BOOT = 0x308000
OUT_NAME = 'Super Empire Strikes Back (SA-1).sfc'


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
        STA $2221       ; DXB: $20-$3F = block 1
        STA $2223       ; FXB: $A0-$BF = block 1 (the game's banks $A0-$AF, new code at $B0)
        LDA #$80
        STA $2226       ; SBWE: S-CPU may write BW-RAM
        STZ $2224       ; BMAPS: $6000-$7FFF = BW-RAM block 0
        LDA #$FF
        STA $2229       ; SIWP: S-CPU may write all of I-RAM
        SEP #$20        ; clear BW-RAM $40-$41 (the game's RAM from milestone 2 on): emulators
        LDA #$00        ; keep it in a save file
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
        LDA #$003F      ; copy the S-CPU's wait loop to WRAM
        LDX #!WW_ROM
        LDY #!WW_RAM
        MVN ^WW_ROM,^WW_RAM
        SEP #$30
        LDA #$00
        PHA
        PLB
        LDA #START_STAGE
        STA $31C0       ; title stage select: stage 1 (see STAGE_SEL; --stage=n for tests)
        STZ $31C1
        LDA #SA1_CCNT
        STA $2200       ; CCNT: start the SA-1 (or keep it in reset: --no-sa1)
        JML $008016     ; REP #$30 / LDA #$1FFF / TCS ... as before
'''


# ---------------------------------------------------------------------------------------------
# Milestone 2: all WRAM moves to BW-RAM, the game still runs on the S-CPU.
#   $7E:0000-$FFFF -> $40:0000-$FFFF, $7F:0000-$FFFF -> $41:0000-$FFFF; the low 8 KiB
#   ($0000-$1FFF in a system bank) -> $6000-$7FFF, the BW-RAM window of every system bank (BMAPS
#   block 0 = $40:0000-$1FFF). The direct page moves with it (D = $6000; the Falcon's $0800 ->
#   $6800), the stack to $7FFF, and the NMI trampoline the game writes at $0100 to $6100.
# Sources of each table: the code map (tools/esb/trace/codemap.py over the demo, stage and play
# traces; games/snes/ssw-esb/prof/codemap.tsv) and sa1_lowram.txt (tools/esb/trace/lowsites.py).
RAMOFF = 0x6000
LOWRAM_LIST = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sa1_lowram.txt')

# long operands in bank $7E/$7F (bank byte at pc+3): -> $40/$41
LONG_SITES = """
    80829F 8082A6 8082AD 8082B4 8082BB 8082C2 8082C9 8082D0 8082DA 8082E1
    8082E8 8082EF 8082F6 8082FD 808304 80830B 808316 808C77 808CA7 808CBB
    80A665 80EFCA 80EFE6 80F01E 80F04F 80F058 80F061 80F06A 80F073 80F07C
    80F085 80F0B3 80F15A 80F165 80F19D 80F1A4 80F1B1 80F1C8 80F1CC 80F34C
    80F35A 80F362 80F369 81A585 81B0EB 81B0EF 81B1B4 81B1BD 81B1C9 81B1E5
    81B244 81B24F 81B257 81B2A0 81B324 81B32B 81B342 81B359 81B364 81B879
    81B88F 81B89B 81B8AB 81B8CA 81B8D0 81B8DF 81B8EF 81B8FA 81B904 81B90E
    81B92D 81B933 81B93C 81B944 81B94C 81B993 81BA74 81BA7E 81BB4D 81BBB8
    81C4CB 81C4D5 81C4DF 81C4E9 81C4F3 81C4FD 81C507 81C511 81C51B 81C525
    81C52F 81C539 81C543 81C54D 81C557 81C561 81C5AD 81C5BA 81C5C7 81C5D4
    81C5E1 81C5EE 81C5FB 81C608 81C615 81C622 81C62F 81C63C 81C649 81C656
    81C663 81C670 81D6C2 81D6C9 81D6DB 81D6E2 81DF4C 81DFF1 81E02A 81E061
    81E484 81E488 81E48C 81E490 81E494 81E49A 81E49E 81E4A2 81E4A6 81E4AA
    81EDAC 81EDB0 81EDB7 81EDBF 81EE16 81EE1A 81EE21 81EE29 83894D 83895E
    83896F 83CB95 83CF26 85849C 858532 8585F7 8588A5 8589D7 858A06 858A22
    858A5B 858AFB 858B01 858B06 858B12 858BBF 858BC8 858BD1 858BDA 858BE7
    858BED 858BF3 858BF9 858BFF 858C05 858C0B 858C11 858C17 858C1D 858C23
    858D30 858D3C 858D48 858F22 858F35 858F59 858F93 858FA7 859262 85926F
    859276 859281 859290 85929A 8592A1 8592A9 8592AD 8592B1 8592B8 8592BC
    8592C3 8593DE 8593E2 8599ED 8599F1 8599F5 8599F9 8599FD 859A01 859A05
    859A09 859A0D 859A11 859A15 859A19 859A2A 859A2E 859A32 859A36 859A3A
    859A3E 85AD72 85AD7A 85ADF9 85AE14 85AE32 85AE4B 85AE74 85AE8C 85B1FF
    85B204 85B275 85B279 85B280 85B284 85B288 85B28C 85B290 85B294 85B2AB
    85B2B6 85B2C5 85B2D4 85B2DB 85B2E6 85B2F2 85B2F6 85B2FF 85B30E 85B315
    85B320 85B32C 85B330 85C27C 85DA53 85DA57 85DA68 85DA6C 85DAAF 85DBB7
    85DBBD 85DBDE 85DBE4 85DE8B 85DE92 85DEA0 85DEA7 85DF00 85DF18 85E079
    85FBC3
""".split()

# long operands in a system bank below $2000 (pc: original bytes): address + $6000
LONG_LOW = """
    83EDEA:8f1a0b80  83EDF1:8f2e0b80  83EE27:8f1a0b80  83EE2E:8f2e0b80  858150:8f780880
    85B89A:9f220180  85B8BA:9f4a0180  85B980:9f220180  85B987:9f240180  85B9AC:bf220180
    85B9B0:9f260180  85B9BA:bf180180  85B9BE:9f190180  85B9D2:bf4a0180  85B9D6:9f510180
    85BA98:9f4a0180
""".split()

# immediates (and PEA) holding a WRAM bank: pointer banks, DMA/HDMA source banks, DB loads
# (PEA $7E20 / PLB / PLB at $85B21A). Each $7E/$7F byte of the operand -> $40/$41.
# Left alone (not banks): $808776/$808792 (APU command $7F01), $809863 ($0B5F = $7F00, a
# value), $80BAF4/$83D958 (object type $7E), $80F238/$838C43 (palette count), $81B13D,
# $81B85F/$81B9F3/$81BAB4/$81BAF0/$81BB1A/$81BBD5 (index $7E), $81E7D6-$81ED02 (tile values),
# $83CB21 (animation number $7E for a spawned object, $07F4: patched by mistake once, and the
# object got no script and crashed), $83E0F4 ($AF/$B1 values), $85880C (counter), $85DF97 ($1F79 value), every CMP #$7E/$7F.
BANK_IMM = """
    8081B8:a27e  8081D2:a27e  8081EC:a27e  808206:a27e  8088CC:a97f  808EF0:a97e
    808EF6:a97f  80E4DB:a97f  80F1DE:a97e  80F208:a97e  818104:a97f  818A90:a97e
    818A9E:a97e00  81976F:a97f  81977D:a97f00  819983:a97f  8199C2:a97e  819FAC:a97e
    819FE0:a97e  81A01A:a97e  81A16F:a97f  81A17D:a97e  81A5B0:a97f  81A5D4:a07e7f
    81A5FF:a97f  81A615:a07e7f  81A627:a07e7f  81A637:a97e  81A704:a97f  81A713:a97f00
    81B046:a97f  81BB15:a9007e  81BEFE:a9007e  81C2A9:a97e  81C2D1:a97e00  81C305:a97e
    81C48C:a97e  81C579:a97f00  81CBF1:a97f  81D8F1:a97f  81D90E:a97f00  81E4B0:a97e
    83CAF3:a97e00  83CE23:a97e00  8582BF:f47f7f  8582F1:f47f7f  8584A2:a97f00
    858538:a97f00  8585FD:a97f00  8588BF:a97f00  858A56:f47e7e  858E5C:a97f00  858E67:a07f00
    858E74:a97f00  858E7F:a07f00  858E8C:a97f00  858E97:a07f00  858F41:a97f00  859302:a97f
    85AD67:a97e00  85AF0D:f47e00  85AF98:f47e00  85AFDC:f47e00  85B01E:a97e00  85B0F4:a97e00
    85B21A:f4207e  85B25B:f4207e  85C230:a97e00  85D952:a97e  85D970:a97e  85DA77:a07e00
    85DA85:a07e00  85DB76:a97e  85DCD9:a27e00  85DD4B:a27e00  85DDD6:a27e00  85E209:a97e
    85FB69:a97e  85FBCC:a97e00  81F406:a97e  81F424:a97e
""".split()

# block moves (pc: original MVN/MVP bytes, new): banks $7E/$7F -> $40/$41
MOVES = [(0x80821A, '54 7E 80', '54 40 80'), (0x80EFAC, '54 7F 7E', '54 41 40'),
         (0x80F004, '54 7F 7E', '54 41 40'), (0x80F0EC, '54 7F 7E', '54 41 40'),
         (0x80F0FB, '54 7E 7F', '54 40 41'), (0x81CE1E, '54 7F 7E', '54 41 40'),
         (0x84CBC5, '54 7E 96', '54 40 96'), (0x85DABD, '54 7E 7E', '54 40 40'),
         (0x85DD21, '54 7E 7E', '54 40 40'), (0x85DDAC, '54 7E 7E', '54 40 40'),
         (0x85E245, '54 7E 7E', '54 40 40'), (0x85EFE1, '54 7E 96', '54 40 96')]

# other immediates and data (pc, original bytes, new bytes)
FIXES = [
    (0x008018, 'A9 FF 1F', 'A9 FF 7F'),     # reset: stack $1FFF -> $7FFF
    (0x008038, 'A9 FF 1F', 'A9 FF 7F'),
    (0x808F40, 'A9 FF 1F', 'A9 FF 7F'),     # main loop: stack reset
    (0x00801C, 'A9 00 00', 'A9 00 60'),     # reset: D = $6000
    (0x00803C, 'A9 00 00', 'A9 00 60'),
    (0x838DB7, 'A9 00 00', 'A9 00 60'),     # Falcon exit, scenes: D back to the main page
    (0x859236, 'A9 00 00', 'A9 00 60'),
    (0x85B681, 'A9 00 00', 'A9 00 60'),
    (0x85B69B, 'A9 00 00', 'A9 00 60'),
    (0x8591A7, 'A9 00 08', 'A9 00 68'),     # Falcon engine: D = $0800 -> $6800
    (0x859B2D, 'A9 00 08', 'A9 00 68'),
    (0x85AFEA, 'A9 00 08', 'A9 00 68'),
    (0x85B6AA, 'A9 00 08', 'A9 00 68'),
    (0x85B888, 'A9 00 08', 'A9 00 68'),
    (0x85BDE1, 'A9 00 08', 'A9 00 68'),
    # MVN within low RAM in bank $80 (MVN leaves DB = its destination bank, and the code after
    # them uses DB = $80): the bank stays, X/Y get +$6000
    (0x808A7C, 'A2 00 00 A0 01 00', 'A2 00 60 A0 01 60'),   # clear $0000-$00FF
    (0x808A8B, 'A2 92 01 A0 93 01', 'A2 92 61 A0 93 61'),   # clear $0192-$1F80
    (0x80D93E, '69 64 03', '69 64 63'),     # object slot move: X = $0364 + n, Y = X + 4
]
# found by tools/esb/trace/miss.lua on the relocated build:
FIXES += [
    (0x80D75C, 'A9 64 03', 'A9 64 63'),     # OAM DMA source $00:0364 -> $6364
    (0x81968E, 'A9 48 00', 'A9 48 60'),     # VRAM DMA sources in the direct page: $00:0048
    (0x8196BE, 'A9 49 00', 'A9 49 60'),     #   and $0049 -> $6048/$6049
    (0x81B0BF, '7F 00 7E 00', '41 00 40 00'),   # bank table of the two map buffers ($81B31A)
    (0x81B1B8, 'C9 7E 00', 'C9 40 00'),     # ... compared with the stored bank ($7E34EC,X)
    (0x859CFC, 'A9 C8 0B', 'A9 C8 6B'),     # Falcon: pointers to RAM for ($00),Y at $859E0A
    (0x859D1A, 'A9 3C 0B', 'A9 3C 6B'),
    (0x858180, 'A9 00 8D 03 43', 'A9 60 8D 03 43'),   # Falcon VRAM clear: source $00:0000 -> $6000
    # Falcon init clears RAM from $0802 up to the stack (S - 3) with STA $0000,X: X now runs
    # $6802..S-3 and the store keeps its operand (SKIP_LOW)
    (0x8581BF, 'A2 02 08', 'A2 02 68'),
    # snowspeeder (Mode 7) HDMA tables built in low RAM, bank $80: table addresses +$6000, both
    # the HDMA sources and the long pointers [$36]/[$3A] the tables are written through
    (0x81F437, 'A9 E6 1B', 'A9 E6 7B'),
    (0x81F455, 'A9 12 1C', 'A9 12 7C'),
    (0x81F473, 'A9 00 1C', 'A9 00 7C'),
    (0x81F491, 'A9 95 1B', 'A9 95 7B'),
    (0x81E851, 'E6 1B 80 00 F3 1B 80', 'E6 7B 80 00 F3 7B 80'),
    (0x81E869, '00 1C 80 00 09 1C 80', '00 7C 80 00 09 7C 80'),
    (0x81EC44, '12 1C 80 00 1F 1C 80', '12 7C 80 00 1F 7C 80'),
]
# Falcon: RAM addresses passed as DMA sources / text pointers in a system bank: +$6000
FIXES += [
    (0x859328, 'A2 EE 08', 'A2 EE 68'),     # OAM DMA from $00:08EE
    (0x85ADAF, 'A9 1C 0F', 'A9 1C 6F'),     # VRAM uploads from $80:0F1C/$0F28/$0F2C ($858ACB,
    (0x85ADC6, 'A9 28 0F', 'A9 28 6F'),     #   bank pushed by PEA $0080)
    (0x85ADD9, 'A9 2C 0F', 'A9 2C 6F'),
    (0x85B7C4, '69 4A 01', '69 4A 61'),     # text from $80:014A+n ($85C288: [$2E] = X, Y)
    (0x85B809, 'A2 4F 0F', 'A2 4F 6F'),     # text from $80:0F4F
    (0x85C166, 'A2 4E 0F', 'A2 4E 6F'),     # password letter from $80:0F4E
    # title/menu text table $81:DA37, entry 28: the Game Over screen's password, built at $1F99 ($81D867)
    (0x81DA6F, '99 1F', '99 7F'),
    (0x85BD4B, 'A2 4E 0F', 'A2 4E 6F'),     # name entry (high scores): letter from $80:0F4E
]
# Falcon scene set-up blocks (20 bytes, copied by $8588AD into $7F:0400): long pointers at +6,
# +$C and +$10 into WRAM; their bank bytes ($7E/$7F) -> $40/$41
for _a in (0x859450, 0x85A31C, 0x85A330, 0x85B1E5, 0x85BDC9, 0x85C25D):
    for _k in (8, 0xE, 0x12):
        FIXES.append((_a + _k, 'BANK', ''))
# sa1_lowram.txt sites that keep their operand: $8581CB (above); $8588CC LDA $0000,X copies
# from a ROM bank (DB = the caller's Y, X >= $8000). Not here: $808F3B STA $0C8B,X with X =
# $3582 and $838817 STA $19F0,X are MEMSEL writes ($420D = 1, FastROM); relocated they hit ROM
# and do nothing, so the S-CPU keeps slow ROM access (--fastrom keeps them).
SKIP_LOW = {0x8581CB, 0x8588CC}
FASTROM_LOW = {0x808F3B, 0x838817}
# 16-bit pointers to low RAM used with DB = a system bank: the pointer gets +$6000 where it is
# made (LOWPTR: A < $2000 -> A + $6000; C = 0 after the CMP when it adds).
_n = [0]


def LOWPTR_():
    _n[0] += 1
    return f'CMP #$2000\n BCS lp{_n[0]}\n ADC #$6000\nlp{_n[0]}:'
# (pc, original bytes, stub body; M = X = 16): the bytes become JSL stub (+ NOPs); the stub ends
# with RTL
JSL_STUBS = [
    # object script ops reading/writing a variable through the pointer at $62 (from the script)
    (0x80D367, 'B7 5F 85 62', 'LDA [$5F],Y\n ' + LOWPTR_() + '\n STA $62'),
    (0x80D376, 'B7 5F 85 62', 'LDA [$5F],Y\n ' + LOWPTR_() + '\n STA $62'),
    (0x80D386, 'B7 5F 65 A5 85 62', 'LDA [$5F],Y\n ADC $A5\n ' + LOWPTR_() + '\n STA $62'),
    (0x80D3AF, 'B7 5F 85 62', 'LDA [$5F],Y\n ' + LOWPTR_() + '\n STA $62'),
    (0x8193DD, 'B7 5F 85 62', 'LDA [$5F],Y\n ' + LOWPTR_() + '\n STA $62'),
    # VRAM fill ($808A4C): the DMA source is the pushed fill value A as an address in bank 0
    # (fixed mode: the byte at $00:A); PLA / STA $4302 -> source A + $6000, the pushed word dropped
    (0x808A64, '68 8D 02 43', 'LDA $04,S\n CLC\n ADC #$6000\n STA $4302\n LDA $02,S\n STA $04,S\n'
                              ' SEP #$20\n LDA $01,S\n STA $03,S\n REP #$20\n PLA'),
]
# menu helpers called with a pointer to RAM in A: $81D9E4 steps a setting (title/option menus),
# $81D30B reads one; the pointer gets +$6000 on entry. (pc, original bytes, stub body ending in JML)
JML_STUBS = [
    (0x81D9E4, '85 62 86 96', LOWPTR_() + '\n STA $62\n STX $96\n JML $81D9E8'),
    (0x81D30B, '84 4C 85 65', 'STY $4C\n ' + LOWPTR_() + '\n STA $65\n JML $81D30F'),
]
STUBS = 0xB0A000        # file $182000

# native NMI vector ($FFEA): the game's trampoline JML (written at $0100 by the reset, at
# $8581B3 by the Falcon) is now at $6100 (its writes are in sa1_lowram.txt)
NMI_VEC = (0x7FEA, '00 01', '00 61')


def relocate(rom, fastrom=False):
    for t in LONG_SITES:
        a = int(t, 16)
        o = off(a)
        if rom[o] not in (0xAF, 0xBF, 0x8F, 0x9F, 0x0F, 0x1F, 0x2F, 0x3F, 0x4F, 0x5F, 0x6F, 0x7F,
                          0xCF, 0xDF, 0xEF, 0xFF) or rom[o + 3] not in (0x7E, 0x7F):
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
    for a, old, new in MOVES + FIXES:
        if old == 'BANK':       # one bank byte, $7E/$7F
            b = rom[off(a)]
            assert b in (0x7E, 0x7F), f'{a:06X}: {b:02X} is not a WRAM bank'
            rom[off(a)] = b - 0x3E
            continue
        patch(rom, a, bytes.fromhex(old), bytes.fromhex(new))
    patch(rom, NMI_VEC[0], bytes.fromhex(NMI_VEC[1]), bytes.fromhex(NMI_VEC[2]), file_offset=True)
    src = ''
    for i, (a, old, body) in enumerate(JSL_STUBS):
        src += f' .a16\n .i16\nstub{i}: {body}\n RTL\n'
    for i, (a, old, body) in enumerate(JML_STUBS):
        src += f' .a16\n .i16\njstub{i}: {body}\n'
    code, syms = assemble(src, STUBS, m=0, x=0)
    patch(rom, STUBS, b'\xFF' * len(code), code)
    moved = set()
    for i, (a, old, body) in enumerate(JSL_STUBS):
        old = bytes.fromhex(old)
        patch(rom, a, old, long_op(0x22, syms[f'stub{i}']) + b'\xEA' * (len(old) - 4))
        moved |= set(range(a, a + len(old)))
    for i, (a, old, body) in enumerate(JML_STUBS):
        old = bytes.fromhex(old)
        patch(rom, a, old, long_op(0x5C, syms[f'jstub{i}']) + b'\xEA' * (len(old) - 4))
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
SS_CODE = 0xB09000      # file $181000, after BOOT
SCENE_TABLE = 0x808D4E
# the 23 gameplay scenes in play order (tools/esb/trace/stage_rom.py; its 24th, $12/2, is the
# ending)
STAGES = [(0x04, 0x01), (0x04, 0x02), (0x04, 0x06), (0x04, 0x03), (0x04, 0x05), (0x04, 0x04),
          (0x04, 0x09), (0x0E, 0x0A), (0x04, 0x15), (0x04, 0x07), (0x04, 0x08), (0x12, 0x00),
          (0x04, 0x0C), (0x04, 0x0D), (0x04, 0x0E), (0x04, 0x0F), (0x04, 0x13), (0x04, 0x12),
          (0x04, 0x10), (0x0E, 0x1A), (0x04, 0x17), (0x04, 0x18), (0x04, 0x16)]


# from this stage on (4/$0F, the first after Yoda's training) the game's passwords grant all the
# Force powers ($81D193: level >= $0F except $14/$15 -> $85D4EF); the stage select does the same
FORCE_FROM = STAGES.index((0x04, 0x0F))


def long_op(op, a):
    return bytes([op, a & 0xFF, (a >> 8) & 0xFF, a >> 16])


def scene_table(rom):
    t, a = [], SCENE_TABLE
    while rom[off(a)] != 0xFF:
        t.append(tuple(rom[off(a):off(a) + 4]))
        a += 4
    return t


def stage_select(rom):
    r = lambda a: f'${a + RAMOFF:04X}'      # game RAM below $2000, relocated (milestone 2)
    t = scene_table(rom)
    assert t[0] == (0x0A, 0x1B, 0x00, 0x00), t[0]
    # each stage's entry; from it the table goes through scenes ($0A) only to the next stage
    entries = [0]
    for i, (m, l) in enumerate(STAGES[:-1]):
        k = [j for j, e in enumerate(t) if e[:2] == (m, l)]
        assert len(k) == 1, f'stage {m:02X} {l:02X}: {len(k)} entries'
        entries.append(k[0] * 4)
        nxt = t[k[0]][2:]
        while nxt != STAGES[i + 1]:
            assert nxt[0] == 0x0A, f'after stage {i + 1}: {nxt}'
            nxt = [e for e in t if e[:2] == nxt][0][2:]

    def tiles(text):    # the title font: A-Z $2944+, 0-9 $295E+ (O is the 0 tile), space $2186
        return [0x2186 if ch == ' ' else 0x295E + int(ch) if ch.isdigit() else
                0x295E if ch == 'O' else 0x2944 + ord(ch) - 65 for ch in text]
    names = [w for n in range(len(STAGES)) for w in tiles(('START GAME' if n == 0 else f'STAGE {n + 1}').ljust(10))]
    n = len(STAGES)
    src = f"""
ss_title: .a16
        .i16
        LDA {r(0x0588)}       ; buttons pressed (title: once per press, $81DA19)
        AND #$0300
        BEQ ss_draw
        AND #$0100      ; Right: next stage
        BEQ ss_left
        LDA ${STAGE_SEL:06X}
        INC
        CMP #{n}
        BCC ss_set
        LDA #$0000
        BRA ss_set
ss_left: LDA ${STAGE_SEL:06X}
        DEC
        BPL ss_set
        LDA #{n - 1}
ss_set: STA ${STAGE_SEL:06X}
        STZ {r(0x0B22)}       ; demo timer
        LDA #$0012      ; the menu's move sound
        JSL $8086BD
ss_draw: LDA ${STAGE_SEL:06X}
        CMP #{n}
        BCC ss_ok
        LDA #$0000
        STA ${STAGE_SEL:06X}
ss_ok:  ASL
        TAX
        LDA.l ss_off,X
        TAX
        LDY #$0396      ; row 14, column 11
ss_put: LDA.l ss_names,X
        STA [$1C],Y
        INX
        INX
        INY
        INY
        CPY #$03AA
        BCC ss_put
        LDA {r(0x0588)}       ; displaced
        AND #$0800
        RTL

ss_go:  PHP
        REP #$30
        LDA {r(0x01B6)}       ; mode
        CMP #$000A
        BNE ss_no
        LDA {r(0x01B8)}       ; scene: the title
        CMP #$001B
        BNE ss_no
        LDA {r(0x0328)}       ; demo
        BNE ss_no
        LDA {r(0x07BE)}       ; title cursor: START GAME
        BNE ss_no
        LDA ${STAGE_SEL:06X}
        BEQ ss_no
        CMP #{n}
        BCS ss_no
        CMP #{FORCE_FROM}
        BCC ss_nf
        PHA
        JSL $85D4EF     ; after Dagobah: all Force powers, as a password there gives them
        PLA
ss_nf:  ASL
        TAX
        LDA.l ss_entry,X
        TAX
        PLP
        JML $808E45     ; the dispatcher with X = that entry
ss_no:  PLP
        SEP #$20        ; displaced
        REP #$10
        JML $808E27
ss_entry: .dw {', '.join(f'${e:04X}' for e in entries)}
ss_off: .dw {', '.join(f'${i * 20:04X}' for i in range(n))}
ss_names: .dw {', '.join(f'${w:04X}' for w in names)}
"""
    code, syms = assemble(src, SS_CODE, m=0, x=0)
    patch(rom, SS_CODE, b'\xFF' * len(code), code)
    patch(rom, 0x81CFFB, bytes.fromhex('AD 88 65 29 00 08'), long_op(0x22, syms['ss_title']) + b'\xEA\xEA')
    patch(rom, 0x808E23, bytes.fromhex('E2 20 C2 10'), long_op(0x5C, syms['ss_go']))


# ---------------------------------------------------------------------------------------------
# Milestone 3: the heavy part of the game frame runs on the SA-1 (see the docstring). The method
# and most of the code are Super Star Wars's (games/snes/ssw-original/make_ssw_sa1.py).
#
# Mailboxes in I-RAM (both CPUs see it at $3000-$37FF in every system bank): $3100 S-CPU -> SA-1,
# $3110 SA-1 -> S-CPU. +0 request flag, +2 done flag, +4 address, +6 bank ($0100 set: an RTL
# routine), +8 A, +A X, +C Y, +E P, +F DB. The executor pushes a return chain (its RTL return,
# then for an RTS routine the address of an RTL in the routine's bank), loads the registers and
# JMLs to the target; the registers it ends with go back to the caller.
# The S-CPU waits in a loop in WRAM (no ROM/BW-RAM bus conflicts with the SA-1), serving the
# SA-1's requests. NMI: the S-CPU stops the SA-1 (CCNT $2200 bit 6) from NMI entry to exit, so
# the NMI never runs alongside game logic, as on the original.
M3 = 0xB18000           # file $188000
OFFLOAD = {4, 0x0E}     # modes ($01B6) whose frame routine (table $80:8D3A) runs on the SA-1
OFFLOAD_PRE = {4, 0x0E} # ... and whose routine before it (table $81:A0B2: scrolling, Mode 7 floor)
WRAM_WAIT = 0x7E8000    # the S-CPU's wait loop, copied to WRAM at boot (free since milestone 2)
WRAM_WAIT_ROM = 0xB1F000
WRAM_WAIT_LEN = 0x40
MB_S2A, MB_A2S = 0x3100, 0x3110
# Frame cap of the snowspeeder stages (mode $0E): the original took 3 vblanks a frame at best
# (demo 5: 3.1 on average; real play 12-20 frames a second) and its movement is per frame, so
# uncapped (1.3-1.8 vblanks) it plays about twice too fast. 3 = a steady 20 frames a second.
FRAME_CAP = (0x0E, 3)   # (mode, vblanks); None: no cap
M7_LAST = 0x0031B0      # NMI count at the capped mode's last frame

# Side-scrolling snowspeeder (stage 9, mode 4 level $15): every 4th game frame the object list entry
# at $82:C19A (02 / 00 03 / 04 02 / 0C 82C29C ...; op $00 = go on only if random AND mask = 0) spawns a
# probe mine ($30) or a speeder bike ($58) from the right edge; $82C29C picks which by the player's
# age and stops at game frame $794. All per game frame: the original ran this section at 30-45
# frames a second (37 in the fights), so at 60 the same enemies came about 1.6 times as fast. Mask
# $0F makes the chance 1 in 16 (the user's choice, after trying 7 = 1 in 8); the game speed stays at 60.
# Original: 3 = 1 in 4.
SPEEDER_SPAWN = 0x82C19C
SPEEDER_MASK = 0x0F
# After a hit the player can't be hurt for $079E game frames, set to $20 at $80B5CB: 0.85 s at the
# original's 37 frames a second, 0.53 s at 60. In that section only (level $15, player pose $12 = in
# the speeder) it is SPEEDER_GUARD frames instead: the original's time.
SPEEDER_GUARD = 0x34
GUARD_CODE = 0xB09F00
GUARD_SRC = '''
        LDA $61B8
        CMP #$0015
        BNE guard_normal
        LDA $6D6E
        CMP #$0012
        BNE guard_normal
        LDA #GUARD
        BRA guard_set
guard_normal:
        LDA #$0020
guard_set:
        STA $679E
        RTL
'''


def speeder_balance(rom):
    """Side-scrolling snowspeeder: enemies and hits per second closer to the original's."""
    patch(rom, SPEEDER_SPAWN, b'\x03\x04\x02\x0C\x9C\xC2\x82', bytes([SPEEDER_MASK]) + b'\x04\x02\x0C\x9C\xC2\x82')
    code, _ = assemble(GUARD_SRC, GUARD_CODE, {'GUARD': SPEEDER_GUARD}, m=0, x=0)
    patch(rom, GUARD_CODE, b'\xFF' * len(code), code)
    patch(rom, 0x80B5CB, bytes.fromhex('A9 20 00 8D 9E 67'), long_op(0x22, GUARD_CODE) + b'\xEA' * 2)

RTL_IN = {0x80: 0x808713, 0x81: 0x81F8F3, 0x83: 0x838099, 0x84: 0x848B06, 0x85: 0x85D463}
RTS_IN = {0x80: 0x808010, 0x81: 0x81F90C, 0x83: 0x838019, 0x84: 0x84A6B5, 0x85: 0x85815D}
RTS80 = 0x808010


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
    # $809870: $92.l = signed $96 * signed 8-bit $98 (was the PPU multiplier); $95 = 0
    0x809870: '''
        .a16
        REP #$20
        PHA
        LDA #$0000
        STA $002250     ; MCNT: multiply
        LDA $96
        STA $002251
        LDA $98
        AND #$00FF
        BIT #$0080
        BEQ n70_p
        ORA #$FF00
n70_p:  STA $002253
        NOP
        LDA $002306
        STA $92
        LDA $002308
        AND #$00FF
        STA $94
        PLA
        SEP #$20
        LDA $94
        REP #$20
        JML $808010
''',
    # $8098C2: $92.l = $96 * $98 (16x16 unsigned); A = $93, X = $98, Y = $97 (8-bit index)
    0x8098C2: '''
        .a16
        .i16
        PHP
        REP #$20
        SEP #$10
        STZ $92
        STZ $94
        LDA $96
        BEQ n8c_z
        LDA $98
        BEQ n8c_z
        JSR mulu
        LDX $98
        LDY $97
        LDA $93
n8c_z:  PLP
        JML $808010
''',
    # $80991E: $92.l = $96 * $98 signed, by absolute values (left in $96/$98) and a sign flag
    # $9A = $00FF; the original's sign logic is kept (it also flags $8000 * negative)
    0x80991E: '''
        .a16
        .i16
        PHP
        REP #$20
        SEP #$10
        STZ $9A
        LDA $96
        BPL n9s_3f
        EOR #$FFFF
        INC A
        STA $96
        LDA $98
        BPL n9s_49
        EOR #$FFFF
        INC A
        STA $98
        BPL n9s_4d
n9s_3f: LDA $98
        BPL n9s_4d
        EOR #$FFFF
        INC A
        STA $98
n9s_49: LDX #$FF
        STX $9A
n9s_4d: JSR mulu
        LDY $97
        LDX $9A
        BPL n9s_p
        LDA $92
        EOR #$FFFF
        CLC
        ADC #$0001
        STA $92
        LDA $94
        EOR #$FFFF
        ADC #$0000
        STA $94
        PLP
        JML $808010
n9s_p:  LDA $93
        PLP
        JML $808010
''',
    # $8099A7: A = A(8) * X(8)
    0x8099A7: '''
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
        JML $808010
''',
    # $8099D4: A = A / X(8) (remainder kept at $3146 for $809A0C)
    0x8099D4: '''
        .a16
        .i16
        STA $003142
        TXA
        STA $003140
        JSR udiv
        LDA $003144
        JML $808010
''',
    # $809A0C: the remainder of the $8099D4 divide just before (inside $8099EF, 24 / 8 bits)
    0x809A0C: '''
        .a16
        LDA $003146
        AND #$00FF
        JML $809A12
''',
    # $809A71: $96.l = $92.l / X, both normalized to 16/8 bits, quotient shifted back
    0x809A71: '''
        .a16
        .i16
        REP #$30
        PHX
        LDX #$0000
        LDA $94
        BEQ nb_45
nb_3b:  INX
        LSR A
        BEQ nb_43
        ROR $92
        BRA nb_3b
nb_43:  ROR $92
nb_45:  LDA $92
        STA $003142
        PLA
nb_4b:  CMP #$0100
        BCC nb_54
        DEX
        LSR A
        BRA nb_4b
nb_54:  STA $003140
        JSR udiv
        STZ $98
        TXA
        BMI nb_70
        BEQ nb_7a
        LDA $003144
nb_68:  ASL A
        ROL $98
        DEX
        BNE nb_68
        BRA nb_77
nb_70:  LDA $003144
nb_73:  LSR A
        INX
        BNE nb_73
nb_77:  STA $96
        JML $808010
nb_7a:  LDA $003144
        STA $96
        JML $808010
''',
    # $80D67E: V counter -> $34 (then clamped to 261): the SA-1's own (reading HCR $2302 latches)
    0x80D67E: '''
        .a16
        SEP #$20
        LDA $002302
        LDA $002304
        STA $34
        LDA $002305
        AND #$01
        STA $35
        REP #$20
        JML $80D694
''',
    # $80D69F: random number from the H counter
    0x80D69F: '''
        .a16
        SEP #$20
        LDA $002302
        STA $34
        LDA $002303
        AND #$01
        STA $35
        REP #$20
        LDA $34
        JML $808010
''',
    # $81A078 (in $81A06E): A(8) * map width $0786 + Y; $24 copied to $27 and $5E
    0x81A078: '''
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
        LDA $6786
        STA $002253
        LDA #$00
        STA $002254
        LDA $24
        STA $27
        STA $5E
        REP #$20
        TYA
        CLC
        ADC $002306
        JML $81A090
''',
    # $81F8F4: A = A(8) * X(8), X kept
    0x81F8F4: '''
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
        JML $81F90C
''',
}

# Hooks: (address, bytes there after the RAM relocation (whole instructions, position
# independent: the S-CPU runs a copy of them and goes on after them), SA-1 side: None = NATIVE,
# 'rts'/'rtl' = the S-CPU runs the whole routine while the SA-1 waits, 'step' = the S-CPU runs
# only these bytes, for the SA-1 too).
HOOKS = [
    (0x809870, 'E2 20 A5 96', None),
    (0x8098C2, '08 C2 20 E2 10', None),
    (0x80991E, '08 C2 20 E2 10', None),
    (0x8099A7, 'E2 30 8D 02 42', None),
    (0x8099D4, '8D 04 42 8A', None),
    (0x809A0C, 'AD 16 42 29 FF 00', None),
    (0x809A71, 'C2 30 DA A2 00 00', None),
    (0x80D67E, 'E2 20 AD 37 21', None),
    (0x80D69F, 'E2 20 AD 37 21', None),
    (0x81A078, 'E2 20 8D 02 42', None),
    (0x81F8F4, 'C2 30 E2 20', None),
    # sound: commands and uploads to the APU
    (0x8085C0, '08 E2 20 C2 10', 'rts'),
    (0x8085EB, 'E2 20 C2 10', 'rts'),
    (0x8084A5, '08 E2 20 C2 10', 'rts'),
    (0x80943B, 'E2 20 A9 80', 'rtl'),       # wait for the start of vblank ($4212)
    # rare branches of the frame (tools/esb/trace/iosites.py over the frame routines, every
    # object AI and every script native; blind play reached none of them)
    (0x809515, 'E2 30 A2 01', 'rts'),       # joypad read ($4016), from the pause loop $808B07
    (0x81CE0D, '8D BC 67 22 AD 80 80', 'rtl'),  # in-game sub-screen: DMA, own loop, SEI/CLI
    (0x81C22B, 'AE 61 7E DD 65 7E', 'rtl'), # section graphics on a BG (object AI $84AED9)
    (0x81C3AD, '22 20 93 80', 'rtl'),       # ... and back ($81C42D)
    (0x80904C, '8D 94 67 E2 20', 'rts'),       # arms an IRQ split: $4211, CLI ($809048, scripts)
    (0x83CC3F, '8D C2 66 8D 08 21', 'step'),    # BG2 tilemap base $2108: $83CC20 and object AI
    (0x84A7A2, '8D C2 66 8D 08 21', 'step'),    # $84A7xx
    (0x85FB34, '8B 4B AB 22 51 94 80', 'rtl'),  # window/colour HDMA effect: start ...
    (0x85FBAB, '8B 4B AB AD B8 67', 'rtl'),     # ... and step (its end writes $420C)
    (0x85E04B, '22 34 E0 85', 'rtl'),       # screen wipe after the last life ($80E6A7)
]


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


def offload_stub(name, table, modes, end, cap=None):
    """S-CPU: call the mode's routine from table (JSR (table,X), X = $01B6): on the SA-1 when the
    mode is in modes (the S-CPU waits, serving the SA-1's requests), else here. cap = (mode,
    vblanks): that mode's frames start at least that many NMIs apart (count at M7_LAST)."""
    bank = table >> 16
    capsrc = '' if cap is None else f'''        LDA $61B6
        CMP #{cap[0]}
        BNE {name}_nocap
{name}_cap:
        LDA $678E
        SEC
        SBC ${M7_LAST:04X}
        CMP #{cap[1]}
        BCS {name}_capok
        JSL $809451     ; wait for the next NMI
        BRA {name}_cap
{name}_capok:
        LDA $678E
        STA ${M7_LAST:04X}
{name}_nocap:
'''
    return f'''
; ---------------- JSR (${table & 0xFFFF:04X},X) in bank ${bank:02X}, X = $01B6
{name}:
        REP #$30
{capsrc}        LDX $61B6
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
        .dw {', '.join('1' if i in modes else '0' for i in range(0, 0x14, 2))}
        .dw {', '.join('0' for i in range(10))}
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

{offload_stub('pre_stub', 0x81A0B2, OFFLOAD_PRE, 'RTL', FRAME_CAP)}
{offload_stub('frame_stub', 0x808D3A, OFFLOAD, 'RTL')}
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
        LDA $96
        STA $002251
        LDA $98
        STA $002253     ; starts
        NOP
        LDA $002306
        STA $92
        LDA $002308
        BIT $96         ; unsigned: + b << 16 if a < 0, + a << 16 if b < 0
        BPL mu_1
        CLC
        ADC $98
mu_1:   BIT $98
        BPL mu_2
        CLC
        ADC $96
mu_2:   STA $94
        RTS

; ---------------- $808E64 mode start. The S-CPU restarts the SA-1 (it may be waiting on a call
; that the mode change abandons) and clears the mailboxes; on the SA-1 (a mode change inside an
; offloaded frame routine) the S-CPU takes over the jump, and this SA-1 never returns.
hk_808E64:
        .a16
        .i16
        PHP
        SEP #$20
        PHA
        LDA $000000
        BNE hk_808E64_a
        PLA
        PLP
        REP #$30
        PHA
        JSR sa1_reset
        REP #$30
        PLA
        PHA             ; displaced
        CMP #$0012
        JML $808E6A
hk_808E64_a:
        PLA
        PLP
{remote(0x808E64, 'rts')}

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

; ---------------- $80EEB9 JSR $E36E / JMP $8F32: a door inside a level. The frame is dropped
; for a new pass of the main loop (which resets the stack), so as for a mode start the S-CPU
; takes over from the SA-1 and this SA-1 frame never returns.
hk_80EEB9:
        PHP
        SEP #$20
        PHA
        LDA $000000
        BNE hk_80EEB9_a
        PLA
        PLP
        .a16
        .i16
        REP #$30
        PHA
        JSR sa1_reset
        PLA
        PHK
        PEA hk80EEB9_r-1
        PEA ${(RTL_IN[0x80] - 1) & 0xFFFF:04X}
        JML $80E36E
hk80EEB9_r:
        JML $808F32
hk_80EEB9_a:
        PLA
        PLP
        .a16
        .i16
{remote(0x80EEB9, 'rts')}

; ---------------- $80BEEA: A(8) * $0786(8) + Y (replaces SEP .. ADC $4216; BRA to ASL)
mul_beea:
        SEP #$20
        PHA
        LDA $000000
        BNE mc_sa1
        PLA
        STA $4202
        LDA $6786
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
        LDA $6786
        STA $002253
        LDA #$00
        STA $002254     ; start
        REP #$20
        TYA
        CLC
        ADC $002306
        RTL

; ---------------- NMI: hold the SA-1 while the NMI runs
nmi_in:
        REP #$30
        PHA
        PHX
        SEP #$20
        LDA #$40
        STA $002200     ; CCNT: SA-1 wait
        REP #$20
        JML $809371
nmi_out:
        SEP #$20
        LDA $004210     ; displaced
        LDA #${0x10 if SAMPLE else 0:02X}
        STA $002200     ; CCNT: SA-1 runs ({'and takes an NMI: --sample' if SAMPLE else 'no NMI'})
        JML $8093E0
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
    assert M3 + len(code) <= WRAM_WAIT_ROM
    patch(rom, M3, b'\xFF' * len(code), code)
    ww, _ = assemble(wram_wait_src(syms['serve_s_l']), WRAM_WAIT, m=0, x=0)
    assert len(ww) <= WRAM_WAIT_LEN
    patch(rom, WRAM_WAIT_ROM, b'\xFF' * len(ww), ww)

    def jml(a):
        return long_op(0x5C, a)

    def jsl(a):
        return long_op(0x22, a)
    # $808F9A REP #$30 / LDX $01B6 / JSR ($8D3A,X) -> JSL frame_stub
    patch(rom, 0x808F9A, bytes.fromhex('C2 30 AE B6 61 FC 3A 8D'), jsl(syms['frame_stub']) + b'\xEA' * 4)
    # $81A1A2 REP #$30 / LDX $01B6 / JSR ($A0B2,X), just before it -> JSL pre_stub
    patch(rom, 0x81A1A2, bytes.fromhex('C2 30 AE B6 61 FC B2 A0'), jsl(syms['pre_stub']) + b'\xEA' * 4)
    for a in RTS_IN.values():
        assert a is None or rom[off(a)] == 0x60, f'{a:06X} is not RTS'
    for a in RTL_IN.values():
        assert a is None or rom[off(a)] == 0x6B, f'{a:06X} is not RTL'
    for r, old, *_ in HOOKS + [(0x808E64, 'C2 30 48 C9 12 00'), (0x80EEB9, '20 6E E3 4C 32 8F')]:
        old = bytes.fromhex(old)
        for a in list(RTS_IN.values()) + list(RTL_IN.values()):
            assert a is None or not r <= a < r + len(old), f'hook {r:06X} covers the return byte {a:06X}'
        patch(rom, r, old, jml(syms[f'hk_{r:06X}']) + b'\xEA' * (len(old) - 4))
    # $80BEEA-$80BEFB: JSL mul_beea / BRA $80BEFC
    old = bytes.fromhex('E2 20 8D 02 42 AD 86 67 8D 03 42 C2 20 98 18 6D 16 42')
    patch(rom, 0x80BEEA, old, jsl(syms['mul_beea']) + b'\x80\x0C' + b'\xEA' * 12)
    # NMI entry; exit at $8093DB. The snowspeeder's NMI ends with JMP $93E0, the exit IRQs use
    # (also inside the NMI, after its CLI): sent to $93DB, so only the NMI releases the SA-1.
    patch(rom, 0x80936D, bytes.fromhex('C2 30 48 DA'), jml(syms['nmi_in']))
    patch(rom, 0x8093DB, bytes.fromhex('E2 20 AD 10 42'), jml(syms['nmi_out']) + b'\xEA')
    patch(rom, 0x80FEBF, bytes.fromhex('4C E0 93'), bytes.fromhex('4C DB 93'))
    return syms


# ---------------------------------------------------------------------------------------------
# --selftest: at power-on, before the game starts, the S-CPU runs each SA-1-native routine on
# random inputs, first itself, then by asking the SA-1, and compares registers and four 256-byte
# pages of RAM ($40:0000 direct page, $0800, $0700, $1B00). Results: I-RAM $3300 + 2t =
# mismatches of test t (tools/esb/trace/selftest.lua prints them), $3400 + 32t = the first
# failing case's input registers (A X Y), +8 the S-CPU's A X Y P after it, +$10 the SA-1's;
# BW-RAM $41:8000 + $400t = that case's input pages.
SELFTEST = 0xB28000
ST_N = 500      # cases per test
ST_ONLY = set()  # --selftest=t,t,...: only these tests
# (name, routine, 'rts'/'rtl', entry P, DB, inputs: (A/X/Y or RAM address in $40, mask), registers compared)
_R, _96, _98 = [('A', 0xFFFF), ('X', 0xFFFF), ('Y', 0xFFFF)], (0x96, 0xFFFF), (0x98, 0xFFFF)
ST_TESTS = [
    ('mul 16x8 signed $809870', 0x809870, 'rts', 0x00, 0x80, [_96, _98] + _R, 'AXYP'),
    ('mul16 $8098C2', 0x8098C2, 'rts', 0x00, 0x80, [_96, _98] + _R, 'AXYP'),
    ('mul16 signed $80991E', 0x80991E, 'rts', 0x00, 0x80, [_96, _98] + _R, 'AXYP'),
    ('mul16 signed, $8000', 0x80991E, 'rts', 0x00, 0x80, [(0x96, 0x8003, 0x8000), (0x98, 0x8001)] + _R, 'AXYP'),
    ('mul8 $8099A7', 0x8099A7, 'rts', 0x00, 0x80, _R, 'AXYP'),
    ('div $8099D4', 0x8099D4, 'rts', 0x00, 0x80, _R, 'AXYP'),
    ('div 24/8 $8099EF', 0x8099EF, 'rts', 0x00, 0x80, [(0x92, 0xFFFF), (0x94, 0xFFFF), _96] + _R, 'AXYP'),
    ('div32 $809A71', 0x809A71, 'rts', 0x00, 0x80, [(0x92, 0xFFFF), (0x94, 0xFFFF), _98] + _R, 'AXYP'),
    ('mul8 $81F8F4', 0x81F8F4, 'rts', 0x00, 0x81, _R, 'AXYP'),
    ('mul8 $80BEEA', 'mul_beea', 'rtl', 0x00, 0x80, _R + [(0x0786, 0x00FF)], 'AXYP'),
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
        JML $008016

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
        raise SystemExit('expected Super Star Wars - The Empire Strikes Back (USA) (Rev 1), 1.5 MiB, '
                         f'CRC32 {ORIG_CRC:08X}')
    rom += b'\xFF' * (NEW_SIZE - ORIG_SIZE)

    patch(rom, 0x7FD5, b'\x30\x00\x0B\x00', b'\x23\x34\x0B\x07', file_offset=True)
    boot_code, _ = assemble(BOOT_SRC, BOOT, {'SA1_CCNT': 0x00 if sa1 else 0x20, 'START_STAGE': stage - 1,
                                       'SA1_ENTRY': M3, 'WW_ROM': WRAM_WAIT_ROM, 'WW_RAM': WRAM_WAIT})
    patch(rom, BOOT, b'\xFF' * len(boot_code), boot_code)
    patch(rom, 0x008012, b'\x78\xD8\x18\xFB', bytes([0x5C, BOOT & 0xFF, (BOOT >> 8) & 0xFF, BOOT >> 16]))
    if not fastrom:
        patch(rom, 0x858137, b'\xA9\x01\x8D\x0D\x42', b'\xA9\x00\x8D\x0D\x42')
    relocate(rom, fastrom)
    stage_select(rom)
    speeder_balance(rom)
    if sa1:
        syms = sa1_core(rom)
        if selftest:
            code, _ = assemble(selftest_src(syms), SELFTEST, m=1, x=1)
            patch(rom, SELFTEST, b'\xFF' * len(code), code)
            patch(rom, BOOT + len(boot_code) - 4, long_op(0x5C, 0x008016), long_op(0x5C, SELFTEST))
        print(f"frame_stub_off at ${syms['frame_stub_off']:06X}, pre_stub_off at ${syms['pre_stub_off']:06X}")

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
    dst = args[1] if len(args) > 1 else os.path.join(os.path.dirname(os.path.abspath(src)), OUT_NAME)
    rom = build(src, fastrom='--fastrom' in sys.argv, sa1='--no-sa1' not in sys.argv,
                selftest=any(a.startswith('--selftest') for a in sys.argv),
                stage=int(next((a.split('=')[1] for a in sys.argv if a.startswith('--stage=')), 1)))
    open(dst, 'wb').write(rom)
    print(f'wrote {dst}: {len(rom)} bytes, CRC32 {zlib.crc32(rom):08X}, MD5 {hashlib.md5(rom).hexdigest()}')


if __name__ == '__main__':
    main()
