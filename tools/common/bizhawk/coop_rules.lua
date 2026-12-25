-- PASS/FAIL of the co-op standard (skill hack-coop, rule numbers R..) for any game. A game's tools/<game>/rules.lua boots into
-- play, fills the table below and calls  dofile(".../coop_rules.lua")(G). Model: tools/mcarnage/rules.lua.
-- G.log(line)          writes a line
-- G.run(n, p1, p2)     n frames with these buttons, "Right+B" style
-- G.human()            is a human playing player 2?
-- G.on(p)              is player p (1, 2) in play, not out of lives?
-- G.lives(p), G.setlives(p, n), G.full, G.least    count; what a revive gives; the count of somebody on his last life
-- G.kill(p)            lets p lose one life the way the game does it, and returns when that is over (or after a limit)
-- G.pos(p)             x, y (or depth)
-- G.away()             puts the partner at the far edge of the screen
-- G.camera()           scroll position
-- G.over()             is it game over (or the continue screen)?
-- G.nextstage()        ends the stage as the game does and returns when the next one is in play
-- G.safe()             refills both healths (called every frame of the tests that are not about dying)
-- Optional: G.near (pixels, 40), G.skip = {R5 = "reason"}, G.only = "R4" (env R)
return function(G)
  local near, only = G.near or 40, G.only or os.getenv("R")
  local start = memorysavestate.savecorestate()
  local fails = 0
  local function safe(n, p1, p2, f) for _ = 1, n do G.safe(); G.run(1, p1, p2); if f then f() end end end
  local function dist() local a, b = G.pos(1); local c, d = G.pos(2); return math.abs(a - c) + math.abs(b - d) end
  local function info() return string.format("lives %d/%d, in play %s/%s, human %s, distance %d", G.lives(1), G.lives(2),
    tostring(G.on(1)), tostring(G.on(2)), tostring(G.human()), dist()) end
  local function out() G.setlives(2, G.least); G.kill(2) end
  local function test(r, name, f)
    if only and only ~= r then return end
    if G.skip and G.skip[r] then G.log("SKIP " .. r .. " " .. name .. ": " .. G.skip[r]); return end
    memorysavestate.loadcorestate(start); G.run(1)
    local ok, res, extra = pcall(f)
    if not (ok and res) then fails = fails + 1 end
    G.log((ok and res and "PASS " or "FAIL ") .. r .. " " .. name .. "  [" .. (ok and (extra or info()) or tostring(res)) .. "]")
  end
  test("R1", "the computer plays player 2 without a second pad", function() return G.on(2) and not G.human() end)
  test("R2", "Start on pad 2: human, who can move him, and back", function()
    safe(4, nil, "Start"); safe(8); local h = G.human()
    local x = G.pos(2); local far = 0
    for _, b in ipairs{"Right", "Left"} do safe(30, nil, b, function() far = math.max(far, math.abs(G.pos(2) - x)) end) end
    safe(4, nil, "Start"); safe(8)
    return h and far > 8 and not G.human(), "human " .. tostring(h) .. ", moved " .. far .. ", back " .. tostring(not G.human())
  end)
  test("R3", "Select brings him to player 1", function()
    G.away(); local before, best = dist(), 9999
    safe(4, "Select"); safe(20, nil, nil, function() best = math.min(best, dist()) end)
    return before > near and best <= near, "distance " .. before .. " -> " .. best
  end)
  test("R4", "his last life lost: he is out, player 1 plays on", function() out(); return not G.on(2) and G.on(1) and not G.over() end)
  test("R5", "Select revives him with all his lives", function()
    out(); local o = not G.on(2); safe(4, "Select"); safe(120)
    return o and G.on(2) and G.lives(2) == G.full
  end)
  test("R6", "also while player 1 is on his last life", function()
    out(); G.setlives(1, G.least); safe(4, "Select"); safe(120)
    return G.on(2) and G.lives(2) == G.full and G.lives(1) == G.least
  end)
  test("R7", "out: he is back at the next stage", function()
    out(); local o = not G.on(2); G.nextstage(); safe(120); return o and G.on(2) and G.lives(2) == G.full
  end)
  test("R8", "player 1 out: takes one of his lives", function()
    G.setlives(1, G.least); G.setlives(2, G.least + 1); G.kill(1); safe(60)
    return not G.over() and G.on(1) and G.lives(1) == G.least and G.lives(2) == G.least
  end)
  test("R9", "none to spare: game over", function()
    G.setlives(1, G.least); G.setlives(2, G.least); G.kill(1)
    for _ = 1, 600 do if G.over() then return true end; G.run(1) end
  end)
  test("R10", "he never moves the camera", function()
    local c = G.camera(); local m = 0
    safe(900, nil, nil, function() m = math.max(m, math.abs(G.camera() - c)) end); return m == 0, "moved " .. m
  end)
  test("R11", "left far behind he comes back by himself", function()
    G.away(); local t; for i = 1, 600 do safe(1); if dist() <= 2 * near then t = i; break end end
    return t ~= nil, "after " .. tostring(t) .. " frames"
  end)
  G.log(fails == 0 and "ALL PASS" or fails .. " FAILED")
end
