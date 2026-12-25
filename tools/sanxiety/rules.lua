-- Checks the hack's rules (PASS/FAIL). ST = folder with title.State and L0.State (stage 1). PART = title | play.
local M = dofile(os.getenv("SX") .. "/lib.lua")
local AI, S, V = 0xFE40, 0x77E, 0x7F8
local function ok(c, ...) M.p("%s %s", c and "PASS" or "FAIL", string.format(...)) end
local function load(n) savestate.load(os.getenv("ST") .. "/" .. n .. ".State"); M.adv("", "", 2) end
local function play() load("L0"); M.w16(AI, 1); M.w16(0x1F24, 1); for _, s in ipairs(M.SLOTS) do if s > V then M.w16(s, 0) end end end
if os.getenv("PART") == "title" then
  for _, hero in ipairs({0, 1}) do
    load("title")
    M.adv("Down", "", 5); M.adv("", "", 40); M.adv("Start", "", 5); M.adv("", "", 60); M.shot("menu" .. hero)
    M.adv("", "", 60)
    if hero == 1 then M.adv("Down", "", 5); M.adv("", "", 30) end
    M.shot("pick" .. hero)
    M.adv("Start", "", 5)
    for i = 1, 30 do M.adv("", "", 40); if M.r16(S) & 1 == 1 and M.r16(0x7A6) == 2 then break end; M.adv("Start", "", 3) end
    M.adv("", "", 120)
    ok(M.r16(AI) == 1 and M.r16(0x1F22) == 1, "hero %d: computer on, two players (AI %d, 1f22 %d, 1f30 %x)", hero, M.r16(AI), M.r16(0x1F22), M.r16(0x1F30))
    local me, he = hero == 0 and S or V, hero == 0 and V or S
    local x, y = M.r16(me + 6), M.r16(he + 6)
    M.adv("Right", "", 20)
    ok(M.r16(me + 6) > x + 15 and M.r16(he + 6) < y + 15, "hero %d: pad 1 moves him (%x>%x), other %x>%x", hero, x, M.r16(me + 6), y, M.r16(he + 6))
    M.shot("game" .. hero)
  end
  load("title"); M.adv("Start", "", 5); M.adv("", "", 60); M.adv("Start", "", 5)
  for i = 1, 30 do M.adv("", "", 40); if M.r16(S) & 1 == 1 and M.r16(0x7A6) == 2 then break end; M.adv("Start", "", 3) end
  ok(M.r16(AI) == 0 and M.r16(0x1F22) == 0, "one player game: no computer")
else
  play(); M.adv("Left", "", 60); M.adv("", "", 60)
  ok(math.abs(M.r16(S + 6) - M.r16(V + 6)) < 0x48, "he follows")
  M.adv("", "A", 3); ok(M.r16(AI) == 0, "pad 2 button: human")
  M.adv("", "", 5); local x = M.r16(V + 6); M.adv("", "Right", 20); ok(M.r16(V + 6) > x + 10, "pad 2 moves him")
  M.adv("", "", 5); M.adv("", "Start", 5); M.adv("", "", 30)
  ok(M.r16(AI) == 0 and M.r16(0xFE60) ~= 0, "pad 2 Start tapped: pause, still human (AI %d, pause %x)", M.r16(AI), M.r16(0xFE60))
  M.adv("", "Start", 5); M.adv("", "", 60); ok(M.r16(0xFE60) == 0, "Start again: game goes on")
  M.adv("", "Start", 170); M.adv("", "", 60)
  ok(M.r16(AI) == 1 and M.r16(0xFE60) == 0, "pad 2 Start held: computer, not paused (AI %d, pause %x)", M.r16(AI), M.r16(0xFE60))
  M.adv("Start", "", 5); M.adv("", "", 60); ok(M.r16(0xFE60) ~= 0 and M.r16(AI) == 1, "pad 1 Start pauses")
  M.adv("Start", "", 5); M.adv("", "", 60); ok(M.r16(0xFE60) == 0, "and goes on")
  play(); M.w16(V + 6, M.r16(0x70) + 8); M.w16(S + 6, 0x230); M.w16(V + 8, 0x140); M.adv("", "", 400)
  ok(math.abs(M.r16(S + 6) - M.r16(V + 6)) < 0x48, "stranded partner comes back (dx %d)", M.r16(S + 6) - M.r16(V + 6))
  -- lives: kill through the game's own hits, so use a fight
  savestate.load(os.getenv("ST") .. "/L0.State"); M.w16(AI, 1); M.w16(0x1FA4, 1); M.w16(V + 0x3E, 1)
  for i = 1, 40 do M.adv("", "", 60); M.w16(S + 0x3E, 0x30); if M.r16(0x1F22) == 0 then break end end
  ok(M.r16(0x1F22) == 0 and M.r16(0x77C) & 0x8000 == 0, "partner out: player 1 plays on (lives %d/%d, 77c %x)", M.r16(0x1FA2), M.r16(0x1FA4), M.r16(0x77C))
  M.w16(S + 0x3E, 0x30); M.w16(0x77C, 0x2002)
  for i = 1, 40 do M.adv("", "", 40); if M.r16(0x139C) == 2 and M.r16(0x7A6) == 2 then break end; M.adv("Start", "", 3) end
  M.adv("", "", 60)
  ok(M.r16(0x1F22) == 1 and M.r16(0x1FA4) == 2 and M.r16(V + 2) >= 0x8000 and M.r16(V + 0x3E) == 0x30, "next stage: he is back (1f22 %d lives %d hp %x)", M.r16(0x1F22), M.r16(0x1FA4), M.r16(V + 0x3E)); M.shot("back")
  savestate.load(os.getenv("ST") .. "/L0.State"); M.w16(AI, 1); M.w16(0x1FA2, 1); M.w16(S + 0x3E, 1)
  local over = false
  for i = 1, 1200 do M.adv("", "", 1); M.w16(V + 0x3E, 0x30); if M.r16(0x77C) & 0x8000 ~= 0 then over = true; break end end
  ok(over, "player 1 out: game over"); M.adv("", "", 300); M.shot("over")
end
client.exit()
