Duck Hunt - Controller

Play Duck Hunt (NES) with a normal controller. The original only works with the NES Zapper light gun, which needs an old CRT TV. This hack adds an on-screen crosshair that you aim with the joypad.

Screenshots and updates: https://drmdev.github.io/hacks/duck-hunt-controller/

CONTROLS (CONTROLLER 1)
- D-pad: Move the crosshair
- B: Hold to move the crosshair faster
- A: Shoot
- Select: Choose Game A, B or C on the title screen (as before)
- Start: Start the game (as before)

On the title screen, A starts the game, the same as shooting the screen with the Zapper.

WHAT'S CHANGED
- Crosshair: A crosshair appears during play. A shot hits whatever is under the center of the crosshair, using the same target areas the game uses for the Zapper. All three games work: 1 Duck, 2 Ducks and Clay Shooting.
- The Zapper still works: If you have a Zapper in port 2, you can still use it. Firing the Zapper hides the crosshair. Touching the D-pad or A brings it back.

Scoring, ducks, the dog, timing and everything else are unchanged.

ROM REQUIRED
Apply the patch to this exact ROM. Other versions won't work.
- Game: Duck Hunt (World)
- System: Nintendo Entertainment System (NES)
- Format: .nes, with its 16-byte iNES header
- Size: 24,592 bytes (24 KiB + 16-byte header)
- CRC32: E9F806A9
- MD5: 1C2B01E982667D7BA723988C771D88FA
- SHA-1: F5B310E71129315192C28EF457DA16D5FB1BC91E
- Headerless CRC32: 24598791

Some ROM databases list this game by its checksum without the header (CRC32 24598791). That is the same ROM: patch the .nes file as it is.

HOW TO PATCH
Patch file: Duck Hunt - Controller.ips

Use any IPS patcher, for example:
- Floating IPS (Flips)
- Lunar IPS
- ROM Patcher JS (runs in your web browser)

Patch a copy of your ROM, not the original.

In your emulator, put a standard controller in port 1. You don't need a Zapper in port 2.
- Patched CRC32: 0DBA72CE

Tested in BizHawk (NesHawk core), with a controller and with the emulated Zapper.

NEW RELEASES
See all my hacks and what I'm working on now, and vote for the game you want next: https://drmdev.github.io/whats-cooking/
Want an email when something new is out? Open https://github.com/drmDev/RetroGameHacksNP and choose Watch > Custom > Releases > Apply. You need a free GitHub account.
