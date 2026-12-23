-- PASS/FAIL checks of the AI Partner rules. Env: BH_DIR, V = player 1's vehicle (0 heli, 1 jeep). Writes rules.txt.
local d, V = os.getenv("BH_DIR") .. "/", tonumber(os.getenv("V") or "0")
client.speedmode(6400); client.invisibleemulation(true)
local R = function(a) return memory.read_u8(a, "RAM") end
local W = function(a, v) memory.write_u8(a, v, "RAM") end
local log = io.open(d .. "rules.txt", "w")
local function ok(c, t) log:write(c and "PASS " or "FAIL ", "V", V, " ", t, "\n"); log:flush() end
local function adv(n, ...) local p = {}; for _, b in ipairs({...}) do p[b] = true end; for i = 1, n do joypad.set(p); emu.frameadvance() end end
local function tap(b) adv(4, b); adv(8) end
local function untilf(f, n) for i = 1, n do if f() then return true end; adv(1) end; return f() end
local me, ai = V * 0x11, (1 - V) * 0x11
local ST, X, CR, LI, TI = 0x51, 0x53, 0x56, 0x57, {[0] = 0x5F, [0x11] = 0x71}
local DRV, AION = 0x115, 0x116
local function safe() for _, o in ipairs({0, 0x11}) do if R(ST + o) >= 0x10 then W(ST + o, 0x11); W(TI[o], 0x80) end end end
local function hold(n, b) for i = 1, n do safe(); adv(1, b) end end
adv(430); savestate.save(d .. "title.State")
for v = 0, 1 do  -- 1 PLAYER
  savestate.load(d .. "title.State"); tap("P1 Start"); if v == 1 then tap("P1 Select") end; adv(4, "P1 Start")
  untilf(function() return R(0x23) == 1 end, 600)
  ok(R(0x3D) == v and R(ST + v * 0x11) >= 0x10 and R(ST + (1 - v) * 0x11) == 8, "1 PLAYER vehicle " .. v .. " alone")
end
savestate.load(d .. "title.State"); tap("P1 Select"); tap("P1 Start"); if V == 1 then tap("P1 Select") end; adv(4, "P1 Start")
untilf(function() return R(0x23) == 1 end, 600); adv(30); savestate.save(d .. "play.State")
ok(R(0x3D) == 2 and R(DRV) == V and R(AION) == 1, "2 PLAYERS: chosen vehicle, computer on")
local function moves(b, o) local x = R(X + o); hold(20, b); return R(X + o) - x end
ok(moves("P1 Right", me) >= 36, "pad 1 drives the chosen vehicle")
adv(4, "P1 Start"); adv(10); ok(R(0x4F) == 1, "pad 1 Start pauses"); adv(4, "P1 Start"); adv(10); ok(R(0x4F) == 0, "and resumes")
hold(4, "P1 Select"); hold(4); ok(R(DRV) == 1 - V, "Select swaps")
ok(moves("P1 Right", ai) >= 36, "pad 1 drives the other vehicle"); hold(4, "P1 Select"); hold(4); ok(R(DRV) == V, "and back")
hold(4, "P2 Start"); hold(6); ok(R(AION) == 0 and R(0x4F) == 0, "pad 2 Start: human, no pause")
ok(moves("P2 Right", ai) >= 36, "pad 2 drives the partner")
hold(4, "P1 Select"); hold(4); ok(R(DRV) == V, "no swap with a human partner")
W(LI + me, 1); W(ST + me, 0); untilf(function() return R(ST + me) == 8 end, 200)
for i = 1, 60 do W(ST + ai, 0x11); W(TI[ai], 0x80); adv(1) end
ok(R(0x23) == 1 and R(ST + me) == 8, "human partner plays on alone when player 1 is out")
W(ST + ai, 0x11); W(TI[ai], 0x80); adv(4, "P2 Start"); adv(6); ok(R(AION) == 0, "computer can't take over then")
savestate.load(d .. "play.State"); adv(1)
W(LI + me, 1); W(LI + ai, 3); local c0 = R(CR + me); W(ST + me, 0)
for i = 1, 150 do if R(ST + ai) >= 0x10 then W(ST + ai, 0x11); W(TI[ai], 0x80) end; adv(1) end
ok(R(LI + me) == 1 and R(LI + ai) == 2 and R(ST + me) >= 0x10 and R(CR + me) == c0, "player 1 out: takes a life of the computer")
for _, yes in ipairs({true, false}) do
  savestate.load(d .. "play.State"); adv(1)
  W(LI + me, 1); W(LI + ai, 1); W(ST + me, 0)
  ok(untilf(function() if R(ST + ai) >= 0x10 then W(ST + ai, 0x11); W(TI[ai], 0x80) end; return R(0x23) == 5 end, 300), "none to spare: CONTINUE")
  adv(60); client.invisibleemulation(false); adv(2); client.screenshot(d .. "shots/continue" .. V .. ".png"); client.invisibleemulation(true)
  if not yes then tap("P1 Select") end
  adv(4, "P1 A")
  if yes then
    ok(untilf(function() return R(0x23) == 1 end, 900) and R(0x21) == 1 and R(LI + me) == 3 and R(LI + ai) == 3 and R(ST + ai) >= 0x10, "YES: same stage, 3 lives each")
  else ok(untilf(function() return R(0x20) == 0 end, 900), "NO: title") end
end
savestate.load(d .. "play.State"); adv(1)
W(LI + ai, 1); c0 = R(CR + ai); W(ST + ai, 0)
for i = 1, 150 do if R(ST + me) >= 0x10 then W(ST + me, 0x11); W(TI[me], 0x80) end; adv(1) end
ok(R(ST + ai) == 8 and R(0x23) == 1 and R(CR + ai) == c0, "computer out: play goes on, no continue spent")
adv(4, "P1 Select"); adv(6); ok(R(DRV) == V, "no swap while it is out")
W(0x22, 13)
local function keep() if R(ST + me) >= 0x10 then W(ST + me, 0x11); W(TI[me], 0x80) end end
ok(untilf(function() keep(); return R(0x23) == 3 and R(0x603) ~= 0 end, 1500), "boss reached")
for i = 1, 60 do keep(); adv(1) end
local asked = false
W(0x600, 1)
ok(untilf(function() keep(); W(0x600, R(0x23) == 3 and 1 or R(0x600)); return R(0x21) == 2 and R(0x23) == 1 end, 1500), "stage 2 without a CONTINUE screen")
ok(R(ST + ai) >= 0x10 and R(LI + ai) == 3, "computer is back with 3 lives")
log:close(); client.exit()
