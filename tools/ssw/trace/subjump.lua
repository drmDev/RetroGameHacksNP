-- Which mode-change jumps (JMP $9E66 / $9EE8) run inside a frame routine called from the main
-- loop's JSR ($9D38,X) at $809F3D? Logs site, mode ($04DA) and count. Env as driver.lua, SITES.
local W = os.getenv("BH_DIR") or "."
local here = debug.getinfo(1, "S").source:sub(2):match("(.*[/\\])") or ""
local drive = dofile(here .. "driver.lua")
local inside, depth = false, 0
local hits = {}
event.onmemoryexecute(function() inside = true end, 0x809F3D)
event.onmemoryexecute(function() inside = false end, 0x809F40)
event.onmemoryexecute(function() inside = false end, 0x809E66)
event.onmemoryexecute(function() depth = depth + 1 end, 0x00A030)
event.onmemoryexecute(function() depth = depth + 1 end, 0x00A012)
event.onmemoryexecute(function() if depth > 0 then depth = depth - 1 end end, 0x00A09F)
for s in (os.getenv("SITES") or ""):gmatch("%x+") do
  local a = tonumber(s, 16)
  event.onmemoryexecute(function()
    if inside and depth == 0 then
      local k = string.format("%06X mode %d", a, memory.read_u16_le(0x04DA, LOWRAM or "WRAM"))
      hits[k] = (hits[k] or 0) + 1
    end
  end, a)
end
drive(W, function(tag)
  local o = io.open(W .. "/subjump_" .. tag .. ".txt", "w")
  for k, n in pairs(hits) do o:write(k, " ", n, "\n") end
  o:close()
end)
