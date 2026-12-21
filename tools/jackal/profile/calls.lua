-- Jackal routine profile: inclusive/exclusive cycles and calls per routine, from a shadow
-- call stack (JSR pushes, JMP (ind) from the $CA96 jump-table dispatch pushes its target,
-- the NMI at $C292 pushes "NMI"; frames pop when S rises back above them).
-- Env as prof.lua (BH_DIR, ST, TWO, N, TAG). Output calls_<tag>.log:
--   name incl excl calls (cycles over the run) and "frames N".
-- MOVIE=1: no driver, the caller plays a .bk2 (EmuHawk --movie=...); profiles from frame SKIP.
local W = os.getenv("BH_DIR"); local ST = tonumber(os.getenv("ST") or "0")
local TWO = os.getenv("TWO") == "1"; local N = tonumber(os.getenv("N") or "1500")
local MOVIE = os.getenv("MOVIE") == "1"; local SKIP = tonumber(os.getenv("SKIP") or "0")
local tag = (MOVIE and "movie" or (ST .. (TWO and "_2p" or "_1p"))) .. (os.getenv("TAG") or "")
local cyc = emu.totalexecutedcycles
local function rd(a) return memory.read_u8(a, "RAM") end
local function wr(a, v) memory.write_u8(a, v, "RAM") end
client.speedmode(6400)

local function f(n, b) for i = 1, n do if b then joypad.set(b) end emu.frameadvance() end end
if not MOVIE then savestate.load(W .. "/title.State")
event.onmemoryexecute(function() wr(0x30, ST) end, 0xC6A6)   -- after the new-game clear
if TWO then f(4, {["P1 Select"] = true}); f(10) end
f(2, {["P1 Start"] = true})
for i = 1, 1200 do f(1); if rd(0x18) == 5 and rd(0x1D) & 4 ~= 0 then break end end
f(60)
end

-- scripted drivers: Up + fire, sidestep for a while when not moving up
local drv = { {y = 0x58, last = 0, still = 0, side = 0, dir = "Left", p = "P1 "},
              {y = 0x59, last = 0, still = 0, side = 0, dir = "Right", p = "P2 "} }
local fr = 0
local function step()
  fr = fr + 1
  local b = {}
  for i = 1, (TWO and 2 or 1) do
    local d = drv[i]; local y = rd(d.y)
    if y < d.last then d.still = 0 else d.still = d.still + 1 end
    d.last = y
    if d.side > 0 then
      d.side = d.side - 1; b[d.p .. d.dir] = true
      if fr % 3 == 0 then b[d.p .. "Up"] = true end
    else
      b[d.p .. "Up"] = true
      if d.still > 40 then d.side = 40; d.still = 0; d.dir = (d.dir == "Left") and "Right" or "Left" end
    end
    if fr % 4 < 2 then b[d.p .. "B"] = true end
    if fr % 16 == i then b[d.p .. "A"] = true end
  end
  joypad.set(b)
  wr(0x31, 5); if TWO then wr(0x32, 5) end
  emu.frameadvance()
end


local bus = function(a) return memory.read_u8(a, "System Bus") end
local getreg = emu.getregister
local stk = {}  -- {name, s0}
local incl, excl, calls = {}, {}, {}
local lc = cyc(); local inside = {}
local function key(a) if a >= 0x8000 and a < 0xC000 then return string.format("b%d:%04X", rd(0x27), a) end return string.format("%04X", a) end
local function push(name, s0)
  stk[#stk + 1] = {name, s0, cyc()}; calls[name] = (calls[name] or 0) + 1
end
local on = false
local errf = nil
local function hook(addr)
  if not on then return end
  local c = cyc(); local d = c - lc; lc = c
  -- charge the instruction that just ran to the routine on top
  local top = stk[#stk]; local tn = top and top[1] or "main"
  excl[tn] = (excl[tn] or 0) + d
  -- unwind: a frame's inclusive time is added when it pops
  local S = getreg("S")
  while #stk > 0 and stk[#stk][2] <= S do
    local e = stk[#stk]; incl[e[1]] = (incl[e[1]] or 0) + (c - e[3]); stk[#stk] = nil
  end
  if addr == 0xC292 then push("NMI", S + 3) end
  local op = bus(addr)
  if op == 0x20 then
    local t = bus(addr + 1) + 256 * bus(addr + 2)
    pendJ = {key(t), S}
  elseif op == 0x6C and addr == 0xCAB1 then
    local t = rd(0x00) + 256 * rd(0x01)
    pendJ = {key(t), S + 1}
  else
    pendJ = nil
  end
  if lastJ then push(lastJ[1], lastJ[2]) end
  lastJ = pendJ
end
event.onmemoryexecuteany(function(addr)
  local ok, e = pcall(hook, addr)
  if not ok and not errf then errf = io.open(W .. "/calls_err.txt", "w"); errf:write(tostring(e)); errf:close(); client.exit() end
end)

f(1); on = true; lc = cyc()
local frames = 0
if MOVIE then
  for i = 1, SKIP do emu.frameadvance() end
  while movie.isloaded() and (N == 0 or frames < N) and emu.framecount() < movie.length() do emu.frameadvance(); frames = frames + 1 end
else
  for i = 1, N do step(); frames = frames + 1 end
end
on = false
local o = io.open(W .. "/calls_" .. tag .. ".log", "w")
for k, v in pairs(incl) do o:write(string.format("%s %d %d %d\n", k, v, excl[k] or 0, calls[k] or 0)) end
o:write(string.format("frames %d\n", frames)); o:close()
client.exit()
