# Retro Game Hacks

ROM hacks of retro games (NES, SNES, Mega Drive/Genesis).

**Website: [drmdev.github.io](https://drmdev.github.io/)**. Browse [all the hacks](https://drmdev.github.io/hacks/) by type or console, read the [blog](https://drmdev.github.io/blog/), or see [how I playtest and use AI](https://drmdev.github.io/about/).

**This repository never contains ROMs**, original or patched. Each hack is shared as an IPS or BPS patch, which you apply to your own copy of the original ROM. You need to supply the exact ROM each patch's `readme.txt` lists (size and checksums are given there).

## Downloads

Patches are on the [Releases](../../releases) page, one release line per game (tags like `rock-n-roll-racing-v1.0`). Each zip holds the patch (`.ips` or `.bps`) and a `readme.txt` with the required ROM and patching steps. Floating IPS (Flips) and ROM Patcher JS apply both kinds; Lunar IPS only does `.ips`.

Each hack's page on the [website](https://drmdev.github.io/hacks/) has its features, controls, patching steps and a "Check your ROM" button.

## Get notified about new releases

You don't have to keep checking back. With a free GitHub account:

1. Click **Watch** at the top of this page.
2. Choose **Custom**, tick **Releases**, then click **Apply**.

GitHub then notifies you whenever I release a new hack or an update. No account? Add the [releases feed](https://github.com/drmDev/RetroGameHacksNP/releases.atom) to any RSS reader.

## Games

Every hack, with its features, controls and patching steps, is on the [website](https://drmdev.github.io/hacks/).

## Folders

Each game has a folder in `games/<platform>/`:

- `dist/`: the patch and its `readme.txt`, the same files as in the release zip.
- `screenshots/`: the hack in action.

Behind the scenes:

- [How I Use AI to Make ROM Hacks](https://drmdev.github.io/blog/how-i-use-ai-to-make-rom-hacks/)
- [Why Jimmy Bumps His Head on the Spiked Ceilings](https://drmdev.github.io/blog/flying-jimmy/)
