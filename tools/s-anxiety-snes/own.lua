-- PASS/FAIL of this game's own rules, on the PATCHED ROM; scenario for play.lua, FROM = S.State of start.lua at the stage named.
-- PART = pit (stage 2) | item (15) | door (3, 8, 9) | room | roomlife | roomout (any with a room: 1) | pause | show (2) | human (2) | rescue (any with two enemies: 1)
local AI, S, V = 0x1D00, 0x9A4, 0xA1D
local sw = rd16(0x1A1B) >= 0x8000
local A, B = sw and V or S, sw and S or V          -- player 1's hero, the partner
local LA, LB = sw and 0x1A8B or 0x1A89, sw and 0x1A89 or 0x1A8B
local function rom(a, n) local v = 0; for i = n - 1, 0, -1 do v = v * 256 + memory.read_u8(a + i, "System Bus") end return v end
local function ok(c, ...) log(c and "PASS" or "FAIL", os.getenv("PART"), string.format(...)) end
local function info() return string.format("lives %d/%d two %d ai %d stage %X event %X hp %d/%d state %X/%X", rd16(LA), rd16(LB), rd16(0x1A0D), rd16(AI),
  rd16(0x15A2), rd16(0x9A2), rd16(A + 0x3D), rd16(B + 0x3D), rd16(A + 0x27), rd16(B + 0x27)) end
local function safe(n, p1, p2) for _ = 1, n do for _, r in ipairs{A, B} do local h = rd16(r + 0x3D); if h > 0 and h < 200 then wr16(r + 0x3D, 48) end end; run(1, p1, p2) end end
local function dist() return math.abs(rd16(A + 6) - rd16(B + 6)) + math.abs(rd16(A + 10) - rd16(B + 10)) end
local function put(r, x, y, z) wr16(r + 6, x); wr16(r + 8, y); wr16(r + 10, z) end
local function fall(r) put(r, 0x140, rd16(0x15B6) - 6, 0x1A0); wr16(r + 2, rd16(r + 2) & 0x7FFF) end  -- a pit of the bridge (stage 2)
local P = {}
function P.pit()
  local n = rd16(LB); fall(B); local low = 0
  for _ = 1, 60 do safe(1); low = math.max(low, rd16(B + 8)) end; local d = dist(); log("fell to", low, "floor", rd16(0x15B6)); safe(140); ok(rd16(LB) == n and rd16(0x1A0D) == 1 and d < 40, "partner: distance %d, %s", d, info())
  n = rd16(LA); fall(A); for i = 1, 300 do run(1); end
  ok(rd16(LA) == n - 1, "player 1: %s", info())
end
function P.item()
  local it; for a = 0xA96, 0x14FB, 0x79 do local t = rd16(a + 4); if rd(a) & 1 == 1 and t >= 0x1028 and t <= 0x1038 then it = a; log(string.format("item %X at %d %d %d", t, rd16(a + 6), rd16(a + 8), rd16(a + 10))) end end
  if not it then return ok(false, "no item here") end
  local x, z = rd16(it + 6), rd16(it + 10)
  for _ = 1, 30 do put(A, x + 90, rd16(A + 8), z); put(B, x, rd16(B + 8), z); run(1) end
  ok(rd(it) & 1 == 1, "the partner stood on it"); for _ = 1, 10 do put(A, x, rd16(A + 8), z); run(1) end
  ok(rd(it) & 1 == 0, "player 1 took it")
end
function P.door()
  local l = rom(0x840000 | (0x82C8 + rd16(0x15A2)), 2); if l == 0 then return ok(false, "no door") end
  local d = rom(0x840000 | (l + rd16(0x1AF9)), 2)
  local x, y, z = rom(0x840000 | d, 2), rom(0x840000 | (d + 2), 2), rom(0x840000 | (d + 4), 2)
  log(string.format("door at %X %X %X", x, y, z)); local x0 = rd16(0x5B)
  wr16(0x5B, x - 128); safe(8); y = rd16(A + 8); put(A, x, y, z); put(B, x - 70, rd16(B + 8), z + 20); run(1); put(A, x, y, z)
  local through = 0
  for i = 1, 60 do safe(1, z == 0x100 and "Up" or "Down"); if rd16(A + 0x27) == 8 and rd16(B + 0x27) == 8 then through = i; break end end
  for k = 1, 20 do safe(20); log(string.format("  %d/%d state %X/%X scroll %X mask %X y %d/%d", rd16(A + 6), rd16(B + 6), rd16(A + 0x27), rd16(B + 0x27), rd16(0x5B), rd16(0x1B01), rd16(A + 8), rd16(B + 8))) end; shot("door" .. rd16(0x15A2))
  ok(through > 0 and rd16(0x1AF9) ~= 0 and rd16(A + 0x27) ~= 8 and rd16(B + 0x27) ~= 8, "after %d frames, screen %X -> %X, distance %d, %s", through, x0, rd16(0x5B), dist(), info())
end
local function room() wr16(0x15E4, sw and 2 or 0); wr16(0x9A2, 0x2024)
  for i = 1, 300 do run(4, i % 8 == 0 and rd16(A + 0x3D) == 0 and "Start" or nil); if rd16(0x15A2) == 0x24 and rd16(0x9A2) == 0 and rd16(A + 0x27) == 2 then break end end; run(60) end
local function leave() put(A, rd16(0x5B) + 0x130, rd16(A + 8), rd16(A + 10))
  for i = 1, 300 do run(4, i % 8 == 0 and rd16(A + 0x3D) == 0 and "Start" or nil); if rd16(0x15A2) ~= 0x24 and rd16(0x9A2) == 0 and rd16(A + 0x27) == 2 then break end end; safe(60) end
function P.room()
  local st = rd16(0x15A2); room(); shot("room"); local x = rd16(A + 6); safe(20, "Right")
  ok(rd16(0x15A2) == 0x24 and rd16(0x1A0D) == 0 and rd16(0x1A11) == A and rd16(A + 6) > x + 8, "inside, player 1 moved %d: %s", rd16(A + 6) - x, info())
  leave(); shot("back"); ok(rd16(0x15A2) == st and rd16(0x1A0D) == 1 and rd16(AI) == 1, "outside: %s", info())
  x = rd16(A + 6); safe(20, "Left"); ok(rd16(A + 6) ~= x, "player 1 moves")
end
function P.roomlife()
  room(); wr16(LA, 1); wr16(LB, 3); put(A, rd16(A + 6), rd16(0x15B6) + 12, rd16(A + 10)); wr16(A + 2, rd16(A + 2) & 0x7FFF)
  for i = 1, 500 do run(1) end; ok(rd16(LA) == 1 and rd16(LB) == 2 and rd16(0x9A2) == 0, "took one: %s", info())
end
function P.roomout()
  room(); wr16(LA, 1); wr16(LB, 1); put(A, rd16(A + 6), rd16(0x15B6) + 12, rd16(A + 10)); wr16(A + 2, rd16(A + 2) & 0x7FFF)
  local e = 0; for i = 1, 500 do run(1); if rd16(0x9A2) & 0x8000 ~= 0 then e = i end end
  for i = 1, 5 do run(200); shot("over" .. i) end; ok(e > 0 and rd16(LA) == 0, "game over: %s", info())
end
function P.pause()
  run(20, "Start"); local f = rd16(8); run(30); shot("pause"); ok(rd16(8) == f and rd16(0x1D22) ~= 0, "held 20 frames, still paused")
  run(4, nil, "Start"); run(10); ok(rd16(0x1D22) ~= 0, "pad 2 doesn't end it"); run(4, nil, "Start"); run(10)
  run(4, "Start"); run(30); f = rd16(8); run(10); ok(rd16(8) ~= f and rd16(0x1D22) == 0, "ended")
  run(4, "Select"); run(20); ok(rd16(0x1D22) == 0, "Select doesn't pause")
end
function P.show()  -- out: his bar and a 0 stay
  wr16(LB, 1); wr16(AI, 0); fall(B); for _ = 1, 60 do run(1); if rd16(B + 0x27) == 0x42 then break end end; wr16(AI, 1)
  for _ = 1, 400 do safe(1); if rd16(0x1A0D) == 0 then break end end; safe(60); shot("out"); local s = info()
  local x = rd16(A + 6); safe(20, "Right"); ok(rd16(0x1A0D) == 0 and rd16(LB) == 0 and rd16(A + 6) ~= x, "%s", s)
  safe(4, nil, "Start"); safe(20); ok(rd16(0x1A0D) == 0, "his Start doesn't bring him in: %s", info())
  safe(4, "Select"); safe(60); shot("back"); ok(rd16(0x1A0D) == 1, "%s", info())
end
function P.human()  -- two humans: player 1 out, player 2 plays on
  safe(4, nil, "Start"); safe(10); ok(rd16(AI) == 0, "human"); wr16(LA, 1); fall(A)
  for _ = 1, 400 do safe(1); if rd16(0x1A0D) == 0 then break end end; safe(60); local x = rd16(B + 6); safe(25, nil, "Right"); safe(5, nil, nil)
  ok(rd16(0x1A0D) == 0 and rd16(LB) == 3 and rd16(B + 6) ~= x and rd16(0x9A2) == 0, "player 2 plays on, moved %d: %s", rd16(B + 6) - x, info()); shot("human")
end
function P.rescue()  -- player 1 is held: the partner goes for the enemy at him, not for the nearest
  local e = {}
  for _ = 1, 900 do e = {}; for a = 0xA96, 0x14FB, 0x79 do if rd16(a) & 1 == 1 and rd16(a + 4) >= 0x8000 and rd16(a + 0x27) == 4 then e[#e + 1] = a end end
    if #e >= 2 then break end; safe(1, "Right") end
  local x, z, n, good = rd16(0x5B) + 60, rd16(A + 10), 0, 0
  for i = 1, 40 do for _, r in ipairs{A, B, e[1], e[2]} do wr16(r + 8, rd16(A + 8)) end
    wr16(A + 6, x); wr16(B + 6, x + 90); wr16(e[1] + 6, x + 20); wr16(e[2] + 6, x + 130)
    for _, r in ipairs{B, e[1], e[2]} do wr16(r + 10, z) end
    wr16(e[1] + 0x3D, 5); wr16(e[2] + 0x3D, 5); wr16(e[1] + 0x27, 4); wr16(e[2] + 0x27, 4); wr16(e[1] + 0x2B, 0); wr16(e[2] + 0x2B, 0)
    wr16(A + 0x27, i > 20 and 0x38 or 2); wr16(A + 0x3D, 48); wr16(B + 0x3D, 48); run(1)
    if i == 20 then log("free: the nearest", rd16(0x1D2A) == e[2] and "yes" or "no") end
    if i > 28 then n = n + 1; if rd16(0x1D2A) == e[1] then good = good + 1 end end end
  ok(good >= n - 2, "%d of %d frames at the holder", good, n)
end
P[os.getenv("PART")]()
