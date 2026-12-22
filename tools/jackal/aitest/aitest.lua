-- Run by ait.sh. env: JK_DIR workdir, JK_STATE state, JK_N frames, JK_INV (1 = P1 invincible),
-- JK_SHOT (shot every n frames), JK_RING=1 (last 12 frames of AI state before each death),
-- JK_CALL (hex address of PADHOOK's JSR AI_THINK; make_jackal_wingman.py with JK_SYMS=1 and a
-- disassembly show it). Scores: $07E4 jeep 1, $07E8 jeep 2 (3 BCD bytes).
local dir = os.getenv("JK_DIR") .. "/"
local N = tonumber(os.getenv("JK_N") or "3000")
local inv = os.getenv("JK_INV") == "1"
local SH = tonumber(os.getenv("JK_SHOT") or "150")
local log = io.open(dir .. "ai.log", "w")
client.speedmode(6400)
savestate.load(dir .. os.getenv("JK_STATE"))
local function r(a) return memory.read_u8(a, "RAM") end
local lasty, still, side, sidet = 0, 0, 1, 0
local deaths2, deaths1, warps, last2, last1 = 0, 0, 0, r(0x531), r(0x530)
local lx, ly = r(0x57), r(0x59)
local p2stuck, lag, l1a = 0, 0, r(0x1A)
local near, dsum, dn, wf, gren, lastgren = 0, 0, 0, 0, 0, 0
local ring = {}
local cyc = emu.totalexecutedcycles
local ai0, aisum, aimax, ain = 0, 0, 0, 0
local CALL = tonumber(os.getenv("JK_CALL") or "FE42", 16)
event.onmemoryexecute(function() ai0 = cyc() end, CALL)
event.onmemoryexecute(function() local c = cyc() - ai0; aisum = aisum + c; ain = ain + 1; if c > aimax then aimax = c end end, CALL + 3)
math.randomseed(1)
for f = 1, N do
  if inv then memory.write_u8(0x52, 0x20, "RAM") end
  if r(0x32) < 3 then memory.write_u8(0x32, 5, "RAM") end
  local y = r(0x58)
  if y == lasty and sidet == 0 then still = still + 1 else still = 0 end
  lasty = y
  if still > 20 then sidet = 70; side = (r(0x56) < 0x80) and 1 or -1; if math.random() < 0.45 then side = -side end; still = 0 end
  local p = {["P1 Up"] = true, ["P1 B"] = (f % 4) < 2, ["P1 A"] = (f % 16) == 0}
  if sidet > 0 then sidet = sidet - 1; p[side > 0 and "P1 Right" or "P1 Left"] = true; p["P1 Up"] = false end
  joypad.set(p)
  emu.frameadvance()
  local c1a = r(0x1A); if c1a == l1a then lag = lag + 1 end; l1a = c1a
  local x2, y2, s2, s1 = r(0x57), r(0x59), r(0x531), r(0x530)
  -- nearest enemy (not a shot) distance from P2
  local best = 999
  for i = 0, 15 do
    local ty = r(0x720 + i) & 0x7F
    if ty ~= 0 and r(0x520 + i) & 0x7F ~= 0 and r(0x520 + i) < 0x80 and r(0x730 + i) & 0x40 == 0
       and ty ~= 0x16 and ty ~= 0x3F and ty ~= 0x44 and not (ty >= 0x50 and ty < 0x53) then
      local d = math.max(math.abs(r(0x5A0 + i) - x2), math.abs(r(0x560 + i) - y2))
      if d < best then best = d end
    end
  end
  if s2 == 1 and best < 999 then dsum = dsum + best; dn = dn + 1 end
  if r(0x105) ~= 0 then wf = wf + 1 end
  if r(0x10E) & 0x80 ~= 0 and lastgren == 0 then gren = gren + 1 end
  lastgren = r(0x10E) & 0x80
  ring[#ring + 1] = string.format("  f%d P2 %02x,%02x btn %02x wf %d/%02x goal %d st %d sn %d near %d", f, x2, y2, r(0x10E), r(0x105), r(0x107), r(0x7D4), r(0x104), r(0x7DE), best)
  if #ring > 12 then table.remove(ring, 1) end
  if s2 >= 2 and last2 < 2 then
    deaths2 = deaths2 + 1
    local t = {}
    for i = 0, 15 do
      local ty = r(0x720 + i) & 0x7F
      if ty ~= 0 and r(0x520 + i) & 0x7F ~= 0 and r(0x520 + i) < 0x80 then
        local dx, dy = r(0x5A0 + i) - x2, r(0x560 + i) - y2
        if math.abs(dx) < 40 and math.abs(dy) < 40 then t[#t + 1] = string.format("t%02x f%02x (%d,%d)", ty, r(0x730 + i), dx, dy) end
      end
    end
    if os.getenv("JK_RING") == "1" then log:write(table.concat(ring, "\n") .. "\n") end
    log:write(string.format("f%d P2 died at %02x,%02x face %d | %s\n", f, x2, y2, r(0x65), table.concat(t, "; ")))
  end
  if s1 >= 2 and last1 < 2 then deaths1 = deaths1 + 1 end
  last2, last1 = s2, s1
  if math.abs(x2 - lx) > 16 or math.abs(y2 - ly) > 16 then
    if s2 == 1 then warps = warps + 1; log:write(string.format("f%d jump %02x,%02x -> %02x,%02x (P1 %02x,%02x) sn %d\n", f, lx, ly, x2, y2, r(0x56), r(0x58), r(0x7DE))) end
  end
  if x2 == lx and y2 == ly and s2 == 1 then p2stuck = p2stuck + 1 end
  lx, ly = x2, y2
  if f % SH == 0 then client.screenshot(dir .. string.format("shots/a%03d.png", f // SH)) end
end
local function score(a) return string.format("%02x%02x%02x", r(a), r(a + 1), r(a + 2)) end
local sc = {score(0x7E4) .. " vs P2 " .. score(0x7E8)}
log:write(string.format("AI cycles mean %.0f max %d\n", ain > 0 and aisum / ain or 0, aimax))
log:write(string.format("LAG %d  mean enemy dist %.0f  follow %d  grenades %d  score P1 %s\n", lag, dn > 0 and dsum / dn or 0, wf, gren, table.concat(sc, " ")))
log:write(string.format("END P2 deaths %d, P1 deaths %d, jumps %d, P2 still frames %d, lives %d/%d stage %02x\n", deaths2, deaths1, warps, p2stuck, r(0x31), r(0x32), r(0x30)))
local rf = io.open(dir .. "ram.bin", "wb")
for a = 0, 0x7FF do rf:write(string.char(r(a))) end
rf:close(); client.screenshot(dir .. "end.png")
log:close()
client.exit()
