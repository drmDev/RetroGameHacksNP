-- Checks the lives rules of the AI Partner build. Env: BH_DIR. Writes rules.txt (one PASS/FAIL a line).
local d = os.getenv("BH_DIR") .. "/"
client.speedmode(6400); client.invisibleemulation(true)
local R = function(a) return memory.read_u8(a, "RAM") end
local W = function(a, v) memory.write_u8(a, v, "RAM") end
local log = io.open(d .. "rules.txt", "w")
local safe = true
local function adv(n, p) for i = 1, n do if safe then W(0x9F, 0xC0); W(0xA0, 0xC0) end; joypad.set(p or {}); emu.frameadvance() end end
local L1, L2, AI = function() return R(0xD4) - 0xF2 end, function() return R(0xD5) - 0xF2 end, function() return R(0x180) == 0xA5 end
local function check(name, ok) log:write(string.format("%s %s (lives %d/%d ai %s st %02X/%02X stage %d-%d cont %d/%d)\n", ok and "PASS" or "FAIL", name, L1(), L2(), tostring(AI()), R(0x9A), R(0x9C), R(0xD2), R(0xD3), R(0x60), R(0x61))); log:flush() end
local function sel() adv(4, {["P1 Select"] = true}); adv(12) end
local function kill(x)  -- as $9558 does when something hits
  W(0x9D + x, 0); W(0x7F + x, 0xFF); W(0x78 + 2 * x, 0); W(0x99 + 2 * x, 0x54); W(0x9A + 2 * x, 0x92)
  local l, n = R(0xD4 + x), 0
  while R(0xD4 + x) == l and n < 600 and not (x == 0 and n > 20 and R(0x9A) == 0) do adv(1); n = n + 1 end
  adv(10)
end
local function waitplay() local n = 0; while (R(0x6B) == 0 or R(0x1F) == 0 or R(0x31) == 0) and n < 1500 do adv(1); n = n + 1 end; adv(20); return n end
local function nextstage()  -- all enemies gone: walk off, map screen if a level ends, next stage
  local s = R(0xD2) * 8 + R(0xD3); W(0xCF, 0); local n = 0
  while R(0xD2) * 8 + R(0xD3) == s and n < 3000 do adv(1); n = n + 1 end
  waitplay()
end
adv(420); adv(5, {["P1 Start"] = true}); adv(525); adv(5, {["P1 Start"] = true}); waitplay()
savestate.save(d .. "play.State")
check("1 player start, no partner", L1() == 5 and L2() == 0 and not AI())
sel(); check("Select brings him with 5", L2() == 5 and AI())
nextstage(); check("still there after a won stage", L2() == 5 and AI())
savestate.load(d .. "play.State"); emu.frameadvance(); sel()
W(0xD5, 0xF6); adv(2); sel(); check("Select sends him away", L2() == 0 and not AI())
nextstage(); check("sent away: stays away next stage", L2() == 0 and not AI())
sel(); check("called back with the 4 he had", L2() == 4 and AI())
W(0xD4, 0xF3); kill(0); check("last life lost: takes one of his", L1() == 1 and L2() == 3 and AI() and R(0x9A) == 0)
W(0xD5, 0xF3); kill(0); check("takes his very last: he leaves", L1() == 1 and L2() == 0 and not AI())
sel(); check("Select: back with 3", L2() == 3 and AI())
savestate.save(d .. "nogift.State")
kill(0); check("those are not for giving: player 1 out, he leaves", L1() == 0 and L2() == 0 and not AI())
sel(); check("no partner without player 1", L2() == 0)
adv(5, {["P1 Start"] = true}); adv(20); check("continue still works", L1() == 5)
sel(); check("and he can be called again", L2() == 3 and AI())
savestate.load(d .. "nogift.State"); emu.frameadvance()
W(0xD5, 0xF3); kill(1); check("he runs out: gone, player 1 plays on", L1() == 1 and L2() == 0 and not AI())
nextstage(); check("back by himself next stage with 3", L2() == 3 and AI() and L1() == 1)
kill(0); check("new stage: gives lives again", L1() == 1 and L2() == 2)
W(0xD4, 0xF7); adv(5, {["P2 Start"] = true}); adv(20); check("Start on pad 2: human takes over", not AI() and L2() == 2)
do local x = R(0x98); adv(20, {[x > 0x80 and "P2 Left" or "P2 Right"] = true}); check("and plays at once, no pause", R(0x98) ~= x) end
sel(); check("Select leaves a human player 2 alone", not AI() and L2() == 2)
W(0xD4, 0xF3); kill(0); check("human partner: no life taken", L1() == 0 and L2() == 2)
nextstage(); check("human partner: player 1 back next stage with 3", L1() == 3 and L2() == 2 and not AI())
-- no gift + no continue = game over, then a new game starts clean
savestate.load(d .. "nogift.State"); emu.frameadvance()
W(0x60, 0); W(0x61, 0); kill(0)
local n = 0; while R(0x31) ~= 0 and n < 1500 do adv(1); n = n + 1 end
check("out for good: game over after " .. n, n < 1500)
savestate.load(d .. "play.State"); emu.frameadvance(); sel()
W(0xD4, 0xF3); W(0xD5, 0xF7); safe = false
for i = 1, 3000 do adv(1); if R(0x31) == 0 then break end end
check("unprotected idle player 1 for 50 s (info)", true)
log:close(); client.exit()
