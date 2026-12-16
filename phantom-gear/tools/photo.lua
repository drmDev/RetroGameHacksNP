-- Photographer: boot to gameplay, then warp to (room, x, y) jobs and screenshot.
-- jobs file lines: tag room_hex x y
-- Work folder (jobs.txt in; photos/ and photo.log out): set PG_DIR, with a trailing slash.
local dir = os.getenv("PG_DIR") or "./"
local D = "68K RAM"
local jobfile = os.getenv("PG_JOBS") or (dir .. "jobs.txt")
local outdir = dir .. "photos/"
local log = io.open(dir .. "photo.log", "w")

local jobs = {}
for line in io.lines(jobfile) do
  local tag, room, x, y = line:match("^(%S+)%s+(%x+)%s+(%-?%d+)%s+(%-?%d+)")
  if tag then jobs[#jobs + 1] = {tag = tag, room = tonumber(room, 16), x = tonumber(x), y = tonumber(y)} end
end

local basestate = os.getenv("PG_BASESTATE")
if basestate and #basestate > 0 then savestate.load(basestate) else
local f = 0
while f < 9000 and (memory.read_u32_be(0x100c, D) & 0xffffff) == 0 do
  f = f + 1
  if f % 90 < 5 and f > 200 then joypad.set({["P1 Start"] = true}) end
  if f % 90 >= 45 and f % 90 < 50 and f > 200 then joypad.set({["P1 A"] = true}) end
  emu.frameadvance()
end
for g = 1, 400 do emu.frameadvance() end
end
local st = os.getenv("PG_STATEOUT") or (dir .. "photo_base.State")
savestate.save(st)
client.speedmode(6400)
client.screenshot(st .. ".png")

for _, j in ipairs(jobs) do
  savestate.load(st)
  for f = 1, 10 do emu.frameadvance() end
  memory.write_u32_be(0x100c, 0xff000000 + j.room, D)
  memory.write_u16_be(0x10b8, j.x, D); memory.write_u16_be(0x10ba, j.y, D); memory.write_u16_be(0x10bc, 0x3a0, D)
  memory.write_u16_be(0x10fa, memory.read_u16_be(0xa1e6, D), D)
  memory.write_u16_be(0xa1e0, 0, D)
  memory.write_u8(0x0030, (memory.read_u8(0x0030, D) | 0x40), D)
  for f = 1, 75 do
    emu.frameadvance()
    if f > 30 then memory.write_u16_be(0x10c6, j.x, D); memory.write_u16_be(0x10ca, j.y, D) end
  end
  client.screenshot(outdir .. j.tag .. ".png")
  local s = j.tag
  for a = 0xa440, 0xa45e, 2 do s = s .. string.format(" %04x", memory.read_u16_be(a, D)) end
  s = s .. string.format(" | px %d py %d", memory.read_u16_be(0x10c6, D), memory.read_u16_be(0x10ca, D))
  log:write(s, "\n"); log:flush()
end
log:close()
client.exit()
