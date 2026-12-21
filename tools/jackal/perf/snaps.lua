-- RAM snapshots for check.py: before every Kth execution of SNAP_PC (hex, default C2D7, the
-- NMI's JSR to the sprite builder) during scripted play (prof.lua's driver).
-- Env: BH_DIR (title.State), ST, TWO, L frames, K, OUT file name.
local W = os.getenv("BH_DIR"); local ST = tonumber(os.getenv("ST") or "0")
local TWO = os.getenv("TWO") == "1"; local L = tonumber(os.getenv("L") or "3000")
local K = tonumber(os.getenv("K") or "3"); local PC = tonumber(os.getenv("SNAP_PC") or "C2D7", 16)
local TITLE = os.getenv("TITLE") == "1"   -- snapshot from power-on: title, demo, map screens
local out = io.open(W .. "/" .. (os.getenv("OUT") or ("snap_" .. ST .. (TWO and "_2p" or "_1p") .. ".bin")), "wb")
local function rd(a) return memory.read_u8(a, "RAM") end
local function wr(a, v) memory.write_u8(a, v, "RAM") end
client.speedmode(6400)
local n = 0
event.onmemoryexecute(function()
  n = n + 1; if n % K ~= 0 then return end
  local r = memory.read_bytes_as_array(0, 0x800, "RAM")
  local t = {}
  for i = 1, 0x800 do t[i] = string.char(r[i]) end
  out:write(string.char(rd(0x27))); out:write(table.concat(t))
end, PC)
local function f(k, b) for i = 1, k do if b then joypad.set(b) end emu.frameadvance() end end
if TITLE then
  f(L); out:close(); client.exit()
end
savestate.load(W .. "/title.State")
event.onmemoryexecute(function() wr(0x30, ST) end, 0xC6A6)
if TWO then f(4, {["P1 Select"] = true}); f(10) end
f(2, {["P1 Start"] = true})
local drv = { {y = 0x58, last = 0, still = 0, side = 0, dir = "Left", p = "P1 "},
              {y = 0x59, last = 0, still = 0, side = 0, dir = "Right", p = "P2 "} }
for fr = 1, L do
  local b = {}
  for i = 1, (TWO and 2 or 1) do
    local d = drv[i]; local y = rd(d.y)
    if y < d.last then d.still = 0 else d.still = d.still + 1 end
    d.last = y
    if d.side > 0 then
      d.side = d.side - 1; b[d.p .. d.dir] = true
      if fr % 3 == 0 then b[d.p .. "Up"] = true end
    else
      b[d.p .. "Up"] = true
      if d.still > 40 then d.side = 40 + (fr % 50); d.still = 0; d.dir = (d.dir == "Left") and "Right" or "Left" end
    end
    if fr % 4 < 2 then b[d.p .. "B"] = true end
    if fr % 16 == i then b[d.p .. "A"] = true end
  end
  joypad.set(b)
  if fr % 1000 < 800 then wr(0x31, 5); if TWO then wr(0x32, 5) end end   -- lets lives run out now and then
  emu.frameadvance()
end
out:close(); client.exit()
