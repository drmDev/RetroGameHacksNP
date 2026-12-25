-- BizHawk side of nescores.py check: replays BH_DIR/pads.txt (one line per frame, buttons
-- "Left+A" or "-") and screenshots every frame, for the brightness log.
local d = os.getenv("BH_DIR") .. "/"
client.speedmode(6400)
local n = 0
for l in io.lines(d .. "pads.txt") do
  local t = {}
  if l ~= "-" then for b in l:gmatch("%a+") do t["P1 " .. b] = true end end
  joypad.set(t)
  emu.frameadvance()
  n = n + 1
  client.screenshot(string.format("%sframes/%05d.png", d, n))
end
client.exit()
