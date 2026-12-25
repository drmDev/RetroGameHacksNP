-- Checks the title's stage select (PASS/FAIL). ST = folder with title.State made from the PATCHED ROM (start.lua BOOT=1).
-- PART = menu (choice, wrap, password, demo) or a list of places in the stage order ("0 1 2"), started with TWO=1 as a
-- two player game, else one player.
local M = dofile(os.getenv("SX") .. "/lib.lua")
local ORDER = {0, 2, 4, 0x1A, 6, 8, 0x1C, 0xA, 0xC, 0x1E, 0xE, 0x10, 0x20, 0x12, 0x14, 0x22, 0x16, 0x18}
local two, part = os.getenv("TWO"), os.getenv("PART")
local function ok(c, ...) M.p("%s %s", c and "PASS" or "FAIL", string.format(...)) end
local function load() savestate.load(os.getenv("ST") .. "/title.State"); M.adv("", "", 5) end
local function tap(b, n) M.adv(b, "", 4); M.adv("", "", n or 8) end
if part == "menu" then
  load(); M.shot("title"); local good = true
  for i = 1, 18 do
    good = good and M.r16(0x139C) == ORDER[i]
    if i == 13 or i == 5 then M.shot("place" .. i) end
    tap("Right")
  end
  ok(good, "Right goes through the stages in order"); ok(M.r16(0x139C) == 0, "Right on the last one: stage 1")
  tap("Left"); ok(M.r16(0x139C) == 0x18, "Left on stage 1: the last one"); M.shot("last")
  tap("Down"); ok(M.r16(0x139C) == 0x18 and M.r16(0xE502) == 1, "Down moves the choice, not the stage")
  tap("Down"); tap("Start", 30)
  for i, v in ipairs({0x03, 0x02, 0x02, 0x0F, 0x0C, 0x07}) do memory.write_u8(0xFF2156 + i - 1, v, "M68K BUS") end   -- DCCPMH
  tap("Up"); tap("Down"); M.shot("password"); tap("Start", 200); M.shot("afterpw")
  ok(M.r16(0x139C) == 6, "password DCCPMH: stage 6 is chosen (%x)", M.r16(0x139C))
  tap("Right"); ok(M.r16(0x139C) == 8, "Right goes on from there")
  load(); tap("Right"); tap("Right")
  local seen = false
  for _ = 1, 200 do M.adv("", "", 60); if M.r16(0x139C) ~= 4 then seen = true end; if seen and M.r16(0x139C) == 4 then break end end
  M.adv("", "", 300); ok(M.r16(0x139C) == 4, "after a demo the choice is still there (demo seen: %s)", tostring(seen)); M.shot("demo")
else
  for n in part:gmatch("%S+") do
    local L = ORDER[n + 1]
    load(); for _ = 1, n do tap("Right") end
    if two then tap("Down") end
    M.adv("Start", "", 5); M.adv("", "", 90); M.adv("Start", "", 5)
    local got = false
    for _ = 1, 60 do
      M.adv("", "", 40)
      if M.r16(0x77E) & 1 == 1 and M.r16(0x780) >= 0x8000 and M.r16(0x139C) == L and M.r16(0x7A6) == 2 and M.r16(0x77C) == 0 then got = true; break end
      M.adv("Start", "", 3)
    end
    M.adv("", "", 120)
    if M.r16(0xFE60) ~= 0 then M.adv("Start", "", 5); M.adv("", "", 60) end   -- the last Start came too late: paused
    M.shot("s" .. n); local mode = M.r16(0x1F24); local help = ""; for i = 0, 4 do help = help .. M.r16(0x20DE + 2 * i) end; help = help .. ", selected " .. M.r16(0x20D4) // 2
    local pick = M.r16(0x20D4); local hok = help:sub(1, 5) == "00000" or M.r16(0x20DE + pick) > 0
    local x = M.r16(0x784); M.adv("Right", "", 40)
    local moved = M.r16(0x784) ~= x
    M.adv("", "", 5)
    M.w16(0x7BC, 0x30)
    -- and the stage's end leads to the next one
    M.w16(0x77C, 0x4000); local nx = M.r16(0x13A2)
    for _ = 1, 60 do M.adv("", "", 40); M.w16(0x7BC, 0x30); if M.r16(0x139C) == nx and M.r16(0x7A6) == 2 and M.r16(0x77C) == 0 then break end; M.adv("Start", "", 3) end
    ok(got and moved and hok and (two ~= nil) == (mode ~= 0) and (n + 0 == 17 or M.r16(0x139C) == ORDER[n + 2]),
      "place %d: stage %x starts, plays (moved %s, lives %d, helpers %s), next %x", n + 1, L, tostring(moved), M.r16(0x1FA2), help, M.r16(0x139C))
  end
end
client.exit()
