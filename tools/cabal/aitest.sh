#!/bin/sh
# usage: aitest.sh <rom> <workdir> : aitest.lua on 20 stages, 5 lanes at once (env: PLAY, JOIN,
# AREAS="1 3" = only those areas of each level, to keep a run short)
H="$(cd "$(dirname "$0")" && pwd)"
for i in 1 2 3 4 5; do
  mkdir -p "$2/$i/shots"
  L=""; for a in ${AREAS:-1 2 3 4}; do L="$L $i-$a"; done
  STAGES="$L" TIMEOUT=${TIMEOUT:-170} sh "$H/../common/bizhawk/lua.sh" "$H/aitest.lua" "$1" "$2/$i" &
done
wait
cat "$2"/[1-5]/ai.txt
