-- PASS/FAIL of the partner's rules (tools/common/bizhawk/coop_rules.lua). R=R5 runs one of them.
-- LEVEL=02 SCN=<this file> sh tools/common/bizhawk/lua.sh tools/mcarnage/play.lua <rom> <workdir>   -> play.log
local P1, P2, LIVES2, G990 = 0xB3B, 0x15A7, 0xF704, 0xF824
local G = {log = log, run = run, full = rd16(0x19CF), least = 1}
local function s16(v) v = v & 0xFFFF; return v > 0x7FFF and v - 0x10000 or v end
function G.human() return rd16(0xF702) ~= 0 end
function G.on(p) if p == 1 then return rd16(P1) & 1 == 1 end return rd16(P2) & 1 == 1 and rd16(0xF708) == 0 end
function G.lives(p) return rd16(p == 1 and 0x990 or LIVES2) end
function G.setlives(p, n) if p == 1 then wr16(0x990, n) else wr16(LIVES2, n); wr16(G990, n) end end
function G.pos(p) local a = p == 1 and P1 or P2; return s16(rd16(a + 6) + rd16(a + 10)), s16(rd16(a + 10)) end
function G.camera() return rd16(0x4E) end
function G.over() return rd16(0xA10) & 0x8000 ~= 0 end
local function heal(a, n) local h = rd16(a + 0x41); if h > 0 and h < 200 then wr16(a + 0x41, n) end end
function G.safe() heal(P1, 48); heal(P2, 48) end
function G.away() local x = G.pos(1); local left = x - rd16(0x4E) - 0x100 > 128
  wr16(P2 + 6, rd16(0x4E) + 0x100 + (left and 14 or 240) - rd16(P2 + 10)) end
-- p has 1 health; player 1 walks into the enemies, who can't be beaten
function G.kill(p)
  local function l() return G.lives(1) * 100 + G.lives(2) end
  local n0, done = l(), 0
  for _ = 1, 3000 do
    heal(P1, p == 1 and 1 or 48); heal(P2, p == 2 and 1 or 48)
    local bd, DX, DZ = 9999, 0, 0
    for s = 3, 22 do
      local a = P1 + s * 0x74
      if rd(a) & 1 == 1 and rd16(a + 4) >= 0x8034 and rd16(a + 0x41) > 0 and rd16(a + 0x41) < 200 then
        local dx, dz = s16(rd16(a + 6) + rd16(a + 10)) - G.pos(1), s16(rd16(a + 10) - rd16(P1 + 10))
        if math.abs(dx) < bd then bd, DX, DZ = math.abs(dx), dx, dz end
        wr16(a + 0x41, 40)
      end
    end
    run(1, bd == 9999 and "Right" or math.abs(DZ) > 4 and (DZ > 0 and "Down" or "Up") or bd > 30 and (DX > 0 and "Right" or "Left") or nil)
    if l() ~= n0 or G.over() or not G.on(p) then done = done + 1; if done > 150 then return end end
  end
end
function G.nextstage()
  local s = rd16(0xA0E); wr16(0xA10, rd16(0xA10) | 0x4000)
  local n = 0; while (rd16(0xA0E) == s or rd16(0xA0E) == 0x44) and n < 3000 do run(4, "Start"); run(8); n = n + 12 end
  local g = game; while game < g + 60 and n < 6000 do run(4, "Start"); run(8); n = n + 12 end
end
run(60)
dofile((debug.getinfo(1, "S").source:sub(2):gsub("[^/\\]+$", "")) .. "../common/bizhawk/coop_rules.lua")(G)
