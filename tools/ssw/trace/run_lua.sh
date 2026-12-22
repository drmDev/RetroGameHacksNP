#!/bin/sh
# usage: run_lua.sh <script.lua> <rom> <workdir> [demo numbers]  - runs a driver.lua-based script
# headless on attract demos in parallel (default 1-11), from power-on (BOOT=1) unless BOOT=0.
# Extra env (TAG, PHASE, ...) passes through. workdir needs config.ini (see tools/ssw/profile).
# BizHawk runs on a hidden desktop (tools/common/hidden.py) so it never takes the focus
HID="$(cd "$(dirname "$0")" && git rev-parse --show-toplevel)/tools/common/hidden.py"
abs() { case "$1" in /*|?:*) echo "$1";; *) echo "$(pwd -W 2>/dev/null || pwd)/$1";; esac; }
L=$(abs "$1"); ROM=$(abs "$2"); W=$(abs "$3"); shift 3
for f in "$L" "$ROM" "$W/config.ini"; do [ -f "$f" ] || { echo "run_lua.sh: missing $f" >&2; exit 1; }; done
[ $# -eq 0 ] && set -- 1 2 3 4 5 6 7 8 9 10 11
sed -i 's/"SoundEnabled": true/"SoundEnabled": false/' "$W/config.ini"   # never play sound
sed -i 's/"DispMethod": [0-9]*/"DispMethod": 1/' "$W/config.ini"   # GDI+: draws on the hidden desktop
for d in "$@"; do
  (cd /c/Games/_MISC/BizHawk && DEMO=$d BOOT=${BOOT:-1} BH_DIR="$W" python "$HID" --timeout 3600 C:/Games/_MISC/BizHawk/EmuHawk.exe --config="$W/config.ini" --lua="$L" "$ROM" >/dev/null 2>&1) &
done
wait
