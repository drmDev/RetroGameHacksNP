# Super Return of the Jedi SA-1 port: head start

Status (2026-12-23): **milestones 1 (SA-1 shell), 2 (all game RAM in BW-RAM), 3 (game logic on the SA-1,
Falcon included, frame caps) and the title stage select are done**. Next: play tests, stages 9-20 first. Build:
`make_rotj_sa1.py`; tools: `tools/rotj/` (Empire's, retargeted; local only). Method:
`ssw-original/SA1_PORTING.md`. **Base the later milestones on `ssw-esb/make_esb_sa1.py`, not on Super
Star Wars**: 514 of Empire's code runs exist unchanged in Jedi, against 189 of Super Star Wars's.

ROM: `Super Star Wars - Return of the Jedi (USA) (Rev 1).sfc`, 2,097,152 bytes, CRC32 4A5F30D8,
LoROM, map mode $30 (FastROM), no SRAM (`$7FD8` = 0), internal name SUPER JEDI.

## What differs from Empire

- **The ROM is full** (2 MiB), so the file grows to 4 MiB and new code goes in block 2 (file
  $200000), mapped at $20-$3F with DXB = $82. The first boot step sits in bank $01's free tail
  ($01:FE56, 426 bytes): the hardware shows block 2 at $80 at power-on, but snes9x shows block 0
  there, and a boot that relied on it crashed.
- **IRQ vector is in WRAM too**: NMI $0100 and IRQ $0104. $838ED8 writes both as JMLs; the
  relocation has to move both (Empire only had the NMI).
- **The Falcon engine** (mode $0A, the last two stages) is in banks $86-$89. It writes its own NMI
  ($88F8D0, a bare RTI) and IRQ ($88F8D1) vectors at $88F4F0-$88F51A, runs on V-IRQs, and does not use
  the main loop: a frame starts at $88F7BC and waits at $88F8C7 for `$030E` to change. **It is the
  slowest part of the game** (below); Empire's Falcon lagged 1% and was never moved.
- **Hero select is mode 8**, before every platform stage and the speeder bikes.
- Object definitions are in bank $84, with the word table at $84:A4A0 (Empire: $82:FE9F).

## Landmarks

RAM is voted from matched code (`xref.py --ram`); (R) = also seen changing as expected in the attract
run. Code addresses were read in the disassembly, not yet hooked in BizHawk.

| What | Empire | Jedi |
|---|---|---|
| Reset | $00:8012 | $00:801A |
| NMI / exit path | $80936D | $8089E9 / IRQ exits through $808A65 |
| NMI per-mode table | $8D12 | $85E5 (JMP at $8089F8) |
| IRQ / table | $80906E / $901C by `$0794` | $80FB3C / $FACE by `$070F` |
| IRQ set-up with CLI | $80904C | $80FB1A |
| Main loop wait | $808F48 | $808883 |
| Frame body | $808F85 | $8088C0 |
| Pre-frame table (scrolling, Mode 7) | $81:A0B2, call $81A1A2 | $81:A79A, call $81A89B |
| Frame table | $8D3A, call $808F9A | $8611, call $8088DC (also $80E4E0) |
| Second frame table | $8CFE | $85CF, call $8088E4 |
| Mode 4 state machine | $80E9C2 | $80F71A |
| Frame time check | $808FD0 | $80890F |
| Scene dispatcher / table | $808E23 / $80:8D4E | $8086FA / $80:8627 |
| Vblank wait | $809455 | $808B0F |
| Pad read | $809515 | $808BCF |
| Demo input | $81DDB4 | $81EACA |
| Multiply/divide, PPU multiply | $8098C2, $8099A7, $809A71, $809870 | $808F93, $809078, $809146, $808F41 |
| 8x8 multiply | $80BEEA | $80B832 |
| RNG | $80D69F | $80D700 |
| Object AI pointer | def +$31/+$32 | def +$31/+$33, read at $80BD80 |
| MEMSEL write | $858137 | $88F7AE |
| Enter the Falcon mode | $838D68 | $839634 |

| RAM | Empire | Jedi |
|---|---|---|
| Mode / level | `$01B6` / `$01B8` | `$01BE` / `$01C0` (R) |
| NMI frame counter / copy per frame | `$078E` / `$0792` | `$0709` / `$070D` (R) |
| NMI updates off | `$0796` | `$0711` |
| OAM pending | `$0BB3` | `$0B59` |
| Pads raw 1/2, pressed 1/2 | `$0588` `$058A` `$058E` `$0590` | `$04DF` `$04E1` `$04E5` `$04E7` |
| Demo number / input pointer / timer | `$0328` `$032A` `$0330` | `$023B` (R) `$023D` `$0243` |
| Lives | `$01AC` | `$01B2` |
| Title menu cursor | `$07BE` | `$0731` (one use) |
| Slow mode | `$0B8F` | `$0B37` |

Object scripts: interpreter $80C3E5 (`LDA [$6A],Y`, then `JMP ($C1E2,X)`), op table $80:C1E2, op bytes are even.
**Ops that call native code: $5E (2-byte pointer, bank $80), $60 (3-byte pointer), $62 (2-byte pointer, the
script's own bank)**, handlers $80C543, $80C572, $80C558 (Empire's $28, $29, $2A). Found by listing every handler
with an indirect jump. Stage object lists (interpreter $8195C2, table $81:9294): op $0F = 3-byte native pointer.
Sprite scripts (interpreter $8183CB, table $81:8000): op $0B = 3-byte native pointer. `codemap.py` knows all of
them. Object definitions: 164 words at $84:A4A0, $38 bytes each in bank $84; script table = word +$31, bank +$33;
AI = word +$34, bank +$33.

Still to find: the in-level door (one of the two places that drop a frame).

Title $06/$15. A new game goes title -> 0/0 -> $0E/$14 (logo) -> 6/18 -> 6/19 -> stage 1. Stages in play order
(table $80:8627; the title stage select and `tools/rotj/trace/stage_rom.py` use these numbers):
1 14/12 speeder, 2 4/02, 3 4/07, 4 4/01, 5 4/08, 6 4/05, 7 4/06, 8 12/11 speeder bikes, 9 4/0A, 10 4/0B,
11 4/03, 12 0C/10 Falcon in space, 13 4/09, 14 4/0F, 15 14/13 Death Star surface, 16 4/0E, 17 4/0C, 18 4/0D,
19 0A/01, 20 0A/02 Falcon inside the Death Star.

## Speed of the original

Attract demos (`tools/rotj/profile/`, full table in `prof/baseline.txt`): 10.2% of vblanks lag. Worst:
demo 12 (4/0A) 31.4%, demo 7 (4/01) 21.1%, demo 8 (4/03) 18.5%. Demo 5 (mode $0A) is not a valid measurement.

Blind play of every stage, 3000 frames, vblanks per game frame (`pace.lua`; the paths differ between
the two ROMs, so compare roughly):

| Stage | Mode/level | Original | SA-1 shell |
|---|---|---|---|
| 1 | 14/12 | 1.75 | 2.20 |
| 8 | 12/11 | 1.25 | 1.51 |
| 9 | 4/0A | 1.43 | 1.82 |
| 12 | 0C/10 | 1.17 | 1.25 |
| 15 | 14/13 | **2.85** | 3.26 |
| 19 | 0A/01 | **3.62** (about 17 fps) | 4.90 |
| 20 | 0A/02 | **4.61** (about 13 fps) | 5.29 |
| other platform stages | 4/xx | 1.00-1.18 | 1.01-1.27 |

The Falcon stages have only 11-13% idle time: the rest is computation, mainly the 8.8 multiply $89FB67
(about 22-27% of all clocks, up to 60 calls a vblank; it uses $4202, so it needs an SA-1 version) and the
polygon set-up around $88EEA0/$88F39A. Modes $14 and $0A will need a frame cap once they are fast.

## Milestone 1 checks

- `equiv` (`--fastrom`, RNG=1, power-on): same number of game frames in all 13 demos. Demo 10 identical, demos
  4, 6, 7, 8, 9, 11 first differ in one byte, the others drift after 270-480 frames, except demo 5
  (its first dump). Same timing drift as Empire's shell, so it stays a smoke test.
- All 20 stages start and play from the stage select in snes9x (`lrall.py`, LRRAM=wram) and BizHawk
  (`par.sh pace.lua`).
- Banks $20-$3F (new code; a mirror of ROM block 1 in the original): the traces of all 13 attract demos show
  no code and no reads there. Run `tools/rotj/trace/mirror.sh` on every new trace; it must list nothing.

## Milestone 2: what moved and the traps

Tables and reasons are in `make_rotj_sa1.py` (`relocate`). Lua tools need `LOWRAM="SA1 BWRAM"` on this build.
New compared with Empire:

- **Falcon engine**: about 20 coroutines, each with its own stack (`LDA #n / TCS` at $88F54D-$88F77A; the
  switch $89FCE6 keeps S in `$0354,X`). Its object records are walked with D itself (D = $037C, + $46, until
  `CMP #$0BB0`: four loops, and `ADC #$037C / TCD` at $88EF8F). Look for `TDC`, not only for `LDA #n / TCD`.
- **WRAM port**: $87F3E3 writes $7F:03A0+n through $2180-$2183. No address in the code shows it and
  miss.lua does not see it.
- **VRAM upload queue** at `$0796`-`$0A96`, written and read with S as the pointer: start and end values.
- **HDMA table $85:91A4** (indirect, data bank $00) holds low-RAM addresses.
- **Reads through a bank's low mirror by accident**: camera zone table with no table set ($81939C, pointer 0 in
  bank $82) and the shade table $B1:FC5C read past its end in stage 15 ($85DA6D). Both now read the same
  bytes as in the original.

Checks (all on the final build unless noted):

- `miss.lua` PHASE=c: 13 demos, 20 stages (blind play, 3500 frames; all but stage 15 on the build just before
  the stage 15 shade fix), the 15 hero-select stages again with heroes 2 and 3, options, password, Game Over with
  continue and quit (LATE=1). Only the boot sites remain ($20803B, $01FE67 and the reset itself).
- RAM against the milestone 1 build, both `--fastrom` (equiv dumps every 30 game frames): identical in 11 of
  13 demos for the first 210-810 game frames, apart from never-written RAM; then the usual timing drift. Demo 9
  differs in one byte ($0004) from the start and demo 5 (Falcon) from its first dump, as in milestone 1.
- snes9x (`lrall.py`): all 20 stages start and play. Screenshots side by side with the original look the same.
- **Not covered: bosses and stage ends of stages 9-20.** The play recording stops at stage 8; the code map has
  them only from static probing. Play those on this build (`playtest.bat`).

Speed (S-CPU, slow ROM; vblanks per game frame, blind play): stage 1 2.34, 8 1.46, 9 1.60, 12 1.23, 15 3.24,
19 3.91, 20 5.23, other platform stages 1.00-1.33.

A BizHawk instance sometimes hangs at launch and leaves no output file: count the files, rerun the missing ones.

## Milestone 3: game logic on the SA-1

Modes 4, $0C, $12, $14 use Empire's method (mailboxes, `HOOKS`, `OFFLOAD`); every patch is in
`make_rotj_sa1.py`. The Falcon (mode $0A) is new, see `falcon_src` there:

- The main thread (the coroutine loop $88F7BC) runs on the SA-1 for the whole stage. The S-CPU sits in the WRAM
  wait loop, takes the V-IRQs and serves sound calls.
- The frame work the original does inside its vblank IRQ ($88FA58-$88FADB) is an IRQ on the SA-1, raised with
  CCNT bit 7. So it still interrupts the main thread, and the main thread's SEI sections still protect it.
- The handler's DMA, sound tick and pause loop hold the SA-1 (`hold`/`release`, nesting count at I-RAM $3126).
- $2203-$2208 (the SA-1's vectors, CIV included) are **S-CPU** registers. Written from the SA-1 they do nothing,
  and the first IRQ jumps to address 0.
- `$0302` counts down once per vblank, below 0 during the work, so it also tells how long the work took. The cap uses that.

Speed (vblanks per game frame, blind play, BizHawk; Falcon = runs of the frame work, `prof/fpace.lua`):

| Stage | Original | Milestone 2 | Now |
|---|---|---|---|
| 1 | 1.75 | 2.34 | 1.99, capped at 2 (1.20 uncapped) |
| 8 | 1.25 | 1.46 | 1.00 |
| 9 | 1.43 | 1.60 | 1.01 |
| 12 | 1.17 | 1.23 | 1.00 |
| 15 | 2.85 | 3.24 | 3.01, capped at 3 (2.11 uncapped) |
| 19 | 3.51 | - | 3.00, capped at 3 (2.40 uncapped) |
| 20 | 4.53 | - | 4.07, capped at 4 (2.74 uncapped) |
| other platform stages | 1.00-1.18 | 1.00-1.33 | 1.00 |

Caps are `FRAME_CAPS` and `FALCON_VB`; how they feel is for the player to judge.

Checks:

- `--selftest`: the SA-1 arithmetic against the original routines, 500 random inputs each, no mismatch. The
  inline sites (`MUL7`, `MUL128`, `DIV50`) are not in it.
- `pace.lua`: 20 stages and 13 demos run without a hang. `lrall.py` (snes9x): all 20 stages play.
- Falcon: `fpause.lua` pauses and unpauses three times, then runs to Game Over, in both stages.
- Pause in stages 2, 9 and 13, options, password, Game Over with continue and quit.
- The `--no-sa1` build is byte for byte the milestone 2 game code, so its miss.lua results still hold.
- I/O audits: static (`prof/audit.sh`, `prof/fal.sh`) and `ioframe.lua` (blind play, plus the user's recording:
  all 27 segments of session
  20261223-013010, stages 1-8, nothing unhooked). A routine can show up in ioframe.lua although it is hooked (stale `hookS`): check the chain
  against `prof/hooked.txt`.
- `crash.lua` stops at once on these builds: it reads code in banks $20-$3F from the wrong ROM block.
- **Not covered:** bosses and stage ends of stages 9-20, finishing a Falcon stage, real hardware.

## Object scripts (natives the traces never reached)

`tools/rotj/trace/scripts.py` walks every object script (handler lengths read from the handlers, see its
docstring) and is a trusted source of `codemap.py` (tier 'script'). The old byte search missed 18 natives,
all op $62 (own bank) in 12 objects ($02, $10A, $11C, $124, $128, $12E, $16, $20, $34, $88, $A6, $D6): the map
now has them, and `lowsites.py` has 35 more low-RAM sites. Their I/O: $83B067 (object $12E) and $83CA88 /
$83CAFC (object $11C) reach VRAM/vblank writes, so they are HOOKS ('rtl'). Not walked: 34 op $30 switch
sites (their table is not known); a candidate walk of their words finds 4 more natives ($82F616, $82F634,
$82F710, $82F7A4), not in the map because nothing confirms them.

## Next steps

1. A play test of stages 9-20 (`playtest.bat`), bosses and stage ends first, and the speed of stages 1, 15, 19, 20.
2. Then a release (readme, IPS).

Extend the tables with `python tools/esb/xref.py ssw-esb/prof/codemap.tsv <jedi rom> out.tsv --min=5
--find=<empire pcs> --ram=<empire addresses>`.
