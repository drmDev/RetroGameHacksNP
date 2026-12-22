-- Pace of the platform stages (mode 4) during a driver.lua run (AUTO/SEL, DEMO, ...): vblanks per
-- game frame (gaps between changes of the game frame counter $04DE) and how many vblanks the
-- game's slowdown mode was on ($090F < 0: set for 32 frames by $809EFE after a frame of >= 400
-- lines; it changes the player's jump/gravity values). Every STEP vblanks a line per window.
-- Env: BH_DIR, TAG, LOWRAM, STEP (default 600), plus driver.lua's. Output BH_DIR/pace_<tag>.log
local W = os.getenv("BH_DIR") or "."
local TAG = os.getenv("TAG") or "x"
local D = os.getenv("LOWRAM") or "WRAM"
local STEP = tonumber(os.getenv("STEP") or "600")
local log = io.open(W .. "/pace_" .. TAG .. ".log", "w")
local last, gap = nil, 0
local h, slow, n = {0, 0, 0, 0}, 0, 0
local H, SLOW, N = {0, 0, 0, 0}, 0, 0
event.onframeend(function()
  local f = emu.framecount()
  local mode = memory.read_u16_le(0x04DA, D)
  local gf = memory.read_u16_le(0x04DE, D)
  if mode == 4 then
    n = n + 1
    gap = gap + 1
    if last and gf ~= last then
      local k = math.min(gap, 4); h[k] = h[k] + 1; gap = 0
    end
    if memory.read_u16_le(0x090F, D) >= 0x8000 then slow = slow + 1 end
  else
    gap = 0
  end
  last = gf
  if f % STEP == 0 then
    if n > 0 then
      log:write(string.format("%6d level %02X vblanks %4d frames 1:%d 2:%d 3:%d 4+:%d slowmode %d\n", f,
        memory.read_u16_le(0x0368, D), n, h[1], h[2], h[3], h[4], slow))
      log:flush()
    end
    for i = 1, 4 do H[i] = H[i] + h[i]; h[i] = 0 end
    SLOW, N = SLOW + slow, N + n; slow, n = 0, 0
  end
end)
local here = debug.getinfo(1, "S").source:sub(2):match("(.*[/\\])") or ""
local drive = dofile(here .. "driver.lua")
drive(W, function(tag)
  log:write(string.format("total vblanks %d frames 1:%d 2:%d 3:%d 4+:%d slowmode %d\n", N, H[1], H[2], H[3], H[4], SLOW))
  log:close()
end)
