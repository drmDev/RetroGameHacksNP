-- Super Star Wars SA-1 port: find RAM accesses the relocation missed (BizHawk 2.9.1, bsnes).
-- Logs every CPU read/write, DMA source and HDMA table that still points at RAM which has moved
-- (or at the part of BW-RAM that nothing should use yet), with the PC of the instruction.
-- Env: BH_DIR work dir, DEMO=n / REPLAY=name (+SEGS, BOOT=1) as driver.lua, TAG,
--   PHASE=ab (default): WRAM $7E:2000-$FFFF and $7F are gone (now BW-RAM $40/$41), and
--   BW-RAM $40:0000-$1FFF is still unused. PHASE=c: no WRAM access at all (set LOWRAM="SA1 BWRAM").
--   PHASE=dp: as c, and nothing at BW-RAM's old direct page (the direct page is I-RAM $3200).
-- Output BH_DIR/miss_<tag>.txt: kind (R/W/DMA/HDMA) pc address count, most frequent first.
local W = os.getenv("BH_DIR") or "."
local PHASE = os.getenv("PHASE") or "ab"
local getreg = emu.getregister

local BAD = {
  ab = function(a)
    local b, o = a >> 16, a & 0xFFFF
    return b == 0x7F or (b == 0x7E and o >= 0x2000) or (b == 0x40 and o < 0x2000)
  end,
  -- phase C: no WRAM at all (bank $7E/$7F, or $0000-$1FFF in a system bank)
  c = function(a)
    local b, o = a >> 16, a & 0xFFFF
    return b == 0x7E or b == 0x7F or ((b < 0x40 or (b >= 0x80 and b < 0xC0)) and o < 0x2000)
  end,
  -- direct page in I-RAM ($3200): as c, and BW-RAM's old direct page ($40:0000-$00FF, $6000-$60FF)
  dp = function(a)
    local b, o = a >> 16, a & 0xFFFF
    local sys = b < 0x40 or (b >= 0x80 and b < 0xC0)
    return b == 0x7E or b == 0x7F or (sys and o < 0x2000) or (sys and o >= 0x6000 and o < 0x6100) or
      (b == 0x40 and o < 0x100)
  end,
}
local bad = BAD[PHASE]
local hits, order = {}, {}
local function hit(kind, pc, a)
  local k = string.format("%s %06X %02X", kind, pc, a >> 16)
  local e = hits[k]
  if not e then e = {a, a, 0}; hits[k] = e; order[#order + 1] = k end
  if a < e[1] then e[1] = a end
  if a > e[2] then e[2] = a end
  e[3] = e[3] + 1
end

local dma = {}      -- shadow of $4300-$437F
local function check_dma(v, hdma)
  local pc = getreg("PC")
  for c = 0, 7 do
    if v & (1 << c) ~= 0 then
      local r = 0x4300 + c * 16
      local mode = dma[r] or 0
      local src = ((dma[r + 4] or 0) << 16) | ((dma[r + 3] or 0) << 8) | (dma[r + 2] or 0)
      if bad(src) then hit(hdma and "HDMA" or "DMA", pc, src) end
      if hdma and mode & 0x40 ~= 0 then
        local ind = (dma[r + 7] or 0) << 16
        if bad(ind | 0x2000) then hit("HDMA-ind", pc, ind) end
      end
    end
  end
end

event.onmemoryread(function(a) if bad(a) then hit("R", getreg("PC"), a) end end)
event.onmemorywrite(function(a, v)
  if a & 0xFFFF >= 0x4300 and a & 0xFFFF < 0x4380 and (a >> 16) & 0x40 == 0 then
    dma[a & 0xFFFF] = v
  elseif a & 0xFFFF == 0x420B and (a >> 16) & 0x40 == 0 then check_dma(v, false)
  elseif a & 0xFFFF == 0x420C and (a >> 16) & 0x40 == 0 then check_dma(v, true)
  elseif bad(a) then hit("W", getreg("PC"), a) end
end)

local here = debug.getinfo(1, "S").source:sub(2):match("(.*[/\\])") or ""
local drive = dofile(here .. "driver.lua")
drive(W, function(tag)
  local o = io.open(W .. "/miss_" .. tag .. ".txt", "w")
  table.sort(order, function(x, y) return hits[x][3] > hits[y][3] end)
  for _, k in ipairs(order) do
    local e = hits[k]
    o:write(string.format("%s %06X-%06X %d\n", k, e[1], e[2], e[3]))
  end
  o:write(string.format("# %d sites, frame %d\n", #order, emu.framecount()))
  o:close()
end)
