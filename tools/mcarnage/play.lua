-- Boots Maximum Carnage into a stage and runs a scenario. Run through tools/common/bizhawk/lua.sh.
-- Env: BH_DIR work dir; LEVEL hex stage id for $0A0E (default 02; ids: the build script's docstring); SCN scenario file (Lua,
-- absolute path) that gets the globals below; HERO=2 starts as Venom; FROM=<file> loads that savestate instead of booting.
-- Globals: rd(a) rd16(a) wr(a,v) wr16(a,v) (WRAM offsets, $7F0000 = 0x10000), run(n, p1, p2) advances n frames holding
-- "Right+Y" style buttons, shot(name), log(...), save(name). Writes play.log and shots/ in the work dir.
W = os.getenv("BH_DIR") .. "/"
local LEVEL = tonumber(os.getenv("LEVEL") or "02", 16)
local out = io.open(W .. "play.log", "w")
luanet.load_assembly("mscorlib"); luanet.import_type("System.IO.Directory").CreateDirectory(W .. "shots")  -- (os.execute flashes a window)
client.speedmode(6400)
function log(...)
  local t = {...}
  for i = 1, #t do t[i] = tostring(t[i]) end
  out:write(table.concat(t, " "), "\n"); out:flush()
end
function rd(a) return memory.read_u8(a, "WRAM") end
function rd16(a) return memory.read_u16_le(a, "WRAM") end
function wr(a, v) memory.write_u8(a, v, "WRAM") end
function wr16(a, v) memory.write_u16_le(a, v, "WRAM") end
local function pads(s, pre, t) for b in (s or ""):gmatch("[^+]+") do t[pre .. b] = true end end
function run(n, p1, p2)
  for _ = 1, n do
    local t = {}
    pads(p1, "P1 ", t); pads(p2, "P2 ", t)
    joypad.set(t); emu.frameadvance()
  end
end
function shot(n) client.screenshot(W .. "shots/" .. n .. ".png") end
function save(n) savestate.save(W .. n .. ".State") end
game = 0
event.on_bus_exec(function() game = game + 1 end, 0x818193)
if os.getenv("FROM") then
  savestate.load(os.getenv("FROM")); run(2)
else
  while game == 0 and emu.framecount() < 6000 do
    if LEVEL ~= 2 and rd16(0x0A0E) ~= 0x44 then wr(0x0A0E, LEVEL) end
    if os.getenv("HERO") then wr(0x09A8, tonumber(os.getenv("HERO"))) end
    run(4, "Start"); run(16)
  end
  run(60)
  log("in play after", emu.framecount(), "frames, stage", string.format("%02X", rd(0x0A0E)))
end
local ok, e = pcall(dofile, os.getenv("SCN"))
if not ok then log("ERROR", e) end
out:close(); client.exit()
