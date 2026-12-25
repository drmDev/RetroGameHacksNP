#!/bin/sh
# usage: run.sh <rom> <workdir> [secs] : rules.lua and aitest.lua (player 1 walking, then idle) on all stages, side by side.
# ST = folder with title.State and L<stage>.State (start.lua makes the L states).
D=$(cd "$(dirname "$0")" && pwd -W 2>/dev/null || pwd); export SX="$D" TIMEOUT=150
L="$D/../common/bizhawk/lua.sh"; mkdir -p "$2"; rm -f "$2"/*/out.txt
for p in title play; do (PART=$p bash "$L" "$D/rules.lua" "$1" "$2/r_$p") & done
i=0; for g in "0 2 4 6" "8 a c e" "10 12 14 16" "18 1a 1c 1e"; do i=$((i+1)); (P1=${P1:-walk} LV="$g" SECS=${3:-30} bash "$L" "$D/aitest.lua" "$1" "$2/w$i") & done
wait; cat "$2"/w?/out.txt "$2"/r_*/out.txt
