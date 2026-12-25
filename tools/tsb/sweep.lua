-- Tecmo Super Bowl co-op: every offensive play script (index 0-$5B), with player 2 holding a D-pad
-- direction from before the snap on each man, against the same play without him.
-- Checks that the ball still gets to the back it was meant for. Env ST=<state at the line>, LANE, LANES.
local D=os.getenv("BH_DIR") memory.usememorydomain("RAM")
client.speedmode(6400) emu.limitframerate(false) client.invisibleemulation(true)
local LANE,LANES=tonumber(os.getenv("LANE")),tonumber(os.getenv("LANES"))
local log=io.open(D.."/sweep.log","w")
local r,w=memory.read_u8,memory.write_u8
local function run(play,id)
  savestate.load(os.getenv("ST"))
  local a=0xA400+play*22 w(0x7A,a&255) w(0x7B,a>>8)
  w(0x78,0)
  w(0x6f8,id>0 and 0xA5 or 0) w(0x65f,0) w(0x6f9,id)
  local seq,last,took,over="",-1,-1,0
  for f=1,(tonumber(os.getenv('FRAMES')) or 200) do
    local p={} if f>=20 and f<24 then p["P1 A"]=true end
    if id>0 and f>=10 then p["P2 "..(id%2==0 and "Up" or "Left")]=true end
    joypad.set(p) emu.frameadvance()
    if took<0 and r(0x6fb)==1 and r(0x65f)>0 then took=f end
    if f>26 then local c=-1
      for i=0,10 do if r(0x39f+i*32+1)&0x20>0 then c=i end end
      if c>=0 and c~=last then seq=seq..c.." " last=c end end
    if r(0x71)>=0x80 then over=f break end
  end
  return seq,took,over,r(0x6fc)
end
for play=LANE,0x5B,LANES do
  local base,_,bo=run(play,0)
  for id=tonumber(os.getenv('ID1') or 1),tonumber(os.getenv('ID2') or 5) do local s,t,o,l=run(play,id)
    log:write(string.format("%02X id%d lock%02X base[%s]%d got[%s]%d took%d %s\n",play,id,l,base,bo,s,o,t,(s:sub(1,3)==base:sub(1,3) and s:sub(-2)==base:sub(-2)) and "ok" or "DIFF")) end
  log:flush()
end
log:write("done\n") log:close() client.exit()
