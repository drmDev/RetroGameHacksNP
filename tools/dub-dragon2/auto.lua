-- Drives player 1 through whole missions with cheats, to test area changes with the partner: enemies vanish after
-- KILL frames (or die at the partner's next good hit: health 0), player 1 can't run out of health or lives, and when a step of the area's script stalls he is put in
-- the current exit box ($0428, table $9859) holding its direction. LADX=x LADA=area. LADS=step: climbs the ladder at x there
-- once the enemies are gone, and logs both brothers. Env: BH_DIR, FRAMES, KILL, SHOTS=1 (a picture
-- per step), SAVE=area.step (saves at.State there and stops).
local dir=os.getenv("BH_DIR").."/"
local N,KILL=tonumber(os.getenv("FRAMES") or 6000),tonumber(os.getenv("KILL") or 500)
client.speedmode(6400) client.invisibleemulation(true)
local function r(a) return memory.read_u8(a,"RAM") end
local function w(a,v) memory.write_u8(a,v,"RAM") end
local function prg(a) return memory.read_u8(6*0x4000+a-0x8000,"PRG ROM") end
savestate.load(dir.."start.State")
local log=io.open(dir.."auto.txt","w") local age={0,0} local key,since,ex=-1,0,0 local deaths,lv=0,r(0x433) local shotat=-1
for f=1,N do
  local playing=r(0xEC)==0xC0 and r(0x422)<15
  local p={}
  if playing then
    if r(0x361)&7==6 then w(0x41E,0) else w(0x41E,0x7F) end if r(0x432)<4 then w(0x432,4) end
    for i=0,1 do if r(0x3E+i)>=0x80 and r(0x3E+i)&0x20==0 then age[i+1]=age[i+1]+1 w(0x420+i,0) if age[i+1]>KILL then w(0x3E+i,0) age[i+1]=0 end else age[i+1]=0 end end
    local k=r(0x422)*256+r(0x423)
    if k~=key then log:write(string.format("%5d area %d step %d partner %02X s%02X x%d (p1 x%d) lives %d\n",f,r(0x422),r(0x423),r(0x3D),r(0x44),r(0x78)+256*r(0x81),r(0x77)+256*r(0x80),r(0x433))) key=k since=0 shotat=f+150
      if os.getenv("SAVE")==r(0x422).."."..r(0x423) then for i=1,40 do emu.frameadvance() end savestate.save(dir.."at.State") log:close() client.exit() end end
    since=since+1
    p["P1 "..((since//500)%2==0 and "Right" or "Left")]=true
    local chk=r(0x36)&0x10~=0 w(0x36,r(0x36)&0xEF) seen=chk and 6 or math.max(0,(seen or 0)-1)
    if since>120 and seen>0 and f%250<60 then local z=r(0x428) if z<9 then
      local b=prg(0x9859+2*z)+256*prg(0x985A+2*z) local function q(o) return prg(b+o) end
      local x=(q(1)+256*q(2)+q(3)+256*q(4))//2
      if f%250==1 then w(0x77,x&255) w(0x80,x>>8) w(0x92,(q(5)+q(6))//2) w(0xAD,q(7)) w(0xB6,q(8)) end
      p={} local d=q(0)&3 p["P1 "..(({[0]="Up","Left","Right","Up"})[d])]=true end end
    if r(0x43)&0x7F==0x57 then p={} if f%8<4 then p["P1 "..(f%16<8 and "A" or "B")]=true end end
    local lx=tonumber(os.getenv("LADX") or "") if lx and (LA or r(0x422)..".")==(LA or os.getenv("LADA")) and r(0x423)>=tonumber(os.getenv("LADS") or 0) and r(0x3E)<0x80 and r(0x3F)<0x80 then
      local d=lx-(r(0x77)+256*r(0x80)) p={} if r(0x43)&0x7F>=3 and r(0x43)&0x7F<=5 then p["P1 "..(os.getenv("LADDIR") or "Up")]=true elseif math.abs(d)>1 then p[d>0 and "P1 Right" or "P1 Left"]=true else p["P1 "..(os.getenv("LADDIR") or "Up")]=true end
      if f%20==0 then log:write(string.format("   lad %d s%02X/%02X x%d/%d y%d/%d z%d/%d far%d do%d warp%d cam%d step%d\n",f,r(0x43),r(0x44),r(0x77)+256*r(0x80),r(0x78)+256*r(0x81),r(0x92),r(0x93),r(0xAD)+256*r(0xB6),r(0xAE)+256*r(0xB7),r(0x117),r(0x11E),r(0x116),r(0xD2)+256*r(0xD3),r(0x423))) end end
  elseif f%30<4 then p["P1 Start"]=true end
  if r(0x433)<lv then deaths=deaths+1 end lv=r(0x433)
  if f==shotat-2 then client.invisibleemulation(false) end
  joypad.set(p) emu.frameadvance()
  if f==shotat then if os.getenv("SHOTS") then client.screenshot(dir..string.format("auto_%02d_%d.png",r(0x422),r(0x423))) end client.invisibleemulation(true) end
end
log:write(string.format("END area %d step %d exit %d since %d x%d/%d y%d/%d z%d/%d s%02X/%02X partner deaths %d lives %d\n",r(0x422),r(0x423),r(0x428),since,r(0x77)+256*r(0x80),r(0x78)+256*r(0x81),r(0x92),r(0x93),r(0xAD)+256*r(0xB6),r(0xAE)+256*r(0xB7),r(0x43),r(0x44),deaths,r(0x433))) log:close() client.exit()
