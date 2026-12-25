-- Partner statistics. LV = stages (hex, "0 2 c"), SECS = seconds each (30), P1 = idle|walk (idle), ST = folder with L<stage>.State.
-- One line per stage: damage dealt by each hero is not known, so: enemy HP lost, kills, partner HP lost, lives, mean distance.
local M = dofile(os.getenv("SX") .. "/lib.lua")
local secs = tonumber(os.getenv("SECS") or "30")
for l in os.getenv("LV"):gmatch("%S+") do
  savestate.load(os.getenv("ST") .. "/L" .. l .. ".State")
  M.w16(0xFE40, 1); M.w16(0x1F24, 1)
  local dealt, kills, hurt, dist, n, still, lx = 0, 0, 0, 0, 0, 0, 0
  local st, tel = {}, 0
  for f = 1, secs * 60 do
    local h = {}
    for _, s in ipairs(M.SLOTS) do h[s] = (M.r16(s) & 1 == 1) and M.s16(s + 0x3E) or 0 end
    local ox = M.s16(0x7FE)
    local b = ""
    if os.getenv("P1") == "walk" then b = (f // 60) % 6 < 4 and "Right" or ((f // 8) % 2 == 0 and "A" or "") end
    M.adv(b, "", 1)
    for _, s in ipairs(M.SLOTS) do
      if M.r16(s) & 1 == 1 then
        local d = h[s] - M.s16(s + 0x3E)
        if d > 0 and d < 48 then
          if s == 0x7F8 then hurt = hurt + d elseif s ~= 0x77E and M.r16(s + 4) >= 0x8000 then dealt = dealt + d; if M.s16(s + 0x3E) <= 0 then kills = kills + 1 end end
        end
      end
    end
    local x = M.s16(0x7FE)
    if math.abs(x - ox) > 40 then tel = tel + 1 end
    dist = dist + math.abs(x - M.s16(0x784)); n = n + 1
    local k = string.format("%x", M.r16(0x820)); st[k] = (st[k] or 0) + 1
  end
  local s = ""
  for k, v in pairs(st) do if v > n / 25 then s = s .. k .. ":" .. (v * 100 // n) .. "% " end end
  M.p("%s: dealt %d kills %d hurt %d lives %d/%d dist %d teleports %d scroll %x 1f22 %d AI %d states %s", l, dealt, kills, hurt, M.r16(0x1FA2), M.r16(0x1FA4), dist // n, tel, M.r16(0x70), M.r16(0x1F22), M.r16(0xFE40), s)
  M.shot("A" .. l)
end
client.exit()
