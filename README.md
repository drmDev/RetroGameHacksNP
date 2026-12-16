# Retro Game Hacks

ROM hacks and reverse-engineering notes for retro games (NES, SNES, Mega Drive/Genesis).

**This repository never contains ROMs**, original or patched. Each hack is a Python build script that reads your own copy of the original ROM and writes a patched copy, and is shared as an IPS patch. You need to supply the exact ROM each patch's `readme.txt` lists (size and checksums are given there).

## Projects

| Folder | Game | What it is |
| --- | --- | --- |
| [`rock-n-roll-racing/`](rock-n-roll-racing/) | Rock N' Roll Racing (SNES) | **No Repeats**: one division per planet, half-price shop. |
| [`astyanax/`](astyanax/) | Astyanax (NES) | **Assyanax**: renames the game in the title logo and text. |
| [`phantom-gear/`](phantom-gear/) | Phantom Gear (Mega Drive) | Not a hack: a level-data parser and renderer, with full stage and room maps in [`phantom-gear/maps/`](phantom-gear/maps/). |

## Downloads

Patches are on the [Releases](../../releases) page, one release line per game (tags like `rock-n-roll-racing-v1.0`). Each zip holds the `.ips` and a `readme.txt` with the required ROM and patching steps. Patch with any IPS tool, such as Floating IPS (Flips), Lunar IPS or ROM Patcher JS.

## Layout

Each hack folder holds:

- `make_<hack>.py`: the build script. Its docstring records every change (ROM offset, original and new bytes, and why). Run it as `python make_<hack>.py "<original rom>" [output]`.
- `dist/`: what gets released, the `.ips` and the player-facing `readme.txt`.

Shared tools live in [`tools/common/`](tools/common/):

- `ips.py`: create and apply IPS patches.
- `release.py`: zip a hack's `dist/` and publish it as a GitHub release: `python tools/common/release.py <folder> <version> [--dry-run]`.
- `d65.py`: 65816 (SNES) disassembler with M/X flag tracking.
- `bizhawk/`: headless BizHawk test harness used to verify hacks.
