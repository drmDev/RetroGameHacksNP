-- Super Star Wars equivalence check: play attract demo n (recorded input) and dump the game's
-- RAM at the start of every 30th gameplay frame (main loop body $809F28), so the original ROM
-- and an SA-1 build can be compared frame for frame with equiv.py, whatever their speed.
-- Env: BH_DIR (title.State made from the same ROM), DEMO=n, TAG (output equiv_<TAG>_demo<n>.bin),
-- BOOT=1 to start from power-on, EVERY (default 30) game frames between dumps. AUTO=n (with
-- BOOT=1): driver.lua's blind play instead of a demo.
-- NEUTRAL=1: takes vblank timing out of the game logic, so builds of different speed can be
--   compared: NMIs that land inside a game frame body ($809F28 .. the wait at $809EEE) have their
--   $04DC increment undone, so the body always sees the same counter and the next frame always
--   sees one vblank elapsed (the game's logic reads $04DC: $9F61, RNG-like uses).
-- LAYOUT=wram (default): the 128 KiB of WRAM. Later milestones move RAM to I-RAM/BW-RAM;
-- equiv.lua then rebuilds the original WRAM layout from them (see LAYOUTS below).
local W = os.getenv("BH_DIR"); local DEMO = tonumber(os.getenv("DEMO") or "1")
local TAG = os.getenv("TAG") or "x"; local LAYOUT = os.getenv("LAYOUT") or "wram"
local EVERY = tonumber(os.getenv("EVERY") or "30")
local LOWRAM = (LAYOUT == "c" or LAYOUT == "dp") and "SA1 BWRAM" or "WRAM"
client.speedmode(6400)

local LAYOUTS = {
  wram = function() return memory.read_bytes_as_array(0, 0x20000, "WRAM") end,
  -- milestone 2 phase AB: $0000-$1FFF still WRAM, $7E:2000-$7F:FFFF in BW-RAM $40:2000-$41:FFFF
  ab = function()
    local a = memory.read_bytes_as_array(0, 0x2000, "WRAM")
    local b = memory.read_bytes_as_array(0x2000, 0x1E000, "SA1 BWRAM")
    table.move(b, 1, #b, 0x2001, a)
    return a
  end,
  -- phase C: all of it in BW-RAM $40:0000-$41:FFFF
  c = function() return memory.read_bytes_as_array(0, 0x20000, "SA1 BWRAM") end,
  -- direct page in I-RAM ($3200, "SA1 IRAM" $200): as c with $0000-$00FF from there
  dp = function()
    local a = memory.read_bytes_as_array(0, 0x20000, "SA1 BWRAM")
    local d = memory.read_bytes_as_array(0x200, 0x100, "SA1 IRAM")
    table.move(d, 1, 0x100, 1, a)
    return a
  end,
}
local grab = LAYOUTS[LAYOUT]
local out = io.open(W .. "/equiv_" .. TAG .. "_demo" .. DEMO .. ".bin", "wb")
local gframes, dumps, started = 0, 0, false
event.onmemoryexecute(function() memory.write_u16_le(0x0903, DEMO - 1, LOWRAM) end, 0x81E604)
event.onmemoryexecute(function() started = true end, 0x81E6C4)
if os.getenv("NEUTRAL") == "1" then
  local body = false
  -- the body ends at the main loop's wait, a menu wait ($80A2C2) or a mode start ($809E66)
  for _, a in ipairs({0x809EEE, 0x80A2C2, 0x809E66}) do
    event.onmemoryexecute(function() body = false end, a)
  end
  event.onmemoryexecute(function() body = true end, 0x809F28)
  event.onmemoryexecute(function()
    if body then memory.write_u16_le(0x04DC, (memory.read_u16_le(0x04DC, LOWRAM) - 1) & 0xFFFF, LOWRAM) end
  end, 0x00A043)
end
event.onmemoryexecute(function()
  if not started then return end
  gframes = gframes + 1
  if gframes % EVERY == 0 then
    local a = grab()
    local s = {}
    for i = 1, #a, 4096 do s[#s + 1] = string.char(table.unpack(a, i, math.min(i + 4095, #a))) end
    out:write(string.pack("<I4", gframes), table.concat(s))
    dumps = dumps + 1
  end
end, 0x809F28)
-- BOOT=1: start from power-on instead of title.State (states can't cross ROMs, and a
-- title.State taken at the same frame count holds different leftovers if the builds run at
-- different speeds)
if os.getenv("BOOT") ~= "1" then savestate.load(W .. "/title.State")
elseif LAYOUT ~= "wram" then
  -- power-on: give the moved RAM the emulator's power-on WRAM contents, so reads of
  -- never-written RAM match the original (BW-RAM starts as $FF, WRAM as a fill pattern)
  local lo = (LAYOUT == "c" or LAYOUT == "dp") and 0 or 0x2000
  memory.write_bytes_as_array(lo, memory.read_bytes_as_array(lo, 0x20000 - lo, "WRAM"), "SA1 BWRAM")
end
if os.getenv("AUTO") then
  -- driver.lua's AUTO play (from power-on; give both builds the same title -> stage path, e.g.
  -- tools/ssw/trace/stage_rom.py for the original and make_ssw_sa1.py --stage=n)
  started = true
  local here = debug.getinfo(1, "S").source:sub(2):match("(.*[/\\])") or ""
  dofile(here .. "driver.lua")(W, function() out:close() end)
end
for i = 1, 9000 do
  emu.frameadvance()
  if started and memory.read_u16_le(0x0903, LOWRAM) == 0 then break end
end
out:close()
client.exit()
