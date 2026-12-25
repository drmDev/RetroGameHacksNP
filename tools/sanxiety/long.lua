-- Stalemates: LV stages, SECS each; player 1 only walks (DIR) and both heroes keep their HP. Reports the longest time
-- with an enemy on the screen and no enemy hurt, what stood there, how far the stage got, and hangs (ticks stopped).
local M = dofile(os.getenv("SX") .. "/lib.lua")
for l in os.getenv("LV"):gmatch("%S+") do
  savestate.load(os.getenv("ST") .. "/L" .. l .. ".State"); M.w16(0xFE40, 1); M.w16(0x1F24, 1)
  local dir = l == "8" and "Left" or "Right"
  local idle, worst, what, kills, h = 0, 0, "", 0, {}
  local t0, stages, sc = M.r16(8), l, {}
  for f = 1, tonumber(os.getenv("SECS") or "80") * 60 do
    M.adv(f % 240 < 180 and dir or (f % 480 < 240 and "Up+" .. dir or "Down+" .. dir), "", 1)
    if f % 30 == 0 then M.w16(0x7BC, 0x30); M.w16(0x836, 0x30) end
    local any, hit, d = false, false, ""
    for _, s in ipairs(M.SLOTS) do
      if s > 0x7F8 then
        local v = (M.r16(s) & 1 == 1 and M.r16(s + 4) >= 0x8000) and M.s16(s + 0x3E) or 0
        if (h[s] or 0) > v then hit = true; if v <= 0 then kills = kills + 1 end end
        h[s] = v
        local x = M.r16(s + 6) - M.r16(0x70)
        if v > 0 and x > 0 and x < 256 then any = true; d = d .. string.format(" t%x st%x fl%x/%x dx%d dy%d dz%d hp%x", M.r16(s + 4), M.r16(s + 0x28), M.r16(s + 2), M.r16(s + 0x2C), M.r16(s + 6) - M.r16(0x7FE), M.r16(s + 10) - M.r16(0x802), M.r16(s + 8) - M.r16(0x800), v) end
      end
    end
    if hit or not any then idle = 0 else idle = idle + 1; if idle > worst then worst = idle; what = d .. string.format(" me st%x", M.r16(0x820)); if idle == 900 then M.shot("stale" .. l) end end end
    if f % 600 == 0 then sc[#sc + 1] = string.format("%x:%x,%x", M.r16(0x139C), M.r16(0x70), M.r16(0x74)) end
  end
  M.p("%s: kills %d ticks %d worst idle %ds |%s | %s", l, kills, (M.r16(8) - t0) & 0xFFFF, worst // 60, what, table.concat(sc, " "))
  M.shot("end" .. l)
end
client.exit()
