-- P1 idle and pinned at full health; Jimmy fights. Damage by the move he was in. edge = frames he spends within 32 px of the screen's side while enemies are out; p1hurt = player 1 hit while Jimmy flies near him (mode B)
local dir=os.getenv("BH_DIR").."/" client.speedmode(6400) client.invisibleemulation(true) local function r(a) return memory.read_u8(a,"RAM") end
savestate.load(os.getenv("STATE")) memory.write_u8(0x17D,0x80,"RAM") memory.write_u8(0x17B,0,"RAM") memory.write_u8(0x180,0,"RAM") memory.write_u8(0x181,0,"RAM") for a=0x101,0x1FE do if r(a)==0xB9 and r(a+1)==0xF4 and a>emu.getregister("S")+0x100 then bad="UNSAFE STATE (made inside bank 8 code) " end end for a=0x185,0x189 do memory.write_u8(a,a==0x185 and 0x80 or 0,"RAM") end
local hp,lost,deaths,kills,dmg,by,mv,idle,near,van=r(0x41F),0,0,0,0,{},{},0,0,0 local eh,ps,on,ph={r(0x420),r(0x421)},0,{0,0},0 local N=tonumber(os.getenv("FRAMES") or 2700)
local nm={[0x35]="kick",[0x39]="spin",[0x3A]="knee",[0x57]="hold"} local edge,p1h,pj=0,0,0 local fr=0 local pl=r(0x433)
for n=1,N do memory.write_u8(0x41E,0x7F,"RAM") if r(0x432)<3 then memory.write_u8(0x432,3,"RAM") end if r(0x433)<3 then memory.write_u8(0x433,3,"RAM") end
 joypad.set({}) emu.frameadvance() local s=r(0x44)&0x7F local ph1=0x7F-r(0x41E) if ph1>0 and nm[s] and s~=0x57 and math.abs(r(0x77)-r(0x78))<48 then p1h=p1h+1 end local h=r(0x41F) if h<hp then lost=lost+hp-h if h==0 then deaths=deaths+1 end end hp=h
 local v=r(0x17B) if v>0 and ph==0 then van=van+1 end ph=v
 for i=1,2 do local e,o=r(0x41F+i),r(0x3D+i)&0x80 if e<eh[i] and o~=0 then dmg=dmg+eh[i]-e local k=nm[s] or nm[ps] or "punch" by[k]=(by[k] or 0)+eh[i]-e end local es=r(0x44+i)&0x7F if es==0x26 and on[i]~=0x26 and o~=0 then kills=kills+1 end on[i]=es eh[i]=e end
 if s~=ps then local k=nm[s] if k then mv[k]=(mv[k] or 0)+1 end end ps=s
 local any=(r(0x3E)|r(0x3F))&0x80~=0 if any then fr=fr+1 local jx=r(0x78)+256*r(0x81)-r(0xD0)-256*r(0xD1) if jx<0x20 or jx>0xE0 then edge=edge+1 end if r(0x121)==0 then idle=idle+1 end end end
local function f(t) local o="" for _,k in ipairs({"punch","kick","spin","knee","hold"}) do if t[k] then o=o..k.." "..t[k].." " end end return o end
local L=io.open(dir.."fight.txt","w") L:write(bad or "",string.format("dmg %d kills %d lost %d deaths %d  | enemies there %d, no target %d | moves: %s| dmg by: %s| van %d edge %d p1hurt %d area %d step %d\n",dmg,kills,lost,deaths,fr,idle,f(mv),f(by),van,edge,p1h,r(0x422),r(0x423))) L:close() client.exit()
