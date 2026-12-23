-- Partner bench for Silkworm. Env: BH_DIR, RUNS="1:0 1:1" (stage:player 1's vehicle, 0 heli 1 jeep), PLAY=frames,
-- OFF=1 (partner idle: the baseline), SHOT=frames between screenshots (0 none), TRACE=n (log every n frames).
-- BOSS=1: start just before the stage's boss.
-- "turns": the partner reversed (up/down or left/right) within half a second of moving the other way, per minute.
-- Player 1 is invincible and idle; the partner's lives are kept at 3 and its deaths counted. Writes ai.txt.
local d = os.getenv("BH_DIR") .. "/"
local play = tonumber(os.getenv("PLAY") or "3000")
local off = os.getenv("OFF") == "1"
local fire = os.getenv("FIRE") == "1"  -- with OFF=1: a "human" partner who holds B and weaves, invincible
local shotn = tonumber(os.getenv("SHOT") or "0")
local trace = tonumber(os.getenv("TRACE") or "0")
client.speedmode(6400); client.invisibleemulation(true)
local R = function(a) return memory.read_u8(a, "RAM") end
local W = function(a, v) memory.write_u8(a, v, "RAM") end
local function adv(n, b) for i = 1, n do joypad.set(b and {["P1 " .. b] = true} or {}); emu.frameadvance() end end
adv(430); savestate.save(d .. "title.State")
local prof
if os.getenv("PROF") then  -- PROF="hookaddr": cycles of the partner's code per phase of $47
  prof = {}; for k = 0, 3 do prof[k] = {0, 0, 0} end
  local a, t = tonumber(os.getenv("PROF"), 16)
  event.onmemoryexecute(function() t = emu.totalexecutedcycles() end, a)
  event.onmemoryexecute(function() if t then local c, q = emu.totalexecutedcycles() - t, prof[R(0x47) % 4]; t = nil
    q[1] = q[1] + c; q[2] = q[2] + 1; if c > q[3] then q[3] = c end end end, 0xE19E)
end
local log = io.open(d .. "ai.txt", "w")
for s, v in os.getenv("RUNS"):gmatch("(%d):(%d)") do
  s, v = tonumber(s), tonumber(v)
  savestate.load(d .. "title.State")
  for i = 2, s do adv(3, "Right"); adv(4) end
  adv(4, "Select"); adv(8); adv(4, "Start"); adv(12)
  if v == 1 then adv(4, "Select"); adv(8) end
  adv(4, "Start")
  local n = 0
  while (R(0x23) ~= 1 or R(0x21) ~= s) and n < 6000 do adv(1); n = n + 1 end
  local me, ai = v * 0x11, (1 - v) * 0x11
  local killp, killa = 0x59 + v * 0x12, 0x59 + (1 - v) * 0x12
  local deaths, prev, lag, t0, maxst, boss, bosst, k1, k2 = 0, 3, 0, R(0x47), 0, 0, 0, 0, 0
  local pk1, pk2 = R(killp), R(killa)
  local last = R(0x47)
  local cleared = 0
  local ax = {{0x54, 0, -99, R(0x54 + ai), 0}, {0x53, 0, -99, R(0x53 + ai), 0}}  -- address, last direction, when, last value, quick turns
  if os.getenv("BOSS") == "1" and s < 9 then  -- jump to the last screen but one of the stage's map
    local hi = {0x00, 0x15, 0x2A, 0x00, 0x15, 0x2A, 0x00, 0x15}
    local a, n = ((s - 1) // 3) * 0x4000 + 0x540 + hi[s] * 256, 0
    while memory.read_u8(a + n, "PRG ROM") ~= 0xFF do n = n + 1 end
    W(0x22, n - 2)
    log:write(string.format("stage %d has %d screens\n", s, n))
  end
  for i = 1, play do
    W(0x51 + me, 0x11); W(0x5F + (v == 1 and 0x12 or 0), 0x80)
    if off then W(0x116, 0) end
    local p = {}
    if fire then
      W(0x51 + ai, 0x11); W(0x5F + (v == 0 and 0x12 or 0), 0x80)
      p["P2 B"] = true; p[(i // 40) % 2 == 0 and "P2 Up" or "P2 Down"] = true
    end
    joypad.set(p)
    local shot = shotn > 0 and i % shotn == 0
    if shot then client.invisibleemulation(false) end
    emu.frameadvance()
    if shot then client.screenshot(d .. string.format("shots/s%d%d_%05d.png", s, v, i)); client.invisibleemulation(true) end
    local c = R(0x47)
    if c == last then lag = lag + 1 end
    last = c
    local l = R(0x57 + ai)
    if l < prev then deaths = deaths + 1; W(0x57 + ai, 3); l = 3 end
    prev = l
    for _, m in ipairs(ax) do
      local q = R(m[1] + ai); local dq = q - m[4]; m[4] = q
      if dq ~= 0 and math.abs(dq) < 8 and (m[1] == 0x54 and v == 0) == false then
        local s1 = dq > 0 and 1 or -1
        if s1 == -m[2] and i - m[3] <= 30 then m[5] = m[5] + 1 end
        m[2], m[3] = s1, i
      end
    end
    local a, b = R(killp), R(killa)
    if a > pk1 then k1 = k1 + a - pk1 end; if b > pk2 then k2 = k2 + b - pk2 end; pk1, pk2 = a, b
    if R(0x23) == 3 then boss = boss + 1; if bosst == 0 then bosst = i end end
    if R(0x23) == 3 and os.getenv("BOSS") == "1" and i % 300 == 0 then
      log:write(string.format("  %d boss kind %d hp %d test $%02X%02X scroll %02X%02X %02X%02X | partner %d,%d pad %02X %02X aim %d tgt %d,%d\n", i, R(0x604), R(0x611), R(0x631), R(0x630), R(0x609), R(0x608), R(0x60B), R(0x60A),
        R(0x53 + ai), R(0x54 + ai), R(0x43), R(0x45), R(0x63), R(0x11D), R(0x11E)))
    end
    if trace > 0 and i % trace == 0 then
      local t = {}; for k = 0x116, 0x131 do t[#t + 1] = string.format("%02X", R(k)) end
      log:write(string.format("%5d st %d.%d ai %02X %02X,%02X pad %02X %02X | %s\n", i, R(0x21), R(0x23), R(0x51 + ai), R(0x53 + ai), R(0x54 + ai), R(0x43), R(0x45), table.concat(t, " ")))
    end
    if R(0x21) ~= s then cleared = i; break end
  end
  local fr = cleared > 0 and cleared or play
  log:write(string.format("stage %d partner %s: deaths %2d in %5d frames, kills partner %3d (player 1 %d), boss from %d for %d, cleared@%d, lag %.1f%%, turns/min y %d x %d\n",
    s, v == 0 and "jeep" or "heli", deaths, fr, k2, k1, bosst, boss, cleared, lag * 100 / fr,
    ax[1][5] * 3600 // fr, ax[2][5] * 3600 // fr)); log:flush()
end
if prof then for k = 0, 3 do log:write(string.format("  phase %d: avg %d max %d cycles\n", k, prof[k][1] // math.max(1, prof[k][2]), prof[k][3])) end end
log:close(); client.exit()
