#!/bin/sh
# Like tools/common/bizhawk/run.sh, plus an access tracer (see trace.lua).
# usage: trace.sh <rom> <cmds.txt> <workdir> "<spec e.g. r:0221,w:02A6-02A7,x:C228>"
abs() { case "$1" in /*|?:*) echo "$1";; *) echo "$(pwd -W 2>/dev/null || pwd)/$1";; esac; }
ROM=$(abs "$1"); CMDS=$(abs "$2"); W=$(abs "$3")
[ -f "$ROM" ] || { echo "trace.sh: no ROM $ROM" >&2; exit 1; }
[ -f "$CMDS" ] || { echo "trace.sh: no command file $CMDS" >&2; exit 1; }
H=$(cd "$(dirname "$0")" && pwd -W 2>/dev/null || pwd)
C=$(cd "$H/../common/bizhawk" && pwd -W 2>/dev/null || pwd)
mkdir -p "$W/shots"
if [ ! -f "$W/config.ini" ]; then
  sed -e 's/"NTSC_TopLine": 8,/"NTSC_TopLine": 0,/' \
      -e 's/"NTSC_BottomLine": 231,/"NTSC_BottomLine": 239,/' \
      /c/Games/_MISC/BizHawk/config.ini > "$W/config.ini"
fi
cd /c/Games/_MISC/BizHawk
BH_DOM=${BH_DOM:-RAM} BH_DIR="$W" BH_CMDS="$CMDS" BH_TRACE="$4" BH_NOCHAIN="${BH_NOCHAIN:-0}" BH_REGS="${BH_REGS:-0}" BH_RUNLUA="$C/run.lua" \
  ./EmuHawk.exe --config="$W/config.ini" --lua="$H/trace.lua" "$ROM" >/dev/null 2>&1
cat "$W/run.log"
