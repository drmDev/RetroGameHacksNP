-- Jackal CPU profile (BizHawk NesHawk, emu.totalexecutedcycles).
-- Env: BH_DIR (holds title.State: title menu, cursor on 1 PLAYER), ST stage 0-5, TWO=1 for
-- 2 PLAYERS (pad 2 scripted too), N frames of play (default 3000), PCS=1 also logs cycles per
-- executed PC (bank-tagged with $27) to pcs_<tag>.log, TAG suffix for the output names.
-- All game logic runs in the NMI ($C292); an NMI that finds $1B set (logic of the previous
-- frame still running) only scrolls and plays sound ($C2EB): that is a lag frame.
local W = os.getenv("BH_DIR"); local ST = tonumber(os.getenv("ST") or "0")
local TWO = os.getenv("TWO") == "1"; local N = tonumber(os.getenv("N") or "3000")
local PCS = os.getenv("PCS") == "1"
local tag = ST .. (TWO and "_2p" or "_1p") .. (os.getenv("TAG") or "")
local out = io.open(W .. "/prof_" .. tag .. ".log", "w")
local cyc = emu.totalexecutedcycles
local function rd(a) return memory.read_u8(a, "RAM") end
local function wr(a, v) memory.write_u8(a, v, "RAM") end
client.speedmode(6400)

savestate.load(W .. "/title.State")
event.onmemoryexecute(function() wr(0x30, ST) end, 0xC6A6)   -- after the new-game clear
local function f(n, b) for i = 1, n do if b then joypad.set(b) end emu.frameadvance() end end
if TWO then f(4, {["P1 Select"] = true}); f(10) end
f(2, {["P1 Start"] = true})
for i = 1, 1200 do f(1); if rd(0x18) == 5 and rd(0x1D) & 4 ~= 0 then break end end
f(60)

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

-- frame accounting
local nmi, lagn = 0, 0
local depth, nmi_t0, nested = 0, 0, 0
local seg, segn, last, lastc, lastnest = {}, {}, nil, 0, 0
local logic_t0, logic_nest0, hist, maxw = 0, 0, {}, 0
local names = { [0xC2CC] = "sound", [0xC2CF] = "pads", [0xC2D2] = "bank1_8008", [0xC2DA] = "state_C508",
                [0xC2DD] = "D250", [0xC2E0] = "end" }
event.onmemoryexecute(function()
  nmi = nmi + 1; depth = depth + 1
  if depth == 2 then nmi_t0 = cyc() end
end, 0xC292)
event.onmemoryexecute(function() lagn = lagn + 1 end, 0xC2EB)
event.onmemoryexecute(function()
  if depth == 2 then nested = nested + (cyc() - nmi_t0) end
  depth = depth - 1
end, 0xC2E4)
event.onmemoryexecute(function() logic_t0 = cyc(); logic_nest0 = nested end, 0xC2CA)
for a, n in pairs(names) do
  event.onmemoryexecute(function()
    if depth ~= 1 then return end
    local c = cyc()
    if last then seg[last] = (seg[last] or 0) + (c - lastc - (nested - lastnest)) end
    if n == "end" then
      last = nil
      local w = c - logic_t0 - (nested - logic_nest0)
      local k = math.floor(w / 2000); hist[k] = (hist[k] or 0) + 1
      if w > maxw then maxw = w end
      frame_done(w)
    else last = n end
    lastc = c; lastnest = nested
  end, a)
end

local acc, accH, cur, cnt = {}, {}, {}, {}
local HEAVY = tonumber(os.getenv("HEAVY") or "26000")
heavy_n = 0
function frame_done(w)
  if not PCS then return end
  local t = (w > HEAVY) and accH or acc
  if w > HEAVY then heavy_n = heavy_n + 1 end
  for k, v in pairs(cur) do t[k] = (t[k] or 0) + v end
  cur = {}
end
if PCS then
  local lastk, lc = nil, cyc()
  event.onmemoryexecuteany(function(addr)
    local c = cyc()
    if lastk then cur[lastk] = (cur[lastk] or 0) + (c - lc) end
    cnt[addr] = (cnt[addr] or 0) + 1
    if addr >= 0x8000 and addr < 0xC000 then lastk = rd(0x27) * 65536 + addr else lastk = addr end
    lc = c
  end)
end

local c0, n0, l0 = cyc(), nmi, lagn
for k in pairs(seg) do seg[k] = 0 end; hist = {}; maxw = 0
for i = 1, N do step() end
local frames_game = (nmi - n0) - (lagn - l0)
out:write(string.format("stage %d %s: %d NMIs, %d lag (%.1f%%), max logic %d cyc, stage now %d\n",
  ST, TWO and "2P" or "1P", nmi - n0, lagn - l0, 100 * (lagn - l0) / (nmi - n0), maxw, rd(0x30)))
local ks = {}
for k, v in pairs(seg) do ks[#ks + 1] = {k, v} end
table.sort(ks, function(a, b) return a[2] > b[2] end)
for _, kv in ipairs(ks) do out:write(string.format("  %-12s %6d cyc/game frame\n", kv[1], math.floor(kv[2] / frames_game))) end
local hs = {}
for k in pairs(hist) do hs[#hs + 1] = k end
table.sort(hs)
for _, k in ipairs(hs) do out:write(string.format("  logic %5d-%5d: %d\n", k * 2000, k * 2000 + 1999, hist[k])) end
out:close()
if PCS then
  local o = io.open(W .. "/pcs_" .. tag .. ".log", "w")
  for k, v in pairs(acc) do o:write(string.format("%d %d\n", k, v)) end
  o:write(string.format("frames %d\n", N - heavy_n)); o:close()
  o = io.open(W .. "/cnt_" .. tag .. ".log", "w")
  for k, v in pairs(cnt) do o:write(string.format("%d %d\n", k, v)) end
  o:close()
  o = io.open(W .. "/pcsH_" .. tag .. ".log", "w")
  for k, v in pairs(accH) do o:write(string.format("%d %d\n", k, v)) end
  o:write(string.format("frames %d\n", heavy_n)); o:close()
end
client.exit()
