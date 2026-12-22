#!/bin/sh
# usage: lua.sh <script.lua> <rom> <workdir>  - runs one Lua script headless (sound off, on the
# hidden desktop of tools/common/hidden.py, so no window takes the focus). The script gets
# BH_DIR=<workdir> plus the caller's environment; it should end with client.exit().
# workdir gets a private config.ini (bsnes core) like run.sh's. TIMEOUT (seconds, default 900).
HID="$(cd "$(dirname "$0")" && git rev-parse --show-toplevel)/tools/common/hidden.py"
abs() { case "$1" in /*|?:*) echo "$1";; *) echo "$(pwd -W 2>/dev/null || pwd)/$1";; esac; }
L=$(abs "$1"); ROM=$(abs "$2"); W=$(abs "$3")
for f in "$L" "$ROM"; do [ -f "$f" ] || { echo "lua.sh: missing $f" >&2; exit 1; }; done
mkdir -p "$W"
[ -f "$W/config.ini" ] || sed -e 's/"SNES": "Snes9x"/"SNES": "BSNESv115+"/' /c/Games/_MISC/BizHawk/config.ini > "$W/config.ini"
sed -i 's/"SoundEnabled": true/"SoundEnabled": false/' "$W/config.ini"   # never play sound
sed -i 's/"DispMethod": [0-9]*/"DispMethod": 1/' "$W/config.ini"         # GDI+: draws on the hidden desktop
cd /c/Games/_MISC/BizHawk && BH_DIR="$W" python "$HID" --timeout "${TIMEOUT:-900}" C:/Games/_MISC/BizHawk/EmuHawk.exe --config="$W/config.ini" --lua="$L" "$ROM" >/dev/null 2>&1
