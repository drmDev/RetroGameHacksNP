-- Which instructions write a WRAM bank ($7E/$7F) into a pointer's bank byte or a bank table?
-- Logs PC, address and value of every such write (CPU writes to low WRAM only).
-- Env: BH_DIR, DEMO/REPLAY/BOOT as driver.lua, TAG. Output BH_DIR/banksrc_<tag>.txt
local W = os.getenv("BH_DIR") or "."
local here = debug.getinfo(1, "S").source:sub(2):match("(.*[/\\])") or ""
local drive = dofile(here .. "driver.lua")
local getreg = emu.getregister
local hits, order = {}, {}
event.onmemorywrite(function(a, v)
  if (v == 0x7E or v == 0x7F) and ((a >> 16) & 0x7F) < 0x40 and a & 0xFFFF < 0x2000 then
    local k = string.format("%06X %04X %02X", getreg("PC"), a & 0xFFFF, v)
    if not hits[k] then hits[k] = 0; order[#order + 1] = k end
    hits[k] = hits[k] + 1
  end
end)
drive(W, function(tag)
  local o = io.open(W .. "/banksrc_" .. tag .. ".txt", "w")
  table.sort(order)
  for _, k in ipairs(order) do o:write(k, " ", hits[k], "\n") end
  o:close()
end)
