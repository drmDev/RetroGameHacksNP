-- Silkworm CPU profile (NesHawk). Env: BH_DIR, ST stage 1-8, HACK=1 for the AI Partner build (computer = jeep),
-- else the original with a scripted, invincible 2 PLAYERS pair holding fire; SKIP frames before measuring, N frames measured.
-- Writes prof.txt (load per game frame) and pcs.txt: "where bank pc cycles_all cycles_heavy" (where: M main, N NMI; heavy =
-- the busiest 20% of frames). Idle = the wait loop $C7B0. A game frame runs from $C7B4 to the next $C7B0.
local d = os.getenv("BH_DIR") .. "/"
local ST, HACK = tonumber(os.getenv("ST") or "6"), os.getenv("HACK") == "1"
local SKIP, N = tonumber(os.getenv("SKIP") or "900"), tonumber(os.getenv("N") or "400")
client.speedmode(6400); client.invisibleemulation(true)
local R = function(a) return memory.read_u8(a, "RAM") end
local W = function(a, v) memory.write_u8(a, v, "RAM") end
local cyc = emu.totalexecutedcycles
local function adv(n, b) for i = 1, n do joypad.set(b and {["P1 " .. b] = true} or {}); emu.frameadvance() end end
local started = false
event.onmemoryexecute(function() if not started then started = true; W(0x21, ST - 1) end end, 0xC8C8)
adv(430); adv(4, "Select"); adv(8); adv(4, "Start"); adv(12); if HACK then adv(4, "Start") end
while R(0x23) ~= 1 do adv(1) end
local fr = 0
local function step()
  fr = fr + 1
  W(0x51, 0x11); W(0x5F, 0x80)
  if not HACK then W(0x62, 0x11); W(0x71, 0x80) end
  local p = {["P1 B"] = true}; p[(fr // 45) % 2 == 0 and "P1 Up" or "P1 Down"] = true
  if not HACK then p["P2 B"] = true; p[(fr // 60) % 2 == 0 and "P2 Up" or "P2 Down"] = true end
  joypad.set(p); emu.frameadvance()
end
for i = 1, SKIP do step() end
local frames, cur, innmi, last, lc = {}, {}, false, nil, 0
local count, late = 0, 0
event.onmemoryexecuteany(function(a)
  local c = cyc()
  if last then cur[last] = (cur[last] or 0) + c - lc end
  lc = c
  if a == 0xC151 then innmi = true; if R(0x42) ~= 0 then late = late + 1 end end
  if a == 0xC7B4 then frames[#frames + 1] = cur; cur = {} end
  last = (innmi and 0x1000000 or 0) + (a < 0xC000 and R(0x36) * 0x10000 or 0x70000) + a
  if a == 0xC1A2 or (innmi and memory.read_u8(a) == 0x40) then innmi = false end
end)
for i = 1, N do step() end
local load = {}
for i, f in ipairs(frames) do local b = 0; for k, v in pairs(f) do if k ~= 0x7C7B0 and k ~= 0x7C7B2 then b = b + v end end; load[i] = b end
local s = {}; for i = 2, #load do s[#s + 1] = load[i] end; table.sort(s)
local cut = s[math.max(1, math.floor(#s * 0.8))]
local all, heavy, nh, sum = {}, {}, 0, 0
for i = 2, #frames do
  local h = load[i] >= cut; if h then nh = nh + 1 end; sum = sum + load[i]
  for k, v in pairs(frames[i]) do all[k] = (all[k] or 0) + v; if h then heavy[k] = (heavy[k] or 0) + v end end
end
local o = io.open(d .. "prof.txt", "w")
o:write(string.format("stage %d %s: %d game frames, %d late NMIs; busy cycles avg %d, median %d, 80%% %d, 95%% %d, max %d (of 29780)\n", ST, HACK and "hack" or "orig",
  #s, late, sum // #s, s[#s // 2], cut, s[math.floor(#s * 0.95)], s[#s])); o:close()
o = io.open(d .. "pcs.txt", "w"); o:write(string.format("frames %d %d\n", #s, nh))
for k, v in pairs(all) do o:write(string.format("%s %d %04X %d %d\n", k >= 0x1000000 and "N" or "M", (k & 0xFFFFFF) >> 16, k & 0xFFFF, v, heavy[k] or 0)) end
o:close(); client.exit()
