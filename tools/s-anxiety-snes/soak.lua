-- Does the game survive? Scenario for play.lua, FROM = S.State of start.lua. Player 1 mashes every button (SEED) for SECS (30), then
-- the end of the stage is triggered (the last one: the ending): PASS = no error screen, no standstill, the next stage starts with both heroes in play.
local crash, g = false, 0
event.on_bus_exec(function() crash = true end, 0x82BE4E)
event.on_bus_exec(function() g = g + 1 end, 0x81D405)
math.randomseed(tonumber(os.getenv("SEED") or "1"))
local b = {"Right", "Right+Y", "Y", "Left", "Up", "Down", "B+Right", "Right", "A", "Select", "R", "L", "X", "Right+Up", "Y"}
local ev, was, path = 0, rd16(0x15A2), ""
local st, p, still, worst = rd16(0x15A2), "", 0, 0
for f = 1, tonumber(os.getenv("SECS") or "30") * 60 do
  if f % 12 == 1 then p = b[math.random(#b)] end
  local q = g; run(1, p); still = g == q and rd16(0x9A2) == 0 and still + 1 or 0; worst = math.max(worst, still)
  if f % 30 == 0 then for _, r in ipairs{0x9A4, 0xA1D} do local h = rd16(r + 0x3D); if h > 0 and h < 200 then wr16(r + 0x3D, 48) end end end
  if rd16(0x9A2) ~= ev or rd16(0x15A2) ~= was then ev, was = rd16(0x9A2), rd16(0x15A2); path = path .. string.format(" %d:%X/%X", f // 60, was, ev) end
  if crash then break end
end
st = rd16(0x15A2)
local moved = rd16(0x5B); wr16(0x9A2, 0x4000); local q, nx = g, rd16(0x15A8)
for i = 1, 900 do run(4, i % 8 == 0 and "Start" or nil); if rd16(0x15A2) ~= st and rd16(0x9A2) == 0 and rd16(0x9CB) == 2 then break end; if crash then break end end
run(60); shot("next")
log((not crash and worst < 200 and (nx == 0xFFFF or rd16(0x15A2) == nx and rd16(0x1A0D) == 1)) and "PASS" or "FAIL", string.format("stage %02X scroll %X crash %s longest stop %d next %X (%X) two %d ai %d states %X/%X, on the way (second:stage/event)%s", st, moved, tostring(crash), worst, rd16(0x15A2), nx, rd16(0x1A0D), rd16(0x1D00), rd16(0x9CB), rd16(0xA44), path))
