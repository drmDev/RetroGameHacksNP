-- Lists memory domains and reads the NMI counter ($04DC, bus $00:64DC in the SA-1 build).
local W = os.getenv("BH_DIR") or "."
local f = io.open(W .. "/probe.txt", "w")
f:write("core ", tostring(emu.getsystemid()), "\n")
for _, d in ipairs(memory.getmemorydomainlist()) do f:write("dom ", d, " ", memory.getmemorydomainsize(d), "\n") end
client.speedmode(6400)
for i = 1, 600 do emu.frameadvance() end
local ok, v = pcall(memory.read_u16_le, 0x64DC, "System Bus")
f:write("bus64DC ", tostring(ok), " ", tostring(v), "\n")
client.screenshot(W .. "/probe.png")
f:close()
client.exit()
