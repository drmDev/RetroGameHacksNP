-- Command-driven harness. Env BH_CMDS = command file. Commands (one per line):
-- wait N | press BTN[+BTN] N (controller 2 buttons as P2.BTN, e.g. press Right+P2.Left 30) | shot name | poke addr val | load file | save file | dump name addr len [domain] | domains
-- zap X Y N (NES Zapper in port 2: aim at X,Y, hold the trigger N frames) | aim X Y N (aim only) | regs
-- watch START END (hex system-bus addresses: from now on, note every write to them) | unwritten name
-- (log the watched addresses nobody wrote since `watch`: free-RAM candidates; play through
-- title, demo, a level, a death and Game Over between the two)
local dir = (os.getenv("BH_DIR") or ".") .. "/"
local cmdfile = os.getenv("BH_CMDS") or (dir .. "cmds.txt")
local log = io.open(dir .. "run.log", "w")
local D = os.getenv("BH_DOM") or "WRAM"
local watched, written = {}, {}
client.speedmode(6400)
local prev
for line in io.lines(cmdfile) do
  local w = {}
  for t in line:gmatch("%S+") do w[#w + 1] = t end
  local c = w[1]
  if c == "wait" then
    for i = 1, tonumber(w[2]) do emu.frameadvance() end
  elseif c == "press" then
    local p = {}
    for b in w[2]:gmatch("[^+]+") do
      if b:sub(1, 3) == "P2." then p["P2 " .. b:sub(4)] = true else p["P1 " .. b] = true end
    end
    for i = 1, tonumber(w[3]) do joypad.set(p); emu.frameadvance() end
  elseif c == "shot" then
    if prev == "press" then  -- the picture is taken before this frame's PPU updates land
      log:write("warning: shot ", w[2], " right after a press shows the screen one step behind; put `wait 2` between\n")
    end
    client.screenshot(dir .. "shots/" .. w[2] .. ".png")
  elseif c == "poke" then
    memory.write_u8(tonumber(w[2], 16), tonumber(w[3], 16), D)
  elseif c == "load" then
    savestate.load(dir .. w[2])
  elseif c == "save" then
    savestate.save(dir .. w[2])
  elseif c == "dump" then
    local s = w[2]
    local dom = w[5] and table.concat(w, " ", 5) or D  -- domain names may contain spaces
    for a = tonumber(w[3], 16), tonumber(w[3], 16) + tonumber(w[4], 16) - 1 do
      s = s .. string.format(" %02x", memory.read_u8(a, dom))
    end
    log:write(s, "\n")
  elseif c == "zap" or c == "aim" then
    for i = 1, tonumber(w[4]) do
      joypad.setanalog({["P2 Zapper X"] = tonumber(w[2]), ["P2 Zapper Y"] = tonumber(w[3])})
      joypad.set({["P2 Fire"] = (c == "zap")})
      emu.frameadvance()
    end
  elseif c == "regs" then
    local r = emu.getregisters()
    log:write(string.format("regs PC=%04X A=%02X X=%02X Y=%02X S=%02X", r["PC"], r["A"], r["X"], r["Y"], r["S"]), "\n")
  elseif c == "watch" then
    for a = tonumber(w[2], 16), tonumber(w[3], 16) do
      if not watched[a] then
        watched[a] = true
        event.on_bus_write(function() written[a] = true end, a)
      end
    end
  elseif c == "unwritten" then
    local s, keys = w[2], {}
    for a in pairs(watched) do if not written[a] then keys[#keys + 1] = a end end
    table.sort(keys)
    for _, a in ipairs(keys) do s = s .. string.format(" %04x", a) end
    log:write(s, "\n")
  elseif c == "domains" then
    for _, n in ipairs(memory.getmemorydomainlist()) do log:write(n, "\n") end
  elseif c and not c:match("^#") then
    log:write("unknown command: ", line, "\n")
  end
  prev = c
  log:flush()
end
log:close()
client.exit()
