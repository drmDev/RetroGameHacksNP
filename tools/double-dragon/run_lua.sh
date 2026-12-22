#!/bin/sh
# run_lua.sh <workdir> <rom> <script.lua>: runs a Lua script headless in BizHawk with sound off,
# on the hidden desktop (tools/common/bizhawk/lua.sh). The work dir holds the savestates the script
# loads (m0.State ...) and gets its out.log. Env vars are passed through to the script (STATES,
# FRAMES, OUTLOG, SEQ, ...); T = timeout in seconds (default 600).
[ -f "$2" ] && [ -f "$3" ] || { echo "usage: run_lua.sh <workdir> <rom> <script.lua>"; exit 1; }
W=$(cygpath -m "$(cd "$1" && pwd)")
TIMEOUT="${T:-600}" sh "$(dirname "$0")/../common/bizhawk/lua.sh" "$3" "$2" "$W"
cat "$W/${OUTLOG:-out.log}"
