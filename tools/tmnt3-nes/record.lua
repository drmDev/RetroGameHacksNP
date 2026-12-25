-- With record.py. Skips to the title, sets the stage (both ROMs: REC_LEVEL = the game's level number; the hack also shows it on its title,
-- REC_STAGE) and hands over: the player picks turtles himself. Notes the first frame of play (REC_START) and each press of keyboard M
-- (REC_MARKS). REC_TEST = frames: plays by itself (REC_2P = 1: two turtles), counts lost frames (REC_LOST), then closes BizHawk.
local E = os.getenv
local hack, level, stage, test = E("REC_KIND") == "hack", tonumber(E("REC_LEVEL")), tonumber(E("REC_STAGE")), tonumber(E("REC_TEST") or "0")
local n, started, held, menu, was = 0, nil, false, false, 0
local lost, two = 0, hack or E("REC_2P") == "1"
local function rd(a) return memory.read_u8(a, "RAM") end
local function note(path, v) local f = io.open(path, "a"); f:write(v, "\n"); f:close() end
local pad = {}
local function frame()
  if next(pad) then joypad.set(pad) end
  pad = {}
  emu.frameadvance()
  n = n + 1
end
local function tap(b) for _ = 1, 3 do pad["P1 " .. b] = true; frame() end for _ = 1, 8 do frame() end end

client.speedmode(800)
for _ = 1, 700 do frame() end
for _ = 1, 2 do pad["P1 Start"] = true; frame() end
for _ = 1, 60 do frame() end
if two then tap("Select") end
if hack then for _ = 2, stage do tap("Right") end end
client.speedmode(test > 0 and 6400 or 100)
gui.addmessage(two and "Start = begin. The computer plays the second turtle" or "Start = begin (Select: 1 or 2 turtles)")

while true do
  if test > 0 then
    if not started then
      if n % 40 < 2 then pad["P1 Start"], pad["P1 A"], pad["P2 A"] = true, rd(0x41) == 2, rd(0x41) == 2 and two and not hack end
    else
      pad["P1 Right"], pad["P1 B"] = n % 240 < 130, n % 24 < 3
      pad["P1 Left"] = n % 240 >= 170
    end
  end
  frame()
  local s = rd(0x20)
  if s == 6 and was ~= 6 and not hack then memory.write_u8(0x2D, level, "RAM") end      -- a new game: the level it starts in
  was = s
  if not started and s == 6 and rd(0x40) == 0x0E and rd(0x58) == level then
    started = n
    note(E("REC_START"), n)
  end
  if started and emu.islagged() then lost = lost + 1 end
  local m = input.get()["M"] or (test > 0 and n == test - 600) or false
  if m and not held and started then
    note(E("REC_MARKS"), n)
    gui.addmessage("Marked: a clip will start here")
  end
  held = m
  if test > 0 and n >= test then
    if started then note(E("REC_LOST"), lost .. " of " .. (n - started)) end
    client.exit()
  end
end
