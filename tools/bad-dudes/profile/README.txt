Bad Dudes co-op CPU profiling (BizHawk Lua, NesHawk; emu.totalexecutedcycles).
Both scripts load BH_DIR/title.State (title screen, cursor on 2 PLAYER), start stage ST
(ONEP=1 for 1 PLAYER) and play a scripted walk/fight with Blade's health and lives held.
- frames.lua: lag % (frames without a gameplay pass at $C3EB), cycles per part of the gameplay
  frame (markers in $C3EB-$C411 and COLLIDE2, NMI/IRQ time subtracted) and spans (FAR routines
  by number, player draw). Marker addresses are for one build: check them against BD_SYMS=1.
- pcs.lua: cycles per executed PC (bank-tagged) for N frames -> profpc_*.log.
- agg.py <2p log> <1p log>: groups pcs.lua output by hack symbol (syms.txt from
  `BD_SYMS=1 python make_baddudes_twiceasbad.py ...`) or 64-byte block and diffs 2P vs 1P.
Run: cd C:/Games/_MISC/BizHawk; ST=0 BH_DIR=<workdir> ./EmuHawk.exe --config=<workdir>/config.ini --lua=<script> <rom>
