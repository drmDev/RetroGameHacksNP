-- Shots per second, holding B against tapping it. Env: BH_DIR, V (0 heli, 1 jeep). 1 PLAYER, invincible, works on the original too.
local d, V = os.getenv("BH_DIR") .. "/", tonumber(os.getenv("V") or "0")
client.speedmode(6400); client.invisibleemulation(true)
local W = function(a, v) memory.write_u8(a, v, "RAM") end
local R = function(a) return memory.read_u8(a, "RAM") end
local function adv(n, b) for i = 1, n do joypad.set(b and {["P1 " .. b] = true} or {}); emu.frameadvance() end end
adv(430); adv(4, "Start"); adv(10); if V == 1 then adv(4, "Select"); adv(8) end; adv(4, "Start")
while R(0x23) ~= 1 do adv(1) end
adv(20); savestate.save(d .. "f.State")
local n, main = 0, 0
event.onmemoryexecute(function() n = n + 1; local a = emu.getregister("A"); if a ~= 4 and a ~= 5 then main = main + 1 end end, 0xF130)
local log = io.open(d .. "fire.txt", "w")
for _, speedup in ipairs({0, 1}) do
  for _, t in ipairs({{"hold", 1, 0}, {"tap 6/s", 5, 5}, {"tap 8.6/s", 4, 3}, {"tap 10/s", 3, 3}}) do
    savestate.load(d .. "f.State"); adv(1); n, main = 0, 0
    for i = 0, 599 do
      W(0x51 + V * 0x11, 0x11); W(0x5F + V * 0x12, 0x80); W(0x58 + V * 0x12, speedup * 0x40)
      for k = 0x600, 0x6E0, 0x20 do W(k, 0) end  -- no enemies
      adv(1, i % (t[2] + t[3]) < t[2] and "B" or nil)
    end
    log:write(string.format("%s speed-up %d %-9s: %.1f forward shots/s, %.1f all\n", V == 0 and "heli" or "jeep", speedup, t[1], main / 10, n / 10))
  end
end
log:close(); client.exit()
