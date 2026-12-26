# Retro Game Hacks

ROM hacks of retro games (NES, SNES, Mega Drive/Genesis).

**This repository never contains ROMs**, original or patched. Each hack is shared as an IPS or BPS patch, which you apply to your own copy of the original ROM. You need to supply the exact ROM each patch's `readme.txt` lists (size and checksums are given there).

## Downloads

Patches are on the [Releases](../../releases) page, one release line per game (tags like `rock-n-roll-racing-v1.0`). Each zip holds the patch (`.ips` or `.bps`) and a `readme.txt` with the required ROM and patching steps. Floating IPS (Flips) and ROM Patcher JS apply both kinds; Lunar IPS only does `.ips`.

## Get notified about new releases

You don't have to keep checking back. With a free GitHub account:

1. Click **Watch** at the top of this page.
2. Choose **Custom**, tick **Releases**, then click **Apply**.

GitHub then notifies you whenever I release a new hack or an update. No account? Add the [releases feed](https://github.com/drmDev/RetroGameHacksNP/releases.atom) to any RSS reader.

## Games

| Game | Platform | Hack | Folder |
| --- | --- | --- | --- |
| Astyanax | NES | Assyanax | [`astyanax`](games/nes/astyanax/) |
| Bad Dudes | NES | Twice as Bad; Stage Select | [`bad-dudes`](games/nes/bad-dudes/) |
| Bad Dudes | NES | Button Swap | [`bad-dudes-button-swap`](games/nes/bad-dudes-button-swap/) |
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
| Tecmo Super Bowl | NES | Co-op | [`tsb`](games/nes/tsb/) |
| Teenage Mutant Ninja Turtles | NES | Stage Select | [`tmnt1`](games/nes/tmnt1/) |
| Teenage Mutant Ninja Turtles II - The Arcade Game | NES | AI Co-op | [`tmnt-2-nes`](games/nes/tmnt-2-nes/) |
| Teenage Mutant Ninja Turtles III - The Manhattan Project | NES | Turtle Power Edition (AI Co-op) | [`tmnt3-nes`](games/nes/tmnt3-nes/) |
| Wild Gunman | NES | Controller | [`wild-gunman`](games/nes/wild-gunman/) |

## Folders

Each game has a folder in `games/<platform>/`:

- `dist/`: the patch and its `readme.txt`, the same files as in the release zip.
- `screenshots/`: the hack in action.
