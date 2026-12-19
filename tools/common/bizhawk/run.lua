-- Command-driven harness. Env BH_CMDS = command file. Commands (one per line):
-- wait N | press BTN[+BTN] N | shot name | poke addr val | load file | save file | dump name addr len [domain] | domains
-- zap X Y N (NES Zapper in port 2: aim at X,Y, hold the trigger N frames) | aim X Y N (aim only) | regs
local dir = (os.getenv("BH_DIR") or ".") .. "/"
local cmdfile = os.getenv("BH_CMDS") or (dir .. "cmds.txt")
local log = io.open(dir .. "run.log", "w")
local D = os.getenv("BH_DOM") or "WRAM"
client.speedmode(6400)
for line in io.lines(cmdfile) do
  local w = {}
  for t in line:gmatch("%S+") do w[#w + 1] = t end
  local c = w[1]
  if c == "wait" then
    for i = 1, tonumber(w[2]) do emu.frameadvance() end
  elseif c == "press" then
    local p = {}
    for b in w[2]:gmatch("[^+]+") do p["P1 " .. b] = true end
    for i = 1, tonumber(w[3]) do joypad.set(p); emu.frameadvance() end
  elseif c == "shot" then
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
  elseif c == "domains" then
    for _, n in ipairs(memory.getmemorydomainlist()) do log:write(n, "\n") end
  end
  log:flush()
end
log:close()
client.exit()
