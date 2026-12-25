-- Shared by the Separation Anxiety test scripts: dofile(os.getenv("SX").."/lib.lua").
-- r16/w16 take offsets from a4 ($FF0000). adv(p1, p2, n): hold buttons ("Right+B") for n frames.
local M = {}
local BUS = "M68K BUS"
M.dir = (os.getenv("BH_DIR") or ".") .. "/"
M.log = io.open(M.dir .. "out.txt", "w")
function M.r16(a) return memory.read_u16_be(0xFF0000 + a, BUS) end
function M.s16(a) return memory.read_s16_be(0xFF0000 + a, BUS) end
function M.w16(a, v) memory.write_u16_be(0xFF0000 + a, v, BUS) end
function M.p(...) M.log:write(string.format(...), "\n"); M.log:flush() end
function M.adv(p1, p2, n)
  local t = {}
  for b in (p1 or ""):gmatch("[^+]+") do t["P1 " .. b] = true end
  for b in (p2 or ""):gmatch("[^+]+") do t["P2 " .. b] = true end
  for _ = 1, n or 1 do joypad.set(t); emu.frameadvance() end
end
function M.shot(n) client.screenshot(M.dir .. n .. ".png") end
M.SLOTS = {}
for a = 0x77E, 0x12EE - 0x7A, 0x7A do M.SLOTS[#M.SLOTS + 1] = a end
-- power-on to the first fight of a two player game. opt: menu presses before Start on the title menu
function M.boot(onep)
  M.adv("", "", 600)
  for _, w in ipairs({200, 200, 200, 300, 600}) do M.adv("Start", "", 5); M.adv("", "", w) end
  if not onep then M.adv("Down", "", 5); M.adv("", "", 60) end
  for _, w in ipairs({300, 300, 300, 400}) do M.adv("Start", "", 5); M.adv("", "", w) end
end
function M.objs()
  for _, a in ipairs(M.SLOTS) do
    if M.r16(a) & 1 == 1 then
      local s = string.format("%04x:", a)
      for o = 0, 0x78, 2 do s = s .. string.format("%s%04x", (o % 16 == 0) and " |" or " ", M.r16(a + o)) end
      M.p("%s", s)
    end
  end
end
client.speedmode(6400)
return M
