-- RAM snapshots for check.py + a report of slow frames. Env: BH_DIR, ST stage 1-9, HACK=1 (AI Partner build), BOSS=1 (start before the boss), LEN frames, K (every
-- Kth game frame). Writes snaps.bin (2 KiB each, at $C87C, start of the frame routine) and info.txt: frames over 29780 cycles with
-- the routines (JSR targets in bank 7 + bank 6 $8100) that took the time, longest sound call, lowest stack, checks for the split.
local d = os.getenv("BH_DIR") .. "/"
local ST, HACK = tonumber(os.getenv("ST") or "3"), os.getenv("HACK") == "1"
local L, K = tonumber(os.getenv("LEN") or "2500"), tonumber(os.getenv("K") or "9")
client.speedmode(6400); client.invisibleemulation(true)
local R = function(a) return memory.read_u8(a, "RAM") end
local W = function(a, v) memory.write_u8(a, v, "RAM") end
local cyc = emu.totalexecutedcycles
local function adv(n, b) for i = 1, n do joypad.set(b and {["P1 " .. b] = true} or {}); emu.frameadvance() end end
local started = false
event.onmemoryexecute(function() if not started then started = true; W(0x21, ST - 1) end end, 0xC8C8)
adv(430); adv(4, "Select"); adv(8); adv(4, "Start"); adv(12); if HACK then adv(4, "Start") end
local n = 0; while R(0x23) ~= 1 and n < 3000 do adv(1); n = n + 1 end
if os.getenv("BOSS") == "1" then  -- jump to the last screen but one of the stage's map
  local hi = {0x00, 0x15, 0x2A, 0x00, 0x15, 0x2A, 0x00, 0x15}
  local a, k = ((ST - 1) // 3) * 0x4000 + 0x540 + hi[ST] * 256, 0
  while memory.read_u8(a + k, "PRG ROM") ~= 0xFF do k = k + 1 end
  W(0x22, k - 2)
end
local out, info = io.open(d .. "snaps.bin", "wb"), io.open(d .. "info.txt", "w")
local g, t0, marks, f = 0, nil, {}, 0
local free = {}; for a = 0x174, 0x1FF do free[a] = R(a) end
local smax, st0, sp, hot, minsp = 0, nil, 0, 0, 255
event.onmemoryexecute(function() st0 = cyc() end, 0x8100)          -- also bank 6 / 3; told apart by $36
event.onmemoryexecute(function() if st0 then local c = cyc() - st0; if c > smax then smax = c end; st0 = nil end end, 0xC206)
event.onmemoryexecute(function() if R(0x3F) ~= 0 then hot = hot + 1 end end, 0xD0E1)
event.onmemoryexecute(function()
  g = g + 1; t0 = cyc(); marks = {}
  if g % K == 0 then
    local r = memory.read_bytes_as_array(0, 0x800, "RAM"); local t = {}
    for i = 1, 0x800 do t[i] = string.char(r[i]) end; out:write(table.concat(t))
  end
end, 0xC87C)
for _, a in ipairs({0xCDF8, 0xD2DB, 0xEF4F, 0xE19E, 0xE4F5, 0xF0FC, 0xEA74, 0xE9A4, 0xD4F1, 0xF232, 0xEE46, 0xEEBF, 0xEF2C, 0xC7B0, 0xD0AE, 0xC8C8, 0xCADE, 0xD078, 0xC151}) do
  event.onmemoryexecute(function()
    if not t0 then return end
    local s = emu.getregister("S"); if s < minsp then minsp = s end
    if a == 0xC7B0 then
      local c = cyc() - t0
      if c > 24000 then info:write(string.format("f %d st %d.%d scr %d scroll %02X total %d:", f, R(0x21), R(0x23), R(0x22), R(0x39), c))
        local en = 0; for i = 0, 7 do if R(0x600 + i * 32) ~= 0 then en = en + 1 end end
        for _, m in ipairs(marks) do info:write(string.format(" %04X@%d", m[1], m[2])) end; info:write(string.format(" enemies %d\n", en)) end
      t0 = nil
    elseif #marks < 40 then marks[#marks + 1] = {a, cyc() - t0} end
  end, a)
end
for i = 1, L do
  f = i
  W(0x51, 0x11); W(0x5F, 0x80); if not HACK then W(0x62, 0x11); W(0x71, 0x80) end
  local p = {["P1 B"] = true}; p[(i // 45) % 2 == 0 and "P1 Up" or "P1 Down"] = true
  if not HACK then p["P2 B"] = true; p[(i // 60) % 2 == 0 and "P2 Up" or "P2 Down"] = true end
  joypad.set(p); emu.frameadvance()
end
info:write(string.format("frames %d, sound/8100 max %d, copy with score bar outside play %d, lowest S %02X\n", g, smax, hot, minsp))
local ch = {}; for a = 0x174, 0x1FF do if R(a) ~= free[a] then ch[#ch + 1] = string.format("%X", a) end end
info:write("changed page 1: " .. table.concat(ch, " ") .. "\n"); info:close(); out:close(); client.exit()
