-- Super Star Wars: screenshots of an attract demo, to compare builds by eye.
-- Env: BH_DIR work dir, DEMO=n, EVERY=frames between shots (default 60), TAG (default "demo<n>"),
-- LOWRAM domain of the game's $0000-$1FFF ("SA1 BWRAM" for SA-1 builds), BOOT=1 from power-on.
-- Writes BH_DIR/shots_<tag>/f<frame>.png, frames counted from the demo's first input frame.
-- Run with run_lua.sh shots.lua <rom> <workdir> <demos>; tile with tools/common/bizhawk/grid.py.
local W = os.getenv("BH_DIR") or "."
local DEMO = tonumber(os.getenv("DEMO") or "1")
local EVERY = tonumber(os.getenv("EVERY") or "60")
local TAG = os.getenv("TAG") or ("demo" .. DEMO)
local LOWRAM = os.getenv("LOWRAM") or "WRAM"
local dir = W .. "/shots_" .. TAG
luanet.load_assembly("mscorlib"); luanet.import_type("System.IO.Directory").CreateDirectory(dir)  -- (os.execute flashes a window)
client.speedmode(6400)
local first = nil
event.onmemoryexecute(function() memory.write_u16_le(0x0903, DEMO - 1, LOWRAM) end, 0x81E604)
event.onmemoryexecute(function() if not first then first = emu.framecount() end end, 0x81E6C4)
if os.getenv("BOOT") ~= "1" then savestate.load(W .. "/title.State") end
for i = 1, 12000 do
  emu.frameadvance()
  if first then
    local n = emu.framecount() - first
    if n > 0 and n % EVERY == 0 then client.screenshot(string.format("%s/f%05d.png", dir, n)) end
    if memory.read_u16_le(0x0903, LOWRAM) == 0 then break end
  end
end
client.exit()
