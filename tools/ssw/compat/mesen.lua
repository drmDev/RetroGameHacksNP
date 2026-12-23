-- Mesen (MesenCE, --testRunner) driver of scenario.lua; same outputs as bh.lua.
-- Needs a portable Mesen copy whose settings.json has "AllowIoOsAccess": true (run.sh makes it).
-- Env: BH_DIR, TAG, COMPAT_DIR (this folder: Mesen gives the script no path of its own).
-- The test runner quits after 100 s (exit 127; ~100 SA-1 frames/s), so a run goes in parts of
-- PART frames: each part ends by saving <tag>.part (state, frame, held pattern) and exit 2;
-- run.sh relaunches until exit 0 and the next part resumes from that file.
local W = os.getenv("BH_DIR") or "."
local TAG = os.getenv("TAG") or "x"
local src = io.open(os.getenv("COMPAT_DIR") .. "/scenario.lua"):read("a")
local S = load(src)()
local dir = W .. "/" .. TAG
os.execute('mkdir "' .. dir:gsub("/", "\\") .. '" 2>nul')
local PART = tonumber(os.getenv("PART") or "6000")
local partf = W .. "/" .. TAG .. ".part"
local resume = io.open(partf, "rb")
local start, state = 0, nil
if resume then
  start = tonumber(resume:read("l")); S.setcur(resume:read("l")); state = resume:read("a"); resume:close()
end
local mode = start > 0 and "a" or "w"
local log = io.open(W .. "/" .. TAG .. ".log", mode)
local pads = io.open(W .. "/" .. TAG .. ".pads", mode)
-- RAM=wram: an original ROM (stage_rom.py), whose game RAM is still in WRAM
local MT = os.getenv("RAM") == "wram" and emu.memType.snesWorkRam or emu.memType.snesSaveRam
local function rd(a) return emu.read16(a, MT) end
local f, padf = start, -1
local KEY = {A = "a", B = "b", X = "x", Y = "y", L = "l", R = "r", Up = "up", Down = "down",
  Left = "left", Right = "right", Start = "start", Select = "select"}
emu.addEventCallback(function()
  local b = S.pad(f, rd(S.ADDR.mode))
  if padf ~= f and b ~= "" then pads:write(f, " ", b, "\n"); padf = f end
  local t = {}
  for k in b:gmatch("%a+") do t[KEY[k]] = true end
  emu.setInput(t, 0)
end, emu.eventType.inputPolled)
-- Mesen takes and loads savestates only inside an exec callback of the main CPU: arm one
-- over the whole address space for the next instruction, then drop it
local save, hook = false, nil
local function at_next_instruction(fn)
  hook = emu.addMemoryCallback(function()
    emu.removeMemoryCallback(hook, emu.callbackType.exec, 0, 0xFFFFFF)
    fn()
  end, emu.callbackType.exec, 0, 0xFFFFFF)
end
if state then at_next_instruction(function() emu.loadSavestate(state); state = nil end) end
emu.addEventCallback(function()
  if state or save then return end
  f = f + 1
  if f % S.LOG == 0 then
    local r = {}
    for k, a in pairs(S.ADDR) do r[k] = rd(a) end
    log:write(S.logline(f, r)); log:flush()
  end
  if f % S.SHOT == 0 and f >= S.FROM then
    local g = io.open(string.format("%s/%05d.png", dir, f), "wb"); g:write(emu.takeScreenshot()); g:close()
  end
  if f >= S.FRAMES then
    log:write("end\n"); log:close(); pads:close(); os.remove(partf)
    emu.stop(0)
  elseif f - start >= PART then
    log:close(); pads:close(); save = true
    at_next_instruction(function()
      local o = io.open(partf, "wb"); o:write(f, "\n", S.getcur(), "\n", emu.createSavestate()); o:close()
      emu.stop(2)
    end)
  end
end, emu.eventType.endFrame)
