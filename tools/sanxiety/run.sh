#!/bin/sh
# usage: run.sh <rom> <workdir> [states|rules|stages|fight ...] (all): every check of the hack, at most 9 emulators at once.
# states: makes the L states in ST from title.State/s1.State (start.lua BOOT=1 makes those two). ST = <workdir>/st by default.
D=$(cd "$(dirname "$0")" && pwd -W 2>/dev/null || pwd); export SX="$D" TIMEOUT=${TIMEOUT:-280}
R="$1"; W="$2"; shift 2; L="$D/../common/bizhawk/lua.sh"; export ST="${ST:-$W/st}"; mkdir -p "$W" "$ST"
lua() { bash "$L" "$D/$1.lua" "$R" "$W/$2" >/dev/null; }
for what in ${@:-states rules stages fight}; do
  rm -f "$W"/${what}_*/out.txt
  case $what in
    states) [ -f "$ST/s1.State" ] || BOOT=1 lua start states_0
      i=0; for g in "0 2 4" "6 8 a" "c e 10" "12 14 16" "18 1a 1c" "1e 20 22"; do i=$((i+1)); (LV="$g" lua start states_$i) & done; wait; continue ;;
    rules) for s in "" 1; do export SWAP=$s; [ -n "$s" ] || unset SWAP
        for g in "std own title" "pit door rescue out" "room roomout scroll"; do for p in $g; do (PART=$p lua rules rules_$p$s) & done; [ "$g" = "std own title" ] || wait; done; done; unset SWAP ;;
    stages) (PART=menu lua stages stages_menu) &
      i=0; for g in "0 1 2 3 4" "5 6 7 8 9" "10 11 12 13" "14 15 16 17"; do i=$((i+1)); (PART="$g" TWO=1 lua stages stages_two$i) & (PART="$g" lua stages stages_one$i) & done; wait ;;
    fight) i=0; for g in "0 2 4 6" "8 a c e" "10 12 14 16" "18 1a 1c" "1e 20 22"; do i=$((i+1)); (LV="$g" lua aitest fight_$i) & done; wait ;;
  esac
  cat "$W"/${what}_*/out.txt
done
