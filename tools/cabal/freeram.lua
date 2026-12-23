-- RAM nobody writes, over everything between stages too. Env: BH_DIR, STAGES. Runs the ORIGINAL ROM.
-- Each stage: play 250 frames, win it ($CF = 0), then on for POST frames (walk off, boss of x-4,
-- map screen, next stage). With END=1 also a game over up to the title. Writes free.txt.
local d = os.getenv("BH_DIR") .. "/"
local post = tonumber(os.getenv("POST") or "1300")
client.speedmode(6400); client.invisibleemulation(true)
local R = function(a) return memory.read_u8(a, "RAM") end
local W = function(a, v) memory.write_u8(a, v, "RAM") end
local wr, minsp = {}, 255
local cur = "boot"
local CAND = {{0x5A, 0xFF}, {0x118, 0x1A4}, {0x1D1, 0x1EF}, {0x3B4, 0x3BF}, {0x7B4, 0x7E7}}  -- all other RAM is known to be used
for _, c in ipairs(CAND) do for a = c[1], c[2] do
  event.on_bus_write(function() if not wr[a] then wr[a] = cur end end, a) end
end
local function adv(n, f) for i = 1, n do W(0x9F, 0xC0); W(0xA0, 0xC0); joypad.set(f and f(i) or {}); emu.frameadvance(); if i % 5 == 0 then local s = emu.getregister("S"); if s < minsp then minsp = s end end end end
adv(420); adv(5, function() return {["P1 Start"] = true} end); adv(200); savestate.save(d .. "map.State")
wr = {}
local function mash(i) return {["P1 A"] = i % 80 < 50, ["P1 Right"] = i % 200 < 100, ["P1 Left"] = i % 200 >= 100, ["P1 Up"] = i % 90 < 45, ["P1 Down"] = i % 90 >= 45, ["P2 Start"] = i < 5, ["P2 A"] = i % 60 < 30, ["P2 Left"] = i % 240 < 120, ["P2 Right"] = i % 240 >= 120} end
local log = io.open(d .. "free.txt", "w")
for s in os.getenv("STAGES"):gmatch("%S+") do
  local a, b = s:match("(%d)-(%d)")
  cur = s; savestate.load(d .. "map.State"); emu.frameadvance()
  W(0xD2, tonumber(a)); W(0xD3, tonumber(b))
  adv(5, function() return {["P1 Start"] = true} end); adv(330)
  adv(250, mash); W(0xCF, 0)
  adv(post, function(i) local p = mash(i + 10); if R(0x31) == 0 and i % 60 < 4 then p = {["P1 Start"] = true} end; if i % 400 == 399 and tonumber(b) == 4 and R(0x6E) ~= 0 then W(0xCF, 0) end; return p end)
  log:write(string.format("%s -> %d-%d 6E %02X\n", s, R(0xD2), R(0xD3), R(0x6E))); log:flush()
end
if os.getenv("END") == "1" then
  cur = "end"; W(0xD4, 0xF2); W(0xD5, 0xF2); W(0x60, 0); W(0x61, 0)
  adv(2500, function(i) return {["P1 A"] = i % 40 < 20, ["P1 Start"] = i % 300 < 4} end)
end
log:write("free:"); for _, c in ipairs(CAND) do for a = c[1], c[2] do if not wr[a] then log:write(string.format(" %03x", a)) end end end
log:write(string.format("\nmin SP %02X\n", minsp)); log:close(); client.exit()
