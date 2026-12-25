#!/bin/sh
# Headless test of the Wingman CPU partner: jeep 1 is a scripted driver (Up + fire, sidestep
# when blocked), jeep 2 the AI. Logs jeep 2's deaths and warps, lag, AI cycles, scores.
# usage: ait.sh <rom> <workdir> <state> <frames> <inv 0/1> [shot every n frames]
#   state: a savestate at the start of a stage in a 2 PLAYERS game (copied into workdir).
#   The AI cycle count hooks the JSR AI_THINK in PADHOOK (JK_CALL, default $FE42).
H=$(cd "$(dirname "$0")" && pwd -W 2>/dev/null || pwd)
case "$1" in /*|?:*) R="$1";; *) R="$(pwd -W 2>/dev/null || pwd)/$1";; esac
mkdir -p "$2/shots"; rm -f "$2"/shots/a*.png; cp "$3" "$2/" || exit 1
W=$(cd "$2" && pwd -W 2>/dev/null || pwd)
JK_DIR="$W" JK_STATE="$(basename "$3")" JK_N="$4" JK_INV="$5" JK_SHOT="${6:-150}" JK_RING="$JK_RING" \
  TIMEOUT=600 sh "$H/../../common/bizhawk/lua.sh" "$H/aitest.lua" "$R" "$W"
cat "$W/ai.log"
