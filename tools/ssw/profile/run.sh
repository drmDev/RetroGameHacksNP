#!/bin/sh
# usage: run.sh <rom> <workdir> [demo numbers...]   (default: all 11 attract demos)
# Profiles each demo with prof.lua (workdir needs config.ini from tools/common/bizhawk/run.sh
# and title.State from title.txt), then prints agg.py's summary.
# BizHawk runs on a hidden desktop (tools/common/hidden.py) so it never takes the focus
HID="$(cd "$(dirname "$0")" && git rev-parse --show-toplevel)/tools/common/hidden.py"
case "$1" in /*|?:*) ;; *) set -- "$(pwd -W 2>/dev/null || pwd)/$1" "${@:2}";; esac
case "$2" in /*|?:*) ;; *) set -- "$1" "$(pwd -W 2>/dev/null || pwd)/$2" "${@:3}";; esac
ROM="$1"; W="$2"; shift 2
[ -f "$ROM" ] || { echo "$0: missing ROM $ROM" >&2; exit 1; }
[ $# -eq 0 ] && set -- 1 2 3 4 5 6 7 8 9 10 11
H=$(cd "$(dirname "$0")" && pwd -W 2>/dev/null || pwd)
sed -i 's/"SoundEnabled": true/"SoundEnabled": false/' "$W/config.ini"   # never play sound
sed -i 's/"DispMethod": [0-9]*/"DispMethod": 1/' "$W/config.ini"   # GDI+: draws on the hidden desktop
for d in "$@"; do
  (cd /c/Games/_MISC/BizHawk && DEMO=$d BH_DIR="$W" python "$HID" --timeout 900 C:/Games/_MISC/BizHawk/EmuHawk.exe --config="$W/config.ini" --lua="$H/prof.lua" "$ROM" >/dev/null 2>&1)
  [ -f "$W/prof_err.txt" ] && { cat "$W/prof_err.txt"; exit 1; }
done
cd "$W" && python "$H/agg.py" $(for d in "$@"; do printf 'demo%s ' "$d"; done)
