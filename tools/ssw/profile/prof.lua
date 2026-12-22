-- Super Star Wars (SNES) CPU profile: lag, CPU load per frame, cycles per routine.
-- BizHawk 2.9.1, BSNESv115+ core (emu.totalexecutedcycles = master clocks, 357366 per frame).
--
-- Frame structure: the NMI at $00A030 bumps the frame counter $04DC. The gameplay main loop
-- ($809EEE) spins until $04DC differs from $04E0 (counter at the last game frame), then runs
-- one game frame; menus and fades wait in $80A2C2 (LDA $04DC / CMP $04DC / BEQ). Inside the
-- frame, before building sprites, each mode's frame routine also spins on $0997 (OAM buffer
-- full: set by the sprite build $80E055, cleared by the NMI's OAM DMA $80DE96) at $808E42,
-- $808ECE, $8091CD, $80977D, $80EAFE. Those are vblank waits too. An NMI that interrupts
-- anything other than these spins is a lag vblank: the game frame overran.
--
-- Env:
--   BH_DIR   work dir (holds title.State, made by title.txt; output files go here)
--   DEMO=n   play attract demo n (1-11, table $81E563, 13 bytes each). $0903 is the demo
--            number (0 = real game); $81E604 increments it, so it is set to n-1 there.
--            Profiles the vblanks between the first and last demo input call ($81E6C4).
--   STATE=f  instead: load savestate f (in BH_DIR), hold BTN (e.g. Right+Y) for N frames.
--   MOVIE=1  instead: profile the .bk2 given to EmuHawk with --movie=, from frame SKIP.
--   N        frames (STATE/MOVIE; MOVIE 0 = whole movie), TAG suffix for output names.
-- Output (tag = demoN / state name / movie):
--   frames_<tag>.csv  one row per vblank: n,lag,blank,gf,logic,nmi,irq,idle,pc (clocks are
--                     master clocks; gf = gameplay frames started; pc = interrupted PC);
--                     blank=1: loading (forced blank or NMI updates off)
--   gframes_<tag>.csv one row per gameplay frame (main loop body $809F28 to the next): logic
--                     clocks (no idle spins, no NMI), vblanks it spanned, counted (1 = gameplay
--                     vblank, not loading, demo running)
--   calls_<tag>.log   routine incl excl calls (shadow call stack over JSR/JSL/JSR (a,X),
--                     NMI/IRQ as their own frames; idle spins under "(idle)", left out of
--                     every routine; a routine's inclusive time leaves out NMIs/IRQs),
--                     then "frames N" (vblanks counted)
--   pcs_<tag>.log     cycles per executed PC (exclusive), then "frames N"
--   Both count only gameplay vblanks: not loading, and for DEMO only while the demo runs.
-- Summarise with agg.py.
local W = os.getenv("BH_DIR")
local DEMO = tonumber(os.getenv("DEMO") or "0")
local STATE = os.getenv("STATE"); local MOVIE = os.getenv("MOVIE") == "1"
local N = tonumber(os.getenv("N") or "1800"); local SKIP = tonumber(os.getenv("SKIP") or "0")
local tag = (MOVIE and "movie") or (STATE and STATE:gsub("%.State$", "")) or ("demo" .. DEMO)
tag = tag .. (os.getenv("TAG") or "")
local cyc = emu.totalexecutedcycles
local getreg = emu.getregister
-- LOWRAM="SA1 BWRAM" for SA-1 builds (game RAM in BW-RAM; the stack and low RAM at $6000-$7FFF)
local LOWRAM = os.getenv("LOWRAM") or "WRAM"
-- IRAM_DP=1: builds with the direct page in I-RAM at $3200 (page 0 is "SA1 IRAM" $200-$2FF)
local IRAM_DP = os.getenv("IRAM_DP") == "1"
local function wram(a)
  if LOWRAM ~= "WRAM" and a >= 0x6000 and a < 0x8000 then a = a - 0x6000 end
  if IRAM_DP and a < 0x100 then return memory.read_u8(0x200 + a, "SA1 IRAM") end
  return memory.read_u8(a, LOWRAM)
end
local function bus(a) return memory.read_u8(a, "System Bus") end
client.speedmode(6400)

-- idle spins (PCs folded to banks $80+): gameplay loop $809EEE-$809EF4, wait routine
-- $80A2C3-$80A2C9, OAM-flag waits (LDA $0997 / BNE)
local OAMWAIT = {[0x808E42] = 1, [0x808ECE] = 1, [0x8091CD] = 1, [0x80977D] = 1, [0x80EAFE] = 1}
local function spin(pc)
  if (pc >= 0x809EEE and pc <= 0x809EF5) or (pc >= 0x80A2C3 and pc <= 0x80A2CA) then return true end
  return OAMWAIT[pc] ~= nil or OAMWAIT[pc - 3] ~= nil
end
local NMI, IRQ = 0x00A030, 0x00A012

-- per-vblank accounting
local rows = {}
local cur = {logic = 0, nmi = 0, irq = 0, idle = 0}
local on = false
local acc, accn = false, 0   -- acc: this vblank interval counts for calls/pcs (gameplay, not loading)
local demo_calls, demo_first, demo_last = 0, nil, nil

-- shadow call stack: {name, s0, t0}; a frame pops when S rises to s0 or above
local stk = {}
local incl, excl, calls, pcs = {}, {}, {}, {}
local pend = nil        -- s0 of a JSR/JSL just executed: the next PC is the callee
local lc = cyc(); local lastpc = nil; local lastkind = "logic"

local function fold(a)          -- banks $00-$3F mirror $80-$BF for ROM
  if a < 0x400000 and (a & 0xFFFF) >= 0x8000 then return a | 0x800000 end
  return a
end
local tot = {idle = 0, nmi = 0, irq = 0, logic = 0}  -- running clocks per kind
-- gameplay frames: the main loop body starts at $809F28 (after the $809EEE wait)
local GFRAME = 0x809F28
local gfr, g_logic, g_row = {}, 0, 0
local function push(name, s0)
  stk[#stk + 1] = {name, s0, cyc(), tot.idle, tot.nmi + tot.irq}
  if acc then calls[name] = (calls[name] or 0) + 1 end
end
local function kind_of_stack()
  for i = #stk, 1, -1 do
    local n = stk[i][1]
    if n == "NMI" then return "nmi" elseif n == "IRQ" then return "irq" end
  end
  return nil
end

local function hook(addr)
  local c = cyc(); local d = c - lc; lc = c
  if on and lastpc then
    cur[lastkind] = cur[lastkind] + d
  end
  if lastpc then tot[lastkind] = tot[lastkind] + d end
  if acc and lastpc then
    if lastkind == "idle" then
      excl["(idle)"] = (excl["(idle)"] or 0) + d
    else
      pcs[lastpc] = (pcs[lastpc] or 0) + d
      local top = stk[#stk]; local tn = top and top[1] or "main"
      excl[tn] = (excl[tn] or 0) + d
    end
  end
  local S = getreg("S")
  while #stk > 0 and stk[#stk][2] <= S do
    local e = stk[#stk]
    -- inclusive clocks leave out idle spins and, for routines, the NMI/IRQs that hit them
    if acc then
      local t = c - e[3] - (tot.idle - e[4])
      if e[1] ~= "NMI" and e[1] ~= "IRQ" then t = t - (tot.nmi + tot.irq - e[5]) end
      incl[e[1]] = (incl[e[1]] or 0) + t
    end
    stk[#stk] = nil
  end
  local pc = fold(addr)
  if pc == GFRAME and on then
    -- one gameplay frame done: its logic clocks, and the vblanks it spanned
    gfr[#gfr + 1] = {tot.logic - g_logic, #rows - g_row, acc and 1 or 0}
    g_logic = tot.logic; g_row = #rows
    cur.gf = (cur.gf or 0) + 1
  end
  if addr == NMI or addr == IRQ then
    -- the CPU pushed PB, PC, P: S+1 = P, S+2..S+4 = return address
    local ret = fold(wram(S + 2) + 256 * wram(S + 3) + 65536 * wram(S + 4))
    if addr == NMI then
      if on then
        cur.n = #rows + 1
        cur.pc = ret
        cur.lag = spin(ret) and 0 or 1
        -- loading screens: forced blank (INIDISP shadow $5A bit 7) or NMI updates off ($04E6)
        cur.blank = ((wram(0x5A) & 0x80) ~= 0 or wram(0x04E6) ~= 0 or wram(0x04E7) ~= 0) and 1 or 0
        rows[#rows + 1] = cur
      end
      cur = {logic = 0, nmi = 0, irq = 0, idle = 0}
      acc = on and ((wram(0x5A) & 0x80) == 0 and wram(0x04E6) == 0 and wram(0x04E7) == 0)
      if DEMO > 0 then acc = acc and demo_first ~= nil and memory.read_u16_le(0x0903, LOWRAM) ~= 0 end
      if acc then accn = accn + 1 end
    end
    push(addr == NMI and "NMI" or "IRQ", S + 4)
    pend = nil
  elseif pend then
    push(string.format("%06X", pc), pend); pend = nil
  end
  local op = bus(addr)
  if op == 0x20 or op == 0x22 or op == 0xFC then pend = S else pend = nil end
  lastpc = pc
  lastkind = kind_of_stack() or (spin(pc) and "idle" or "logic")
end

local errf = nil
event.onmemoryexecuteany(function(addr)
  local ok, e = pcall(hook, addr)
  if not ok and not errf then
    errf = io.open(W .. "/prof_err.txt", "w"); errf:write(tostring(e)); errf:close(); client.exit()
  end
end)

local frames = 0
if DEMO > 0 then
  event.onmemoryexecute(function() memory.write_u16_le(0x0903, DEMO - 1, LOWRAM) end, 0x81E604)
  event.onmemoryexecute(function()
    demo_calls = demo_calls + 1
    if not demo_first then demo_first = #rows + 1 end
    demo_last = #rows + 1
  end, 0x81E6C4)
  savestate.load(W .. "/title.State")
  on = true
  for i = 1, 6000 do
    emu.frameadvance()
    if demo_first then
      if memory.read_u16_le(0x0903, LOWRAM) == 0 or demo_last < #rows - 30 then break end
    end
  end
elseif STATE then
  savestate.load(W .. "/" .. STATE)
  local b = {}
  for x in (os.getenv("BTN") or ""):gmatch("[^+]+") do b["P1 " .. x] = true end
  on = true
  for i = 1, N do joypad.set(b); emu.frameadvance() end
else
  for i = 1, SKIP do emu.frameadvance() end
  on = true
  while movie.isloaded() and (N == 0 or frames < N) and emu.framecount() < movie.length() do
    emu.frameadvance(); frames = frames + 1
  end
end
on = false; acc = false

local lo, hi = 1, #rows
if DEMO > 0 then lo, hi = demo_first or 1, demo_last or #rows end
local o = io.open(W .. "/frames_" .. tag .. ".csv", "w")
o:write("n,lag,blank,gf,logic,nmi,irq,idle,pc\n")
for i = lo, hi do
  local r = rows[i]
  o:write(string.format("%d,%d,%d,%d,%d,%d,%d,%d,%06X\n", r.n, r.lag, r.blank, r.gf or 0, r.logic, r.nmi, r.irq, r.idle, r.pc))
end
o:close()
o = io.open(W .. "/gframes_" .. tag .. ".csv", "w")
o:write("logic,vblanks,counted\n")
for i = 2, #gfr do o:write(string.format("%d,%d,%d\n", gfr[i][1], gfr[i][2], gfr[i][3])) end
o:close()
o = io.open(W .. "/calls_" .. tag .. ".log", "w")
for k, v in pairs(excl) do o:write(string.format("%s %d %d %d\n", k, incl[k] or v, v, calls[k] or 0)) end
o:write(string.format("frames %d\n", accn)); o:close()
o = io.open(W .. "/pcs_" .. tag .. ".log", "w")
for k, v in pairs(pcs) do o:write(string.format("%06X %d\n", k, v)) end
o:write(string.format("frames %d\n", accn)); o:close()
client.exit()
