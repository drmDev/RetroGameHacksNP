#!/bin/sh
# usage: equiv_run.sh <rom> <workdir> <tag> <layout> [demo numbers]: equiv.lua dumps from power-on
# for attract demos in parallel (default 1-11) -> <workdir>/equiv_<tag>_demo<n>.bin
# BizHawk runs on a hidden desktop (tools/common/hidden.py) so it never takes the focus
HID="$(cd "$(dirname "$0")" && git rev-parse --show-toplevel)/tools/common/hidden.py"
abs() { case "$1" in /*|?:*) echo "$1";; *) echo "$(pwd -W 2>/dev/null || pwd)/$1";; esac; }
H=$(cd "$(dirname "$0")" && pwd -W 2>/dev/null || pwd)
ROM=$(abs "$1"); W=$(abs "$2"); T=$3; LAY=$4; shift 4
[ -f "$ROM" ] || { echo "$0: missing ROM $ROM" >&2; exit 1; }
[ $# -eq 0 ] && set -- 1 2 3 4 5 6 7 8 9 10 11
sed -i 's/"SoundEnabled": true/"SoundEnabled": false/' "$W/config.ini"   # never play sound
sed -i 's/"DispMethod": [0-9]*/"DispMethod": 1/' "$W/config.ini"   # GDI+: draws on the hidden desktop
for d in "$@"; do
  (cd /c/Games/_MISC/BizHawk && EVERY=${EVERY:-30} NEUTRAL=${NEUTRAL:-0} DEMO=$d BOOT=1 TAG=$T LAYOUT=$LAY BH_DIR="$W" python "$HID" --timeout 3600 C:/Games/_MISC/BizHawk/EmuHawk.exe --config="$W/config.ini" --lua="$H/equiv.lua" "$ROM" >/dev/null 2>&1) &
done
wait
