-- PASS/FAIL of the co-op standard (tools/common/bizhawk/coop_rules.lua); R=R5 runs one. Scenario for play.lua:
-- FROM = S.State of start.lua (stage 1, either hero), from the PATCHED ROM.
local AI, S, V = 0x1D00, 0x9A4, 0xA1D
local function rec(p) return ((p == 1) == (rd16(0x1A1B) < 0x8000)) and S or V end
local function lv(p) return rec(p) == S and 0x1A89 or 0x1A8B end
local G = {log = log, run = run, full = rd16(0x1AE1), least = 1}
function G.human() return rd16(AI) == 0 end
function G.on(p) if rd16(0x1A0D) ~= 0 then return rd16(lv(p)) > 0 end return rd16(0x1A11) == rec(p) and rd16(0x9A2) < 0x8000 end
function G.lives(p) return rd16(lv(p)) end
function G.setlives(p, n) wr16(lv(p), n) end
function G.pos(p) return rd16(rec(p) + 6), rd16(rec(p) + 10) end
function G.camera() return rd16(0x5B) + rd16(0x5F) end
function G.over() return rd16(0x9A2) & 0x8000 ~= 0 end
local function hp(p, n) local a = rec(p) + 0x3D; if rd16(a) > 0 and rd16(a) < 200 then wr16(a, n) end end
function G.safe() hp(1, 48); hp(2, 48) end
function G.away() local x = G.pos(1); wr16(rec(2) + 6, rd16(0x5B) + (x - rd16(0x5B) > 128 and 20 or 236)) end
-- p has 1 health; player 1 walks into the enemies, who can't be beaten
function G.kill(p)
  local function l() return G.lives(1) * 100 + G.lives(2) end
  local n0, done = l(), 0
  for _ = 1, 4000 do
    if done == 0 then hp(p, 1) end
    hp(3 - p, 48)
    local bd, DX, DZ = 9999, 0, 0
    local x, z = G.pos(1)
    for a = 0xA96, 0x14FB, 0x79 do
      if rd(a) & 1 == 1 and rd16(a + 4) >= 0x8000 and rd16(a + 0x3D) > 0 and rd16(a + 0x3D) < 0x8000 then
        local dx, dz = rd16(a + 6) - x, rd16(a + 10) - z
        if math.abs(dx) < bd then bd, DX, DZ = math.abs(dx), dx, dz end
        wr16(a + 0x3D, 40)
      end
    end
    run(1, bd == 9999 and "Right" or math.abs(DZ) > 4 and (DZ > 0 and "Down" or "Up") or bd > 24 and (DX > 0 and "Right" or "Left") or nil)
    if l() ~= n0 or G.over() or not G.on(p) then done = done + 1; if done > 200 then return end end
  end
  log("  kill: nobody died")
end
function G.nextstage()
  local s = rd16(0x15A2); local g = 0
  event.on_bus_exec(function() g = g + 1 end, 0x81D405)
  wr16(0x9A2, 0x4000)  -- the event at the end of a stage
  for i = 1, 600 do local q = g; run(4, i % 8 == 0 and "Start" or nil); if rd16(0x15A2) ~= s and g > q and rd16(0x9CB) == 2 then break end end
end
dofile((debug.getinfo(1, "S").source:sub(2):gsub("[^/\\]+$", "")) .. "../common/bizhawk/coop_rules.lua")(G)
