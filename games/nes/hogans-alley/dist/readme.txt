Hogan's Alley - Controller

Play Hogan's Alley (NES) with a normal controller. The original only works with the NES Zapper light gun, which needs an old CRT TV. This hack adds an on-screen crosshair that you aim with the joypad.

Screenshots and updates: https://drmdev.github.io/hacks/hogans-alley-controller/

CONTROLS (CONTROLLER 1)
- D-pad: Move the crosshair
- B: Hold to move the crosshair faster
- A: Shoot
- Select: Choose Game A, B or C on the title screen (as before)
- Start: Start the game / pause (as before)

On the title screen, A starts the game, the same as shooting the screen with the Zapper.

WHAT'S CHANGED
- Crosshair: A crosshair appears during play. A shot hits whatever is under the center of the crosshair, using the same target areas the game uses for the Zapper. All three games work: Hogan's Alley A, Hogan's Alley B and Trick Shot.
- The Zapper still works: If you have a Zapper in port 2, you can still use it. Firing the Zapper hides the crosshair. Touching the D-pad or A brings it back.

Scoring, targets, timing and everything else are unchanged.

ROM REQUIRED
Apply the patch to this exact ROM. Other versions won't work.
- Game: Hogan's Alley (World)
- System: Nintendo Entertainment System (NES)
- Format: .nes, with its 16-byte iNES header
- Size: 24,592 bytes (24 KiB + 16-byte header)
- CRC32: 328556AC
- MD5: B60D3D6EFC684722D214F0E7DD70FBFA
- SHA-1: 12B0564567CC57C58AF2B03C69186E1BA9C2886F
- Headerless CRC32: FF24D794

Some ROM databases list this game by its checksum without the header (CRC32 FF24D794). That is the same ROM: patch the .nes file as it is.

HOW TO PATCH
Patch file: Hogan's Alley - Controller.ips

Use any IPS patcher, for example:
- Floating IPS (Flips)
- Lunar IPS
- ROM Patcher JS (runs in your web browser)

Patch a copy of your ROM, not the original.

In your emulator, put a standard controller in port 1. You don't need a Zapper in port 2.
- Patched CRC32: 0E4F3F62

Tested in BizHawk (NesHawk core), with a controller and with the emulated Zapper.

NEW RELEASES
See all my hacks and what I'm working on now, and vote for the game you want next: https://drmdev.github.io/whats-cooking/
Want an email when something new is out? Open https://github.com/drmDev/RetroGameHacksNP and choose Watch > Custom > Releases > Apply. You need a free GitHub account.
