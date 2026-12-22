-- Super Star Wars pointer tracer: at every indirect-addressing site, block move and RAM-vector
-- jump, logs the pointer used and the effective address it reached (BizHawk 2.9.1, bsnes).
-- One execute-any hook with a table lookup (many address-filtered hooks are far slower in
-- BizHawk). Run headless via driver.lua (DEMO=n or
-- REPLAY=name [SEGS=a-b]).
-- Env: BH_DIR, SITES = file of "pc mode" lines (made by relocate.py sites), TAG.
-- Output BH_DIR/ptrs_<tag>.tsv:  pc  kind  ptr_lo  ptr_hi  ea_bank  ea_lo  ea_hi  count
--   kind P: ptr = the pointer value (16 or 24 bits), EA = effective data address
--   kind M: block move, ptr = source bank:X range, EA = destination bank:Y range
local W = os.getenv("BH_DIR")
local here = debug.getinfo(1, "S").source:sub(2):match("(.*[/\\])") or ""
local drive = dofile(here .. "driver.lua")
local getreg = emu.getregister
local function rd(a) return memory.read_u8(a & 0x1FFFF, "WRAM") end
local function rd16(a) return rd(a) | (rd(a + 1) << 8) end
local function rd24(a) return rd(a) | (rd(a + 1) << 8) | (rd(a + 2) << 16) end

local stats = {}   -- key "pc kind bank" -> {plo, phi, elo, ehi, n}
local function note(pc, kind, ptr, ea)
  local k = string.format("%06X\t%s\t%02X", pc, kind, ea >> 16)
  local e = stats[k]
  if not e then stats[k] = {ptr, ptr, ea & 0xFFFF, ea & 0xFFFF, 1}; return end
  if ptr < e[1] then e[1] = ptr end
  if ptr > e[2] then e[2] = ptr end
  if (ea & 0xFFFF) < e[3] then e[3] = ea & 0xFFFF end
  if (ea & 0xFFFF) > e[4] then e[4] = ea & 0xFFFF end
  e[5] = e[5] + 1
end

local function handler(pc, mode, operand)
  return function()
    local D, DB, X, Y = getreg("D"), getreg("B"), getreg("X"), getreg("Y")
    if mode == "idp" then local p = rd16(D + operand); note(pc, "P", p, (DB << 16) + p)
    elseif mode == "idy" then local p = rd16(D + operand); note(pc, "P", p, ((DB << 16) + p + Y) & 0xFFFFFF)
    elseif mode == "idx" then local p = rd16(D + operand + X); note(pc, "P", p, (DB << 16) + p)
    elseif mode == "idl" then local p = rd24(D + operand); note(pc, "P", p, p)
    elseif mode == "idly" then local p = rd24(D + operand); note(pc, "P", p, (p + Y) & 0xFFFFFF)
    elseif mode == "sry" then local p = rd16(getreg("S") + operand); note(pc, "P", p, ((DB << 16) + p + Y) & 0xFFFFFF)
    elseif mode == "ind" then local p = rd16(operand); note(pc, "P", p, (pc & 0xFF0000) | p)
    elseif mode == "ial" then local p = rd24(operand); note(pc, "P", p, p)
    elseif mode == "bm" then
      local dst, src = operand & 0xFF, operand >> 8
      note(pc, "M", (src << 16) | X, (dst << 16) | Y)
    end
  end
end

local H = {}
for line in io.lines(os.getenv("SITES")) do
  local pc, mode, operand = line:match("^(%x+) (%a+) (%x+)")
  if pc then
    pc = tonumber(pc, 16); operand = tonumber(operand, 16)
    local h = handler(pc, mode, operand)
    H[pc] = h
    H[pc ~ 0x800000] = h     -- ROM banks $00-$3F mirror $80-$BF
  end
end
event.onmemoryexecuteany(function(addr) local h = H[addr]; if h then h() end end)

drive(W, function(tag)
  local o = io.open(W .. "/ptrs_" .. tag .. ".tsv", "w")
  for k, e in pairs(stats) do
    o:write(string.format("%s\t%06X\t%06X\t%04X\t%04X\t%d\n", k, e[1], e[2], e[3], e[4], e[5]))
  end
  o:close()
end)
