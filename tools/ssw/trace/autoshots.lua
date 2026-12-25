-- Screenshots + mode/level log every 300 frames of a driver.lua run (AUTO/SEL, DEMO, ...).
-- Env: BH_DIR, TAG, LOWRAM, plus driver.lua's. Output BH_DIR/as_<tag>/NNNNN.png, as_<tag>.log
local W = os.getenv("BH_DIR") or "."
local TAG = os.getenv("TAG") or "x"
local dir = W .. "/as_" .. TAG
luanet.load_assembly("mscorlib"); luanet.import_type("System.IO.Directory").CreateDirectory(dir)  -- (os.execute flashes a window)
local log = io.open(W .. "/as_" .. TAG .. ".log", "w")
event.onframeend(function()
  local f = emu.framecount()
  local step = tonumber(os.getenv("STEP") or "300")
  if f % step == 0 and f >= tonumber(os.getenv("FROM") or "0") then
    local d = os.getenv("LOWRAM") or "WRAM"
    log:write(string.format("%d mode %02X level %02X lives %d hp %04X\n", f, memory.read_u16_le(0x04DA, d),
      memory.read_u16_le(0x0368, d), memory.read_u16_le(0x08FB, d), memory.read_u16_le(0x0A79, d)))
    log:flush()
    client.screenshot(string.format("%s/%05d.png", dir, f))
  end
end)
local here = debug.getinfo(1, "S").source:sub(2):match("(.*[/\\])") or ""
local drive = dofile(here .. "driver.lua")
drive(W, function(tag) log:close() end)
