-- vblanks per game frame ($04DE changes) while feeding recorded inputs; log per 120 vblanks
local W = os.getenv("BH_DIR")
local D = os.getenv("LOWRAM") or "SA1 BWRAM"
local log = io.open(W .. "/pace_" .. (os.getenv("TAG") or "x") .. ".log", "w")
local last, gap, h, tot = nil, 0, {0,0,0,0}, {0,0,0,0}
local over, flushes = 0, 0
event.onmemoryexecute(function() flushes = flushes + 1; if emu.getregister("V") < 225 then over = over + 1 end end, 0x8195E4)
if os.getenv("UPQ") then
  PRE = function()  -- move pending upload-queue entries of a state saved by an older build
    local B = "SA1 BWRAM"
    local r, w = memory.read_u16_le(0x09B5, B), memory.read_u16_le(0x09B7, B)
    local p = r
    while p ~= w do
      for i, a in ipairs({0x09B9, 0x09C1, 0x09C9, 0x09D1}) do
        memory.write_u16_le(0x3580 + (i - 1) * 16 + (p & 15) - 0x3000, memory.read_u16_le(a + (p & 7), B), "SA1 IRAM")
      end
      p = (p + 2) & 0xFFFF
    end
  end
end
local here = debug.getinfo(1, "S").source:sub(2):match("(.*[/\\])") or ""
dofile(here .. "feed.lua").run(function(k)
  if os.getenv("OUTD") and k % 60 == 0 then client.screenshot(string.format("%s/r_%05d.png", os.getenv("OUTD"), k)) end
  local gf = memory.read_u16_le(0x04DE, D)
  gap = gap + 1
  if last and gf ~= last then local i = math.min(gap, 4); h[i] = h[i] + 1; tot[i] = tot[i] + 1; gap = 0 end
  last = gf
  if k % 120 == 0 then
    log:write(string.format("%5d mode %02X 1:%d 2:%d 3:%d 4+:%d\n", k, memory.read_u16_le(0x04DA, D), h[1], h[2], h[3], h[4]))
    h = {0,0,0,0}
  end
end)
log:write(string.format("flushes %d outside vblank %d\n", flushes, over))
log:write(string.format("total 1:%d 2:%d 3:%d 4+:%d\n", tot[1], tot[2], tot[3], tot[4]))
log:close()
client.exit()
