-- SA-1 load per vblank for an SA-1 build of Super Star Wars (BizHawk's Lua sees only the S-CPU).
-- The build's SA-1 idle loop increments I-RAM $3130 and its $0997 wait (sprite buffer pending,
-- $808E42) increments $3132; per vblank this logs both counts. Calibrate with a vblank where the
-- SA-1 has nothing to do (idle count = all of the vblank). Env as trace/driver.lua (DEMO, BOOT,
-- LOWRAM="SA1 BWRAM"). Output BH_DIR/sa1busy_<tag>.csv: frame,idle,spin,demo
local W = os.getenv("BH_DIR")
local here = debug.getinfo(1, "S").source:sub(2):match("(.*[/\\])") or ""
local drive = dofile(here .. "../trace/driver.lua")
local rows = {}
local pi, ps = 0, 0
local started = false
event.onmemoryexecute(function() started = true end, 0x81E6C4)
event.onframeend(function()
  local i = memory.read_u16_le(0x130, "SA1 IRAM"); local s = memory.read_u16_le(0x132, "SA1 IRAM")
  rows[#rows + 1] = string.format("%d,%d,%d,%d", emu.framecount(), (i - pi) & 0xFFFF, (s - ps) & 0xFFFF,
    (started and memory.read_u16_le(0x0903, "SA1 BWRAM") ~= 0) and 1 or 0)
  pi, ps = i, s
end)
drive(W, function(tag)
  local o = io.open(W .. "/sa1busy_" .. tag .. ".csv", "w")
  o:write("frame,idle,spin,demo\n", table.concat(rows, "\n"), "\n"); o:close()
end)
