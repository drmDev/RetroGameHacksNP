Wild Gunman - Controller

Play Wild Gunman (NES) with a normal controller. The original only works with the NES Zapper light gun, which needs an old CRT TV. This hack lets you aim and shoot with the joypad.

Note: Game B (2 Outlaws) has no crosshair. Press Left or Right to pick which outlaw to aim at, then A to shoot. See "Game B has no crosshair" below for why.

Screenshots and updates: https://drmdev.github.io/hacks/wild-gunman-controller/

CONTROLS (CONTROLLER 1)
Game A (1 Outlaw) and Game C (Gang):
- D-pad: Move the crosshair
- B: Hold to move the crosshair faster
- A: Shoot

Game B (2 Outlaws):
- Left: Aim at the outlaw on the left
- Right: Aim at the outlaw on the right
- A: Shoot

All games:
- Select: Choose Game A, B or C on the title screen (as before)
- Start: Start the game, or pause (as before)

WHAT'S CHANGED
- Shooting with A: A shot hits what a Zapper aimed at the same spot would hit. The game uses the same target areas as before. In Game A, the original game counts any shot at the screen as a hit once the outlaw says "FIRE!". It's the same here, so the crosshair only shows where you are aiming.
- Game B has no crosshair: The two outlaws use every sprite the NES can show, so there is no room for a crosshair. The game only checks which half of the screen you shoot at, so Left and Right choose the outlaw. Your last choice is kept, and the left outlaw is chosen at the start.
- The Zapper still works: If you have a Zapper in port 2, you can still use it. Firing the Zapper hides the crosshair. Touching the D-pad or A brings it back.

Nothing else is changed.

ROM REQUIRED
Apply the patch to this exact ROM. Other versions won't work.
- Game: Wild Gunman (Japan, USA) (En)
- System: Nintendo Entertainment System (NES)
- Format: .nes, with its 16-byte iNES header
- Size: 24,592 bytes (24 KiB + 16-byte header)
- CRC32: D8798F09
- MD5: ED2BA36582EE7E98B1F8948E3ECF5211
- SHA-1: 04372173766B7195F92FD0C5FB8F6F87547FBEDB
- Headerless CRC32: B8B9ACA3

Some ROM databases list this game by its checksum without the header (CRC32 B8B9ACA3). That is the same ROM: patch the .nes file as it is.

HOW TO PATCH
Patch file: Wild Gunman - Controller.ips

Use any IPS patcher, for example:
- Floating IPS (Flips)
- Lunar IPS
- ROM Patcher JS (runs in your web browser)

In your emulator, put a standard controller in port 1. You don't need a Zapper in port 2.
- Patched CRC32: C9433DAB

Tested in BizHawk (NesHawk core) with a controller.

NEW RELEASES
See all my hacks and what I'm working on now, and vote for the game you want next: https://drmdev.github.io/whats-cooking/
Want an email when something new is out? Open https://github.com/drmDev/RetroGameHacksNP and choose Watch > Custom > Releases > Apply. You need a free GitHub account.
