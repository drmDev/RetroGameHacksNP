-- dump RAM + mapped banks at every Kth execution of PC (env SNAP_PC hex) during scripted play
local W=os.getenv("BH_DIR"); local ST=os.getenv("ST"); local K=tonumber(os.getenv("K") or "3"); local L=tonumber(os.getenv("L") or "2400")
local PC=tonumber(os.getenv("SNAP_PC") or "C8A9",16)
client.speedmode(6400)
local out=io.open(W.."/snap_"..ST..".bin","wb")
local n=0; local cnt=0
event.onmemoryexecute(function()
  n=n+1; if n%K~=0 then return end
  local r=memory.read_bytes_as_array(0,0x800,"RAM")
  local b6=memory.read_u8(0x9FFF,"System Bus"); local b7=memory.read_u8(0xBFFF,"System Bus")
  local t={}
  for i=1,0x800 do t[i]=string.char(r[i]) end
  out:write(string.char(b6,b7)); out:write(table.concat(t)); cnt=cnt+1
end, PC)
local function step(i)
  local b={}
  if (i%400)<330 then b.Right=true elseif (i%400)<360 then b.Left=true end
  if i%14<2 then b.A=true end
  if i%20==7 then b.B=true end
  if i%50==25 then b.Down=true end
  joypad.set(b,1)
  memory.write_u8(0x2AB,8,"RAM"); memory.write_u8(0x2BE,3,"RAM")
  emu.frameadvance()
end
savestate.load(W.."/st"..ST..".State")
for i=1,L do step(i) end
out:close(); client.exit()
