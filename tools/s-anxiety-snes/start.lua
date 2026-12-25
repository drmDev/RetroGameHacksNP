-- Scenario for play.lua on the PATCHED ROM: starts a two player game at a stage by the title's own buttons, from a savestate of the
-- title menu at stage 1 (FROM; without it: from power-on, which also writes menu.State). Env: PLACE = 1..18 in playing order (default 1),
-- HERO=2 picks Venom, ONE=1 a one player game. Writes S.State, S.png when both heroes can move; PASS/FAIL of the stage in play.log.
local ORDER = {0, 2, 4, 0x1A, 6, 8, 0x1C, 0xA, 0xC, 0x1E, 0xE, 0x10, 0x20, 0x12, 0x14, 0x22, 0x16, 0x18}
local place, one = tonumber(os.getenv("PLACE") or "1"), os.getenv("ONE")
if not os.getenv("FROM") then
  for i = 1, 1500 do run(1, i % 60 < 6 and i < 1400 and "Start" or nil) end
  run(4, "Start"); run(150); save("menu")
end
for _ = 1, place - 1 do run(3, "Right"); run(9) end
if not one then run(4, "Down"); run(16) end
shot("title"); run(4, "Start"); run(30)
if os.getenv("HERO") then run(4, "Down"); run(16) end
local g = 0; event.on_bus_exec(function() g = g + 1 end, 0x81D405)
run(4, "Start")
for i = 1, 800 do run(4, i % 8 == 0 and "Start" or nil); if g > 60 then break end end
for _ = 1, 600 do run(1); if rd16(0x9CB) == 2 and rd16(0xA44) == 2 or one and g > 200 then break end end
run(30); save("S"); shot("S")
local h = {}; for i = 0, 8, 2 do h[#h + 1] = rd16(0x1BC5 + i) end
log(rd16(0x15A2) == ORDER[place] and g > 60 and "PASS" or "FAIL", "place", place, "stage", string.format("%02X", rd16(0x15A2)),
  "computer", rd16(0x1D00), "two", rd16(0x1A0D), "swapped", rd16(0x1A1B), "lone", string.format("%X", rd16(0x1A11)), "helpers", table.concat(h, " "))
