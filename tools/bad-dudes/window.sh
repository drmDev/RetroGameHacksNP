#!/bin/sh
# Read-before-write profile of a code window (see window.lua).
# usage: window.sh <rom> <cmds.txt> <workdir> <start,end>
abs() { case "$1" in /*|?:*) echo "$1";; *) echo "$(pwd -W 2>/dev/null || pwd)/$1";; esac; }
ROM=$(abs "$1"); CMDS=$(abs "$2"); W=$(abs "$3")
H=$(cd "$(dirname "$0")" && pwd -W 2>/dev/null || pwd)
C=$(cd "$H/../common/bizhawk" && pwd -W 2>/dev/null || pwd)
mkdir -p "$W/shots"
BH_DOM=${BH_DOM:-RAM} BH_CMDS="$CMDS" BH_WIN="$4" BH_RUNLUA="$C/run.lua" \
  sh "$C/lua.sh" "$H/window.lua" "$ROM" "$W"
cat "$W/window.log"
