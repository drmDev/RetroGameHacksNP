-- Tecmo Super Bowl co-op: from a state at the line on defense, player 2's man chases the ball carrier and presses
-- B (env BTN, default "P2 B") when close. Logs his movement/collision flags changing. Env ST, WHO=<defender 0-10>.
local D=os.getenv("BH_DIR") memory.usememorydomain("RAM") local r=memory.read_u8
client.speedmode(6400) emu.limitframerate(false) client.invisibleemulation(true)
savestate.load(os.getenv("ST")) memory.write_u8(0x6f8,0xA5) memory.write_u8(0x65f,0) memory.write_u8(0x6fa,tonumber(os.getenv("WHO") or "4"))
local log=io.open(D.."/chase.log","w") local last,last2="",""
for f=1,500 do
  local p={} local c=r(0x65f)*256+r(0x6f7)
  if r(0x71)&4>0 and c>0x300 and c<0x660 then
    for i=0,10 do local a=0x4ff+i*32
      if r(a+1)&0x20>0 then
        local dx=(r(a+0x14)+256*r(a+0x15))-(r(c+0x14)+256*r(c+0x15)) local dy=r(a+0x17)-r(c+0x17)
        if dx>2 then p["P2 Right"]=true elseif dx<-2 then p["P2 Left"]=true end
        if dy>2 then p["P2 Down"]=true elseif dy<-2 then p["P2 Up"]=true end
        if math.abs(dx)<30 and math.abs(dy)<30 and f%4==0 then p[os.getenv("BTN") or "P2 B"]=true end
        local s=string.format("mv%02X col%02X tackler%02X play%02X",r(c+1)&0x7f,r(c),r(0xb5),r(0x71))
        if s~=last then log:write(string.format("%d d=%d,%d %s\n",f,dx,dy,s)) last=s end
      end end
    local s=string.format("mv%02X col%02X play%02X ball%02X cmd%04X",r(c+1),r(c),r(0x71),r(0x72),r(c+3)+256*r(c+4))
    if s~=last2 then log:write(string.format("%d %s\n",f,s)) last2=s end
  end
  joypad.set(p) emu.frameadvance()
end
log:close() client.exit()
