-- What the partner does in a fight. LV = stages (hex, "0 2 c"), SECS each (60), SEED = frames waited first (another fight),
-- ST = folder with L<stage>.State. Player 1 walks and never hits, so all damage is the partner's; both keep their HP.
-- SWAP=1: player 1 is Venom, the partner Spider-Man.
-- HUMAN=1: a second pad that walks and punches instead of the computer (also for the original ROM): to compare lost frames.
-- One line per stage: damage dealt, kills, hits he took, the most in a row (less than 1.5 s apart), worst = longest time with
-- an enemy on the screen and none hurt, share of time he lies or is hit, frames lost (a tick took longer than one).
local M = dofile(os.getenv("SX") .. "/lib.lua")
local V = os.getenv("SWAP") and 0x77E or 0x7F8
for l in os.getenv("LV"):gmatch("%S+") do
  savestate.load(os.getenv("ST") .. "/L" .. l .. ".State"); M.w16(0xFE40, 1); M.w16(0xFE62, 1); M.w16(0x1F24, 1)
  if os.getenv("SWAP") then M.w16(0x1F30, 0xFFFF) end
  local human = os.getenv("HUMAN"); if human then M.w16(0xFE40, 0) end
  M.adv("", "", 1 + tonumber(os.getenv("SEED") or "0"))
  local dir = l == "8" and "Left" or "Right"
  local dealt, kills, hits, row, most, last, idle, worst, down, what, h = 0, 0, 0, 0, 0, -999, 0, 0, 0, "", {}
  local n, t0, mine = tonumber(os.getenv("SECS") or "60") * 60, M.r16(8), M.s16(V + 0x3E)
  for f = 1, n do
    M.adv(f % 240 < 180 and dir or (f % 480 < 240 and "Up+" .. dir or "Down+" .. dir), human and (f % 4 < 2 and "A" or f % 60 < 20 and dir or "") or "", 1)
    local hp = M.s16(V + 0x3E)
    if hp < mine then hits = hits + 1; row = f - last < 90 and row + 1 or 1; last = f; if row > most then most = row end end
    if f % 30 == 0 then M.w16(0x7BC, 0x30); M.w16(0x836, 0x30); hp = 0x30 end
    mine = hp
    local s = M.r16(V + 0x28); if s == 0x36 or s == 0x3C or s == 0x38 or s == 0x3A then down = down + 1 end
    local any, hit, d = false, false, ""
    for _, s in ipairs(M.SLOTS) do if s > 0x7F8 then
      local v = (M.r16(s) & 1 == 1 and M.r16(s + 4) >= 0x8000) and M.s16(s + 0x3E) or 0
      local c = (h[s] or 0) - v
      if c > 0 and c < 48 then hit = true; dealt = dealt + c; if v <= 0 then kills = kills + 1 end end
      h[s] = v
      local x = M.r16(s + 6) - M.r16(0x70)
      if v > 0 and x > 0 and x < 256 then any = true; d = d .. string.format(" t%x st%x fl%x/%x dx%d dy%d dz%d", M.r16(s + 4), M.r16(s + 0x28), M.r16(s + 2), M.r16(s + 0x2C), M.s16(s + 6) - M.s16(V + 6), M.s16(s + 10) - M.s16(V + 10), M.s16(s + 8) - M.s16(V + 8)) end
    end end
    if hit or not any then idle = 0 else idle = idle + 1; if idle > worst then worst = idle; what = d .. string.format(" me st%x", s) end end
  end
  M.p("%2s dealt %4d kills %2d hits %2d row %2d worst %2d down %2d%% lost %4d at %x:%x |%s", l, dealt, kills, hits, most, worst // 60, down * 100 // n, n - ((M.r16(8) - t0) & 0xFFFF), M.r16(0x139C), M.r16(0x70), what)
  M.shot("A" .. l)
end
client.exit()
