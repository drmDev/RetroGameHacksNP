-- Super Star Wars SA-1 build made with make_ssw_sa1.py --selftest: waits for the power-on self-test
-- and writes BH_DIR/selftest.txt (mismatches per test; the first failing case's registers).
local W = os.getenv("BH_DIR") or "."
local f = io.open(W .. "/selftest.txt", "w")
client.speedmode(6400)
local done = false
for i = 1, 3000 do
  emu.frameadvance()
  if memory.read_u16_le(0x16E, "SA1 IRAM") == 0x5A5A then done = true break end
end
f:write("done " .. tostring(done) .. " frame " .. emu.framecount() .. "\n")
local rg = emu.getregisters()
f:write(string.format("PC %02X:%04X A %04X X %04X Y %04X S %04X D %04X DB %02X\n", rg["PBR"] or 0, rg["PC"] or 0,
  rg["A"] or 0, rg["X"] or 0, rg["Y"] or 0, rg["S"] or 0, rg["D"] or 0, rg["DB"] or 0))
local function w(a) return string.format("%04X", memory.read_u16_le(a, "SA1 IRAM")) end
f:write("left " .. w(0x168) .. " flag " .. w(0x16E) .. " mailboxes " .. w(0x100) .. " " .. w(0x102) .. " " .. w(0x104) .. w(0x106) ..
  " | " .. w(0x110) .. " " .. w(0x112) .. " " .. w(0x114) .. w(0x116) .. " idle " .. w(0x130) .. " step " .. w(0x166) .. "\n")
for t = 0, 15 do
  local n = memory.read_u16_le(0x300 + 2 * t, "SA1 IRAM")
  local line = string.format("test %d: %d mismatches", t, n)
  if n > 0 then
    local r = {}
    for k = 0, 11 do r[#r + 1] = string.format("%04X", memory.read_u16_le(0x400 + 32 * t + 2 * k, "SA1 IRAM")) end
    line = line .. "  in A X Y . " .. table.concat(r, " ", 1, 4) .. "  S " .. table.concat(r, " ", 5, 8) ..
      "  SA1 " .. table.concat(r, " ", 9, 12)
  end
  f:write(line .. "\n")
end
f:write("last case: in " .. w(0x180) .. " " .. w(0x182) .. " " .. w(0x184) .. "  S " .. w(0x190) .. " " .. w(0x192) .. " " .. w(0x194) .. " " .. w(0x196) ..
  "  SA1 " .. w(0x1A0) .. " " .. w(0x1A2) .. " " .. w(0x1A4) .. " " .. w(0x1A6) .. "\n")
-- last case: S-CPU result pages ($41:E400) vs SA-1 ($41:E800); page bases $0000 $0800 $2C00 $2F00
local bases = {0x0000, 0x0800, 0x2C00, 0x2F00}
local nd = 0
for i = 0, 0x3FF do
  local a, b = memory.read_u8(0x1E400 + i, "SA1 BWRAM"), memory.read_u8(0x1E800 + i, "SA1 BWRAM")
  if a ~= b and nd < 40 then
    nd = nd + 1
    f:write(string.format("  $40:%04X S %02X SA1 %02X (in %02X)\n", bases[(i >> 8) + 1] + (i & 0xFF), a, b,
      memory.read_u8(0x1E000 + i, "SA1 BWRAM")))
  end
end
f:close()
client.exit()
