-- Who reaches the PCs in SITES (hex, space separated)? At each hit logs the registers, the
-- direct-page vector $4B-$4D and the 9 bytes above the stack pointer (return addresses), once
-- per distinct record (the stack read from LOWRAM, $xFFF-masked). Env as driver.lua; output callers_<tag>.txt in BH_DIR.
local W = os.getenv("BH_DIR") or "."
local here = debug.getinfo(1, "S").source:sub(2):match("(.*[/\\])") or ""
local drive = dofile(here .. "driver.lua")
local seen, lines = {}, {}
for s in (os.getenv("SITES") or ""):gmatch("%x+") do
  local a = tonumber(s, 16)
  event.onmemoryexecute(function()
    local r = emu.getregisters()
    local sp = (r["S"] or 0) & 0xFFFF
    local d = (r["D"] or 0) & 0xFFFF
    local st = {}
    for k = 1, 9 do st[#st + 1] = string.format("%02X", memory.read_u8((sp + k) & 0x1FFF, LOWRAM)) end
    local keys = {}
    for k, v in pairs(r) do keys[#keys + 1] = k .. "=" .. string.format("%X", v) end
    table.sort(keys)
    local l = string.format("%06X stack %s | %s", a, table.concat(st, " "), table.concat(keys, " "))
    local key = string.format("%06X %s", a, table.concat(st, " "))
    if not seen[key] then seen[key] = true; lines[#lines + 1] = l end
  end, a)
end
drive(W, function(tag)
  local o = io.open(W .. "/callers_" .. tag .. ".txt", "w")
  for _, l in ipairs(lines) do o:write(l, "\n") end
  o:close()
end)
