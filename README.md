# Retro Game Hacks

ROM hacks and reverse-engineering notes for retro games (NES, SNES, Mega Drive/Genesis).

**This repository never contains ROMs**, original or patched. Each hack is a Python build script that reads your own copy of the original ROM and writes a patched copy, and is shared as an IPS or BPS patch. You need to supply the exact ROM each patch's `readme.txt` lists (size and checksums are given there).

## Downloads

Patches are on the [Releases](../../releases) page, one release line per game (tags like `rock-n-roll-racing-v1.0`). Each zip holds the patch (`.ips` or `.bps`) and a `readme.txt` with the required ROM and patching steps. Floating IPS (Flips) and ROM Patcher JS apply both kinds; Lunar IPS only does `.ips`.

## Layout

Each hack folder holds:

- `make_<hack>.py`: the build script. Its docstring records every change (ROM offset, original and new bytes, and why). Run it as `python make_<hack>.py "<original rom>" [output]`.
- `dist/`: what gets released, the patch and the player-facing `readme.txt`.

Shared tools live in [`tools/common/`](tools/common/):

- `ips.py`, `bps.py`: create and apply IPS and BPS patches (BPS for hacks that move data in the ROM, so the patch holds none of the moved data).
- `release.py`: zip a hack's `dist/` and publish it as a GitHub release: `python tools/common/release.py <folder> <version> [--dry-run]`.
- `d65.py`: 65816 (SNES) disassembler with M/X flag tracking.
- `d6502.py`, `asm6502.py`: 6502 (NES) disassembler and a minimal assembler for hook routines.
- `gamegenie.py`: decode NES and SNES Game Genie codes to ROM addresses.
- `bizhawk/`: headless BizHawk test harness used to verify hacks.
