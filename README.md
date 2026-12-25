# Retro Game Hacks

ROM hacks and reverse-engineering notes for retro games (NES, SNES, Mega Drive/Genesis).

**This repository never contains ROMs**, original or patched. Each hack is a Python build script that reads your own copy of the original ROM and writes a patched copy, and is shared as an IPS or BPS patch. You need to supply the exact ROM each patch's `readme.txt` lists (size and checksums are given there).

## Downloads

Patches are on the [Releases](../../releases) page, one release line per game (tags like `rock-n-roll-racing-v1.0`). Each zip holds the patch (`.ips` or `.bps`) and a `readme.txt` with the required ROM and patching steps. Floating IPS (Flips) and ROM Patcher JS apply both kinds; Lunar IPS only does `.ips`.

## Games

| Game | Platform | Hack | Folder |
| --- | --- | --- | --- |
| Astyanax | NES | Assyanax | [`astyanax`](games/nes/astyanax/) |
| Bad Dudes | NES | Twice as Bad; Stage Select | [`bad-dudes`](games/nes/bad-dudes/) |
| Batman - The Video Game | NES | Stage Select | [`batman`](games/nes/batman/) |
| Cabal | NES | Enhanced (Better Aiming, AI Partner, Stage Select) | [`cabal`](games/nes/cabal/) |
| Double Dragon | NES | Real Double Dragon - AI Partner | [`double-dragon`](games/nes/double-dragon/) |
| Double Dragon II - The Revenge | NES | Flying Jimmy; Easy Specials | [`dub-dragon2`](games/nes/dub-dragon2/) |
| Duck Hunt | NES | Controller | [`duck-hunt`](games/nes/duck-hunt/) |
| Gumshoe | NES | Controller | [`gumshoe`](games/nes/gumshoe/) |
| Hogan's Alley | NES | Controller | [`hogans-alley`](games/nes/hogans-alley/) |
| Jackal | NES | Wingman | [`jackal`](games/nes/jackal/) |
| Phantom Gear | Mega Drive | Maps (no hack) | [`phantom-gear`](games/megadrive/phantom-gear/) |
| Rock N' Roll Racing | SNES | No Repeats | [`rock-n-roll-racing`](games/snes/rock-n-roll-racing/) |
| Silkworm | NES | AI Partner | [`silkworm`](games/nes/silkworm/) |
| Spider-Man and Venom: Maximum Carnage | SNES | AI Co-op | [`mcarnage`](games/snes/mcarnage/) |
| Spider-Man and Venom: Separation Anxiety | Mega Drive | AI Co-op | [`sanxiety`](games/megadrive/sanxiety/) |
| Spider-Man and Venom: Separation Anxiety | SNES | AI Co-op | [`s-anxiety-snes`](games/snes/s-anxiety-snes/) |
| Super C | NES | Stage Select | [`super-c`](games/nes/super-c/) |
| Super Mario Bros. 2 | NES | Stage Select | [`smb2`](games/nes/smb2/) |
| Super Star Wars | SNES | SA-1 | [`ssw-original`](games/snes/ssw-original/) |
| Super Star Wars: Return of the Jedi | SNES | SA-1 | [`ssw-rotj`](games/snes/ssw-rotj/) |
| Super Star Wars: The Empire Strikes Back | SNES | SA-1 | [`ssw-esb`](games/snes/ssw-esb/) |
| Tecmo Super Bowl | NES | Co-op | [`tsb`](games/nes/tsb/) |
| Teenage Mutant Ninja Turtles | NES | Stage Select | [`tmnt1`](games/nes/tmnt1/) |
| Teenage Mutant Ninja Turtles II - The Arcade Game | NES | AI Co-op | [`tmnt-2-nes`](games/nes/tmnt-2-nes/) |
| Teenage Mutant Ninja Turtles III - The Manhattan Project | NES | AI Co-op | [`tmnt3-nes`](games/nes/tmnt3-nes/) |
| Wild Gunman | NES | Controller | [`wild-gunman`](games/nes/wild-gunman/) |

## Layout

Each game has a folder in `games/<platform>/`. It holds:

- `make_<hack>.py`: the build script. Its docstring records every change (ROM offset, original and new bytes, and why). Run it as `python make_<hack>.py "<original rom>" [output]`.
- `dist/`: what gets released, the patch and the player-facing `readme.txt`.

Shared tools live in [`tools/common/`](tools/common/):

- `games.py`: list the games. The tools take just a game's folder name (`jackal`), whatever its platform.
- `ips.py`, `bps.py`: create and apply IPS and BPS patches (BPS for hacks that move data in the ROM, so the patch holds none of the moved data).
- `release.py`: zip a hack's `dist/` and publish it as a GitHub release: `python tools/common/release.py <game> <version> [--dry-run]`.
- `d65.py`: 65816 (SNES) disassembler with M/X flag tracking.
- `d6502.py`, `asm6502.py`: 6502 (NES) disassembler and a minimal assembler for hook routines.
- `gamegenie.py`: decode NES and SNES Game Genie codes to ROM addresses.
- `bizhawk/`: headless BizHawk test harness used to verify hacks.
