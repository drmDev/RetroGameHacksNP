-- start mission M area A in a 2 PLAYERS game from menu.State (title menu); saves m<M>a<A>.State and a screenshot
local dir = os.getenv("BH_DIR").."/"
local log = io.open(dir.."out.log","w")
client.speedmode(6400)
savestate.load(dir.."menu.State")
local M=tonumber(os.getenv("M")) local A=tonumber(os.getenv("A"))
local function r(a) return memory.read_u8(a,"RAM") end
-- select 2 players
for f=1,4 do joypad.set({["P1 Select"]=true}) emu.frameadvance() end
for f=1,10 do emu.frameadvance() end
memory.write_u8(0x150,M,"RAM")
for f=1,4 do joypad.set({["P1 Start"]=true}) emu.frameadvance() end
local ok=false
for f=1,3000 do
  if r(0x6AB)==M then memory.write_u8(0x6AC,A,"RAM") end
  emu.frameadvance()
  if r(0x3D)==M and r(0x3E)==A and r(0x4A)>=0x80 and r(0x4B)>=0x80 and r(0x33)==0xFF then ok=true break end
end
for f=1,60 do emu.frameadvance() end
log:write(string.format("M%d A%d ok=%s 3d=%d 3e=%d x=%d\n",M,A,tostring(ok),r(0x3D),r(0x3E),r(0x5A)+256*r(0x62)))
savestate.save(dir..string.format("m%da%d.State",M,A))
client.screenshot(dir..string.format("m%da%d.png",M,A))
log:close() client.exit()
