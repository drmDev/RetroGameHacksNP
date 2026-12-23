-- Watches the partner from a savestate. Env: BH_DIR, ST (default start.State), FRAMES, INV=1 (player 1
-- can't die), P1 = script "Right:60;:30;A+B+Right:4" looped, or "idle", or "bot" (walks right, fights),
-- "monkey" (random moves and jumps, SEED=n, lives refilled; maxapart = longest time apart in frames),
-- (ceil = times he hit mission 4's spiked ceiling), TRACE=n logs a line every n frames, SHOTS=n takes a picture every n frames,
-- SAVEAT=n saves at.State at frame n.
local dir=os.getenv("BH_DIR").."/"
local N=tonumber(os.getenv("FRAMES") or 3600)
local trace,shots=tonumber(os.getenv("TRACE") or 0),tonumber(os.getenv("SHOTS") or 0)
local out=os.getenv("OUTN") or "ai"
client.speedmode(6400)
local function rd(a) return memory.read_u8(a,"RAM") end
savestate.load(dir..(os.getenv("ST") or "start.State"))
local seq={}
local p1=os.getenv("P1") or "idle"
math.randomseed(tonumber(os.getenv("SEED") or 1)) local mk,mt={},0 local apart=0 
if p1~="idle" and p1~="bot" and p1~="monkey" then for e in p1:gmatch("[^;]+") do local b,k=e:match("^(.-):(%d+)$")
  local p={} for t in b:gmatch("[^+]+") do p["P1 "..t]=true end for i=1,tonumber(k) do seq[#seq+1]=p end end end
local log=io.open(dir..out..".txt","w")
local c={passes=0,lag=0,warps=0,turnsx=0,turnsy=0,deaths=0,p1deaths=0,hits=0,atk=0,dmgdealt=0,dmgtaken=0,near=0,knee=0,spin=0,ceil=0,idle=0,apart=0,maxapart=0,maxat=0}
local lh,lv,l1,lw,lastdx,lastdy,tdx,tdy,lhp,le=0,rd(0x433),rd(0x432),0,0,0,0,0,rd(0x41F),{rd(0x420),rd(0x421)}
local ls=0
local area,step=rd(0x422),rd(0x423)
client.invisibleemulation(true)
local t0=os.time()
for f=1,N do
  local p={}
  if p1=="bot" then
    local x=rd(0x77)+256*rd(0x80) local y=rd(0x92) local t,b=nil,999
    for i=2,3 do if rd(0x3C+i)>=0x80 and rd(0x4A+i)&0x40==0 then local d=math.abs(rd(0x77+i)+256*rd(0x80+i)-x)+math.abs(rd(0x92+i)-y)/2 if d<b then t,b=i,d end end end
    if t then local ex,ey=rd(0x77+t)+256*rd(0x80+t),rd(0x92+t)
      if math.abs(ey-y)>4 then p[ey>y and "P1 Up" or "P1 Down"]=true end
      if math.abs(ex-x)>22 then p[ex>x and "P1 Right" or "P1 Left"]=true elseif f%24<6 then p[ex>x and "P1 A" or "P1 B"]=true end
    else p["P1 Right"]=true end
  elseif p1=="monkey" then
    if mt==0 then mt=math.random(10,70) local k=math.random(1,20)
      mk=({"Right","Right","Right","Right","Right","Right","A+B+Right","A+B+Right","A+B+Right","A+B+Right","Up","Up","Up","Down","Down","Left","Left","A+B+Left","A+B","B"})[k] if mk:find("A") then mt=8 end end
    mt=mt-1 for b in mk:gmatch("[^+]+") do p["P1 "..b]=true end if rd(0x432)<4 then memory.write_u8(0x432,4,"RAM") end
  elseif #seq>0 then for k,v in pairs(seq[(f-1)%#seq+1]) do p[k]=v end end
  joypad.set(p)
  if os.getenv("INV") then memory.write_u8(0x41E,0x7F,"RAM") end
  emu.frameadvance()
  if emu.islagged() then c.lag=c.lag+1 else c.passes=c.passes+1 end
  if rd(0x3C)>=0x80 and rd(0xEC)==0xC0 and (rd(0x3D)<0x80 or math.abs(rd(0x77)+256*rd(0x80)-rd(0x78)-256*rd(0x81))>100 or rd(0x359)~=rd(0x35A)) then apart=apart+1 c.apart=c.apart+1 if apart>c.maxapart then c.maxapart=apart c.maxat=f end else apart=0 end
  local h=rd(0x114) local dx,dy=h&3,h&12
  if dx~=0 and dx~=lastdx then if lastdx~=0 and f-tdx<45 then c.turnsx=c.turnsx+1 end lastdx=dx end if dx~=0 then tdx=f end
  if dy~=0 and dy~=lastdy then if lastdy~=0 and f-tdy<45 then c.turnsy=c.turnsy+1 end lastdy=dy end if dy~=0 then tdy=f end
  if h==0 then c.idle=c.idle+1 end
  if (h&0xC0)~=0 and (lh&0xC0)==0 then c.atk=c.atk+1 end lh=h
  local w=rd(0x116) if w==0 and lw~=0 then c.warps=c.warps+1 end lw=w
  if rd(0x433)<lv then c.deaths=c.deaths+1 end lv=rd(0x433)
  if rd(0x432)<l1 then c.p1deaths=c.p1deaths+1 end l1=rd(0x432)
  local hp=rd(0x41F) if hp<lhp then c.dmgtaken=c.dmgtaken+lhp-hp end lhp=hp
  for i=1,2 do local e=rd(0x41F+i) if e<le[i] then c.dmgdealt=c.dmgdealt+le[i]-e end le[i]=e end
  local s=rd(0x44)&0x7F if s~=ls then if s==0x3A then c.knee=c.knee+1 elseif s==0x39 then c.spin=c.spin+1 elseif s==0x2B then c.ceil=c.ceil+1 end ls=s end
  if rd(0x422)~=area or rd(0x423)~=step then area,step=rd(0x422),rd(0x423) log:write(string.format("%5d area %d step %d\n",f,area,step)) end
  if trace>0 and f%trace==0 then
    local t=string.format("%5d w%d far%d t%d/%d do%d tg%d h%02X",f,w,rd(0x117),rd(0x11A),rd(0x119),rd(0x11E),rd(0x121),h)
    for x=0,3 do if rd(0x3C+x)>=0x80 then t=t..string.format(" |%d s%02X x%d y%d z%d p%02X/%02X hp%02X",x,rd(0x43+x),rd(0x77+x)+256*rd(0x80+x),rd(0x92+x),rd(0xAD+x)+256*rd(0xB6+x),rd(0x359+x),rd(0x361+x),rd(0x41E+x)) end end
    log:write(t.."\n") end
  if tonumber(os.getenv("SAVEAT") or 0)==f then savestate.save(dir.."at.State") end
  if shots>0 and f%shots==shots-2 then client.invisibleemulation(false) end
  if shots>0 and f%shots==0 then client.screenshot(dir..string.format("%s_%03d.png",out,f/shots)) client.invisibleemulation(true) end
end
local t={} for k,v in pairs(c) do t[#t+1]=k.."="..v end table.sort(t)
log:write("END ",os.time()-t0,"s ",table.concat(t," ")," lives ",rd(0x432),"/",rd(0x433)," area ",rd(0x422)," step ",rd(0x423),"\n") log:close()
client.exit()
