-- Scenario runner for Separation Anxiety (SNES). Run through tools/common/bizhawk/lua.sh.
-- Env: BH_DIR work dir; SCN a Lua file (absolute path) that gets the globals below; FROM a savestate to start from (else power-on).
-- Pad 2 needs "RightPort": 1 in the BsnesCore settings of the work dir's config.ini.
-- rd rd16 wr wr16 (WRAM offsets), run(n, p1, p2) n frames holding "Right+Y" style buttons, shot, save, log. Writes play.log, shots/.
W = os.getenv("BH_DIR") .. "/"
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
function wr(a, v) memory.write_u8(a, v & 0xFF, "WRAM") end
function wr16(a, v) memory.write_u16_le(a, v & 0xFFFF, "WRAM") end
function s16(v) v = v & 0xFFFF; return v > 0x7FFF and v - 0x10000 or v end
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
function dump(n) local f = io.open(W .. n .. ".bin", "wb"); local b = memory.read_bytes_as_array(0, 0x20000, "WRAM")
  local t = {}; for i = 1, #b do t[i] = string.char(b[i]) end; f:write(table.concat(t)); f:close() end
if os.getenv("FROM") then savestate.load(os.getenv("FROM")); run(1) end
local ok, e = pcall(dofile, os.getenv("SCN"))
if not ok then log("ERROR", e) end
out:close(); client.exit()
