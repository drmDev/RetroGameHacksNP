-- Score bar split of a build with speedup.py. Env: BH_DIR, ST stage, MODE 0 heli 1 jeep (1 PLAYER) 2 two players, HACK=1 (AI build),
-- SPL, SCR, POL, BAR = addresses printed by python speedup.py, or none: original. LEN frames, SHOT every n frames.
-- Writes split.txt: when the pads + sound were done and when the split came, in cycles after the NMI (scanline 31 ends at ~5880).
local d = os.getenv("BH_DIR") .. "/"
local ST, MODE, HACK = tonumber(os.getenv("ST")), tonumber(os.getenv("MODE") or "2"), os.getenv("HACK") == "1"
local L, SHOT = tonumber(os.getenv("LEN") or "2500"), tonumber(os.getenv("SHOT") or "0")
client.speedmode(6400)
local R = function(a) return memory.read_u8(a, "RAM") end
local W = function(a, v) memory.write_u8(a, v, "RAM") end
local cyc = emu.totalexecutedcycles
local function adv(n, b) for i = 1, n do joypad.set(b and {["P1 " .. b] = true} or {}); emu.frameadvance() end end
local started = false
event.onmemoryexecute(function() if not started then started = true; W(0x21, ST - 1) end end, 0xC8C8)
adv(430)
if MODE == 2 then adv(4, "Select"); adv(8) end
adv(4, "Start"); adv(12)
if MODE == 1 then adv(4, "Select"); adv(8) end
if MODE < 2 or HACK then adv(4, "Start") end
local n = 0; while R(0x23) ~= 1 and n < 3000 do adv(1); n = n + 1 end
local t, late, nl, nn, f = 0, false, 0, 0, 0
local lo, hi, wmax, odd = {99999, 99999}, {0, 0}, 0, {}
event.onmemoryexecute(function() t = cyc(); late = R(0x42) ~= 0; nn = nn + 1; if late then nl = nl + 1 end end, 0xC151)
if os.getenv("SPL") then
  local bar = false
  local A = function(n) return tonumber(os.getenv(n), 16) end
  event.onmemoryexecute(function() bar = true end, A("BAR"))
  event.onmemoryexecute(function() local c = cyc() - t; if c > wmax and R(0x3F) ~= 0 then wmax = c end end, A("SPL"))
  local function split()
    if not bar then return end; bar = false
    local c = cyc() - t; local k = late and 2 or 1
    if c < lo[k] then lo[k] = c end; if c > hi[k] then hi[k] = c end
    if (c < 5970 or c > 6100) and #odd < 40 then odd[#odd + 1] = f .. ":" .. c .. (late and "L" or "") end
  end
  event.onmemoryexecute(split, A("SCR")); event.onmemoryexecute(split, A("POL"))
end
local dots = 0
for i = 1, L do
  f = i
  if MODE ~= 1 then W(0x51, 0x11); W(0x5F, 0x80) end
  if MODE ~= 0 and not HACK then W(0x62, 0x11); W(0x71, 0x80) end
  local p = {["P1 B"] = true}; p[(i // 45) % 2 == 0 and "P1 Up" or "P1 Down"] = true
  if not HACK then p["P2 B"] = true; p[(i // 60) % 2 == 0 and "P2 Up" or "P2 Down"] = true end
  joypad.set(p); emu.frameadvance()
  for k = 0, 63 do if R(0x201 + k * 4) == 0x94 and R(0x200 + k * 4) < 0xF0 and R(0x200 + k * 4) ~= 30 then dots = dots + 1 end end
  if SHOT > 0 and i % SHOT == 0 then client.screenshot(d .. string.format("shots/%05d.png", i)) end
end
local o = io.open(d .. "split.txt", "w")
o:write(string.format("stage %d mode %d: %d NMIs, %d late (%.1f%%); work done by %d; split %d-%d, late frames %d-%d; tile 94 used %d; odd: %s\n",
  ST, MODE, nn, nl, nl * 100 / nn, wmax, lo[1], hi[1], lo[2], hi[2], dots, table.concat(odd, " ")))
o:close(); client.exit()
