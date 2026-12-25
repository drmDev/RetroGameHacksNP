-- nesim.py <game> boot: the RAM after each frame from power-on into the file RAM, FRAMES=n of them, with the buttons of `boot` in
-- nesim/src/bench.rs (Start and A now and then)
client.speedmode(6400)
local out = io.open(os.getenv("RAM"), "wb")
for i = 0, tonumber(os.getenv("FRAMES")) - 1 do
  local k = i % 300
  joypad.set({["P1 Start"] = k < 3, ["P1 A"] = k > 296})
  emu.frameadvance()
  local m = memory.read_bytes_as_array(0, 0x800, "RAM")
  for j = 1, #m do m[j] = string.char(m[j]) end
  out:write(table.concat(m))
end
out:close()
client.exit()
