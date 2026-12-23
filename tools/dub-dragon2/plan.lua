-- Flying Jimmy: which moves he picks and what becomes of them (player 1 idle). Env: BH_DIR, STATE, FRAMES. plan.txt: a line per
-- change of plan or state (PLAN $0185: 0 spin, 1 knee, 2 kick, 3 punch, $80 none), then picks per plan
local dir=os.getenv("BH_DIR").."/" client.speedmode(6400) client.invisibleemulation(true) local function r(a) return memory.read_u8(a,"RAM") end
savestate.load(os.getenv("STATE")) for a=0x185,0x189 do memory.write_u8(a,a==0x185 and 0x80 or 0,"RAM") end
local L=io.open(dir.."plan.txt","w") local key,pick,pp="",{},0x80
for n=1,tonumber(os.getenv("FRAMES") or 1500) do memory.write_u8(0x41E,0x7F,"RAM") joypad.set({}) emu.frameadvance()
 local p,s=r(0x185),r(0x44)&0x7F local k=p.."/"..s.."/"..r(0x187).."/"..(r(0x114)&0xC0).."/"..r(0x121)
 if p~=pp and p<4 then pick[p]=(pick[p] or 0)+1 end pp=p
 if k~=key or n%200==0 then key=k local t="" for i=0,3 do if r(0x3C+i)>=0x80 then t=t..string.format(" |%d x%d y%d s%02X",i,r(0x77+i)+256*r(0x80+i)-r(0xD0)-256*r(0xD1),r(0x92+i),r(0x43+i)&0x7F) end end
  L:write(string.format("%5d plan%02X j%d bal%d s%02X v%02X.%02X adx%02X tgt%d h%02X%s\n",n,p,r(0x187),r(0x188),s,r(0x326),r(0x32F),r(0x128),r(0x121),r(0x114),t)) end end
L:write(string.format("END picks spin %d knee %d kick %d punch %d\n",pick[0] or 0,pick[1] or 0,pick[2] or 0,pick[3] or 0)) L:close() client.exit()
