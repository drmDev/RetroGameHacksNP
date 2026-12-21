-- From power-on: start a 2 PLAYERS game (stage ST via $30) and play a scripted pad 1 for L
-- frames; per frame log RAM (not the stack page) + OAM as hex and whether it lagged.
-- Two ROMs with identical game logic give identical logs up to the first lag difference.
local W = os.getenv("BH_DIR"); local L = tonumber(os.getenv("L") or "1500"); local ST = tonumber(os.getenv("ST") or "0")
local out = io.open(W .. "/" .. os.getenv("OUT"), "w")
client.speedmode(6400)
local lag = 0
event.onmemoryexecute(function() lag = lag + 1 end, 0xC2EB)
event.onmemoryexecute(function() memory.write_u8(0x30, ST, "RAM") end, 0xC6A6)
local function hex(t, a, b) local s = {} for i = a, b do s[#s + 1] = string.format("%02x", t[i]) end return table.concat(s) end
for fr = 1, L do
  local b = {}
  if fr == 250 then b["P1 Select"] = true end
  if fr == 270 then b["P1 Start"] = true end
  if fr > 600 then
    b["P1 Up"] = (fr % 200) < 150; b["P1 Left"] = (fr % 200) >= 150 and (fr % 400) < 200; b["P1 Right"] = (fr % 200) >= 150 and (fr % 400) >= 200
    b["P1 B"] = fr % 4 < 2; b["P1 A"] = fr % 16 == 1
  end
  joypad.set(b)
  emu.frameadvance()
  local r = memory.read_bytes_as_array(0, 0x800, "RAM")
  local o = memory.read_bytes_as_array(0, 0x100, "OAM")
  out:write(string.format("%d %d %s%s %s\n", fr, lag, hex(r, 1, 0x100), hex(r, 0x201, 0x800), hex(o, 1, 0x100)))
end
out:close(); client.exit()
