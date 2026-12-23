-- With record.py: notes the first frame of the stage (REC_SCENE = mode,level in hex; not the title's
-- demos, $0903 = 0), so the video can start there, and each press of keyboard M (REC_MARKS) for clips.
-- TEST=<frames>: plays by itself (title -> stage 2, simple driving), then closes BizHawk.
local kind, out, test = os.getenv("REC_KIND"), os.getenv("REC_START"), tonumber(os.getenv("REC_TEST") or "0")
local dom = kind == "sa1" and "SA1 BWRAM" or "WRAM"
local n, started, held = 0, nil, false
local mode, level = os.getenv("REC_SCENE"):match("(%x+),(%x+)")
mode, level = tonumber(mode, 16), tonumber(level, 16)
local function rd(a) return memory.read_u16_le(a, dom) end
while true do
  if test > 0 then
    local p = {}
    if not started then
      if n >= 1500 and n < 1503 and kind == "sa1" and level == 4 then p.Right = true
      elseif n >= 1515 and n % 120 < 3 then p.Start = true end
    else
      p.Y, p.B = true, n % 300 > 210
      p.Left, p.Right = n % 240 < 25, n % 240 >= 120 and n % 240 < 145
    end
    joypad.set(p, 1)
  end
  emu.frameadvance()
  n = n + 1
  if not started and rd(0x4DA) == mode and rd(0x368) == level and rd(0x4DE) > 0 and rd(0x903) == 0 then
    started = n
    local f = io.open(out, "w"); f:write(n, "\n"); f:close()
  end
  local m = input.get()["M"] or (test > 0 and (n == test - 900 or n == test - 300)) or false
  if m and not held and started then
    local f = io.open(os.getenv("REC_MARKS"), "a"); f:write(n, "\n"); f:close()
    gui.addmessage("Marked: a clip will start here")
  end
  held = m
  if test > 0 and n >= test then client.exit() end
end
