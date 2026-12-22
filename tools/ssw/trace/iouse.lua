-- Which I/O registers does the game touch outside its interrupt handlers (the code that would run
-- on the SA-1, which can't reach PPU/CPU/DMA/APU registers)? BizHawk 2.9.1, bsnes.
-- Logs, for code outside NMI/IRQ ($00A030/$00A012 .. RTI $00A09F), every read/write of
-- $2100-$21FF and $4000-$43FF with the PC, after the demo or replay has started.
-- Env: BH_DIR, DEMO/REPLAY/BOOT/LOWRAM as driver.lua, TAG. Output BH_DIR/iouse_<tag>.txt:
--   R|W pc register count
local W = os.getenv("BH_DIR") or "."
local here = debug.getinfo(1, "S").source:sub(2):match("(.*[/\\])") or ""
local drive = dofile(here .. "driver.lua")
local getreg = emu.getregister
local depth = 0
event.onmemoryexecute(function() depth = depth + 1 end, 0x00A030)
event.onmemoryexecute(function() depth = depth + 1 end, 0x00A012)
event.onmemoryexecute(function() if depth > 0 then depth = depth - 1 end end, 0x00A09F)
local hits, order = {}, {}
local function note(kind, a)
  if depth > 0 then return end
  local b, o = a >> 16, a & 0xFFFF
  if (b & 0x40) ~= 0 then return end
  if (o >= 0x2100 and o < 0x2200) or (o >= 0x4000 and o < 0x4400) then
    local k = string.format("%s %06X %04X", kind, getreg("PC"), o)
    if not hits[k] then hits[k] = 0; order[#order + 1] = k end
    hits[k] = hits[k] + 1
  end
end
event.onmemoryread(function(a) note("R", a) end)
event.onmemorywrite(function(a) note("W", a) end)
drive(W, function(tag)
  local o = io.open(W .. "/iouse_" .. tag .. ".txt", "w")
  table.sort(order)
  for _, k in ipairs(order) do o:write(k, " ", hits[k], "\n") end
  o:close()
end)
