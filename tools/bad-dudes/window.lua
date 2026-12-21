-- Read-before-write profile of one code window, for finding the per-player RAM state.
-- Env BH_WIN = "start,end" (hex CPU addresses: the window opens when PC executes `start` and
-- closes when it executes `end`, or any of "end1/end2/..."), e.g. C3F2,C3F5 around the player
-- update call.
-- Every RAM byte touched inside the window is classified per frame:
--   RW = first access was a read and it was also written (state carried between frames),
--   R  = only read (input), W = written before any read (scratch/output).
-- Env BH_WINADDR = "02A2-02BF" watches only that range (default: all RAM but the stack).
-- Logs the classes (summed over all frames) to <BH_DIR>/window.log, then runs run.lua.
local dir = (os.getenv("BH_DIR") or ".") .. "/"
local s, es = (os.getenv("BH_WIN") or ""):match("(%x+),([%x/]+)")
s = tonumber(s, 16)
local inside = false
local first, wrote = {}, {}
local rw, ro, wo = {}, {}, {}

event.on_bus_exec(function() inside = true; first = {}; wrote = {} end, s)
local function close()
  inside = false
  for a, k in pairs(first) do
    if k == "r" and wrote[a] then rw[a] = (rw[a] or 0) + 1
    elseif k == "r" then ro[a] = (ro[a] or 0) + 1
    else wo[a] = (wo[a] or 0) + 1 end
  end
end
for e in es:gmatch("%x+") do event.on_bus_exec(close, tonumber(e, 16)) end

local function watch(a)
  event.on_bus_read(function() if inside and not first[a] then first[a] = "r" end end, a)
  event.on_bus_write(function()
    if inside then
      if not first[a] then first[a] = "w" end
      wrote[a] = true
    end
  end, a)
end
local lo, hi = (os.getenv("BH_WINADDR") or ""):match("(%x+)-(%x+)")
if lo then  -- only these addresses (much faster)
  for a = tonumber(lo, 16), tonumber(hi, 16) do watch(a) end
else
  for a = 0x0000, 0x00FF do watch(a) end
  for a = 0x0100, 0x017F do watch(a) end  -- $0180-$01FF: stack
  for a = 0x0200, 0x06FF do watch(a) end
end

local function dumplog()
  local f = io.open(dir .. "window.log", "w")
  for _, pair in ipairs({{"RW", rw}, {"R", ro}, {"W", wo}}) do
    local keys = {}
    for a in pairs(pair[2]) do keys[#keys + 1] = a end
    table.sort(keys)
    local line = pair[1]
    for _, a in ipairs(keys) do line = line .. string.format(" %04X", a) end
    f:write(line, "\n")
  end
  f:close()
end
-- run.lua ends with client.exit(): write the log first
local exit = client.exit
client.exit = function() dumplog(); exit() end

dofile(os.getenv("BH_RUNLUA"))
