-- Replays a playtest.lua recording headless (run by `playtest.py goto`). Env:
--   PT_DIR  session folder;  SEG  segment number
--   TO      frames into the segment to stop at, or "mark:N" (the frame mark N was pressed), or "end"
--   OUT     name for the result: OUT.State and OUT.png in PT_DIR/replay/ (default "at")
--   SHOTS   optional: also a screenshot every SHOTS frames on the way (OUT_NNNNNN.png)
--   LOGRAM  optional: "5A,62,3A8" main-memory bytes (hex) written every LOGN frames (default 1)
--           to replay/OUT.log, one line per frame: +n then the values in hex
-- Checks the main-memory hashes recorded every 600 frames; result in PT_DIR/replay/replay.log.
local DIR = os.getenv("PT_DIR"):gsub("\\", "/")
local SEG = tonumber(os.getenv("SEG") or "1")
local TO = os.getenv("TO") or "end"
local OUT = os.getenv("OUT") or "at"
local SHOTS = tonumber(os.getenv("SHOTS") or "0")
local RD = DIR .. "/replay/"
local LOGA = {}
for a in (os.getenv("LOGRAM") or ""):gmatch("%x+") do LOGA[#LOGA + 1] = tonumber(a, 16) end
local LOGN = tonumber(os.getenv("LOGN") or "1")
local rlog = #LOGA > 0 and io.open(RD .. OUT .. ".log", "w") or nil
local log = io.open(RD .. "replay.log", "a")
local function done(msg) log:write(msg, "\n") log:close() if rlog then rlog:close() end client.exit() end
local function readall(p) local f = io.open(p, "r") if not f then return nil end local s = f:read("*a") f:close() return s end
local info = readall(DIR .. "/info.txt") or ""
local BTN = {}
for b in (info:match("buttons ([^\n]*)") or ""):gmatch("[^,]+") do BTN[#BTN + 1] = b end
local hash = info:match("hash (%S+)")
if hash and hash ~= gameinfo.getromhash() then done("ROM hash " .. gameinfo.getromhash() .. " is not the recorded " .. hash) end
local MAIN = mainmemory.getname()
local MAINSZ = mainmemory.getcurrentmemorydomainsize()
client.speedmode(6400)
local name = string.format("%s/seg_%04d", DIR, SEG)
savestate.load(name .. ".State")
local stop, mark = nil, TO:match("^mark:(%d+)$")
if TO ~= "end" and not mark then stop = tonumber(TO) end
local n, bad, firstbad = 0, 0, nil
local function finish(why)
  savestate.save(RD .. OUT .. ".State")
  client.screenshot(RD .. OUT .. ".png")
  done(string.format("seg %d %s: stopped at +%d (frame %d), hash mismatches %d%s", SEG, why, n,
    emu.framecount(), bad, firstbad and (" first at +" .. firstbad) or " (in sync)"))
end
for l in io.lines(name .. ".txt") do
  if l:sub(1, 1) == "H" then
    if memory.hash_region(0, MAINSZ, MAIN) ~= l:sub(3) then bad = bad + 1 firstbad = firstbad or n end
  elseif l:sub(1, 1) == "M" then
    if mark and l:sub(3) == mark then finish("mark " .. mark) end
  elseif l:sub(1, 1) ~= "#" then
    if stop and n >= stop then finish("TO " .. stop) end
    local v, t = tonumber(l, 16), {}
    for i, b in ipairs(BTN) do t[b] = (v >> (i - 1)) & 1 == 1 end
    joypad.set(t)
    emu.frameadvance()
    n = n + 1
    if rlog and n % LOGN == 0 then
      local t = {"+" .. n}
      for _, a in ipairs(LOGA) do t[#t + 1] = string.format("%02X", mainmemory.read_u8(a)) end
      rlog:write(table.concat(t, " "), "\n")
    end
    if SHOTS > 0 and n % SHOTS == 0 then client.screenshot(string.format("%s%s_%06d.png", RD, OUT, n)) end
  end
end
finish("end of segment")
