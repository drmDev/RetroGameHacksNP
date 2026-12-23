-- Call tree + I/O use outside interrupts, for picking routines to run on the SA-1.
-- Shadow call stack over JSR/JSL/JSR (a,X) (frames pop when S rises past them, as in
-- tools/ssw/profile/prof.lua). Output BH_DIR/iotree_<tag>.txt:
--   E caller callee count            call edges (caller = routine on top of the stack)
--   IO R|W pc reg count path          I/O outside NMI/IRQ, path = routines from the root
--   I routine count                   routine entries, interrupt context excluded
-- Env: BH_DIR, DEMO/REPLAY/BOOT/LOWRAM as driver.lua, TAG.
local W = os.getenv("BH_DIR") or "."

local getreg = emu.getregister
local function bus(a) return memory.read_u8(a, "System Bus") end
local function fold(a)
  if a < 0x400000 and (a & 0xFFFF) >= 0x8000 then return a | 0x800000 end
  return a
end
local NMI, IRQ = 0x00A030, 0x00A012
local stk = {}        -- {name, s0}
local pend = nil
local edges, eorder = {}, {}
local ios, iorder = {}, {}
local ents = {}
local intr = 0
local inframe = false
event.onmemoryexecute(function() inframe = true end, 0x809F38)
event.onmemoryexecute(function() inframe = false end, 0x809F3C)
local function path()
  local t = {}
  for i = 1, #stk do t[#t + 1] = stk[i][1] end
  return table.concat(t, ">")
end
event.onmemoryexecuteany(function(addr)
  local S = getreg("S")
  while #stk > 0 and stk[#stk][2] <= S do
    if stk[#stk][1] == "NMI" or stk[#stk][1] == "IRQ" then intr = intr - 1 end
    stk[#stk] = nil
  end
  if addr == NMI or addr == IRQ then
    stk[#stk + 1] = {addr == NMI and "NMI" or "IRQ", S + 4}; intr = intr + 1; pend = nil
  elseif pend then
    local name = string.format("%06X", fold(addr))
    if intr == 0 then
      local caller = #stk > 0 and stk[#stk][1] or "root"
      local k = caller .. " " .. name
      if not edges[k] then edges[k] = 0; eorder[#eorder + 1] = k end
      edges[k] = edges[k] + 1
      ents[name] = (ents[name] or 0) + 1
    end
    stk[#stk + 1] = {name, pend}; pend = nil
  end
  local op = bus(addr)
  if op == 0x20 or op == 0x22 or op == 0xFC then pend = S else pend = nil end
end)
local hookS, hookA, e66 = nil, nil, false
event.onmemoryexecute(function() e66 = false; hookS = nil end, 0x809F38)
event.onmemoryexecute(function() if inframe then e66 = true end end, 0x809E66)
for l in io.lines(os.getenv("HOOKS")) do
  local a = tonumber(l, 16)
  event.onmemoryexecute(function() if inframe and not hookS then hookS = getreg("S"); hookA = a end end, a)
end
local function tag()
  if not inframe then return "-" end
  if e66 then return "E66" end
  if hookS then
    if getreg("S") <= hookS then return string.format("H%06X", hookA) end
    hookS = nil
  end
  local t = {}
  local S = getreg("S")
  for i = 1, 12 do t[#t + 1] = string.format("%02X", memory.read_u8(S + i - 0x6000, "SA1 BWRAM")) end
  return "F " .. table.concat(t, " ")
end
local function note(kind, a)
  if intr > 0 then return end
  local b, o = a >> 16, a & 0xFFFF
  if (b & 0x40) ~= 0 then return end
  if (o >= 0x2100 and o < 0x2200) or (o >= 0x4000 and o < 0x4400) then
    local k = string.format("%s %06X %04X %s", kind, fold(getreg("PC")), o, tag())
    if not ios[k] then ios[k] = 0; iorder[#iorder + 1] = k end
    ios[k] = ios[k] + 1
  end
end
event.onmemoryread(function(a) note("R", a) end)
event.onmemorywrite(function(a) note("W", a) end)
local here = debug.getinfo(1, "S").source:sub(2):match("(.*[/\\])") or ""
dofile(here .. "feed.lua").run(function(k) end)
local o = io.open(W .. "/iotree_" .. (os.getenv("TAG") or "x") .. ".txt", "w")
for _, k in ipairs(iorder) do
  local kind, pc, reg, p = k:match("^(%S+) (%S+) (%S+) ?(.*)$")
  o:write(string.format("IO %s %s %s %d %s\n", kind, pc, reg, ios[k], p))
end
o:close()
client.exit()
