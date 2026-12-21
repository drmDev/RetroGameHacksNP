-- Access tracer for research: hooks bus reads/writes on the addresses in env BH_TRACE
-- ("r:0221,w:02A6-02AF,x:C228"), logs each distinct (kind, addr, PC, caller chain) once
-- to <BH_DIR>/trace.log, then runs the normal harness command file via run.lua.
-- Caller chain = the return addresses found on the stack (JSR pushes PC+2), up to 4 deep.
-- usage: tools/bad-dudes/trace.sh <rom> <cmds.txt> <workdir> "<spec>"
local dir = (os.getenv("BH_DIR") or ".") .. "/"
local spec = os.getenv("BH_TRACE") or ""
local tl = io.open(dir .. "trace.log", "w")
local seen = {}
local active = true
local withregs = os.getenv("BH_REGS") == "1"  -- add A/X/Y to each entry (and to the dedup key)
local nochain = os.getenv("BH_NOCHAIN") == "1"  -- log (addr, PC, banks) only
-- Each PRG bank ends in its own number (the NMI saves banks by reading $9FFF/$BFFF), so the
-- banks mapped at $8000/$A000 are read back at hook time.
local function banks()
  return memory.read_u8(0x9FFF, "System Bus"), memory.read_u8(0xBFFF, "System Bus")
end

local function chain()
  local s = emu.getregister("S")
  local out = {}
  -- walk up the stack: pairs of bytes that look like a return address into ROM
  local sp = s + 1
  while sp <= 0x1FE and #out < 4 do
    local lo = memory.read_u8(0x100 + sp, "System Bus")
    local hi = memory.read_u8(0x100 + sp + 1, "System Bus")
    local a = hi * 256 + lo
    if a >= 0x8000 then
      out[#out + 1] = string.format("%04X", (a + 1) % 0x10000 - 3)
      sp = sp + 2
    else
      sp = sp + 1
    end
  end
  return table.concat(out, "<")
end

local function hook(kind, a)
  local f = function()
    if not active then return end
    local pc = emu.getregister("PC")
    local c = nochain and "" or chain()
    local r6, r7 = banks()
    local regs = ""
    if withregs then
      local r = emu.getregisters()
      regs = string.format(" A=%02X X=%02X Y=%02X", r["A"], r["X"], r["Y"])
    end
    local key = kind .. a .. ":" .. pc .. ":" .. c .. r6 .. r7 .. regs
    if not seen[key] then
      seen[key] = true
      tl:write(string.format("%s %04X pc=%04X f=%d banks=%d/%d%s via %s\n", kind, a, pc, emu.framecount(), r6, r7, regs, c))
      tl:flush()
    end
  end
  if kind == "r" then event.on_bus_read(f, a)
  elseif kind == "w" then event.on_bus_write(f, a)
  else event.on_bus_exec(f, a) end
end

-- "m:PC=ADDR/ADDR/..." logs those RAM bytes every time PC executes (not deduplicated), e.g.
-- m:C3EB=02A6/0524 samples both players' X at the start of the player update each frame.
for pc, list in spec:gmatch("m:(%x+)=([%x/]+)") do
  local addrs = {}
  for a in list:gmatch("%x+") do addrs[#addrs + 1] = tonumber(a, 16) end
  event.on_bus_exec(function()
    local out = {}
    for _, a in ipairs(addrs) do out[#out + 1] = string.format("%02X", memory.read_u8(a, "System Bus")) end
    tl:write(string.format("m %s f=%d %s\n", pc, emu.framecount(), table.concat(out, " ")))
  end, tonumber(pc, 16))
end
for item in spec:gmatch("[^,]+") do
  local kind, a1, a2 = item:match("^(%a):(%x+)%-?(%x*)$")
  if kind then
    a1 = tonumber(a1, 16); a2 = (a2 ~= "" and tonumber(a2, 16)) or a1
    for a = a1, a2 do hook(kind, a) end
  end
end

dofile(os.getenv("BH_RUNLUA"))
