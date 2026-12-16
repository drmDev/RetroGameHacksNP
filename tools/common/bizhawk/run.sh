#!/bin/sh
# Headless BizHawk run driven by a command file (see run.lua for the commands).
# usage: run.sh <rom> <cmds.txt> <workdir>
#   workdir receives run.log, shots/, savestates, and a private config.ini that
#   selects the bsnes core (Snes9x in BizHawk 2.9 exposes no WRAM domain).
W="$3"; H=$(cd "$(dirname "$0")" && pwd -W 2>/dev/null || pwd)
mkdir -p "$W/shots"
if [ ! -f "$W/config.ini" ]; then
  sed 's/"SNES": "Snes9x"/"SNES": "BSNESv115+"/' /c/Games/_MISC/BizHawk/config.ini > "$W/config.ini"
fi
cd /c/Games/_MISC/BizHawk
BH_DIR="$W" BH_CMDS="$2" ./EmuHawk.exe --config="$W/config.ini" --lua="$H/run.lua" "$1" >/dev/null 2>&1
cat "$W/run.log"
