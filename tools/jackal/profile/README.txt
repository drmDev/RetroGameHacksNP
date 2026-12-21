Jackal CPU profiling (BizHawk Lua, NesHawk; emu.totalexecutedcycles). title.State in BH_DIR =
title menu (240 frames after power-on). ST = stage 0-5, TWO=1 for 2 PLAYERS, N frames.
- prof.lua: lag % (NMIs that hit $C2EB: previous frame's logic still running), cycles per
  part of the NMI, histogram of logic cycles per game frame; PCS=1 adds cycles per PC
  (pcs_*.log normal frames, pcsH_*.log frames over HEAVY cycles) and exec counts (cnt_*.log).
- calls.lua: per-routine inclusive/exclusive cycles and calls (shadow call stack; the $CA96
  jump-table targets count as routines). MOVIE=1 profiles a .bk2 played with --movie=.
The scripted drivers (Up + fire, sidestep when stuck) get stuck early in most stages.
Run: cd C:/Games/_MISC/BizHawk; ST=1 BH_DIR=<workdir> ./EmuHawk.exe --config=<workdir>/config.ini --lua=<script> <rom>
