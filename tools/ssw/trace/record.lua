-- Light-weight play recorder for the code map (BizHawk 2.9.1, bsnes core): costs almost nothing
-- while you play. It saves a savestate at the start of each segment and the pad input of every
-- frame; trace.lua (REPLAY=) later replays the segments headless with the full tracer.
-- A new segment starts when you load a savestate or rewind, and every 3600 frames (so segments can be
-- replayed in parallel). Every 600 frames a hash of WRAM is logged to check the replay.
-- Env: BH_DIR (work dir), TAG (recording name). Output: BH_DIR/rec_<TAG>/seg_NNNN.State/.txt
local W = os.getenv("BH_DIR") or "."
local TAG = os.getenv("TAG") or "play"
local DIR = W .. "/rec_" .. TAG
luanet.load_assembly("mscorlib"); luanet.import_type("System.IO.Directory").CreateDirectory(DIR)  -- (os.execute flashes a window)
local BTN = {"Up", "Down", "Left", "Right", "Select", "Start", "Y", "B", "X", "A", "L", "R"}

local seg, out, segframes = 0, nil, 0
local polled = {0, 0}
local function pads()
  local v = {0, 0}
  for p = 1, 2 do
    local j = joypad.get(p)
    for i, b in ipairs(BTN) do if j[b] then v[p] = v[p] | (1 << (i - 1)) end end
  end
  return v
end
local function new_segment()
  if out then out:close() end
  seg = seg + 1; segframes = 0
  local name = string.format("%s/seg_%04d", DIR, seg)
  savestate.save(name .. ".State")
  out = io.open(name .. ".txt", "w")
  out:write("# frame ", emu.framecount(), "\n")
end
-- the input the core actually read this frame (last poll wins)
event.oninputpoll(function() polled = pads() end)
local loading = false
event.onloadstate(function() loading = true end)
event.onexit(function() if out then out:close() end end)

-- TEST_FRAMES=n (headless self-test): load title.State, start a game with scripted input for
-- n frames, then exit; replay with trace.lua REPLAY=<TAG> and check "in sync".
local TEST = tonumber(os.getenv("TEST_FRAMES") or "0")
if TEST > 0 then client.speedmode(6400); savestate.load(W .. "/title.State") end
local tf = 0
new_segment()
while true do
  if TEST > 0 then
    tf = tf + 1
    if tf > TEST then out:close(); client.exit() end
    local t = {["P1 Right"] = tf % 200 < 150, ["P1 Y"] = tf % 7 < 3, ["P1 B"] = tf % 90 < 10,
               ["P1 Start"] = (tf % 400 == 20)}
    joypad.set(t)
  end
  polled = pads()
  local before = emu.framecount()
  emu.frameadvance()
  -- rewind (and anything else that jumps the frame counter) fires no loadstate event
  if emu.framecount() ~= before + 1 then loading = true end
  if loading then
    loading = false
    new_segment()
  else
    out:write(string.format("%X %X\n", polled[1], polled[2]))
    segframes = segframes + 1
    if segframes % 600 == 0 then out:write("H ", memory.hash_region(0, 0x20000, "WRAM"), "\n") end
    if segframes >= 3600 then new_segment() end
  end
end
