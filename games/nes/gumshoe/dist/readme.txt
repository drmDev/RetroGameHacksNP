Gumshoe - Controller

Play Gumshoe (NES) with a normal controller. The original only works with the NES Zapper light gun, which needs an old CRT TV. This hack adds an on-screen crosshair that you aim with the joypad.

Screenshots and updates: https://drmdev.github.io/hacks/gumshoe-controller/

CONTROLS (CONTROLLER 1)
- D-pad: Move the crosshair
- B: Hold to move the crosshair faster
- A: Shoot
- Start: Pause (as before)

As in the original, shooting Mr. Stevenson makes him jump, and shooting anything else costs a bullet.

On the title screen and the "pull trigger" letter, press A to start. On the Game Over screen, press A to continue.

WHAT'S CHANGED
- Crosshair: A crosshair appears while you play. A shot hits whatever is under its center, or within a few pixels of it. The game uses the same target areas it uses for the Zapper: the outline of Mr. Stevenson or of the thing you shoot at. The crosshair is hidden during the shot flash, the stage intros and the pause.
- The Zapper still works: If you have a Zapper in port 2, you can still use it. Firing the Zapper hides the crosshair. Touching the D-pad or A brings it back.

Scoring, timing, enemies and everything else are unchanged.

ROM REQUIRED
Apply the patch to this exact ROM. Other versions won't work.
- Game: Gumshoe (USA, Europe)
- System: Nintendo Entertainment System (NES)
- Format: .nes, with its 16-byte header
- Size: 163,856 bytes (160 KiB + 16-byte header)
- CRC32: 4652C74D
- MD5: 313E8489A32F0EB2880E0DF72689C5E3
- SHA-1: 1BB98C1E8BC965394304E9556473B40D2459FCCF
- Headerless CRC32: BEB8AB01

Some ROM databases list this game by its checksum without the header (CRC32 BEB8AB01). That is the same ROM: patch the .nes file as it is.

HOW TO PATCH
Patch file: Gumshoe - Controller.ips

Use any IPS patcher, for example:
- Floating IPS (Flips)
- Lunar IPS
- ROM Patcher JS (runs in your web browser)

In your emulator, put a standard controller in port 1. You don't need a Zapper in port 2.
- Patched CRC32: 60C07D27

Tested in BizHawk (NesHawk core), with a controller and with the emulated Zapper.

NEW RELEASES
See all my hacks and what I'm working on now, and vote for the game you want next: https://drmdev.github.io/whats-cooking/
Want an email when something new is out? Open https://github.com/drmDev/RetroGameHacksNP and choose Watch > Custom > Releases > Apply. You need a free GitHub account.
