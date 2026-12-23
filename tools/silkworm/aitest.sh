#!/bin/sh
# usage: aitest.sh <rom> <workdir> : aitest.lua on all 9 stages with the computer in each vehicle, 9 lanes at once (about a minute)
H="$(cd "$(dirname "$0")" && pwd)"
i=0
for r in ${LANES:-1:0,4:1 1:1,5:0 2:0,4:0 2:1,6:0 3:0,5:1 3:1,6:1 7:0,8:1 8:0,7:1 9:0,9:1}; do
  i=$((i+1)); mkdir -p "$2/$i/shots"
  RUNS="$(echo $r | tr , ' ')" TIMEOUT=${TIMEOUT:-110} sh "$H/../common/bizhawk/lua.sh" "$H/aitest.lua" "$1" "$2/$i" &
done
wait
cat "$2"/[1-9]/ai.txt | sort -s -k1,4
