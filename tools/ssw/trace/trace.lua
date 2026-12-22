-- Super Star Wars (SNES) code/RAM tracer for the SA-1 port (BizHawk 2.9.1, BSNESv115+ core).
-- Records, for every executed instruction address:
--   X lines: the CPU context it ran in (P flags M/X, data bank DB, direct page D, E) + count
--   A lines: the WRAM / I/O it read or wrote: region, R/W, lowest and highest address, count
--            regions: WL = $0000-$1FFF via banks $00-$3F/$80-$BF, W7E / W7F = banks $7E/$7F
--            (address $00000-$1FFFF), PPU = $2100-$21FF, IO = $4000-$43FF
--   V lines: values written to the DMA address registers $43x2-$43x4 and $4300-$437F
--            (DMA sources/modes), up to 16 values per PC and register
-- Env: BH_DIR work dir. Modes:
--   DEMO=n      headless, plays attract demo n from title.State (as tools/ssw/profile/prof.lua)
--   REPLAY=dir  headless, replays a record.lua recording (BH_DIR/rec_<name>/): SEGS=a-b picks
--               segments (default all); checks the logged WRAM hashes and reports mismatches
--   AUTO=n      headless, from power-on: Start at the title, then for n frames skips scenes
--               (Start in modes 0/2/$0A/$0C) and plays blind (fire, jump, steer); for ROMs made
--               by stage_rom.py, whose title starts a chosen stage; HERO=0/1/2 picks Luke,
--               Han or Chewbacca on the hero select (stages 9-13)
--   neither     interactive: play in the EmuHawk window (slow: use record.lua for real play)
-- LIGHT=1: X lines only (no read/write callbacks, contexts counted for the first 16
--   executions of each PC): several times faster; enough for the static code map.
-- TAG: output name trace_<tag>.tsv (default demo<n>, the replay name + segments, or "play").
-- Merge and analyse with tools/ssw/trace/ramap.py.
local W = os.getenv("BH_DIR") or "."
local DEMO = tonumber(os.getenv("DEMO") or "0")
local REPLAY = os.getenv("REPLAY"); local SEGS = os.getenv("SEGS")
local LIGHT = os.getenv("LIGHT") == "1"
local AUTO = tonumber(os.getenv("AUTO") or "0")
local tag = os.getenv("TAG") or (DEMO > 0 and ("demo" .. DEMO)) or
  (REPLAY and (REPLAY .. (SEGS and ("_" .. SEGS) or ""))) or (AUTO > 0 and "auto") or "play"
local getreg = emu.getregister

local ctx = {}      -- pc -> {ctxkey -> count}
local acc = {}      -- pc -> {regkey -> {lo, hi, n}}
local vals = {}     -- pc -> {addr -> {value -> true}}
local lastpc = 0

-- Lua 5.4 integers: ctxkey = P(8 bits) | DB << 8 | D << 16 | E << 32
local seen = {}
event.onmemoryexecuteany(function(addr)
  lastpc = addr
  if LIGHT then
    local n = seen[addr] or 0
    if n >= 16 then return end
    seen[addr] = n + 1
  end
  local P = getreg("P"); local key = (P & 0x30) | (getreg("B") << 8) | (getreg("D") << 16) | (getreg("E") << 32)
  local t = ctx[addr]
  if not t then t = {}; ctx[addr] = t end
  t[key] = (t[key] or 0) + 1
end)

local function region(a)
  local bank = a >> 16; local off = a & 0xFFFF
  if bank == 0x7E or bank == 0x7F then return (bank == 0x7E) and "W7E" or "W7F", off end
  if bank < 0x40 or (bank >= 0x80 and bank < 0xC0) then
    if off < 0x2000 then return "WL", off end
    if off >= 0x2100 and off < 0x2200 then return "PPU", off end
    if off >= 0x4000 and off < 0x4400 then return "IO", off end
  end
  return nil
end
local function note(a, rw, v)
  local r, off = region(a)
  if not r then return end
  local t = acc[lastpc]
  if not t then t = {}; acc[lastpc] = t end
  local k = r .. rw
  local e = t[k]
  if not e then t[k] = {off, off, 1} else
    if off < e[1] then e[1] = off end
    if off > e[2] then e[2] = off end
    e[3] = e[3] + 1
  end
  if rw == "W" and r == "IO" and off >= 0x4300 and off < 0x4380 and v then
    local p = vals[lastpc]; if not p then p = {}; vals[lastpc] = p end
    local s = p[off]; if not s then s = {n = 0}; p[off] = s end
    if not s[v] and s.n < 16 then s[v] = true; s.n = s.n + 1 end
  end
end
if not LIGHT then
  event.onmemoryread(function(a, v) note(a, "R", v) end)
  event.onmemorywrite(function(a, v) note(a, "W", v) end)
end

local function save()
  local o = io.open(W .. "/trace_" .. tag .. ".tsv", "w")
  for pc, t in pairs(ctx) do
    for k, n in pairs(t) do o:write(string.format("X\t%06X\t%X\t%d\n", pc, k, n)) end
  end
  for pc, t in pairs(acc) do
    for k, e in pairs(t) do o:write(string.format("A\t%06X\t%s\t%05X\t%05X\t%d\n", pc, k, e[1], e[2], e[3])) end
  end
  for pc, p in pairs(vals) do
    for a, s in pairs(p) do
      local l = {}
      for v in pairs(s) do if v ~= "n" then l[#l + 1] = string.format("%02X", v) end end
      o:write(string.format("V\t%06X\t%04X\t%s\n", pc, a, table.concat(l, ",")))
    end
  end
  o:close()
end

if REPLAY then
  client.speedmode(6400)
  local dir = W .. "/rec_" .. REPLAY
  local lo, hi = 1, 9999
  if SEGS then lo, hi = SEGS:match("(%d+)-(%d+)"); lo, hi = tonumber(lo), tonumber(hi) end
  local log = io.open(W .. "/replay_" .. tag .. ".log", "w")
  for s = lo, hi do
    local name = string.format("%s/seg_%04d", dir, s)
    local f = io.open(name .. ".txt", "r")
    if not f then break end
    savestate.load(name .. ".State")
    local frames, bad = 0, 0
    for line in f:lines() do
      if line:sub(1, 1) == "H" then
        local h = memory.hash_region(0, 0x20000, "WRAM")
        if h ~= line:sub(3) then bad = bad + 1 end
      elseif line:sub(1, 1) ~= "#" then
        local a, b = line:match("(%x+) (%x+)")
        local v = {tonumber(a, 16), tonumber(b, 16)}
        local t = {}
        for p = 1, 2 do
          for i, n in ipairs({"Up", "Down", "Left", "Right", "Select", "Start", "Y", "B", "X", "A", "L", "R"}) do
            if v[p] & (1 << (i - 1)) ~= 0 then t["P" .. p .. " " .. n] = true end
          end
        end
        joypad.set(t)
        emu.frameadvance(); frames = frames + 1
      end
    end
    f:close()
    log:write(string.format("seg %d: %d frames, %s\n", s, frames, bad == 0 and "in sync" or (bad .. " hash mismatches")))
    log:flush()
  end
  log:close()
  save()
  client.exit()
elseif AUTO > 0 then
  client.speedmode(6400)
  local function run(n, b)
    for i = 1, n do
      local t = {}
      if b then for k in b:gmatch("%a+") do t["P1 " .. k] = true end end
      joypad.set(t)
      emu.frameadvance()
    end
  end
  run(1500); run(3, "Start")
  local HERO, picked = tonumber(os.getenv("HERO") or "0"), false
  local pat = {"Y+Right", "Y", "Y+Left", "B+Right", "Y+Up", "Y+Down", "B+Left", "Y+Right"}
  for f = 0, AUTO - 1, 6 do
    local mode = memory.read_u16_le(0x04DA, "WRAM")
    if mode == 0x0C and HERO > 0 and not picked then
      -- hero select: HERO presses of Right (0 Luke, 1 Han, 2 Chewbacca), then Start below
      run(60); for i = 1, HERO do run(3, "Right"); run(20) end; run(3, "Start"); run(3)
      picked = true
    end
    if mode ~= 0x0C then picked = false end
    if (mode == 0 or mode == 2 or mode == 0x0A or mode == 0x0C) and f % 120 == 0 then
      run(3, "Start"); run(3)
    else
      run(3, pat[(f // 90) % #pat + 1]); run(3)
    end
  end
  save()
  client.exit()
elseif DEMO > 0 then
  client.speedmode(6400)
  local first = false
  event.onmemoryexecute(function() memory.write_u16_le(0x0903, DEMO - 1, "WRAM") end, 0x81E604)
  event.onmemoryexecute(function() first = true end, 0x81E6C4)
  savestate.load(W .. "/title.State")
  for i = 1, 6000 do
    emu.frameadvance()
    if first and memory.read_u16_le(0x0903, "WRAM") == 0 then break end
  end
  for i = 1, 120 do emu.frameadvance() end
  save()
  client.exit()
else
  event.onexit(save)
  local f = 0
  while true do
    emu.frameadvance(); f = f + 1
    if f % 600 == 0 then save() end
  end
end
