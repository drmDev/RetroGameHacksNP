-- Partner bench. Env: BH_DIR, STAGES="1-1 1-2", PLAY=frames, JOIN=Select|P2 (P2 = Start on pad 2, idle:
-- the baseline for lag on the original). Player 1 is invincible and idles, or with BOT=1 aims and
-- fires like an average human (0.4 s to react, pauses), to see how the kills split (p1/p2). Writes ai.txt and shots/.
local d = os.getenv("BH_DIR") .. "/"
local play = tonumber(os.getenv("PLAY") or "2400")
local join = os.getenv("JOIN") == "P2" and "P2 Start" or "P1 Select"
client.speedmode(6400)
client.invisibleemulation(true)  -- no drawing except for the shots
local trace = os.getenv("TRACE")
local R = function(a) return memory.read_u8(a, "RAM") end
local W = function(a, v) memory.write_u8(a, v, "RAM") end
local function adv(n, p) for i = 1, n do joypad.set(p or {}); emu.frameadvance() end end
adv(420); adv(5, {["P1 Start"] = true}); adv(200); savestate.save(d .. "map.State")
local bot = os.getenv("BOT") == "1"
local kills = {[0] = 0, [1] = 0}
if bot then event.onmemoryexecute(function() local x = emu.getregister("X"); if kills[x] then kills[x] = kills[x] + 1 end end, 0xB112) end
local wait, burst, lx, ly = 0, 0, 0, 0
local function p1bot(i)
  local best, bx, by = 999
  for k = 0, 9 do
    local st, y = R(0x782 + k) % 128, R(0x764 + k)
    if st ~= 0 and st ~= 3 and st < 32 and y < 0xC0 then
      local v = math.abs(R(0x75A + k) - R(0x74)) + math.abs(y - R(0x76))
      if math.abs(R(0x75A + k) - lx) + math.abs(y - ly) < 12 then v = -1 end  -- stays on his target
      if v < best then best, bx, by = v, R(0x75A + k), math.min(y, 0x9A) end
    end
  end
  if not bx then return {} end
  if math.abs(bx - lx) > 24 and wait == 0 then wait = 24 end
  lx, ly = bx, by; burst = burst + 1; if burst > 60 then burst = 0; wait = 30 end
  if wait > 0 then wait = wait - 1; return {} end
  local p, dx, dy = {["P1 A"] = true}, bx - R(0x74), by - R(0x76)
  if dx > 4 then p["P1 Right"] = true elseif dx < -4 then p["P1 Left"] = true end
  if dy > 4 then p["P1 Down"] = true elseif dy < -4 then p["P1 Up"] = true end
  return p
end
local log = io.open(d .. "ai.txt", "w")
for s in os.getenv("STAGES"):gmatch("%S+") do
  local a, b = s:match("(%d)-(%d)")
  savestate.load(d .. "map.State"); emu.frameadvance()
  W(0xD2, tonumber(a)); W(0xD3, tonumber(b))
  adv(5, {["P1 Start"] = true})
  local n = 0
  while (R(0x6B) == 0 or R(0x1F) == 0) and n < 900 do adv(1); n = n + 1 end
  adv(60)
  local cf0, deaths, prev, lag, won, moved, roll, gren, fire, joined = R(0xCF), 0, 0, 0, 0, 0, 0, 0, 0, 0
  kills[0], kills[1] = 0, 0
  local px, gp, fc = R(0x98), 0, R(0x0B)
  local boss = os.getenv("BOSS") == "1"  -- BOSS=1: areas x-4, win the stage at once, log the boss fight
  local id = R(0xD2) * 8 + R(0xD3)
  for i = 1, play do
    if boss and i == 60 then W(0xCF, 0) end
    if boss and i % 200 == 0 then
      local t = {}; for k = 0, 14 do if R(0x73C + k) > 0 then t[#t + 1] = string.format("%d:%d-%d,%d-%d=%d", k, R(0x700 + k), R(0x71E + k), R(0x70F + k), R(0x72D + k), R(0x73C + k)) end end
      log:write(string.format("  %d 6E %02X CF %d/%d tx %02X,%02X tgt %02X lives %d x %02X | %s\n", i, R(0x6E), R(0xCF), R(0xD1), R(0x189), R(0x18A), R(0x18B), R(0xD5) - 0xF2, R(0x98), table.concat(t, " "))); log:flush()
    end
    if boss and R(0xD2) * 8 + R(0xD3) ~= id then log:write("  boss beaten at " .. i .. "\n"); break end
    W(0x9F, 0xC0)
    local p = bot and p1bot(i) or {}
    if i >= 5 and i < 9 then p[join] = true end
    joypad.set(p)
    local shot = i % 600 == 300
    if shot then client.invisibleemulation(false) end
    emu.frameadvance()
    if R(0x0B) == fc then lag = lag + 1 end  -- $0B steps once per finished game frame
    fc = R(0x0B)
    if trace and i % tonumber(trace) == 0 then
      local t = {}; for k = 0x180, 0x18F do t[#t + 1] = string.format("%02X", R(k)) end
      log:write(string.format("%4d x %02X cur %02X,%02X st %02X pad %02X ah %02X | %s\n", i, R(0x98), R(0x75), R(0x77), R(0x9C), R(0x30), R(0x36), table.concat(t, " ")))
    end
    local st, h = R(0x9C), R(0xD5)
    if h ~= 0xF2 then joined = joined + 1 end
    if st == 0x92 and prev ~= 0x92 and h ~= 0xF2 then deaths = deaths + 1 end
    if st == 0x91 and prev ~= 0x91 then roll = roll + 1 end
    prev = st
    if R(0x98) ~= px then moved = moved + 1; px = R(0x98) end
    local g = R(0xD8) * 256 + R(0xD9); if g < gp then gren = gren + 1 end; gp = g
    if R(0x30) >= 0x80 then fire = fire + 1 end
    if shot then client.screenshot(d .. "shots/" .. s .. "_" .. math.floor(i / 600) .. ".png"); client.invisibleemulation(true) end
    if R(0xCF) == 0 and won == 0 and not boss then won = i; break end
  end
  local sc = ""; for k = 0xE0, 0xE5 do sc = sc .. string.format("%d", (R(k) - 0xF2) % 256) end
  log:write(string.format("%s enemies %d->%d won@%d deaths %d joined %d moved %d%% fire %d%% rolls %d gren %d lag %d/%d score %s kills %d/%d\n",
    s, cf0, R(0xCF), won, deaths, joined, math.floor(moved * 100 / (won > 0 and won or play)), math.floor(fire * 100 / (won > 0 and won or play)), roll, gren, lag, (won > 0 and won or play), sc, kills[0], kills[1]))
  log:flush()
end
log:close(); client.exit()
