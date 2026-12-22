Super Star Wars (SNES) CPU profiling: lag and game-logic cost per frame, cycles per routine.
BizHawk 2.9.1 Lua, BSNESv115+ core (emu.totalexecutedcycles = master clocks, 357366 per frame).

Setup (once per work dir): tools/common/bizhawk/run.sh <rom> tools/ssw/profile/title.txt <workdir>
  (writes config.ini selecting bsnes, and title.State at the title menu)
Run:  tools/ssw/profile/run.sh <rom> <workdir> [demo numbers]   (default all 11 attract demos)
  then python tools/ssw/profile/agg.py <tags...> in the work dir to re-summarise.

- prof.lua: DEMO=n plays attract demo n (recorded input, deterministic: the same benchmark for
  the original and a patched ROM); STATE=x.State BTN=Right+Y N=frames for a savestate;
  MOVIE=1 for a .bk2 (EmuHawk --movie=). Writes frames_<tag>.csv (one row per vblank),
  calls_<tag>.log (routines, shadow call stack) and pcs_<tag>.log (clocks per PC).
- agg.py: lag %, game-frame cost in vblanks (avg/p95/max), NMI share, and the lag left if the
  game logic ran 2x/3x faster (SA-1 estimate); top routines and 256-byte code blocks.

Frame model: NMI $00A030 bumps $04DC; the gameplay loop $809EEE spins until $04DC != $04E0;
each mode's frame routine also spins on $0997 (OAM buffer pending, cleared by the NMI's OAM
DMA) before building sprites. Both count as idle. Lag = an NMI that interrupted anything else.
Loading (INIDISP shadow $5A bit 7, or NMI updates off $04E6/$04E7) is left out.
Demos: $0903 = demo number (0 = real game), table $81E563 (13 bytes: timer $090B, mode,
music, $0112, $0981/$0985 stage, start X/Y $0500/$0502, input $0905).
