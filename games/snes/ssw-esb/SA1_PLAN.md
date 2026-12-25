# Super Empire Strikes Back SA-1 port: plan and status

Goal: as for Super Star Wars (`games/snes/ssw-original/SA1_PLAN.md`, method in `games/snes/ssw-original/SA1_PORTING.md`):
the game logic runs on the SA-1 (10.74 MHz); the S-CPU keeps the NMI (PPU, DMA, pads, sound).
Build script: `make_esb_sa1.py`. Tools: `tools/esb/` (copies of `tools/ssw/` retargeted to ESB's
addresses) and `tools/esb/xref.py` (Super Star Wars -> ESB code matcher).

ROM: `Super Star Wars - The Empire Strikes Back (USA) (Rev 1).sfc`, 1,572,864 bytes, CRC32 1E7EA62C.

## Step 1: survey (done)

- LoROM, map mode $30 (FastROM), **1.5 MiB** (the header already says 2 MiB, `$7FD7` = $0B),
  no SRAM (`$7FD8` = 0). Passwords, no save RAM: all of BW-RAM is free for the relocated WRAM.
- Code runs in banks $80, $81, $83, $84, $85 (attract demos; $82 a few routines). Object AI code
  in $83/$84/$85. Super Star Wars used $80/$81/$82/$9F.
- Free ROM: banks $80-$AF are nearly full (largest tails: $81 1 KiB, $85 1 KiB, $83/$96 300 B).
  New code goes in file $180000-$1FFFFF (the ROM grows to 2 MiB): $30:8000 with the power-on DXB,
  $B0:8000 once FXB = $81. Super MMC: CXB = $80, DXB = $81, EXB = $80, FXB = $81 keep the
  original LoROM layout ($80-$9F = file $000000-$0FFFFF, $A0-$AF = $100000-$17FFFF).

### Engine landmarks

Same engine as Super Star Wars, recompiled: most routines exist at other addresses with other
RAM. `tools/esb/xref.py` matches 344 Super Star Wars code runs (5.4k of 22.7k instructions)
exactly, opcodes and small immediates (`games/snes/ssw-esb/prof/xref.tsv`). Each row below was checked in the
disassembly, and the ones marked (B) in BizHawk (profile, demo screenshots, mode logs).

| What | Super Star Wars | ESB |
|---|---|---|
| Reset | $00:8002 -> $80:801C | $00:8012 (SEI CLD CLC XCE) -> JML $80:8044 |
| NMI | $00:A030 | vector $0100 in WRAM = `JML $80936D`, written by the reset code (B) |
| NMI per-mode handler | `JMP ($9D14,X)` by `$04DA` | `JMP ($8D12,X)` by `$01B6` at $809379 |
| NMI updates off | `$04E6` bit 15 | `$0796` bit 15 (`BIT $0796`) |
| INIDISP shadow | `$5A` | `$6E` |
| IRQ | $00:A012, table $00:9F95 by `$04E4` | $00:906A = `JML $80906E`, table $80:901C by `$0794` |
| Frame counter (NMI) | `$04DC` | `$078E` (INC at $809376) (B) |
| Main loop wait | $809EEE (`$04DC` vs `$04E0`) | $808F48 (`$078E` vs `$0792`) (B) |
| Frame body | $809F28 | $808F85 (B) |
| Per-mode frame stub | $809F38 `JSR ($9D38,X)`, `JSR ($9D02,X)` | $808F9A `JSR ($8D3A,X)`, `JSR ($8CFE,X)` |
| Frame time / slow mode | $809F61, `$090F`/`$0911` | $808FD0 (V counter $80D67E), `$0B8F`/`$0B91` |
| Mode / level | `$04DA` / `$0368` | `$01B6` / `$01B8` (B) |
| Mode start | $809E66 | $808E64 (mode $12 skips the inits) |
| Mode inits | | `JML [$52]` from table $80:8D26 (bank $83) at $808F23 |
| Scene dispatcher | $809DEA, table $809D4A | $808E23, table $80:8D4E (mode, level -> mode, level) |
| Vblank wait | $80A2C2 | $809455 (B) |
| OAM-pending waits | `$0997` at 5 sites | `$0BB3` at $80E35C, $80F4B5, $80F9DE, $80FCCA, $80FD10 (B) |
| Pads | | $809515: `$0588`/`$058A` raw, `$058E`/`$0590` pressed |
| Demo number | `$0903` (1-11), $81E604 | `$0328` (1-12), incremented at $81DCF3 (B) |
| Demo table | $81E563, 13 bytes | $81:DC3F, 13 bytes (timer `$0330`, mode, level `$01CA`, `$0192`, ..., input pointer `$032A`) |
| Demo input | $81E6C4 | $81DDB4, called from the pad read $809551 (B) |
| Object definitions | word table $82:FDCD, AI at +$31/+$32 | word table $82:FE9F (162 entries), AI at +$31 (banks $83-$85)/+$32 |
| Object AI dispatch | $80E730 `JML [$4B]` | $80DF86 `JML [$5F]` (definition pointer `[$C7]`) |
| RNG | $80DE7D (H counter) | $80D69F (H counter), V counter $80D67E |
| MEMSEL write | $00:81CE | $85:8137 |
| Multiply/divide | $80AA9E, $80AAFA, $80AB31, $818A05, PPU mul $80AA54 | $8098C2, $8099A7, $809A71, $818BFB, $809870 (xref, exact) |

Modes (`$01B6`): 4 platform stages, $0A scenes/title (title is $0A level $1B), $0E Mode 7
(snowspeeder, levels $0A and $1A), $12 Falcon cockpit 3D (level 0; level 2 at the end, 8 in a
demo) with its own frame loop (not through $808F85). The NMI handler table ($8D12) has 10 modes
(0-$12); the per-mode frame table $8CFE has work only for mode 4 ($E9C2); the pre-frame table
$8D3A: 0 $FA56, 2 $FA8F, 4 $F439, 6 $FAD7, 8 $F4C8, $A $F573, $C $F4C9, $E $FCAB.

Scene order (table $8D4E): title $0A/$1B -> 4/1 Hoth -> $0A/$21 -> 4/2, 6, 3, 5, 4 -> $0A/$22 ->
4/9 -> $0E/$0A snowspeeder -> 4/$15 -> $0A/$25 -> 4/7, 8 -> $0A/$24 -> $12/0 Falcon -> $0A/$2C ->
$0A/$31 -> 4/$0C -> ... -> 4/$13, $12, $10 ... -> $0E/$1A -> ... 4/$17, $18, $16 -> ... -> $12/2
-> title.

Attract demos (`$0328`, mode/level from the table): 1 $12/2, 2 4/6 (boss), 3 Falcon $12/0, 4 4/7 (Han),
5 $0E/$0A snowspeeder, 6 4/2 (tauntaun), 7 $12/8 (hyperspace), 8 4/4, 9 4/$0E (Dagobah),
10 4/$10 (Chewie), 11 4/9, 12 4/$13 (Chewie).

## Step 2: baseline profile (done)

`tools/esb/profile/` (`prof.lua` retargeted; title.State = idle title menu after 1250 frames).
Results in `games/snes/ssw-esb/prof/baseline.txt`:

| Demo | Mode/level | Game frames | Vblanks | Lag | Logic per frame (vblanks, avg / p95 / max) |
|---|---|---|---|---|---|
| 2 | 4/6 boss | 795 | 831 | 4.3% | 0.73 / 1.24 / 5.28 |
| 4 | 4/7 Han | 916 | 954 | 4.0% | 0.71 / 1.19 / 5.23 |
| 5 | $0E/$0A snowspeeder (Mode 7) | 720 | 2247 | **68.0%** | 3.06 / 4.07 / 5.41 |
| 6 | 4/2 tauntaun | 676 | 843 | 19.8% | 0.91 / 1.32 / 6.78 |
| 8 | 4/4 | 880 | 893 | 1.5% | 0.79 / 1.08 / 3.35 |
| 9 | 4/$0E Dagobah | 795 | 1218 | **34.7%** | 1.25 / 2.02 / 6.30 |
| 10 | 4/$10 Chewie | 675 | 694 | 2.7% | 0.70 / 1.10 / 5.09 |
| 11 | 4/9 | 600 | 777 | 22.8% | 1.04 / 1.71 / 4.28 |
| 12 | 4/$13 Chewie | 436 | 485 | 10.1% | 0.88 / 1.28 / 5.34 |
| all | | 7048 | 9524 | 26.0% (12.4% at 2x logic speed, 6.5% at 3x) | |

Demo 3, the Falcon (mode $12, own engine, see step 4), measured after `prof.lua` learnt its loop:
865 game frames, 874 vblanks, **1.0% lag**, logic 0.53 / 0.94 / 4.27 vblanks per frame (avg / p95 /
max; the 185 logo-scene frames included). The Falcon does not need the SA-1 for speed. Demos 1
and 7 are scripted scenes (ending, hyperspace: fixed WAI counts at $85B155), not gameplay.
Heaviest routines (inclusive, share of gameplay vblanks): $80F439 (mode 4 pre-frame) 42%,
$80DD54 20%, $81F247/$81EA5B/$81EA76 (Mode 7, snowspeeder) 13%, $80D778 10% (exclusive: the
biggest single routine), $80CA0B 10%, divide $809A71 4.6% at 17.8 calls a vblank. Super Star
Wars's attract demos lagged 15.9% in all; ESB lags more, mostly in the snowspeeder and Dagobah.

## Step 3: milestone 1, SA-1 shell (done)

`make_esb_sa1.py`: SA-1 header, BOOT at $30:8000 (Super MMC, SA-1 held in reset, BW-RAM
cleared), reset hook at $00:8012, MEMSEL kept 0 at $85:8137 (`--fastrom` keeps it for tests).
Checks:
- The slow-ROM build plays the attract demos (screenshots of demos 2, 5, 9 match the original).
- `equiv.lua`/`equiv.py` (`--fastrom` build, from power-on): demos 1, 3, 7, 12 identical at every
  30th game frame (stack, `$078E`/`$0792` aside); the others identical for 3-23 dumps, then drift.
- Why they drift: the game is timing-sensitive. The RNG ($80D69F) and the frame-time check
  ($808FD0) read the H/V counters, and the BOOT adds ~20 frames before the original reset code.
  `RNG=1` (new in `equiv.lua`) replaces the counter reads by a fixed sequence, which removes the
  first divergence (RNG table `$2200-$22FF` seeded from `$2E`/`$30`). Padding BOOT to exactly 20
  frames (`emu.totalexecutedcycles` equal at $008016) did not help: the RNG seed writes ($808C8A)
  still drifted by 424 clocks during the first title wait, most likely the APU handshake (the
  SPC700's clock is not locked to the CPU's, so its phase moves with any boot delay). So, as for
  Super Star Wars, equiv is a smoke test; `miss.lua` will be the real check of milestone 2.
- Speed: per-frame logic clocks of the original and the `--fastrom` shell differ only by NMI
  phase jitter (tens of clocks on 357k).

## Step 4: traces and code map (done)

- Traces (`tools/esb/trace/trace.lua`, full: contexts plus WRAM/I/O touched): the 12 attract
  demos (`games/snes/ssw-esb/prof-trace/trace_demo*.tsv`, from title.State) and 8000 frames of blind play
  (AUTO) of each of the 24 gameplay scenes (`games/snes/ssw-esb/prof-stages/trace_stage*.tsv`, ROMs from
  `tools/esb/trace/stage_rom.py`, `trace_stages.sh` runs them 12 at a time, ~27 min a batch).
  Stage numbering (stage_rom.py, play order of the scene table $80:8D4E): 1 4/1 Hoth, 2 4/2
  tauntaun, 3 4/6, 4 4/3, 5 4/5, 6 4/4, 7 4/9, 8 $0E/$0A snowspeeder, 9 4/$15, 10 4/7, 11 4/8,
  12 $12/0 Falcon, 13 4/$0C, 14 4/$0D, 15 4/$0E Dagobah, 16 4/$0F, 17 4/$13, 18 4/$12, 19 4/$10,
  20 $0E/$1A, 21 4/$17, 22 4/$18, 23 4/$16, 24 $12/2 (ending scene). Screenshots of stages 2
  and 12 (autoshots.lua) confirm the title goes straight to them and the blind play plays.
- `codemap.py` retargeted: object definitions $82:FE9F (AI bank +$31, word +$32: 162 entries,
  banks $83-$85), script native calls are **op $29** + 3-byte pointer (handler $80CBB8, op table
  $80:C90B; Super Star Wars's op $23; ESB renumbered the script ops), scripts live in banks
  $83-$85 among the code (where $29 is also AND #imm, so known code is skipped), stage object
  lists op $0C + pointer in bank $82, reset seed $008016. `SWEEP=80,81,83,84,85` sweeps all
  code banks.
- Result: 33,825 traced instructions; the probed map (`games/snes/ssw-esb/prof/codemap.tsv`, `--probe
  --sweep` with SWEEP over all code banks, 179 probe entries in `prof/probe.txt`) has 41,836
  instructions, 98 KB of code (banks $80 11.4k, $81 12.5k, $83 5.9k, $84 4.4k, $85 7.5k
  instructions, $82 124). `prof/codemap_traced.tsv` is the traced-only map. Two overlapping
  decodings at $85:8A02-8A05 and four "suspect opcode" walks (incl. a static path into
  $90:85E0) come from untraced call returns (source A), not from executed code.
- `games/snes/ssw-esb/sa1_lowram.txt` (`lowsites.py`): **9,022** instructions with an absolute operand in
  $0000-$1FFF (Super Star Wars: 4,860). WRAM in use (ramap.py over all 36 traces): all of
  $0000-$1FFF, $7E:2000-FFFF (56 KiB), $7F:0000-F6CC and $7F:FCE4-FFFF (63 KiB): the whole
  128 KiB, as in Super Star Wars (BW-RAM $40/$41 holds it).
- **Mode $12 (Falcon) is a separate engine** in bank $85: the mode init ($83:8D68) disables NMI,
  JMLs through $83:8E3B into $85:8000 + 4*level (level 0 $859B29 cockpit, others $85B6A6,
  $85BDDD, $85B884 hyperspace, $85AFE6), with D = $0800 and DB = $85. It writes **its own NMI
  vector into WRAM $0100 (JML $85919D, at $8581B3)** and restores `JML $80936D` on exit
  ($838DF5). Gameplay loop $859B95 .. `WAI` $859BCE (one frame per iteration). Its demo input
  does not go through $81DDB4. Milestone 2 must relocate its D = $0800 page (or leave it) and
  handle both NMI vectors; its I/O runs inside its own loop, so milestone 3 offloads it
  separately or not at all (1% lag: not needed).

## Title stage select (done)

Left/Right on the title menu pick one of the 23 stages (stage_rom.py's order, ending left out);
START GAME shows "STAGE n". Same method as SSW: hook in the title's input part ($81CFFB) and in
the scene dispatcher ($808E23, which continues from the entry of the stage before, so the
scenes in between play). Stages 16-23 (after Dagobah) first get all Force powers through $85D4EF,
as the passwords for them do (checked: `$0318-$0326` = 1, meter `$0314` = $FFFF, the stage 21
HUD shows FORCE; stage 15 starts without). Choice in I-RAM `$31C0` (BOOT sets it; `--stage=n`). Tested from
power-on (prof-ss/): the label for 2, 8, 12, 20, 23 and Left wrap, and Start leads to the
right scene ($0A/$21, $0E/$0A, $0A/$24, $0A/$30, 4/$16). Milestone 2 must relocate the RAM the
hook code uses (`$0588`, `$0B22`, `$01B6`, `$01B8`, `$0328`, `$07BE`, dp `$1C`).

## First real play session (2026-12-22)

`release/playtest/ssw-esb/20261222-134313/` (original ROM, 26 min, 31 segments): Hoth stages
4/1-4/6, 4/9, the snowspeeder $0E/$0A, 4/$15 and 4/$14 (a level the scene table only leaves
from, reached inside stage 9; blind play never got there), deaths and Game Over.
- Traced with `tools/esb/trace/trace_session.sh <session> games/snes/ssw-esb/prof-play` (8 replays of 4
  segments, ~25 min; all 31 segments in sync). 987 new traced instructions, 874 of them already
  in the probed map; the new map (`prof/codemap.tsv`, 41,832 instructions) drops the probe's
  op29 false positive at $85:BFFF-C1BB. `sa1_lowram.txt` regenerated: 9,018 sites.
- Speed (`tools/esb/trace/lagrep.lua`, game frames per 60 vblanks, $808F85 + $859B95): Hoth
  platform stages average 37-50 (most seconds 30-59), 4/$14-$15 about 41; the snowspeeder 12-20
  in every second played (3-5 vblanks a frame, as the demo 5 profile found).

## Milestone 2: RAM relocation (done)

All WRAM is in BW-RAM and the game still runs on the S-CPU, so it is no faster than before (ROM
access is 2.68 MHz, so a little slower than the original). Mapping: $7E/$7F -> $40/$41, low RAM
-> $6000-$7FFF, D = $6000 (Falcon $6800), stack $7FFF, NMI trampoline $6100. Unlike Super Star
Wars, the direct page is in BW-RAM, not I-RAM. The tables and stubs are described in
`make_esb_sa1.py`. Lua tools read the game's low RAM in this build from domain `"SA1 BWRAM"`.

Bugs found by the checks, worth remembering for other ports:
- An immediate $7E/$7F is not always a bank: `$83CB21 LDA #$007E` is an animation number. Patched
  as a bank, a spawned object got no script and the game crashed (stages 1-4 and 6). Check what
  stores each value.
- Indirect HDMA banks ($43x7) are set apart from the table banks ($81F406, $81F424: snowspeeder).
- The password screen ($85BDDD-$85C20C) was missing from the code map: nobody had opened it.
  Trace every menu, with `trace.lua PADS="W1300;Up3;W15;Start4;..."`.
- Tools: `miss_stages.sh` (every stage), `crash.lua` (last 400 instructions before a crash).

## Milestone 3: frames on the SA-1 (done, needs real play)

Modes 4 (platform) and $0E (snowspeeder) run their frame routines ($8D3A table) and pre-frame
routines ($81:A0B2 table: scrolling, Mode 7 floor) on the SA-1; the S-CPU waits in WRAM and serves
requests. Mode 4's state machine ($80E9C2), the rest of the frame, menus, scenes and the Falcon
stay on the S-CPU. Every patch is listed in `make_esb_sa1.py`'s docstring.

Speed (vblanks per game frame, 1.00 = 60 fps; `pace.lua`, build m3f, power-on runs):

| Demo | Mode/level | Original (lag) | SA-1 |
|---|---|---|---|
| 2 | 4/6 | 1.05 (4.3%) | 1.02 |
| 4 | 4/7 | 1.04 (4.0%) | 1.01 |
| 5 | $0E/$0A snowspeeder | 3.12 (68.0%) | 3.00, capped (1.34 uncapped) |
| 6 | 4/2 | 1.25 (19.8%) | 1.01 |
| 8 | 4/4 | 1.01 (1.5%) | 1.00 |
| 9 | 4/$0E Dagobah | 1.53 (34.7%) | 1.04 |
| 10 | 4/$10 | 1.03 (2.7%) | 1.01 |
| 11 | 4/9 | 1.30 (22.8%) | 1.01 |
| 12 | 4/$13 | 1.11 (10.1%) | 1.01 |

Blind play of all 20 platform stages: 1.00-1.03. Snowspeeder stages 8 and 20: 3.01 and 3.02
(capped).

Lessons for the next port:
- The snowspeeder's cost is in the *pre*-frame table, not the frame table: profile per call of
  the main loop (`steps.lua`) before choosing what to move.
- **Script ops $28 (2-byte pointer, bank $80) and $2A (2-byte pointer, the script's own bank) call
  native code too**, not only op $29. Milestone 2's code map missed them: 5 low-RAM sites were
  never relocated ($84C142, $85EE78, $85EF85, $85EF92, $85EF95) and the I/O audit missed
  $80904C (IRQ set-up with CLI, stage 3). `codemap.py` follows them now. Super Star Wars's
  op $22 is the same (bank $80); checked, its map already covers every such target.
- **Follow the game through Game Over, name entry and high scores** (`driver.lua` OVER=again|quit,
  `miss.lua` LATE=1). No stage run gets there, and two milestone 2 misses were waiting: the Game Over
  password showed AAAAAA ($81:DA6F, a RAM pointer in the menu text table) and name entry read its
  letter from the old RAM ($85BD4B).
- `ioframe.lua` on real play sessions found what the static walk missed; the static walk found
  what play never reached. Run both.
- The first door test ran with the game paused, which made both ROMs crash at the stage 11 door.
  `rare.lua` now checks the pause state.

Checks: `selftest.lua` (10 math routines against the originals), `iogroup.sh` over
`prof/frame_entries.txt` with the stop list `prof/hooked.txt` (0 I/O sites left), `par.sh` +
`pace.lua` on all stages and demos, `rare.lua` (pause, doors, death), `lrall.py` (all 23 stages
in snes9x). Not covered by any of them: most bosses, stage ends, later sections.

## Balance: the side-scrolling snowspeeder (stage 9, 4/$15; play test 2026-12-23)

The original ran its fights at 30-45 frames a second (average 41, worst about 30), the SA-1 build at
60. Everything there counts game frames, so the same enemies and hits came 1.6 times as fast. No port bug:
from the same power-on start both take about 30 hits over the section. Kept at 60 fps, with two changes
(`speeder_balance`): the spawn chance is 1 in 16 instead of 1 in 4 (`SPEEDER_MASK` $0F) and the protection after a hit lasts as
long in seconds as before (`SPEEDER_GUARD`, this section only).

| Recorded pilots, 4 runs each | Hits a second | Damage over the section |
|---|---|---|
| Original | 0.65 | 35 |
| SA-1 before | 1.09 | 45 |
| Half the spawns only | 0.92 | 36 |
| Half the spawns + protection | 0.67 | 25 |
| **A fourth of the spawns + protection (chosen)** | 0.62 | 22 |

A full energy bar is 32. The user played mask 7 and chose $0F. Lessons: compare
builds from the same start (`stage_rom.py` against the stage select) with equal weapon level (`$01D8`) and
energy (`$0CF8` speeder, `$0CF6` player); a state from someone's real game misled the first test. Other
stages use the same $20-frame protection (`$079E`), so it is shorter in seconds wherever the original lagged.

## Bug: the AT-ST boss of stage 11 (play test 2026-12-23)

It was white and hollow, and fired away from the player. Cause: two natives its scripts call, $84:B77A
(palette) and $84:B64D (which side the player is on), were not in the code map, so they still used the old
RAM. The map only took op $28/$2A targets that follow a routine end, and these follow script data.
`tools/esb/trace/scripts.py` now follows every script of every object definition (op lengths from the
handlers) and gives `codemap.py` all 204 natives: 30 were missing, 41 accesses unmoved. Three other
objects ($E8, $F8, $102) had the same palette bug. No native is missing now, and none reaches I/O without a hook.

Passive player, 30 s of the fight: original 33 hits, broken build 10, fixed build 30.

## Next steps

1. **Real play** on the SA-1 build (`games/snes/ssw-esb/playtest.bat`, M marks), later stages first. Trace the
   sessions (`trace.lua REPLAY=`), rebuild the code map, rerun the audits.
2. Snowspeeder speed: 3 vblanks a frame (`FRAME_CAP`), judged by the player.
3. Release: `dist/` with the .ips and readme.txt.

## Tool notes (ESB copies)

- `tools/esb/profile/`: `run.sh <rom> <workdir> [demos]` (default 1-12); title.txt waits 1250
  frames. A demo ends at the second demo start ($81DCF3 runs again: the hook that picks the demo
  would replay it).
- `tools/esb/trace/`: constants retargeted (`$0328`, $81DCF3, $81DDB4, $808F85, $808F48,
  $809455, $808E64, $809376, `$078E`, `$01B6`, `$01B8`, NMI $80936D, IRQ $00906A, RTI $8093E7).
  Ported in step 4: `codemap.py`, `stage_rom.py` (stages 1-24), `lowsites.py`,
  `play_trace.bat` (ssw-esb paths), `trace_stages.sh` (new). `shots.lua` and `autoshots.lua` log mode/level.
- `prof.lua` counts Falcon frames at $859B95 (NMI $85919D, WAI $859BCE as idle) and counts
  them as gameplay although `$6E` says forced blank; `equiv.lua` still counts $808F85 only.


## Tools and traps (moved here from AGENTS.md)

- `games/snes/ssw-esb/` (Super Star Wars - The Empire Strikes Back (USA) Rev 1, LoROM FastROM 1.5 MiB, CRC32 1E7EA62C): SA-1 port in progress: `make_esb_sa1.py` (status, landmark table SSW -> ESB and next steps in `games/snes/ssw-esb/SA1_PLAN.md`). Same engine as Super Star Wars at other addresses: `tools/esb/xref.py` matches SSW code-map runs in the ESB ROM (`games/snes/ssw-esb/prof/xref.tsv`). Key RAM: mode `$01B6`, level `$01B8`, NMI frame counter `$078E` (main loop $808F48 vs `$0792`, body $808F85), demo number `$0328` (1-12, $81DCF3; demo input $81DDB4). NMI vector is WRAM `$0100` (JML $80936D written by the reset); IRQ $00906A -> $80906E. Tools in `tools/esb/` are `tools/ssw/` copies retargeted (profile: `tools/esb/profile/run.sh`, title.txt; trace: equiv.lua has RNG=1 to replace the H/V-counter reads). `stage_rom.py <orig> <1-24>` (gameplay scenes of the scene table $80:8D4E in play order) and `trace_stages.sh <dir> <frames>` (AUTO blind-play traces of each) feed `codemap.py` (object defs $82:FE9F, script native calls op $29 + 3-byte pointer, $28 + 2-byte (bank $80), $2A + 2-byte (own bank), `SWEEP=80,81,83,84,85`); map in `games/snes/ssw-esb/prof/codemap.tsv`, low-RAM sites `games/snes/ssw-esb/sa1_lowram.txt`. Mode $12 (Falcon) is a separate bank $85 engine (D = $0800, DB = $85) entered from $83:8D68 with NMI off; it writes its own NMI vector `JML $85919D` into `$0100` and loops $859B95..WAI $859BCE, not through $808F85. Title stage select (Left/Right, 23 stages in stage_rom.py's order, I-RAM `$31C0`, hooks $81CFFB and the scene dispatcher $808E23; stages 16+ (after Dagobah) get all Force powers via $85D4EF, as the passwords do: powers `$0318-$0326`, meter `$0314`; `--stage=n` for tests); title menu text: BG map buffer [$1C] (+$0396 = row 14 col 11), font A-Z $2944+, 0-9 $295E+ ('O' is '0'), space $2186; title pads `$0588` (zeroed while held, so a press counts once), cursor `$07BE`. Since milestone 2 all WRAM is in BW-RAM ($7E/$7F -> $40/$41, low RAM $6000-$7FFF, D = $6000, Falcon $6800, stack $7FFF, NMI trampoline $6100; the direct page is not in I-RAM as in Super Star Wars): Lua tools need `LOWRAM="SA1 BWRAM"` on that build. Since milestone 3 modes 4 and $0E run their frame ($8D3A) and pre-frame ($81:A0B2) routines on the SA-1 (code $B1:8000, mailboxes I-RAM $3100/$3110; every routine they reach that touches I/O needs a `HOOKS` entry); the snowspeeder is capped at 3 vblanks a frame (`FRAME_CAP`, count at I-RAM `$31B0`). BizHawk Lua sees only the S-CPU, so run miss.lua on a `--no-sa1` build. `tools/esb/trace/par.sh <script.lua> <rom> <workdir> stages demos` runs a script over everything in parallel (a BizHawk instance sometimes hangs at launch: no output at all for that job, rerun it); `pace.lua` speed, `rare.lua` pause/doors/POS=x,y, `where.lua` where code runs, `ioframe.lua` + `iogroup.sh` I/O audit (`games/snes/ssw-esb/prof/frame_entries.txt`, `hooked.txt`), driver OVER=again|quit Game Over/name entry, `lrall.py` snes9x check. Lives `$01AC`. After any relocation change run `miss.lua` (PHASE=c) on the demos (`run_lua.sh`) and on every stage (`miss_stages.sh`, SHOTS=n for screenshots); only 4 boot sites may remain. `crash.lua` dumps the last 400 instructions before the CPU runs wild. `trace.lua`/driver.lua take PADS="W1300;Up3;W15;Start4" (button + frames from power-on; the title menu is up at ~1300) for menus. Passwords: 60 of 6 letters at $04:8000, letter k XOR ($61+k). Work dirs `games/snes/ssw-esb/prof*/` are gitignored. Real play: `games/snes/ssw-esb/playtest.bat` (the standard play test, M marks; plays the SA-1 build, title stage select included; watch list `tools/ssw-esb/watch.txt`); `trace.lua REPLAY=<session folder path>` traces a play-test session directly (input names from its info.txt), so the code map can use it.
