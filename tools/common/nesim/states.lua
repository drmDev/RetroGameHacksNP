-- nesim.py <game> sims: saves the start of every segment of a play-test session once more, in BizHawk's text format, at the first frame
-- boundary at which the CPU is in the game's wait loop. BH_DIR = where to (states.txt: segment, frames played up to there, PC),
-- SESSION, SEGS = "1 2 5 ...", WAIT = "F7F1-F813 ...".
local dir, sess = os.getenv("BH_DIR") .. "/", os.getenv("SESSION")
local wait, buttons = {}, {}
for a, b in os.getenv("WAIT"):gmatch("(%x+)%-(%x+)") do wait[#wait + 1] = {tonumber(a, 16), tonumber(b, 16)} end
for b in io.open(sess .. "/info.txt"):read("*a"):match("buttons ([^\n]*)"):gmatch("[^,]+") do buttons[#buttons + 1] = b end
local function waits()
  local pc = emu.getregister("PC")
  for _, w in ipairs(wait) do if pc >= w[1] and pc <= w[2] + 1 then return true end end
  return false
end
client.speedmode(6400)
local log = io.open(dir .. "states.txt", "w")
for s in os.getenv("SEGS"):gmatch("%d+") do
  local seg = string.format("%s/seg_%04d", sess, tonumber(s))
  savestate.load(seg .. ".State")
  local pads, k = {}, 0
  for l in io.lines(seg .. ".txt") do if l:match("^%x+$") then pads[#pads + 1] = tonumber(l, 16) end end
  while not waits() and k < #pads and k < 600 do
    k = k + 1
    local t = {}
    for i, b in ipairs(buttons) do t[b] = (pads[k] >> (i - 1)) & 1 == 1 end
    joypad.set(t)
    emu.frameadvance()
  end
  if waits() then
    savestate.save(string.format("%sseg_%04d.State", dir, tonumber(s)))
    log:write(string.format("%s %d %04X\n", s, k, emu.getregister("PC")))
    log:flush()
  end
end
log:close()
client.exit()
