-- Tecmo Super Bowl co-op: writes all 2 KiB of RAM every frame for FRAMES frames after ST, player 1 holding PAD
-- (to find the first byte that differs between two ROMs). Output ram.bin.
local D=os.getenv("BH_DIR") memory.usememorydomain("RAM")
client.speedmode(6400) emu.limitframerate(false) client.invisibleemulation(true)
savestate.load(os.getenv("ST")) local o=io.open(D.."/ram.bin","wb")
for f=1,tonumber(os.getenv("FRAMES") or "90") do
  joypad.set({["P1 "..(os.getenv("PAD") or "Right")]=true}) emu.frameadvance()
  local t=memory.read_bytes_as_array(0,2048) for i=1,2048,256 do o:write(string.char(table.unpack(t,i,i+255))) end
end
o:close() client.exit()
