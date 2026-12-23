-- Player 1 uses a ladder from a savestate where he stands beside it; does the partner follow close?
-- Env: BH_DIR, ST (default start.State), SEQ="Up:260;:200" (buttons:frames), NAME. Enemies are removed.
-- NAME.txt: every 10 frames both states, x, heights; END line: when each player got off a ladder.
local dir=os.getenv("BH_DIR").."/" client.speedmode(6400) savestate.load(dir..(os.getenv("ST") or "start.State"))
local function r(a) return memory.read_u8(a,"RAM") end
local name=os.getenv("NAME") or "ladder" local o=io.open(dir..name..".txt","w")
local on,off,flips,last={0,0},{0,0},0,0 local f=0
for b,k in (os.getenv("SEQ") or "Up:260;:200"):gmatch("([^:;]*):(%d+)") do for i=1,tonumber(k) do f=f+1
  local p={} for t in b:gmatch("[^+]+") do p["P1 "..t]=true end joypad.set(p)
  memory.write_u8(0x3E,0,"RAM") memory.write_u8(0x3F,0,"RAM") emu.frameadvance()
  for j=0,1 do local s=r(0x43+j)&0x7F local l=s>=3 and s<=5 if l and on[j+1]==0 then on[j+1]=f end if on[j+1]>0 and l then off[j+1]=f end end
  local d=r(0x114)&12 if d~=0 and d~=last then if last~=0 then flips=flips+1 end last=d end
  if f%10==0 then o:write(string.format("%4d %-5s 1: s%02X x%d z%d  2: s%02X x%d z%d  held %02X doing %d warp %d pieces %d %d\n",f,b,r(0x43),r(0x77)+256*r(0x80),r(0xAD)+256*r(0xB6),r(0x44),r(0x78)+256*r(0x81),r(0xAE)+256*r(0xB7),r(0x114),r(0x11E),r(0x116),r(0x359),r(0x35A))) end
end end
o:write(string.format("END on ladder: p1 %d-%d partner %d-%d, turns %d, z %d %d\n",on[1],off[1],on[2],off[2],flips,r(0xAD)+256*r(0xB6),r(0xAE)+256*r(0xB7))) client.screenshot(dir..name..".png") o:close() client.exit()
