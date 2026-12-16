Duck Hunt - Controller
======================

Play Duck Hunt (NES) with a normal controller. The original only works
with the NES Zapper light gun, which needs an old CRT TV. This hack adds
an on-screen crosshair that you aim with the joypad.


CONTROLS (controller 1)
-----------------------

  D-pad    Move the crosshair
  B        Hold to move the crosshair faster
  A        Shoot
  Select   Choose Game A, B or C on the title screen (as before)
  Start    Start the game (as before)

On the title screen, A starts the game, the same as shooting the screen
with the Zapper.


WHAT'S CHANGED
--------------

1. Crosshair
   A crosshair appears during play. A shot hits whatever is under the
   centre of the crosshair, using the same target areas the game uses
   for the Zapper. All three games work: 1 Duck, 2 Ducks and Clay
   Shooting.

2. The Zapper still works
   If you have a Zapper in port 2, you can still use it. Firing the
   Zapper hides the crosshair. Touching the D-pad or A brings it back.

Scoring, ducks, the dog, timing and everything else are unchanged.


ROM REQUIRED
------------

Apply the patch to this exact ROM. Other versions won't work.

  Game:     Duck Hunt (World)
  System:   Nintendo Entertainment System (NES)
  Format:   .nes, with its 16-byte iNES header
  Size:     24,592 bytes (24 KiB + 16-byte header)
  CRC32:    E9F806A9
  MD5:      1C2B01E982667D7BA723988C771D88FA
  SHA-1:    F5B310E71129315192C28EF457DA16D5FB1BC91E

Some ROM databases list this game by its checksum without the header
(CRC32 24598791). That is the same ROM: patch the .nes file as it is.


HOW TO PATCH
------------

Patch file: Duck Hunt - Controller.ips

Use any IPS patcher, for example:
  - Floating IPS (Flips)
  - Lunar IPS
  - ROM Patcher JS (runs in your web browser)

Patch a copy of your ROM, not the original.

In your emulator, put a standard controller in port 1. You don't need a
Zapper in port 2.

Tested in BizHawk (NesHawk core), with a controller and with the
emulated Zapper.
