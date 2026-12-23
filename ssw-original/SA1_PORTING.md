# Porting another Super Star Wars game to the SA-1

Handoff for an agent starting the SA-1 conversion of **Super Empire Strikes Back** or **Super
Return of the Jedi** (SNES). Super Star Wars (`ssw-original/`) is already converted and plays
start to end without slowdown. All three games come from the same team (Sculptured Software for
LucasArts), so the sequels probably share much of the engine. Every address below is a **Super
Star Wars address**: it is a lead to look for in the sequel, never a fact about the sequel.

Read alongside:
- `ssw-original/make_ssw_sa1.py`: the build. Its docstring and the comments on each table
  record every patch and why it was needed.
- `ssw-original/SA1_PLAN.md`: milestones, measurements and the history of each bug found.
- The `ssw-original/` entry in `AGENTS.md`: the RAM map and the tool list.
- https://github.com/VitorVilela7/SNES-SA-1-doc/: the SA-1 reference used, together with nocash
  fullsnes.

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
   change its constants, and record lag per mode.
   **Done:** a table of vblanks per game frame for each mode, so later builds have a baseline.
3. **Milestone 1, SA-1 shell.** Change the header to SA-1 and add Super MMC banking at boot.
   Keep the SA-1 in reset.
   **Done:** the game plays exactly as the original, with RAM equal frame for frame
   (`equiv.lua`/`equiv.py`, `--fastrom`).
4. **Trace and code map.** This step makes the list of code that touches RAM, which step 5
   rewrites.
   - Trace the attract demos and real play of every stage (`trace.lua`, `record.lua`).
   - Make original-ROM copies that start at stage n (`stage_rom.py`), so traces reach the
     later stages.
   - Run `codemap.py --probe --sweep`, then `lowsites.py` to make the list.

   **Done:** no unprobed code reachable from object definitions, jump tables or script op
   pointers. Check the probe log and the rejections (`PROBE_WHY`).
5. **Milestone 2, RAM relocation.** WRAM moves to BW-RAM (the S-CPU's game RAM $0000-$1FFF goes
   to $6000-$7FFF, banks $7E/$7F to $40/$41) and the direct page to I-RAM.
   **Done:** `miss.lua` reports no access, DMA source or HDMA table still aimed at moved RAM,
   over every demo and a played run of every stage.
6. **Milestone 3, frames on the SA-1.** Move each heavy mode's frame routine to the SA-1.
   Anything touching $21xx/$42xx/$43xx, polling $4212, or using CLI goes back to the S-CPU
   through HOOKS. Replace the multiply/divide registers with the SA-1's arithmetic.
   **Done:** both of these, for every offloaded mode:
   - The offload byte cleared in a copy of the ROM, so its frames run on the S-CPU, lists no
     I/O outside the hooks (`iofrom3.lua`).
   - Every stage plays to its end.
7. **Frame pacing.** Measure vblanks per frame in each mode (`pace.lua`). Movement in Super Star
   Wars is per frame, not per unit of time, so a mode that used to lag plays too fast once it
   stops lagging. Cap such modes at the original's typical rate.
   **Done:** each Mode 7 or 3D stage runs at a fixed rate close to the original's average.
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

Copy the tools in `tools/ssw/` to `tools/<game>/`. These constants are hard-coded in them:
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
are kept in `tools/ssw/sa1/`. Work dirs `ssw-original/prof*/` are local only (gitignored).

## Open questions for the sequels

These are things to check, not known facts:
- **ROM size.** If a sequel is already 2 MiB or larger, new code cannot go in block 1 as it did
  in Super Star Wars. Grow the ROM to the next block and map it with the Super MMC registers
  (CXB-FXB, up to 8 MiB).
- **SRAM.** A sequel with SRAM needs a share of BW-RAM kept for it alongside the relocated RAM.
- **Mode 7 and 3D stages** (snowspeeder, Falcon, speeder bikes): they probably need the same
  frame caps as the landspeeder/X-wing/trench (step 7).
- **Shared code.** Does the sequel's engine share Super Star Wars's object script format (op $23)
  and upload queue? If so, the code map probes and `upload_queue()` carry over almost as they
  are.
