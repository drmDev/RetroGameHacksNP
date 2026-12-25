#!/bin/sh
# Headless BizHawk run driven by a command file (see run.lua for the commands).
# usage: run.sh <rom> <cmds.txt> <workdir>
#   workdir receives run.log, shots/, savestates, and a private config.ini that
#   selects the bsnes core (Snes9x in BizHawk 2.9 exposes no WRAM domain).
# NES: BH_DOM=RAM. Zapper games: in the workdir's config.ini set "NesRightPort": "Zapper" (then zap / aim).
# Menus ignore input for a while after a transition: wait about 120 frames before the next press.
# BizHawk reloads cartridge RAM from <system>/SaveRAM/<rom name>.SaveRAM, so such games don't start clean.
# Start as many as you like: hidden.py runs 10 at once, the others wait.
# BizHawk runs from its own folder, so the ROM, command file and workdir are made absolute here.
# BizHawk runs on a hidden desktop (tools/common/hidden.py) so it never takes the focus
HID="$(cd "$(dirname "$0")" && git rev-parse --show-toplevel)/tools/common/hidden.py"
case "$1" in /*|?:*) ;; *) set -- "$(pwd -W 2>/dev/null || pwd)/$1" "$2" "$3";; esac
case "$2" in /*|?:*) ;; *) set -- "$1" "$(pwd -W 2>/dev/null || pwd)/$2" "$3";; esac
case "$3" in /*|?:*) ;; *) set -- "$1" "$2" "$(pwd -W 2>/dev/null || pwd)/$3";; esac
[ -f "$1" ] || { echo "run.sh: no ROM $1" >&2; exit 1; }
[ -f "$2" ] || { echo "run.sh: no command file $2" >&2; exit 1; }
W="$3"; H=$(cd "$(dirname "$0")" && pwd -W 2>/dev/null || pwd)
mkdir -p "$W/shots"
if [ ! -f "$W/config.ini" ]; then
  # NES: NesHawk clips to scanlines 8-231 (224 lines); 0-239 gives the full 256x240 frame.
  sed -e 's/"SNES": "Snes9x"/"SNES": "BSNESv115+"/' \
      -e 's/"NTSC_TopLine": 8,/"NTSC_TopLine": 0,/' \
      -e 's/"NTSC_BottomLine": 231,/"NTSC_BottomLine": 239,/' \
      /c/Games/_MISC/BizHawk/config.ini > "$W/config.ini"
fi
# Sound off in the private copy (runs go at top speed); the user's own config keeps its sound.
sed -i 's/"SoundEnabled": true/"SoundEnabled": false/' "$W/config.ini"
sed -i 's/"DispMethod": [0-9]*/"DispMethod": 1/' "$W/config.ini"   # GDI+: draws on the hidden desktop
cd /c/Games/_MISC/BizHawk
BH_DIR="$W" BH_CMDS="$2" python "$HID" C:/Games/_MISC/BizHawk/EmuHawk.exe --config="$W/config.ini" --lua="$H/run.lua" "$1" >/dev/null 2>&1
cat "$W/run.log"
