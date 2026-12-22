-- Shared headless drivers for Super Star Wars trace scripts (BizHawk 2.9.1, bsnes core).
--   local drive = dofile(".../driver.lua")
--   drive(W, finish)   plays DEMO=n (attract demo from W/title.State) or REPLAY=name
--                      (record.lua recording W/rec_<name>/, SEGS=a-b) and calls finish(tag)
-- Env as trace.lua: DEMO, REPLAY, SEGS, TAG, INPUT / AUTO + SEL (see below; give TAG too); LOWRAM (domain of RAM $0000-$1FFF); BOOT=1 plays the demo from power-on (no title.State).
return function(W, finish)
  -- LOWRAM: memory domain holding the game's $0000-$1FFF ("SA1 BWRAM" once relocation phase C is in)
  LOWRAM = os.getenv("LOWRAM") or "WRAM"
  local DEMO = tonumber(os.getenv("DEMO") or "0")
  local REPLAY = os.getenv("REPLAY"); local SEGS = os.getenv("SEGS")
  local tag = os.getenv("TAG") or (DEMO > 0 and ("demo" .. DEMO)) or
    (REPLAY and (REPLAY .. (SEGS and ("_" .. SEGS) or ""))) or "x"
  client.speedmode(6400)
  if REPLAY then
    local dir = W .. "/rec_" .. REPLAY
    local lo, hi = 1, 9999
    if SEGS then lo, hi = SEGS:match("(%d+)-(%d+)"); lo, hi = tonumber(lo), tonumber(hi) end
    local names = {"Up", "Down", "Left", "Right", "Select", "Start", "Y", "B", "X", "A", "L", "R"}
    for s = lo, hi do
      local name = string.format("%s/seg_%04d", dir, s)
      local f = io.open(name .. ".txt", "r")
      if not f then break end
      savestate.load(name .. ".State")
      for line in f:lines() do
        local a, b = line:match("^(%x+) (%x+)$")
        if a then
          local v = {tonumber(a, 16), tonumber(b, 16)}
          local t = {}
          for p = 1, 2 do
            for i, n in ipairs(names) do
              if v[p] & (1 << (i - 1)) ~= 0 then t["P" .. p .. " " .. n] = true end
            end
          end
          joypad.set(t)
          emu.frameadvance()
        end
      end
      f:close()
    end
  elseif os.getenv("AUTO") then
    -- AUTO=n from power-on: SEL presses of Right on the title (the SA-1 build's stage select),
    -- Start, then n frames of blind play (as trace.lua AUTO: Start skips scenes)
    local function run(n, b)
      for i = 1, n do
        local t = {}
        if b then for k in b:gmatch("%a+") do t["P1 " .. k] = true end end
        joypad.set(t)
        emu.frameadvance()
      end
    end
    run(1500)
    for i = 1, tonumber(os.getenv("SEL") or "0") do run(3, "Right"); run(12) end
    run(3, "Start")
    local HERO, picked = tonumber(os.getenv("HERO") or "0"), false
    local pat = {"Y+Right", "Y", "Y+Left", "B+Right", "Y+Up", "Y+Down", "B+Left", "Y+Right"}
    for f = 0, tonumber(os.getenv("AUTO")) - 1, 6 do
      local mode = memory.read_u16_le(0x04DA, LOWRAM)
      if mode == 0x0C and HERO > 0 and not picked then
        -- hero select: HERO presses of Right (0 Luke, 1 Han, 2 Chewbacca), then Start below
        run(60); for i = 1, HERO do run(3, "Right"); run(20) end; run(3, "Start"); run(3)
        picked = true
      end
      if mode ~= 0x0C then picked = false end
      if (mode == 0 or mode == 2 or mode == 0x0A or mode == 0x0C) and f % 120 == 0 then
        run(3, "Start"); run(3)
      else
        run(3, pat[(f // 90) % #pat + 1]); run(3)
      end
    end
  elseif os.getenv("INPUT") then
    -- INPUT="frame:Button[+Button]*n,..." from power-on (P1 buttons, held n frames), then
    -- FRAMES (default: 300 after the last press)
    local ev, last = {}, 0
    for f, b, n in os.getenv("INPUT"):gmatch("(%d+):([%a+]+)%*(%d+)") do
      f, n = tonumber(f), tonumber(n)
      for k = f, f + n - 1 do ev[k] = b end
      if f + n > last then last = f + n end
    end
    for i = 1, tonumber(os.getenv("FRAMES") or (last + 300)) do
      local t = {}
      if ev[i] then for b in ev[i]:gmatch("%a+") do t["P1 " .. b] = true end end
      joypad.set(t)
      emu.frameadvance()
    end
  elseif DEMO > 0 then
    local first = false
    event.onmemoryexecute(function() memory.write_u16_le(0x0903, DEMO - 1, LOWRAM) end, 0x81E604)
    event.onmemoryexecute(function() first = true end, 0x81E6C4)
    if os.getenv("BOOT") ~= "1" then savestate.load(W .. "/title.State") end
    for i = 1, 9000 do
      emu.frameadvance()
      if first and memory.read_u16_le(0x0903, LOWRAM) == 0 then break end
    end
    for i = 1, 120 do emu.frameadvance() end
  end
  finish(tag)
  client.exit()
end
