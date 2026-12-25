-- BizHawk driver of scenario.lua. Env: BH_DIR (output), TAG, DOM = memory domain of the SA-1
-- BW-RAM ("SA1 BWRAM" bsnes v115, "CARTRAM" old bsnes/Faust, "" none: Snes9x), INPUTS = a
-- pads file (lines "frame buttons") replayed instead of the script (for a core without RAM).
-- Output: BH_DIR/<tag>.log (RAM every 60 frames, "-1" when unreadable), BH_DIR/<tag>/NNNNN.png
local W = os.getenv("BH_DIR") or "."
local TAG = os.getenv("TAG") or "x"
local here = debug.getinfo(1, "S").source:sub(2):match("(.*[/\\])") or ""
local S = dofile(here .. "scenario.lua")
local D = os.getenv("DOM") or ""
local dir = W .. "/" .. TAG
luanet.load_assembly("mscorlib"); luanet.import_type("System.IO.Directory").CreateDirectory(dir)  -- (os.execute flashes a window)
local log = io.open(W .. "/" .. TAG .. ".log", "w")
local pads = io.open(W .. "/" .. TAG .. ".pads", "w")
local given
if (os.getenv("INPUTS") or "") ~= "" then
  given = {}
  for l in io.lines(os.getenv("INPUTS")) do
    local f, b = l:match("^(%d+) (%S+)$")
    if f then given[tonumber(f)] = b end
  end
end
local function rd(a) if D == "" then return -1 end return memory.read_u16_le(a, D) end
client.speedmode(6400)
for f = 0, S.FRAMES - 1 do
  local b
  if given then b = given[f] or "" else b = S.pad(f, rd(S.ADDR.mode)) end
  if b ~= "" then
    pads:write(f, " ", b, "\n")
    local t = {}
    for k in b:gmatch("%a+") do t["P1 " .. k] = true end
    joypad.set(t)
  end
  emu.frameadvance()
  local g = f + 1
  if g % S.LOG == 0 then
    local r = {}
    for k, a in pairs(S.ADDR) do r[k] = rd(a) end
    log:write(S.logline(g, r)); log:flush()
  end
  if g % S.SHOT == 0 and g >= S.FROM then client.screenshot(string.format("%s/%05d.png", dir, g)) end
end
log:write("end\n"); log:close(); pads:close()
client.exit()
