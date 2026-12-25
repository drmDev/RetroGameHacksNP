# Super Star Wars SA-1 port: plan and status

Goal: the game logic runs on the SA-1 (10.74 MHz); the S-CPU keeps the NMI (PPU, DMA, pads,
sound). Build script: `make_ssw_sa1.py`. Tools: `tools/ssw/` (profile, trace).

## Facts measured (attract demos, BizHawk bsnes)

- Lag is CPU-bound: 15.9% of gameplay vblanks get no new game frame; NMI uses ~6% of a frame.
  Logic 2x faster -> ~3% lag, 3x -> ~0.5%. Landspeeder runs at ~30 fps throughout.
- Code executed: banks $80, $81, $82, $9F (17.6k instruction addresses in 11 demos).
- D is always $0000, DB is $80 (some routines $7E, a few $00), never emulation mode.
- WRAM in use: all of $0000-$1FFF, $7E2000-$7EFFFF (55 KiB), $7F0000-$7FF521 (62 KiB).
  So the whole 128 KiB of WRAM has to move to BW-RAM.
- WRAM-touching instruction sites seen: 2904 direct page, 3517 absolute, 147 long,
  724 through pointers (mostly `LDA/STA [dp],Y` long pointers), 13 block moves.
- NMI VRAM DMA queue (`$00DD48`...) takes sources in banks $7E/$7F/$99; HDMA tables in $7E29xx;
  OAM DMA from $00:0124. No WRAM port ($2180) use.
- BizHawk 2.9.1 (bsnes) crashes on an SA-1 register / I-RAM write in the first ~1000 cycles
  after power-on: the boot code waits first.
- Savestates cannot be loaded across ROMs (crash): each build needs its own title.State.

## Address mapping (milestone 2)

One uniform rule keeps indexed accesses from crossing region seams:

| original | new | how it is reached |
|---|---|---|
| `$7E:0000-$FFFF` (and its mirror `$00-$3F/$80-$BF:0000-1FFF`) | BW-RAM `$40:0000-$FFFF` | low part also at `$6000-$7FFF` in system banks (BMAP/BMAPS block 0) |
| `$7F:0000-$FFFF` | BW-RAM `$41:0000-$FFFF` | long only |

Rewrites:
- `TCD`/`PLD` sites: D = $6000 (direct page = BW-RAM $40:0000). Later: hot direct page and
  variables to I-RAM ($3000) for speed.
- absolute operand < $2000 with DB a system bank: +$6000.
- code setting DB = $7E/$7F: $40/$41 (absolute operands then stay as they are).
- long operands: bank $7E -> $40, $7F -> $41; system bank + addr < $2000 -> $40:addr.
- pointers: wherever a pointer to WRAM is built (immediates, ROM tables), same rule.
- DMA/HDMA sources: bank $7E/$7F -> $40/$41 where the NMI writes $43x4/$43x7; OAM $00:0124 -> $40:0124.
- MVN/MVP bank operands; X/Y addresses when they are WRAM-low under a system bank.
- The S-CPU stack stays in WRAM ($1FFF); the SA-1 gets its own stack (milestone 3).

## Milestones

1. **SA-1 shell** (done): SA-1 board header, Super MMC banks set at boot, SA-1 held in reset,
   2 MiB ROM (block 1 = new code at $20:8000 / $A0:8000). Verified: from power-on, demo 1's RAM
   matches the original at every 30th game frame (`--fastrom` build; only $0026-$0027 differ).
   With slow ROM (default) only timing bytes differ (vblank counters, stack, `$0997`).
2. **RAM relocation, still on the S-CPU.** Code map status (11 demos + 17 min of play,
   `tools/ssw/trace/codemap.py` on `tools/common/sdis65.py`): 22,845 instructions, 52 KiB of code
   in banks $80/$81/$82/$9F, no overlapping decodings. 21,481 executed, 177 reached statically,
   693 after calls whose return was never executed (assumed widths), 494 from jump tables
   (guessed; entries that collide with real code are dropped). A heuristic scan of the unmapped
   bytes finds only ~1.7 KiB that still looks like code (largest: $81:DB61, $81:D5B9, $81:D2FD,
   $9F:B87F). Code reached only through RAM pointers can't be followed statically:
   `JMP ($004E)` at $8086A8/$808866/$80F1F8 (address tables at $808869, 3-byte entries, and
   $80F1A2, 4-byte), `JMP ($004B)` at $80C00D (code pointer read from script data via `($51),Y`),
   and the script dispatch `JMP ($D35B,X)` at $80D425 (bank $9F holds the script data). More
   play traces close these.
   RAM-reaching sites in the map: 4346 absolute (WRAM low), 3467 direct page, 543 through pointers,
   127 long ($7E 88, $7F 32, low 7), 14 indirect jumps via RAM, 13 block moves; DB unknown
   at none of the absolute sites.
   Needs:
   - traces of real play over every stage (`tools/ssw/trace/trace.lua`, interactive mode),
   - a static recursive disassembler seeded by the traced PCs, propagating M/X/DB,
   - the rewrite rules above applied by the build script from that map, each original
     operand checked.
   Verify: equiv.lua with a layout that reads BW-RAM back as WRAM, every demo + played
   sections identical to the original.
3. **Game frame on the SA-1.** S-CPU: NMI + anything touching $21xx/$42xx/$43xx. The SA-1 runs
   the main loop from $809EEE; frame sync through I-RAM. Every I/O access outside the NMI is
   queued for the NMI or done by the S-CPU on request (SA-1 -> S-CPU IRQ). Multiply/divide via
   $4202-$4206 (88 sites) become SA-1 arithmetic ($2250-$2254, signed 16x16: check operands).
4. **Speed**: hot direct page / object tables to I-RAM, measure with `tools/ssw/profile/`.
5. **Release**: IPS of the 2 MiB SA-1 ROM, readme; test on emulators (bsnes, Snes9x, Mesen)
   and an SA-1-capable flash cart.

## Milestone 2 status (done for the code the demos run)

All of WRAM now lives in BW-RAM (`make_ssw_sa1.py` `relocate()`; `--phase-ab` builds the
intermediate step):
- Phase AB: WRAM $7E:2000+ -> BW-RAM $40, $7F -> $41: 120 long operands, 62 bank immediates,
  block-move banks, a ROM bank table ($81BC0A), 7 script-data bank loads through `xbank` stubs.
- Phase C: WRAM $0000-$1FFF -> BW-RAM $40:0000-$1FFF, seen at $6000-$7FFF in every system bank:
  4271 absolute operands +$6000 (`sa1_lowram.txt`, made by `tools/ssw/trace/lowsites.py`),
  D = $6000, stack $7FFF, DMA sources (OAM, palettes, ...) +$6000, MVN within bank $80 keep
  their bank (MVN leaves DB = destination) with X/Y +$6000, the script's 16-bit pointers to
  low RAM ($4E) used with DB = $40 (pointer values unchanged). Stubs at $A0:8100.
- 90 instructions reached only through guessed jump-table entries are not patched (listed at
  the end of `sa1_lowram.txt`): check them when play reaches them (miss.lua).
- Checks, all 11 demos from power-on: `miss.lua` PHASE=c finds no access to WRAM left (CPU, DMA,
  HDMA); screenshots match; equiv (NEUTRAL=1, against the milestone-1 build on the same
  board) differs in the same few timer bytes as phase AB did.
- equiv: game state depends on timing (vblanks per game frame: $9F61/$0911, script timers
  $0C59,X run from the NMI), so builds of different speed never match exactly; NEUTRAL=1
  removes part of it. Use it as a smoke test; miss.lua is the real check.
- Play recordings only replay on the ROM they were recorded with (savestates).

## Milestone 3-4 status

- Title stage select (`stage_select`): Left/Right on the title menu, "STAGE n" on the START
  GAME line, start through the scene dispatcher ($809D4A table) as if the stage before had been
  cleared (stages 9-13 open with the hero select). Tested for all 15 stages, the option menu
  round trip and the idle demo with `tools/common/lr` (snes9x core).
- Title menu bug (cursor stuck on START GAME, option menu settings too): the menus step a
  setting through a 16-bit pointer (81DF12, LDA/STA ($4E) with DB = $80; 81D91B LDA ($51)),
  which reached WRAM instead of the relocated RAM. No demo opens a menu, so miss.lua never saw
  it. Fixed by `JML_STUBS` / `DB_STUBS`; checked with `tools/common/lr` (snes9x core) against
  the original: same cursor moves and option values. Every other `(dp)` site reads ROM.
  Separately, BizHawk keeps BW-RAM in `SNES/SaveRAM/<rom>.SaveRAM`, and the warm-reset
  signature `$0100 = $D342` left there made mode 10 init (80946D) skip the title set-up: BOOT
  now clears BW-RAM $40/$41.
- Game frame on the SA-1 for modes 4, 8, 14, 16 (`OFFLOAD`; mode 14's pre-frame too): the
  S-CPU starts the frame through the I-RAM mailboxes ($3100/$3110), the SA-1 hands I/O routines
  back (`HOOKS` kind 'rts'/'rtl', `REG_WRITES`). Native SA-1 code for the multiply/divide
  routines ($80AA9E/$80AAFA/$80AB10/$80AB31, $818A05), the RNG (H counter) and the Mode 7 line
  table builder ($819AAA). `--selftest` checks each replacement against the original on 400
  random inputs at boot (read with `tools/ssw/trace/selftest.lua`); all pass.
- Direct page in I-RAM ($3200, `DP`): page-0 operands need no patch, the page-0 clear, DMA
  sources and script pointer stubs (`dp_guard`) follow it.
- Code coverage: the traced map missed code only some stages run (e.g. the object code at
  $82:A5A8, found when a demo diverged). `codemap.py --probe --sweep` adds 76 validated entries
  (about 1900 instructions, 470 more low-RAM sites, one more bank load: $81D311). Code reached
  only through 2-byte pointers in script data and never traced can still be missing: play
  traces of every stage are the remaining check (`miss.lua` PHASE=dp on a recording).
- Lag over the 11 demos (`tools/ssw/profile/`, IRAM_DP=1): original 15.9%, now 3.0% (demo 2,
  Mode 7: 59.8% -> 14.0%; demo 1: 12.6% -> 9.1%; demo 11: 40.6% -> 0.0%). Game logic per frame
  fell by about a third again with the I-RAM direct page (demo 3: 0.73 -> 0.34 vblanks).
- Frame cap in the Mode 7 stages (mode 14, `M7_VBLANKS` = 2): the original never ran them faster
  than 2 vblanks a frame and its movement is per frame, so uncapped they ran twice as fast with an
  uneven pace. Demo 2: original 748 vblanks for 301 frames, uncapped 350, capped 601 (2 vblanks
  273 times). Mode 4 (platform stages) needs no cap: it ran at 60 fps when it could. It does not
  scale movement by frame time: $809EFE only sets a 32-frame "slow" mode (`$090F` < 0, `$0911`)
  after a frame of >= 400 lines, which changes the player's jump/gravity values (object 0 only).
  `tools/ssw/trace/pace.lua` (stage 1, 9000 frames of blind play): original 77% of frames in 1
  vblank, 6.6% in 2; SA-1 99.7% in 1. Slow mode is on about 69% of the time in both builds.
- Frame caps for the X-wing stage (mode 14 level $14, `M7_VBLANKS_XWING` = 3: original averaged
  3.9 vblanks a frame, uncapped 2.35) and the trench (mode 16, `TRENCH_VBLANKS` = 2 through
  `offload_stub`'s cap: original 1.76, uncapped 1.36), both from player reports of "too fast".
- Coverage of later stages: `tools/ssw/trace/stage_rom.py` makes original copies whose title
  jumps to stage n; `trace.lua AUTO=n` (blind play, HERO for the hero select) traced all 15.
  `codemap.py`'s op23 probe tier (native routine pointers after object script op $23) found the
  X-wing tower kill ($81F916: towers could not be destroyed). BANK_IMM gained the sprite cache's
  `CMP #$007F` ($81BC4C): stale sprites made stage 12 run its stack away, in every build.
- I/O inside offloaded frames, all stages (`iotree.lua AUTO` on the stage copies): object
  scripts reach $8286B8 (window registers), $80EBF2 (end of stage) and $81CB15 (stage 12 section
  switch, DMA between $4212 polls: the SA-1 hung there); now HOOKS. Mode inits seen under frames
  come through JMP $809E66, which the S-CPU takes over. RTL_IN[$82] moved to $8286F0 (the
  $8286B8 hook covers the old one; the build now checks this).
- Stage 4 boss death froze (play test): an object script calls $81CC30 (section graphics,
  $4212 poll) directly. The vblank-polling uploads $809B6B and $8194FD and $81CC30 are now
  HOOKS, so the S-CPU runs them whoever calls. Found with an SA-1 PC sampler (`--sample`, or
  `tools/ssw/sa1/mksample.py` to patch a played build so its play-test states still load): the
  S-CPU's NMI exit sends the SA-1 an NMI whose handler stores PC/stack at I-RAM $31E0.
- Stage 6 Bantha arena had no ground (play test): the Bantha's AI ($9F:C99D, objdef $82:ED23)
  was rejected by the probe (5 of its 14 low-RAM operands are variables only it uses; tables'
  own entries now need half known), so it and the IRQ split handler $00:A1F5 (IRQ table
  $00:9F95 by `$04E4`, entry 2 never traced) read unrelocated RAM; and the arena set-up
  $9F:CA49 ends with CLI, which on the SA-1 never enabled the S-CPU's IRQ. Now relocated
  (+ BANK_IMM $9FC9D6) and HOOKS for $9FCA49/$9FCA40. Found by replaying the play test with
  mode 4's frames moved back to the S-CPU (offload table byte cleared in a copy of the
  played ROM, so its states load), where miss.lua/iotree.lua can see every access.
- Stage 13 tractor beam boss missing/garbled and the trench's exhaust port never registering a
  hit (play test): small object-script natives (op $23) with a single low-RAM operand were
  rejected by the probe (e.g. $9F:D212 `SBC $0FC9`, $9F:E10A `STA $0A79,X`, $9F:F014 the port
  test reading `$0FC9`). op $0C/$23 targets whose every low-RAM operand is a known variable are
  now accepted (12 more sites). Two of them set BG2's tilemap base ($2108) after a section
  switch: HOOKS $9FD25E and $9FC7F3 run them on the S-CPU. Checked with
  `tools/ssw/sa1/iofrom3.lua` (I/O inside offloaded frames, outside HOOKS and $809E66).
- Stage 4 Lava Beast fight at ~40 fps (play test): not CPU time but the VRAM upload queue
  ($8196AB, ring of 4, NMI $8195BB drains 2 a vblank, $8196D7 waits for a vblank when full).
  The boss adds 4 entries most frames, so every other frame waited. Ring now 8 entries in
  I-RAM $3580-$35BF, NMI drains up to 4 (`upload_queue()`); the fight measured 99.7% 1-vblank
  frames (`tools/ssw/sa1/pacefeed.lua`, UPQ=1 moves a pending queue of an older build's state).
- Trench (stage 15) broken picture every 4th frame (player report, all emulators): the 4-a-vblank
  drain above. The trench queues 2 KiB entries (13 lines each); with 3-4 the NMI ended up to ~50
  lines into the picture (black band, HDMA started late). The NMI now always sends 2, a 3rd/4th
  only if the V counter says it fits (`UPQ_MORE`, `UPQ_LAST_LINE`). Check the scanline at $00A097
  (`emu.getregister("V")`, bsnes; `ppu.scanline` in Mesen): Lua reads of $4212 always give 0, so
  pacefeed.lua's old "outside vblank" count meant nothing.
- Still on the S-CPU: mode 4's pre-frame ($81B3AE: PPU multiply $80AA54, $4202 at $81AB05),
  mode 8's $819CCA, the attract/title modes.

## Open questions

- Does any code read ROM through banks $40-$7D or $C0-$FF (BW-RAM / HiROM on SA-1)? Check in traces.
- 3.58 MHz ROM access for the S-CPU on an SA-1 board: nocash says not allowed; the shell
  turns MEMSEL off (S-CPU slower until milestone 3 moves the logic).

- OPEN: landspeeder drawn half for ~4 refreshes now and then while the jets fire (seen in the stage
  2 comparison video, 0:04). Not the upload queue: the pool of 96 16x16 sprite tiles runs dry
  ($81C19A, free index $19AF) and $81C1B3 skips the tile (count $04FA), because an object holds its
  old pose's tiles until the new pose is uploaded. The original does it too, less often (5 times
  against 22 in the same 45 s, snes9x). Untested idea: at $81C796, when $04FA is not 0 and the
  object has a pose on screen, free the partial pose ($81C82D) and keep the old one; $1183 = $FFFF
  already makes the game retry next frame. `tools/ssw/video/halfspeeder.py` counts bad refreshes.


## Tools and traps (moved here from AGENTS.md)

- `ssw-original/` (Super Star Wars (USA) Rev 1, SNES LoROM FastROM 1 MiB, CRC32 BE47F6C6): SA-1 port in progress: `make_ssw_sa1.py` (milestones and status in `ssw-original/SA1_PLAN.md`; written with `tools/common/asm65816.py`, a minimal 65816 assembler). `tools/ssw/trace/`: `trace.lua` (per executed PC: M/X/DB/D context and WRAM/I/O touched; DEMO=n, or REPLAY= a `record.lua` recording, LIGHT=1 contexts only), `record.lua` + `play_trace.bat` (full-speed play recording: pad input per frame, a savestate per segment, WRAM hashes to check the replay), `ramap.py` (merges traces, classifies WRAM sites), `codemap.py` (static code map seeded by the traces, on `tools/common/sdis65.py`: recursive descent with M/X/DB tracking, jump-table guesses pruned when they collide with real code; `--out` lists every instruction with its RAM class; `--probe tools/ssw/sa1/probe.txt --sweep` adds code no trace reached (object AI pointers at $82:FDCD defs +$31, jump tables incl. LDA tbl,X/STA v/JMP (v), bytes after routine ends, op $0C pointers in object lists), each walk validated (no BRK/COP/WDM/STP or opcodes the traced code never uses, no overlap, its absolute low-RAM operands mostly known variables); raw pointers (`--ptrs`) are off because a stray pointer into an instruction validates too; `tools/ssw/sa1/codemap.tsv` is the probed map, `codemap_traced.tsv` the traced-only one (same folder); a new code site that loads a $7E/$7F bank must also go into the build's BANK_IMM), `equiv.lua`/`equiv.py` (RAM at every 30th game frame of a demo, compared between builds; BOOT=1 from power-on, since states don't load across ROMs; LAYOUT=ab/c reads relocated RAM back from BW-RAM; NEUTRAL=1 undoes NMI ticks inside a game frame, but the game's state still depends on timing, so it is a smoke test only), `miss.lua` + `misslist.py` (every CPU access, DMA source and HDMA table still aimed at RAM the relocation moved: the real relocation check; `run_lua.sh` runs it over all demos), `banksrc.lua` (who writes $7E/$7F into RAM), `lowsites.py` (makes `ssw-original/sa1_lowram.txt`), `iosites.py`/`iogroup.sh` (I/O sites reachable from an entry, with a stop list of routines the SA-1 hands to the S-CPU), `shots.lua` (screenshots of a demo), `selftest.lua` (reads the `--selftest` results: the build's SA-1 math/Mode 7 replacements against the originals on random inputs), `callers.lua` (stack and registers when SITES execute). Launchers stop on a missing ROM (BizHawk otherwise pops a dialog per instance). The play recordings only replay on the ROM they were recorded with. `play_trace.bat` runs with `prof/play_config.ini` (sound on, remade from `config.ini` at every launch); headless runs keep sound off. Since milestone 2 all game RAM is in BW-RAM ($0000-$1FFF at $6000-$7FFF, stack $7FFF; $7E/$7F -> $40/$41) except the direct page, which is in I-RAM (D = $3200, so page 0 is "SA1 IRAM" $200-$2FF); Lua tools reading the game's low RAM in a new build use domain `"SA1 BWRAM"` (LOWRAM env), and prof.lua needs IRAM_DP=1. miss.lua PHASE=dp checks that layout. BizHawk's bsnes crashes on SA-1 register writes in the first ~1000 cycles after power-on. `tools/ssw/profile/` (README.txt) measures lag and cycles per routine over the 11 attract demos (recorded input, so the same benchmark for any patched build). NMI $00A030 bumps `$04DC`; gameplay main loop waits at $809EEE (`$04DC` vs `$04E0`), frame body from $809F28; each mode's frame routine also spins on `$0997` (OAM buffer pending, NMI OAM DMA $80DE96 from $0124) at $808E42/$808ECE/$8091CD/$80977D/$80EAFE. `$0903` is the demo number (0 = real game; nonzero makes $80A384 play demo input), demo table $81E563 (13 bytes: timer, mode, music, `$0112`, stage `$0981`/`$0985`, start X/Y). New game init $81D753. Scene dispatcher $809DEA: table $809D4A of (mode `$04DA`, level `$0368`) -> next, stages and scenes in play order (title is mode $0A level $20); the build's title stage select (Left/Right, I-RAM `$31C0`) jumps into it. Title menu text: BG map buffer [$12] (+$0416 = row 16 col 11), font A-Z $299A+, 0-9 $29B4+ ('O' uses '0'), space $21DC; pressed buttons `$1991`. Menu settings change through a 16-bit pointer ($81DF12), which the RAM relocation had to stub. Menus can be tested windowless with `tools/common/lr` (snes9x core: `ram('save')` is the game's RAM in an SA-1 build). Later stages: `stage_rom.py <orig> <n>` makes an original copy whose title starts stage n (traces of it seed the code map); `trace.lua`/`driver.lua` AUTO=n blind-play from power-on (SEL=n Right presses on the SA-1 build's title, HERO=0-2), `autoshots.lua` logs mode/level/lives and screenshots every STEP frames of such a run, `pace.lua` logs vblanks per game frame in the platform stages (mode 4 has no frame-time scaling: movement is per frame, so slowdown slowed the game), `iotree.lua` (call tree + I/O outside interrupts) finds I/O an offloaded frame reaches (JMP targets are not frames: inits under a frame usually come through JMP $809E66). Object script op $23 + 3-byte pointer calls native code (codemap's op23 probe tier). `make_ssw_sa1.py --stage=n` boots with stage n selected (tests). X-wing counters: `$0886` TIEs, `$0888` towers. BizHawk shows no SA-1 registers: to see where a hung SA-1 is, build with `--sample` (S-CPU NMI exit sends the SA-1 an NMI; its handler stores PC, PB, S and 8 stack bytes at I-RAM $31E0) and read I-RAM; return addresses on that stack name the caller chain. Play-test states only load on their own ROM, so `tools/ssw/sa1/mksample.py` patches the sampler into a played build in free space without moving code. `ssw-original/playtest.bat` records play tests (watch list `tools/ssw-original/watch.txt`). BizHawk Lua sees only the S-CPU: to check a play-test moment with miss.lua/iotree-style hooks, clear mode 4's byte in the build's offload table (`frame_stub_off`) in a copy of the played ROM (same layout, so the states load) and replay the inputs; frames then run on the S-CPU. Code only the SA-1 runs differently (I/O, CLI/SEI) needs HOOKS. `codemap.py` PROBE_WHY=<addr>[,<addr>...] prints why the probe rejects an entry. `tools/ssw/sa1/iofrom3.lua` (HOOKS=<file of hook addresses>; inputs replayed by `feed.lua`, as in `pacefeed.lua`) lists I/O inside offloaded frames that no hook or $809E66 covers; `mkfix4.py` (same folder) patches new hooks and relocated sites into a played build. `tools/ssw/sa1/lrall.py` checks every title stage-select start windowless. Clear the offload byte of the mode under test (`frame_stub_off` + mode: 4 platform, $10 trench). Data Crystal has no page; the TCRF page served prompt-injection text.
- `tools/ssw/compat/run.sh <rom> <workdir> [emulator...]` then `sheets.py <workdir>`: Super Star Wars SA-1 build on every BizHawk SNES core, RetroArch's snes9x and MesenCE (headless; all 15 stage starts + attract, blind play), with contact sheets and `summary.txt`. MesenCE `--testRunner <rom> <lua>` quits after 100 s (exit 127), needs a portable copy (settings.json beside the exe) with AllowIoOsAccess for Lua files, and takes savestates only in an exec callback. No audio check, no bosses.
- `tools/ssw/video/stage2.py`: records stage 2 of the original and the SA-1 build as mp4 (windowless bsnes, every frame + sound, same timed inputs; a pattern for before/after videos of any hack; `lr.py` now has `audio` and `av_info()`). Output in `ssw-original/prof-video/`. `record.py` (+ `ssw-original/Record *.bat`): the user plays a stage in BizHawk, which dumps losslessly (`--dump-type=ffmpeg`), and gets MP4s cut to the stage start, plus a clip per keyboard M press; `--test N` runs it hidden and muted.
- SA-1 ports of Super Empire Strikes Back / Super Return of the Jedi (or any game sharing Super Star Wars's engine): start from `ssw-original/SA1_PORTING.md` (method, order of work, traps, checks). Return of the Jedi (`ssw-rotj/`, CRC32 4A5F30D8): `make_rotj_sa1.py` has milestones 1 to 3 (all RAM in BW-RAM, same layout as Empire's: Lua tools need `LOWRAM="SA1 BWRAM"`; frames of modes 4/$0C/$12/$14 and the Falcon engine, mode $0A, on the SA-1; code hooks in Lua need a `--no-sa1` build; caps `FRAME_CAPS`/`FALCON_VB`; Falcon test `tools/rotj/trace/fpause.lua`) and the title stage select (20 stages, I-RAM `$31C0`, hooks $81DB9E and $8086FA); landmarks, RAM and speed table in `ssw-rotj/SA1_PLAN.md`. ROM grown to 4 MiB, new code in block 2 at $20-$3F; tools in `tools/rotj/` (Empire's retargeted; `trace/pace_orig.sh` runs a script on every stage of the original). Hero select is mode 8. Next: play tests of stages 9-20.
