-- Play-test recorder (BizHawk 2.9.1, any system). Normally started by `python tools/common/playtest.py
-- start <game>`, which opens BizHawk with it. It can also be loaded by hand (Tools > Lua Console >
-- Script > Open Script): it then records into the session named in release/playtest/current.txt
-- (written by `playtest.py start`/`new`), else into release/playtest/manual/.
-- Costs little at full speed. Session folder:
--   info.txt          ROM name and hash, system, input names, watch list
--   seg_NNNN.State    savestate at the start of each segment (start, after a loadstate/rewind,
--   seg_NNNN.txt      every 3600 frames) + the pad input of each frame (hex bitmask over the
--                     names in info.txt), "H <hash>" of main memory every 600 frames, "M n" marks
--   shots/NN.png      ring of the last 10 s (3 a second); latest.txt = newest number, frame
--   timeline/sSSSS_FFFFFF.png one screenshot every 5 s, kept (segment and frame in the name)
--   watch.log         every second: frame, segment and the RAM bytes listed in watch.txt
--   mark_N.png/.State keyboard M: "look here", also logged in watch.log and seg_NNNN.txt
-- watch.txt (copied from tools/<game>/watch.txt): lines "name hexaddr [domain]", # comments.
local function here()
  local s = debug.getinfo(1, "S").source:gsub("^@", ""):gsub("\\", "/")
  return s:match("^(.*)/[^/]*$") or "."
end
local REPO = here() .. "/../../.."
local function readall(p) local f = io.open(p, "r") if not f then return nil end local s = f:read("*a") f:close() return s end
local DIR = os.getenv("PT_DIR")
if not DIR then
  DIR = (readall(REPO .. "/release/playtest/current.txt") or ""):gsub("%s+$", "")
  if DIR == "" then DIR = REPO .. "/release/playtest/manual" end
end
DIR = DIR:gsub("\\", "/")
for _, d in ipairs({"", "/shots", "/timeline"}) do
  luanet.load_assembly("mscorlib"); luanet.import_type("System.IO.Directory").CreateDirectory(DIR .. d)  -- (os.execute flashes a window)
end

local MAIN = mainmemory.getname()
local MAINSZ = mainmemory.getcurrentmemorydomainsize()
-- buttons: every boolean input of the current controllers, in a fixed order
local BTN = {}
for k, v in pairs(joypad.get()) do if type(v) == "boolean" then BTN[#BTN + 1] = k end end
table.sort(BTN)
local WATCH = {}
for l in ((readall(DIR .. "/watch.txt") or "") .. "\n"):gmatch("([^\n]*)\n") do
  local n, a, d = l:gsub("#.*", ""):match("^%s*(%S+)%s+(%x+)%s*(.-)%s*$")
  if n then WATCH[#WATCH + 1] = {n, tonumber(a, 16), d ~= "" and d or MAIN} end
end
local info = io.open(DIR .. "/info.txt", "w")
info:write("rom ", gameinfo.getromname(), "\nhash ", gameinfo.getromhash(), "\nsystem ", emu.getsystemid(),
  "\nmain ", MAIN, " ", MAINSZ, "\nbuttons ", table.concat(BTN, ","), "\n")
info:close()

local seg, out, segframes, nmark = 0, nil, 0, 0
local polled = 0
local function pads()
  local j, v = joypad.get(), 0
  for i, b in ipairs(BTN) do if j[b] then v = v | (1 << (i - 1)) end end
  return v
end
local wlog = io.open(DIR .. "/watch.log", "a")
local function wline(tag)
  local t = {string.format("%s f=%d seg=%d", tag, emu.framecount(), seg)}
  for _, w in ipairs(WATCH) do t[#t + 1] = string.format("%s=%02X", w[1], memory.read_u8(w[2], w[3])) end
  wlog:write(table.concat(t, " "), "\n") wlog:flush()
end
-- continue numbering if the session folder already has segments
while io.open(string.format("%s/seg_%04d.State", DIR, seg + 1), "r") do seg = seg + 1 end
while io.open(string.format("%s/mark_%d.png", DIR, nmark + 1), "r") do nmark = nmark + 1 end
local function new_segment()
  if out then out:close() end
  -- a segment with no frames yet (rewinding, loadstates in a row) is reused, not kept empty
  if not (out and segframes == 0) then seg = seg + 1 end
  segframes = 0
  local name = string.format("%s/seg_%04d", DIR, seg)
  savestate.save(name .. ".State")
  out = io.open(name .. ".txt", "w")
  out:write("# frame ", emu.framecount(), "\n")
  wline("seg")
end
event.oninputpoll(function() polled = pads() end)
local loading = false
event.onloadstate(function() loading = true end)
event.onexit(function() if out then out:close() end wlog:close() end)

new_segment()
console.log("playtest.lua: recording to " .. DIR .. " (keyboard M = mark)")
-- PT_NOTE: a warning from playtest.py start, shown for the first 10 seconds
local NOTE, note_frames = os.getenv("PT_NOTE"), 0
if NOTE and NOTE ~= "" then console.log(NOTE) else NOTE = nil end
-- PT_EXTRA: a script that returns {before=function, after=function}, called around every frame.
-- What it sets with joypad.set is recorded like real input; it may also load savestates in after().
local EXTRA = os.getenv("PT_EXTRA")
EXTRA = EXTRA and EXTRA ~= "" and dofile(EXTRA) or {}
local nshot, prevM = 0, false
while true do
  if NOTE and note_frames < 600 then
    if note_frames % 120 == 0 then gui.addmessage(NOTE) end
    note_frames = note_frames + 1
  end
  if EXTRA.before then EXTRA.before() end
  polled = pads()
  local before = emu.framecount()
  emu.frameadvance()
  if EXTRA.after then EXTRA.after() end
  local f = emu.framecount()
  -- rewind (and anything else that jumps the frame counter) fires no loadstate event
  if f ~= before + 1 then loading = true end
  if loading then
    loading = false
    new_segment()
  else
    out:write(string.format("%X\n", polled))
    segframes = segframes + 1
    if segframes % 600 == 0 then out:write("H ", memory.hash_region(0, MAINSZ, MAIN), "\n") end
    if segframes >= 3600 then new_segment() end
  end
  if f % 20 == 0 then
    nshot = nshot % 30 + 1
    client.screenshot(string.format("%s/shots/%02d.png", DIR, nshot))
    local h = io.open(DIR .. "/latest.txt", "w") h:write(string.format("%02d %d\n", nshot, f)) h:close()
  end
  if f % 300 == 0 then client.screenshot(string.format("%s/timeline/s%04d_%06d.png", DIR, seg, f)) end
  if f % 60 == 0 then wline("tick") end
  local m = input.get()["M"] == true
  if m and not prevM then
    nmark = nmark + 1
    client.screenshot(string.format("%s/mark_%d.png", DIR, nmark))
    savestate.save(string.format("%s/mark_%d.State", DIR, nmark))
    out:write("M ", nmark, "\n")
    wline("MARK" .. nmark)
    gui.addmessage("mark " .. nmark)
  end
  prevM = m
end
