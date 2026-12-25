-- Tecmo Super Bowl co-op: play on with random input from a state (or power on), and check the game keeps going.
-- Env ST=<state>, SEED, FRAMES, P2=1 pad 2 plays too, HASH=1 log RAM every 30 frames (to compare two ROMs),
-- WRITES=1 log every write to the hack's RAM ($06F7-$06FF, $065F) with its PC.
local D=os.getenv("BH_DIR") memory.usememorydomain("RAM")
client.speedmode(6400) emu.limitframerate(false) client.invisibleemulation(true)
local E=os.getenv local r=memory.read_u8
local seed=tonumber(E("SEED") or "1") local FR=tonumber(E("FRAMES") or "6000")
local x=seed*7919+13 local function rnd(n) x=(x*1103515245+12345)%2147483648 return (x>>8)%n end
local log=io.open(D.."/fuzz.log","w")
if E("ST") then savestate.load(E("ST")) else for i=1,400 do joypad.set({}) emu.frameadvance() end end
if E("WRITES") then
  local seen={}
  for _,a in ipairs({0x65f,0x6f7,0x6f8,0x6f9,0x6fa,0x6fb,0x6fc,0x6fd,0x6fe,0x6ff}) do
    event.onmemorywrite(function() local pc=emu.getregister("PC") local k=a..":"..pc
      if not seen[k] then seen[k]=true log:write(string.format("write %04X pc %04X q%d\n",a,pc,r(0x76))) log:flush() end end,a) end
end
local dirs={"Up","Down","Left","Right","Right","Left"} local d1,d2="Right","Right"
local plays,lastsnap,maxgap,coball,took=0,0,0,0,0 local prev,pt,q0=0,0,0
for f=1,FR do
  local s=r(0x71) local p={}
  if f%24==1 then d1=dirs[1+rnd(s&4>0 and 6 or 4)] d2=dirs[1+rnd(6)] end
  p["P1 "..d1]=true
  local quiet=f%360>=200 and s&4==0     -- at the line: leave the computer time to snap
  if quiet then
  elseif f%24<3 and f%24>0 then p[rnd(3)==0 and "P1 B" or "P1 A"]=true end
  if E("P2") then
    if s&4>0 then p["P2 "..d2]=rnd(40)>0 end
    if quiet then
    elseif rnd(12)==0 then p["P2 A"]=true elseif rnd(12)==0 then p["P2 B"]=true end
    if rnd(1500)==0 then p["P2 Start"]=true end
  end
  joypad.set(p) emu.frameadvance()
  if E("SHORT") and r(0x6b)>0 and s&4>0 then memory.write_u8(0x6b,0) end        -- quarters of under a minute
  if E("SNAPS") and s&4>0 and prev&4==0 and plays<6 then savestate.save(D.."/snap"..plays..".State") end
  if s&4>0 and prev&4==0 then plays=plays+1 maxgap=math.max(maxgap,f-lastsnap) lastsnap=f end
  prev=s
  if r(0x76)~=q0 then q0=r(0x76) log:write(string.format("quarter %d f%d on%02X score %02X-%02X\n",q0,f,r(0x6f8),r(0x399),r(0x39e))) end
  local h=r(0x65f)
  if h>=3 and h<7 then local a=h*256+r(0x6f7)
    if r(a+1)&0x20>0 and s&0x84==4 then coball=coball+1 end
    if r(0x6fb)==1 and pt==0 then took=took+1 end pt=r(0x6fb)
    if a>=0x4ff or (a-0x39f)%32~=0 then log:write(string.format("BAD ADDR %04X f%d\n",a,f)) end end
  if E("HASH") and f%30==0 then local h2=0 for a=0x39f,0x65e do h2=(h2*31+r(a))%4294967291 end
    log:write(string.format("%d %08X s%02X q%d %02X-%02X\n",f,h2,s,r(0x76),r(0x399),r(0x39e))) end
  if f%2000==0 then log:write(string.format("f%d plays %d q%d score %02X-%02X gap %d coball %d took %d on%02X\n",f,plays,r(0x76),r(0x399),r(0x39e),math.max(maxgap,f-lastsnap),coball,took,r(0x6f8))) log:flush() end
  if f-lastsnap>4500 then log:write("STUCK? f"..f.."\n") client.invisibleemulation(false) emu.frameadvance() client.screenshot(D.."/stuck.png") break end
end
log:write("done\n") log:close() client.exit()
