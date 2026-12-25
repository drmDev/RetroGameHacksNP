#!/bin/bash
# Super Star Wars SA-1 build on several emulators: every title stage-select start (SEL 0-14,
# 9000 frames of scripted play) and the attract mode (15000 frames, no input), headless.
#   usage: tools/ssw/compat/run.sh <rom> <workdir> [emulator...]
# Emulators (default all): bsnes115 subbsnes115 bsnes087 faust (BizHawk cores), lr-snes9x
# (RetroArch's snes9x core, windowless), snes9x (BizHawk's Snes9x: no cart RAM domain, so it
# replays lr-snes9x's pads and logs no RAM; run after lr-snes9x), mesen (MesenCE --testRunner,
# SNES RAM at power-on random, its default) and mesen-zero (the same with RAM zeroed, so it can
# be compared frame by frame with the BizHawk cores).
# Output: <workdir>/<emulator>/<tag>.log/.pads and <tag>/NNNNN.png (tags s00-s14, attract);
# then sheets.py <workdir> makes the contact sheets and the summary.
# Env: JOBS (parallel runs, default 10), TAGS (e.g. "s03 attract"), MESEN (Mesen.exe to copy,
# default C:/Games/_MISC/_temp/Mesen.exe), MESEN_SETTINGS (settings.json to copy and edit).
set -e
R=$(cd "$(dirname "$0")/../../.." && pwd -W)
C="$R/tools/ssw/compat"
HID="$R/tools/common/hidden.py"
BH=C:/Games/_MISC/BizHawk

if [ "$1" = "--job" ]; then
  # one run: --job <emulator> <tag> <workdir> <rom>
  E=$2; T=$3; W=$4/$2; ROM=$5
  if [ "$T" = attract ]; then SEL=-1; else SEL=$((10#${T#s})); fi
  rm -rf "$W/$T"; R1="$W/compat_$T.sfc"; cp "$ROM" "$R1"
  case $E in
    lr-snes9x) python "$C/lrrun.py" s9x "$R1" "$W" "$T" "$SEL" ;;
    mesen|mesen-zero)
      # the test runner stops after 100 s: mesen.lua runs in parts, exit 2 = part done, go on
      rm -f "$W/mesen/Saves/compat_$T".* "$W/$T.part"; mkdir -p "$W/$T"
      while :; do
        rc=0
        (cd "$W/mesen" && BH_DIR="$W" TAG=$T SEL=$SEL COMPAT_DIR="$C" python "$HID" --timeout 300 \
          "$W/mesen/Mesen.exe" --testRunner "$R1" "$C/mesen.lua" >/dev/null 2>&1) || rc=$?
        [ $rc = 2 ] && continue
        [ $rc = 0 ] || echo "$E $T: exit $rc" >> "$W/errors.txt"
        break
      done
      rm -f "$W/mesen/Saves/compat_$T".* "$W/$T.part" ;;
    *)
      case $E in bsnes115|subbsnes115) DOM="SA1 BWRAM";; bsnes087|faust) DOM=CARTRAM;; snes9x) DOM="";; esac
      INP=""; [ $E = snes9x ] && INP="$(dirname "$W")/lr-snes9x/$T.pads"
      rm -f "$BH/SNES/SaveRAM/compat_$T".*
      (cd $BH && BH_DIR="$W" TAG=$T SEL=$SEL DOM="$DOM" INPUTS="$INP" python "$HID" --timeout 2400 \
        $BH/EmuHawk.exe --config="$W/config.ini" --lua="$C/bh.lua" "$R1" >/dev/null 2>&1) || echo "$E $T: exit $?" >> "$W/errors.txt"
      rm -f "$BH/SNES/SaveRAM/compat_$T".* ;;
  esac
  rm -f "$R1"
  echo "$E $T done"
  exit 0
fi

ROM=$(cd "$(dirname "$1")" && pwd -W)/$(basename "$1"); W=$2; shift 2
[ -f "$ROM" ] || { echo "run.sh: missing $ROM" >&2; exit 1; }
mkdir -p "$W"; W=$(cd "$W" && pwd -W)
EMUS=${*:-"bsnes115 subbsnes115 bsnes087 faust lr-snes9x snes9x mesen mesen-zero"}
TAGS=${TAGS:-"attract s00 s01 s02 s03 s04 s05 s06 s07 s08 s09 s10 s11 s12 s13 s14"}
for E in $EMUS; do
  mkdir -p "$W/$E"; rm -f "$W/$E/errors.txt"
  case $E in
    bsnes115) CORE="BSNESv115+";; subbsnes115) CORE="SubBSNESv115+";; bsnes087) CORE="BSNES";;
    faust) CORE="Faust";; snes9x) CORE="Snes9x";; *) CORE="";;
  esac
  if [ -n "$CORE" ]; then
    # private BizHawk config: chosen SNES core, sound off, GDI+ (draws on the hidden desktop)
    sed -e "s/\"SNES\": \"[^\"]*\"/\"SNES\": \"$CORE\"/" -e 's/"SoundEnabled": true/"SoundEnabled": false/' \
        -e 's/"DispMethod": [0-9]*/"DispMethod": 1/' $BH/config.ini > "$W/$E/config.ini"
  fi
  if [ "${E%-zero}" = mesen ] && [ ! -f "$W/$E/mesen/Mesen.exe" ]; then
    # portable Mesen copy (settings.json beside the exe): Lua file access on, audio off
    MS=${MESEN_SETTINGS:-$USERPROFILE/OneDrive/Documents/MesenCE/settings.json}
    [ -f "$MS" ] || MS=$USERPROFILE/Documents/MesenCE/settings.json
    [ -f "$MS" ] || { echo "run.sh: no MesenCE settings.json (run Mesen once, or set MESEN_SETTINGS)" >&2; exit 1; }
    mkdir -p "$W/$E/mesen"; cp "${MESEN:-C:/Games/_MISC/_temp/Mesen.exe}" "$W/$E/mesen/"
    python - "$MS" "$W/$E/mesen/settings.json" $E <<'PY'
import json, sys
d = json.load(open(sys.argv[1], encoding='utf-8-sig'))
d['Audio']['EnableAudio'] = False
d['Audio']['MasterVolume'] = 0
d['Debug']['ScriptWindow']['AllowIoOsAccess'] = True
if sys.argv[3] == 'mesen-zero':
    d['Snes']['RamPowerOnState'] = 'AllZeros'
json.dump(d, open(sys.argv[2], 'w'), indent=2)
PY
    # first launch unpacks Mesen's DLLs beside the exe: do it once here, parallel first runs fail
    echo 'emu.addEventCallback(function() emu.stop(0) end, emu.eventType.endFrame)' > "$W/$E/warmup.lua"
    (cd "$W/$E/mesen" && python "$HID" --timeout 120 "$W/$E/mesen/Mesen.exe" --testRunner "$ROM" "$W/$E/warmup.lua" >/dev/null 2>&1) || true
    rm -f "$W/$E/warmup.lua" "$W/$E/mesen/Saves/"*
  fi
done
# snes9x replays lr-snes9x's pads: run it in a second wave
first=""; second=""
for E in $EMUS; do if [ $E = snes9x ]; then second="snes9x"; else first="$first $E"; fi; done
for wave in "$first" "$second"; do
  [ -z "${wave// }" ] && continue
  for E in $wave; do for T in $TAGS; do echo "$E $T"; done; done |
    xargs -P "${JOBS:-10}" -L 1 sh -c 'bash "$0" --job "$1" "$2" "'"$W"'" "'"$ROM"'"' "$C/run.sh"
done
cat "$W"/*/errors.txt 2>/dev/null || true
