-- PASS/FAIL of the co-op standard (tools/common/bizhawk/coop_rules.lua, R1-R11; R=R5 runs one) and of this game's own rules.
-- PART = std | own | pit | door | rescue | scroll | out | room | roomout | title. ST = folder with title.State, L0.State, L2.State (start.lua, from the PATCHED ROM).
-- SWAP=1: player 1 is Venom. Where a fight is needed the test brings its own enemies: a fresh stage has none.
local M = dofile(os.getenv("SX") .. "/lib.lua")
local AI, COOP, S, V = 0xFE40, 0xFE62, 0x77E, 0x7F8
local fails = 0
local function ok(c, ...) if not c then fails = fails + 1 end; M.p("%s %s", c and "PASS" or "FAIL", string.format(...)) end
local function load(n) savestate.load(os.getenv("ST") .. "/" .. n .. ".State"); M.adv("", "", 2); M.w16(AI, 1); M.w16(COOP, 1); if os.getenv("SWAP") then M.w16(0x1F30, 0xFFFF) end end
local function rec(p) return ((p == 1) == (M.r16(0x1F30) < 0x8000)) and S or V end
local function lives(p) return rec(p) == S and 0x1FA2 or 0x1FA4 end
local function clear() for _, s in ipairs(M.SLOTS) do if s > V then M.w16(s, 0) end end end
local function on(p) return M.r16(0x1F22) ~= 0 and M.r16(lives(p)) > 0 or M.r16(0x1F22) == 0 and M.r16(0x1F26) == rec(p) and M.r16(0x77C) < 0x8000 end
local function hp(p, n) M.w16(rec(p) + 0x3E, n) end
-- walk player 1 on until enemies are there
local function fight() for _ = 1, 900 do
  for _, s in ipairs(M.SLOTS) do if s > V and M.r16(s) & 1 == 1 and M.r16(s + 4) >= 0x8000 and M.r16(s + 0x28) ~= 0 then return end end
  hp(1, 0x30); hp(2, 0x30); M.adv("Right", "", 1) end end
-- one life lost as the game does it: 1 HP left and the enemies (who can't die) keep coming
local function kill(p)
  local n0 = M.r16(lives(1)) * 100 + M.r16(lives(2)); local done = 0
  for f = 1, 3000 do
    if done == 0 then
      hp(3 - p, 0x30); if M.r16(rec(p) + 0x3E) > 1 and M.r16(rec(p) + 0x3E) < 0x40 then hp(p, 1) end
      local any = false
      for _, s in ipairs(M.SLOTS) do if s > V and M.r16(s) & 1 == 1 and M.r16(s + 4) >= 0x8000 then any = true
        if M.r16(s + 0x3E) > 0 then M.w16(s + 0x3E, 0x28) end end end
      M.adv(any and "" or "Right", "", 1)
    else M.adv("", "", 1) end
    if M.r16(lives(1)) * 100 + M.r16(lives(2)) ~= n0 then done = done + 1; if done > 150 then return end end
  end
end
local function nextstage()
  local s = M.r16(0x139C); M.w16(0x77C, 0x4000)
  for _ = 1, 60 do M.adv("", "", 40); if M.r16(0x139C) ~= s and M.r16(rec(1) + 0x28) == 2 and M.r16(0x77C) == 0 and M.r16(0xFE60) == 0 then break end; M.adv("Start", "", 3) end
end
local part = os.getenv("PART")
if part == "std" then
  load("L0")
  fight()
  local G = {log = function(l) M.p("%s", l) end, full = 3, least = 1, near = 0x30}
  function G.run(n, a, b) M.adv((a or ""):gsub("Select", "Down+Start"), b or "", n) end
  function G.human() return M.r16(AI) == 0 end
  G.on = on
  function G.lives(p) return M.r16(lives(p)) end
  function G.setlives(p, n) M.w16(lives(p), n) end
  G.kill = kill
  function G.pos(p) return M.r16(rec(p) + 6), M.r16(rec(p) + 10) end
  function G.away() -- alone, both on their feet; he to the edge that is further off
    clear(); for _ = 1, 200 do clear(); M.adv("", "", 1); if M.r16(rec(2) + 0x28) == 2 and M.r16(rec(1) + 0x28) == 2 then break end end
    local x, sc = M.r16(rec(1) + 6), M.r16(0x70)
    M.w16(rec(2) + 6, x - sc > 0x80 and sc + 0x10 or sc + 0xF0)
  end
  function G.camera() return M.r16(0x70) end
  function G.over() return M.r16(0x77C) & 0x8000 ~= 0 or M.r16(rec(1) + 0x28) == 0x42 and M.r16(lives(1)) == 0 and M.r16(0x1F22) == 0 end
  G.nextstage = nextstage
  function G.safe() for p = 1, 2 do local h = M.r16(rec(p) + 0x3E); if h > 0 and h < 0x40 then hp(p, 0x30) end end end
  dofile(os.getenv("SX") .. "/../common/bizhawk/coop_rules.lua")(G)
elseif part == "own" then
  load("L0"); clear()
  M.adv("Down", "", 10); M.adv("Down+Start", "", 5); M.adv("", "", 30); ok(M.r16(0xFE60) == 0, "Down + Start does not pause")
  M.adv("Start", "", 5); M.adv("", "", 60); ok(M.r16(0xFE60) ~= 0 and M.r16(AI) == 1, "pad 1 Start pauses")
  M.adv("Start", "", 5); M.adv("", "", 60); ok(M.r16(0xFE60) == 0, "and goes on")
  M.adv("", "Start", 5); M.adv("", "", 60); ok(M.r16(0xFE60) == 0 and M.r16(AI) == 0, "pad 2 Start: human, no pause")
  M.adv("", "A", 5); M.adv("", "", 30); M.adv("Start", "", 5); M.adv("", "", 60); ok(M.r16(0xFE60) ~= 0, "two humans: pad 1 pauses")
  M.adv("Start", "", 5); M.adv("", "", 60); M.adv("", "Start", 60); M.adv("", "", 30); ok(M.r16(AI) == 1 and M.r16(0xFE60) == 0, "pad 2 Start held long: one switch")
  M.adv("", "A+Right", 30); ok(M.r16(AI) == 1, "other buttons of pad 2 do nothing")
  M.w16(rec(2) + 6, M.r16(0x70) + 0x10); local d = M.r16(rec(1) + 6) - M.r16(rec(2) + 6); M.adv("Mode", "", 4); M.adv("", "", 8)
  ok(d > 0x30 and math.abs(M.r16(rec(1) + 6) - M.r16(rec(2) + 6)) < 0x18, "Mode calls him too (%d away)", d)
elseif part == "pit" then -- only the bridge has holes; one is at x $140, depth $1A0
  load("L2"); clear()
  local function drop(p) local r = rec(p); M.w16(r + 6, 0x140); M.w16(r + 10, 0x1A0); M.w16(r + 8, M.r16(0x13B0) - 6); M.w16(r + 2, M.r16(r + 2) & 0x7FFF) end
  local l1, l2 = M.r16(lives(1)), M.r16(lives(2)); drop(2)
  local low = 0; for _ = 1, 60 do M.adv("", "", 1); low = math.max(low, M.r16(rec(2) + 8)) end
  ok(M.r16(lives(2)) == l2 and M.r16(rec(2) + 0x28) ~= 0x42 and M.r16(rec(2) + 0x3E) > 0 and M.r16(rec(2) + 8) <= M.r16(0x13B0) and math.abs(M.r16(rec(1) + 6) - M.r16(rec(2) + 6)) < 0x18,
    "a pit costs him no life, he is back beside player 1 (fell to %x, floor %x)", low, M.r16(0x13B0))
  drop(1); for _ = 1, 400 do clear(); M.adv("", "", 1) end
  ok(M.r16(lives(1)) == l1 - 1 and M.r16(lives(2)) == l2, "but player 1 one (%d>%d)", l1, M.r16(lives(1)))
  load("L2"); clear(); M.w16(AI, 0); l2 = M.r16(lives(2)); drop(2); for _ = 1, 400 do clear(); M.adv("", "", 1) end
  ok(M.r16(lives(2)) == l2 - 1, "and a human player 2 too (%d>%d)", l2, M.r16(lives(2)))
elseif part == "door" then -- the woods, the mall and the vents: Up/Down at a door
  -- he stands off in depth: the two fell out of step there and the screen stayed black ($20DC stays negative)
  for _, d in ipairs({{"L4", 0x300, 0x100, "Up"}, {"La", 0x57C, 0x100, "Up"}, {"Lc", 0x280, 0x100, "Up"}, {"Lc", 0x1D0, 0x11D, "Down"}}) do
    for _, ai in ipairs({1, 0}) do
      load(d[1]); M.w16(AI, ai); clear()
      if d[2] - M.r16(0x70) > 0xF0 then for _ = 1, 900 do clear(); M.adv("Right", "", 1); if M.r16(rec(1) + 6) >= d[2] then break end end end
      local function at(p) M.w16(rec(p) + 6, d[2]); M.w16(rec(p) + 10, d[3]) end
      local room = M.r16(0x2012); for _ = 1, 120 do at(1); clear(); M.adv("", "", 1); if M.r16(rec(1) + 0x28) == 2 then break end end; at(1); for _, a in ipairs({6, 8, 10}) do if ai == 1 then M.w16(rec(2) + a, M.r16(rec(1) + a) + (a == 10 and 0x18 or 0)) end end; M.adv(d[4], "", 20)
      if ai == 0 then ok(M.r16(0x2012) == room, "%s: two humans, one at the door: it stays shut", d[1]); at(1); at(2); M.adv(d[4], d[4], 20) end
      for _ = 1, 600 do M.adv("", "", 1); if M.r16(0x2014) >= 0x8000 and M.r16(rec(1) + 0x28) == 2 and M.r16(rec(1) + 2) >= 0x8000 then break end end
      M.adv("", "", 60)
      ok(M.r16(0x2012) ~= room and M.r16(0x20DC) == 0 and M.r16(0x1F22) == 1 and M.r16(rec(2) + 2) >= 0x8000 and M.r16(rec(1) + 2) >= 0x8000 and math.abs(M.r16(rec(1) + 6) - M.r16(rec(2) + 6)) < 0x80,
        "%s %s: %s through the door (room %x>%x, at %x and %x)", d[1], d[4], ai == 1 and "he comes along" or "two humans go", room, M.r16(0x2012), M.r16(rec(1) + 6), M.r16(rec(2) + 6))
      M.shot(d[1] .. d[4] .. ai)
    end
  end
elseif part == "rescue" then -- player 1 is held (state $38): the target has to be an enemy at him, not the nearest
  local n, other, good = 0, 0, 0
  for _, l in ipairs({"L6", "L14", "L1e"}) do load(l); fight()
    for _ = 1, 60 do
      for _ = 1, 10 do hp(1, 0x30); hp(2, 0x30); M.adv("", "", 1) end
      local function gap() local t = M.r16(0xFE6E); return t ~= 0 and math.abs(M.r16(t + 6) - M.r16(rec(1) + 6)) or nil end
      local id, g0 = memorysavestate.savecorestate(), gap(); for _ = 1, 6 do M.w16(rec(1) + 0x28, 0x38); M.adv("", "", 1) end; local g1, any = gap(), false
      for _, s in ipairs(M.SLOTS) do if s > V and M.r16(s) & 1 == 1 and M.r16(s + 4) >= 0x8000 and M.s16(s + 0x3E) > 0 and M.r16(s + 0x28) == 4 and math.abs(M.r16(s + 6) - M.r16(rec(1) + 6)) < 0x28 then any = true end end
      if any and g1 then n = n + 1; if g0 and g0 > 0x30 then other = other + 1 end; if g1 <= 0x34 then good = good + 1 end end
      memorysavestate.loadcorestate(id); memorysavestate.removestate(id)
    end
  end
  ok(n > 20 and good >= n * 0.9, "player 1 held: he goes for the one at him (%d of %d; in %d he was at another)", good, n, other)
elseif part == "scroll" then -- he appears (state 0), dies ($42) or comes back (4) while player 1 walks on: the screen goes along
  for _, l in ipairs({"L10", "L14", "L1a"}) do for _, st in ipairs({0, 4, 0x42}) do load(l); clear(); local a = M.r16(0x70)
    for _ = 1, 200 do clear(); hp(1, 0x30); M.w16(rec(2) + 0x28, st); M.adv("Right", "", 1) end
    ok(M.r16(0x70) > a, "%s, partner in state %x: the screen follows player 1 (%x>%x)", l, st, a, M.r16(0x70)) end end
elseif part == "out" then
  load("L0"); fight(); M.w16(lives(2), 1); kill(2); M.adv("", "", 60); M.shot("out")
  ok(M.r16(0x1F22) == 0 and M.r16(lives(2)) == 0, "out: see out.png, his 0 has to be there")
elseif part == "room" or part == "roomout" then -- the secret room of stage 1
  load("L0"); clear(); M.w16(0x13DE, rec(1) == S and 0 or 2); M.w16(0x77C, 0x2024)
  local function wait(n) for _ = 1, 1800 do M.adv("", "", 1); if M.r16(0x139C) == n and M.r16(0x77C) == 0 and M.r16(0x2132) ~= 0 and M.r16(rec(1) + 2) >= 0x8000 and M.r16(rec(1) + 0x28) == 2 then break end end M.adv("", "", 30) end
  wait(0x24); M.shot("room")
  if part == "room" then local x = M.r16(rec(1) + 6); M.adv("Left", "", 20); ok(M.r16(0x139C) == 0x24 and M.r16(rec(1) + 6) ~= x, "secret room: pad 1 plays")
    M.adv("Down+Start", "", 5); M.adv("", "", 30); ok(M.r16(0x1F22) == 0 and M.r16(0xFE60) == 0, "no call in there")
    M.w16(0x77C, 0x4000); wait(0)
    ok(M.r16(0x1F22) == 1 and M.r16(rec(2) + 0x3E) > 0 and M.r16(rec(2) + 2) >= 0x8000, "outside he is there again (hp %x)", M.r16(rec(2) + 0x3E)); M.shot("back")
  else M.w16(lives(1), 1); M.w16(lives(2), 1); hp(1, 1)
    local over; for _ = 1, 2400 do local h = M.r16(rec(1) + 0x3E); if h > 1 and h < 0x40 then hp(1, 1) end M.adv("", "", 1); if M.r16(0x77C) & 0x8000 ~= 0 then over = true break end end
    M.adv("", "", 500); ok(over and M.r16(0x2132) == 0, "player 1 out in there: game over (stage %x, in play %x)", M.r16(0x139C), M.r16(0x2132)); M.shot("over") end
else
  for _, hero in ipairs({0, 1}) do
    load("title"); M.w16(AI, 0)
    M.adv("Down", "", 5); M.adv("", "", 40); M.adv("Start", "", 5); M.adv("", "", 120)
    if hero == 1 then M.adv("Down", "", 5); M.adv("", "", 30) end
    M.shot("pick" .. hero); M.adv("Start", "", 5)
    for _ = 1, 30 do M.adv("", "", 40); if M.r16(S) & 1 == 1 and M.r16(0x7A6) == 2 then break end; M.adv("Start", "", 3) end
    M.adv("", "", 120)
    ok(M.r16(AI) == 1 and M.r16(0x1F22) == 1, "hero %d: computer on, two players", hero)
    local me, he = hero == 0 and S or V, hero == 0 and V or S
    local x = M.r16(me + 6); M.adv("Right", "", 20)
    ok(M.r16(me + 6) > x + 15, "hero %d: pad 1 moves him (%x>%x)", hero, x, M.r16(me + 6))
  end
  load("title"); M.w16(AI, 0); M.adv("Start", "", 5); M.adv("", "", 60); M.adv("Start", "", 5)
  for _ = 1, 30 do M.adv("", "", 40); if M.r16(S) & 1 == 1 and M.r16(0x7A6) == 2 then break end; M.adv("Start", "", 3) end
  ok(M.r16(AI) == 0 and M.r16(COOP) == 0 and M.r16(0x1F22) == 0, "one player game: no computer")
end
M.p("%s %s", part, fails == 0 and "done" or fails .. " FAILED")
client.exit()
