# Porting another Super Star Wars game to the SA-1

Handoff for an agent doing the next SA-1 conversion on this engine. Super Star Wars
(`games/snes/ssw-original/`) is converted and released; Super Empire Strikes Back (`games/snes/ssw-esb/`) is converted
through milestone 3 and in play testing. Super Return of the Jedi (`games/snes/ssw-rotj/`) is in progress
(milestones 1 and 2 done): status in `games/snes/ssw-rotj/SA1_PLAN.md`.

**Start from Empire's build and tools, not Super Star Wars's.** Copy `games/snes/ssw-esb/make_esb_sa1.py`
and `tools/esb/` and retarget them: Empire's versions are newer and Jedi's code is much closer to
Empire's. Addresses below are **Super Star Wars addresses** unless marked; they are leads, never
facts about another game.

Read alongside:
- `games/snes/ssw-original/make_ssw_sa1.py`: the build. Its docstring and the comments on each table
  record every patch and why it was needed.
- `games/snes/ssw-original/SA1_PLAN.md`: milestones, measurements and the history of each bug found.
- The end of `games/snes/ssw-original/SA1_PLAN.md`: the RAM map and the tool list.
- `games/snes/ssw-esb/make_esb_sa1.py` and `games/snes/ssw-esb/SA1_PLAN.md`: the second port, with the landmark table
  Super Star Wars -> Empire.
- https://github.com/VitorVilela7/SNES-SA-1-doc/: the SA-1 reference used, together with nocash
  fullsnes.

## Order that saves the most time

What the second port showed (details in the steps and traps below):

1. **Map addresses by matching, not by reading.** `tools/esb/xref.py <source codemap> <new rom>
   out.tsv --min=5 --find=<pcs> --ram=<addresses>` finds the old game's routines and variables in
   the new ROM in seconds.
2. **Find every script op that calls native code before making the code map.** One missed op
   type meant unrelocated RAM and an unhooked I/O routine, both found only a milestone later.
3. **Trace all menus and the whole end of a game early:** options, password entry, Game Over,
   continue, name entry, high scores. No stage run gets there.
4. **Add the title stage select right after milestone 1.** Every later test uses it.
5. **Get one real play recording on the original ROM before milestone 2.** 26 minutes of play
   added 987 instructions and a level that blind play never reached.
6. **Profile each call of the main loop before choosing what to offload** (`steps.lua`).
7. **Run stages and demos in parallel** (`par.sh`), and rerun the same audits after every change.

## Steps

Each step ends at its **done** line. Build up one milestone at a time, and check each one
against the original before going on.

1. **Survey the sequel.** Run the same checks Super Star Wars got:
   - ROM size and map mode.
   - Where the code lives (Super Star Wars: banks $80-$82 and $9F).
   - NMI/IRQ vectors.
   - The main loop and its frame counter.
   - The scene/mode dispatcher, the demo table, and the object definitions.

   Compare the sequel's NMI, main loop and object dispatch byte by byte with Super Star Wars's
   (the addresses are in "Engine landmarks" below). Same code at other addresses means the
   build's tables can be retargeted instead of rediscovered.
   **Done:** a page of landmarks for the sequel, each one confirmed in BizHawk.
2. **Profile the original.** Copy `tools/ssw/profile/` (attract demos as a fixed benchmark),
   change its constants, and record lag per mode. Modes with their own loop (Empire's Falcon) do
   not pass through the main loop and need their own frame address in `prof.lua`. Leave a mode on
   the S-CPU if it hardly lags: Empire's Falcon lags 1% and was never moved.
   **Done:** a table of vblanks per game frame for each mode, so later builds have a baseline.
3. **Milestone 1, SA-1 shell.** Change the header to SA-1 and add Super MMC banking at boot.
   Keep the SA-1 in reset.
   **Done:** the game plays exactly as the original, with RAM equal frame for frame
   (`equiv.lua`/`equiv.py`, `--fastrom`). Expect drift after a few dumps in some demos: the RNG
   and the frame-time check read the H/V counters, and boot takes longer. `RNG=1` removes the first
   cause. Treat it as a smoke test and don't chase exact equality.
4. **Trace and code map.** This step makes the list of code that touches RAM, which step 5
   rewrites.
   - Trace the attract demos and real play of every stage (`trace.lua`, `record.lua`).
   - Make original-ROM copies that start at stage n (`stage_rom.py`), so traces reach the
     later stages.
   - Run `codemap.py --probe --sweep`, then `lowsites.py` to make the list.

   **Done:** no unprobed code reachable from object definitions, jump tables or script op
   pointers. Check the probe log and the rejections (`PROBE_WHY`).
5. **Milestone 2, RAM relocation.** WRAM moves to BW-RAM (the S-CPU's game RAM $0000-$1FFF goes
   to $6000-$7FFF, banks $7E/$7F to $40/$41). Super Star Wars also moved the direct page to
   I-RAM; Empire left it in BW-RAM (D = $6000), which is simpler and still removed the slowdown.
   Do the same first.
   **Done:** `miss.lua` reports no access, DMA source or HDMA table still aimed at moved RAM,
   over every demo, every stage, the menus and a full Game Over (`driver.lua` OVER=again|quit with
   `miss.lua` LATE=1).
6. **Milestone 3, frames on the SA-1.** Move each heavy mode's frame routine to the SA-1, and its
   pre-frame routine too (Empire: table $81:A0B2, scrolling and the Mode 7 floor): that is where the
   snowspeeder spent its time. Routines that drop the current frame (mode start, in-level doors)
   must be taken over by the S-CPU, which restarts the SA-1.
   Anything touching $21xx/$42xx/$43xx, polling $4212, or using CLI goes back to the S-CPU
   through HOOKS. Replace the multiply/divide registers with the SA-1's arithmetic.
   **Done:** both of these, for every offloaded mode:
   - The offload byte cleared in a copy of the ROM, so its frames run on the S-CPU, lists no
     I/O outside the hooks (`iofrom3.lua`).
   - Every stage plays to its end.
7. **Frame pacing.** Measure vblanks per frame in each mode (`pace.lua`). Movement in Super Star
   Wars is per frame, not per unit of time, so a mode that used to lag plays too fast once it
   stops lagging. Cap such modes at the original's typical rate (`FRAME_CAP` in Empire's build: the snowspeeder
   gets 3 vblanks a frame, a steady 20 fps where the original gave 12-20).
   **Done:** each Mode 7 or 3D stage runs at a fixed rate close to the original's average.
   Where a cap would feel slow, rebalance per second instead: Empire's side-scrolling snowspeeder keeps
   60 fps with half the spawns and a longer protection after a hit (`speeder_balance`).
8. **Play tests.** Have the user play with `playtest.bat` and set marks. Turn each mark into a
   replay state and a fix (see "Debugging a play-test mark").
   **Done:** the user has played start to end with no open marks.

## Reusable parts of make_ssw_sa1.py

These parts are generic. They are parameterised by Super Star Wars addresses, which have to be
retargeted:

| Part | What it is |
|---|---|
| `BOOT_SRC` | Super MMC setup. Clears BW-RAM; emulators reload saved BW-RAM at power-on, and stale data there made Super Star Wars skip its title set-up. Waits ~5000 cycles first, because BizHawk's bsnes crashes on early SA-1 writes. |
| `relocate()` | Applies `sa1_lowram.txt` and the `LONG_SITES`, `BANK_IMM`, `DATA`, `MOVES`, `PHASE_C`, `DB_STUBS`, `JML_STUBS` and `DATA_BANKS` tables. |
| Mailbox and `remote()` | Calls between the two CPUs through I-RAM $3100/$3110. HOOKS kinds are `'rts'`/`'rtl'` (S-CPU runs it) or `None` (native SA-1 text). The S-CPU returns through `RTS_IN`/`RTL_IN`: an RTS or RTL byte in each bank, which no hook may cover (the build asserts this). |
| `offload_stub()` | Per-mode frame offload table (`frame_stub_off`) and frame caps. |
| `native_math()` | SA-1 replacements for the PPU and CPU multiply/divide, checked by `--selftest` against the originals. |
| `m7_loops()` | Mode 7 matrix maths on the SA-1. |
| `--sample` | SA-1 NMI sampler. BizHawk shows no SA-1 registers, so this is how to find where a hung SA-1 is (the result lands in I-RAM $31E0). |
| `upload_queue()` | Enlarges the VRAM upload queue (see the last trap under "Traps"). |

`stage_select()` is game-specific in its addresses but simple to redo: it changes one byte read
by the scene dispatcher. The players use it, and tests use it too (`--stage=n`).

Copy the tools in `tools/esb/` to `tools/<game>/` (Empire's values are in `games/snes/ssw-esb/SA1_PLAN.md`).
These constants are hard-coded in them, shown with Super Star Wars's values:
- NMI $00A030 / IRQ $00A012.
- Mode `$04DA`, frame counter `$04DC`.
- `PROBE_BANKS` and the object table $82:FDCD in `codemap.py`.
- The demo number `$0903`.
- `frame_stub` at $809F38.

The shared tools in `tools/common/` need no changes:
- `asm65816.py`, `sdis65.py` and `d65.py`: assembler and disassemblers.
- `lr/`: drives RetroArch cores with no window.
- `hidden.py` and `bizhawk/lua.sh`: run BizHawk on a hidden desktop.
- `playtest.py`: play-test recording and replay.

## Engine landmarks (Super Star Wars addresses: look for the same code in the sequel)

- NMI $00A030 bumps `$04DC`. The main loop waits at $809EEE and the frame body starts at
  $809F28.
- Mode `$04DA` (4 platform, 8, $0A scenes, $0C hero select, $0E Mode 7, $10 trench), level
  `$0368`.
- Scene dispatcher $809DEA, table $809D4A. Mode start $809E66: inits called from frames come
  through `JMP $809E66`.
- Demo table $81E563 (demo number `$0903`). New game init $81D753.
- Object definitions: word table $82:FDCD; AI at +$31 (bank) and +$32 (word); dispatched at
  $80E730 by `JML [$4B]`.
- Object scripts call native code through opcode $23 plus a 3-byte pointer (and $80D554/$80D571).
- Section switch $81CB15 (`$212C` per section). IRQ splits through table $00:9F95 by `$04E4`.
- VRAM upload queue: $8196AB adds an entry, the NMI's $8195BB sends them.
- Vblank waits: $80A2BE/$80A2C2 wait on `$04DC`; $80A2A8 polls `$4212`.

## Traps that cost the most time

Found in the third port (Jedi), milestone 2:

- Code that walks records with the direct page register (`TDC / ADC #size / CMP #end`): the end value moves too.
- Coroutines or upload queues with their own stacks: every `LDA #n / TCS`, and compares with `TSC`.
- The WRAM port $2180-$2183 only reaches real WRAM, and miss.lua does not see it: search for `STA $2181`.
- IRQ vector in WRAM as well as the NMI's.
- Reads past the end of a ROM table can land in the low-RAM mirror of the next bank.

Found in Jedi, milestone 3:

- **An engine whose vblank IRQ does game work** (the Falcon): main thread on the SA-1, the handler's PPU/DMA/sound
  parts on the S-CPU, its game work as an IRQ on the SA-1 (CCNT bit 7). That keeps the engine's own SEI
  sections valid. `falcon_src` in `games/snes/ssw-rotj/make_rotj_sa1.py`.
- The SA-1's vectors ($2203-$2208) are written by the S-CPU, its interrupt enable and acknowledge
  ($220A/$220B) by the SA-1. A write from the wrong side is ignored.
- Inline multiplies and divides (`STA $4202` in the middle of a routine) need patches of their own; hooks on
  the shared math routines miss them.
- A capped frame time must subtract the time the work itself took, or the cap overshoots (4 became 5).

Found in the second port (Empire); all of them can come back in Jedi:

- **Script ops are renumbered per game, and several call native code.** Super Star Wars: $22
  (2-byte pointer, bank $80) and $23 (3-byte). Empire: $28 (2-byte, bank $80), $29 (3-byte) and $2A
  (2-byte, the script's own bank). Read the whole op table and follow every op whose handler ends in
  a jump through a pointer.
- **An immediate $7E/$7F is not always a bank.** `$83CB21 LDA #$007E` in Empire is an animation
  number; patched as a bank, it crashed five stages. See where each value is stored first.
- **RAM addresses hidden in ROM data.** Text tables, script operands and `LDX #addr` hold RAM
  pointers that no operand scan finds. Symptoms: a Game Over password of AAAAAA, name entry showing
  wrong letters. Also check indirect HDMA banks ($43x7), which are set apart from the table banks.
- **Two NMI handlers.** A mode with its own engine writes its own vector into the RAM trampoline and
  puts the old one back when it leaves. Check that each NMI leaves through the hooked exit
  (Empire's snowspeeder NMI left through the IRQs' exit).
- **Follow the object scripts; don't search them for bytes.** Empire's map took a script's native call only
  if the target followed a routine end. That missed 30 natives placed after script data, and a boss came out
  with wrong colours, firing backwards. No crash, and blind play never got that far. `tools/esb/trace/scripts.py`
  walks every script from the object definitions (it needs the length of every script op, read from the
  handlers) and must report "0 not in the map". Do this before the first play test. `tools/rotj/trace/codemap.py`
  still has the old filter.
- **Static and dynamic I/O audits find different things.** Run both: `iogroup.sh` over all frame
  entries (code play never reached) and `ioframe.lua` on play recordings (code the walk missed).
- **A test can pass or crash for the wrong reason.** A forced-door test ran with the game paused and
  "crashed" both ROMs. Run every new test on the original first and log the state it assumes.
- **A job with no output is a hung BizHawk, not a result.** It sometimes hangs at launch in parallel
  batches. Rerun that job.

First seen in Super Star Wars:

- **Code the traces never reach.** Each case below hid code from the traces:
  - An object AI that runs only in one arena.
  - An IRQ handler that only one stage installs.
  - Five-byte script natives with a single RAM operand.

  When the code map misses such code, its RAM stays unrelocated. The game then reads stale
  values: a boss is missing, the ground is gone, or the exhaust port never registers a hit.
  Probe every object definition, jump table and script pointer. For each relocation miss
  `miss.lua` shows, ask why the probe rejected that code.
- **I/O inside an offloaded frame is lost.** The SA-1 cannot reach the PPU, DMA or `$4212`. It
  spins forever on a `$4212` poll, and its CLI does not enable the S-CPU's IRQ. Symptoms in
  Super Star Wars were a freeze after the stage 4 boss, missing ground (the IRQ split never
  ran) and garbage backgrounds (`$2108` never written). Find them with `iofrom3.lua` on a
  replay whose frames run on the S-CPU.
- **BizHawk Lua sees only the S-CPU.** To check an SA-1 frame, clear its mode's byte in the
  offload table of a copy of the played ROM. The layout stays the same, so play-test states
  still load, and the frames run where Lua can see them.
- **States load across ROMs but only mean something with the same code layout.** To test a fix
  on a play-test moment, patch the fix into the played ROM in free space (`mkfix4.py`) rather
  than rebuilding.
- **Bottlenecks that are not CPU time.** After the move to the SA-1, Super Star Wars's stage 4
  boss still ran at 40 fps. The cause was the 4-entry VRAM upload queue (2 entries sent per
  vblank), which made the frame wait for a vblank. Measure vblanks per frame (`pace.lua`) and
  look for waits before blaming the CPU.
- **Run BizHawk only headless and silent.** Launch it through `hidden.py`/`lua.sh`/`run.sh`,
  with sound off in a private config. Bsnes (`BSNESv115+`) is the core; in an SA-1 build, the
  game's low RAM is the "SA1 BWRAM" memory domain and the direct page is "SA1 IRAM".

## Debugging a play-test mark

1. `playtest.py status <session>`, then `goto --seg S --at K --out NAME` (replays in sync on the
   session's own ROM).
2. Replay the recorded inputs from that state (`tools/ssw/sa1/feed.lua`, `SPANS=seg:a-b`) on:
   - the session ROM, to see the bug;
   - a fixed copy patched in place, to check the fix;
   - a copy with the offload byte cleared, to run `tools/ssw/trace/miss.lua`/`tools/ssw/sa1/iofrom3.lua`.
3. Put the fix in `make_ssw_sa1.py` (or the code map), rebuild, and check every stage start
   (`tools/ssw/sa1/lrall.py`). Then copy the result to the playable ROM.

These scripts and the Super Star Wars code map (`codemap.tsv`, `codemap_traced.tsv`, `probe.txt`)
are kept in `tools/ssw/sa1/`. Work dirs `games/snes/ssw-original/prof*/` are local only (gitignored).

## Checks to run on every milestone 3 build

Paths are Empire's (`tools/esb/trace/`). All run headless and silent.

| Check | What it proves |
|---|---|
| `par.sh pace.lua <rom> <dir> stages demos` | speed per mode, no hangs |
| `par.sh miss.lua` on a `--no-sa1` build (Lua cannot see the SA-1) | no access to moved RAM; only known boot sites may remain |
| `iogroup.sh` with the entry list and `hooked.txt` | no I/O outside the hooks |
| `selftest.lua` on a `--selftest` build | SA-1 math equals the original's |
| `lrall.py` | every stage starts in a second emulator (snes9x) |
| `rare.lua`, `driver.lua` OVER=again / quit | pause, death, Game Over, continue, name entry |

None of these cover most bosses, stage ends or in-level doors: ask the user to play those.

## Files that exist only on this PC

`tools/esb/`, `tools/ssw-esb/`, the code maps (`games/snes/ssw-esb/prof/codemap.tsv`,
`tools/ssw/sa1/codemap.tsv`) and all `prof*/` folders are gitignored: not in git, not on a fresh
clone. Jedi depends on Empire's tools and code map, so keep them (never `git clean -x`) and back
them up before moving to another PC.

## Answers from Empire to the questions left open after Super Star Wars

- **ROM size:** 1.5 MiB, so new code fitted in the unused half of block 1 ($B0-$BF). Jedi is a full
  2 MiB and grew to 4 MiB, with new code in block 2 at $20-$3F. Boot from block 0: snes9x does not
  show block 2 at $80 at power-on.
- **SRAM:** none in Empire or Jedi (passwords), so all of BW-RAM is free for game RAM.
- **Mode 7 stages:** yes, the snowspeeder needed a frame cap.
- **Shared code:** same engine and script design, but op numbers, tables and RAM addresses all moved.
