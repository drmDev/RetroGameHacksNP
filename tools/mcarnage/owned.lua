-- Which work RAM the hero update ($81:81DE) reads and writes, while a savestate is played blind (as trace.lua).
-- Env: BH_DIR, STATE, N, SEED. Output owned_<SEED>.txt: addr reads writes, then how many frames saw it read before written.
local W = os.getenv("BH_DIR") .. "/"
local N, SEED = tonumber(os.getenv("N") or "500"), tonumber(os.getenv("SEED") or "1")
math.randomseed(SEED); client.speedmode(6400); savestate.load(W .. os.getenv("STATE"))
local on, sp, R, WR, RF, first = false, 0, {}, {}, {}, {}
local get = emu.getregister
event.on_bus_exec(function() on = true; first = {} end, 0x8181DE)
event.on_bus_exec(function() on = false end, 0x8181A6)
local function norm(a)
  local b, o = a >> 16, a & 0xFFFF
  if o < 0x2000 and (b < 0x40 or (b >= 0x80 and b < 0xC0) or b == 0x7E) then return o end
end
event.on_bus_read(function(a) if on then a = norm(a); if a then R[a] = (R[a] or 0) + 1
  if not first[a] then first[a] = 1; RF[a] = (RF[a] or 0) + 1 end end end end)
event.on_bus_write(function(a) if on then a = norm(a); if a then WR[a] = (WR[a] or 0) + 1; first[a] = first[a] or 2 end end end)
local btn = {"Y", "Y", "B", "A", "X", "L", "R", "Right", "Left", "Up", "Down", "Right"}
local held, t = {}, 0
for f = 1, N do
  if t == 0 then held = {}; t = math.random(3, 25)
    for _ = 1, math.random(1, 3) do held["P1 " .. btn[math.random(#btn)]] = true end end
  t = t - 1; joypad.set(held); emu.frameadvance()
end
local o = io.open(W .. "owned_" .. SEED .. ".txt", "w")
for a = 0, 0x1FFF do if WR[a] then o:write(string.format("%04X %d %d %d\n", a, R[a] or 0, WR[a], RF[a] or 0)) end end
o:close(); client.exit()
