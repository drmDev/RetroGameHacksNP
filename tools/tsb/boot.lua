-- Tecmo Super Bowl co-op: power on -> preseason MAN VS COM -> savestates at the first plays.
-- Writes off<n>.State (player 1 on offense at the line) and def<n>.State for the first N of each.
-- P1's teams etc. are the menu defaults; player 1 mashes A and returns/tackles by himself.
local D=os.getenv("BH_DIR"); local N=tonumber(os.getenv("N") or "3")
memory.usememorydomain("RAM")
client.speedmode(6400); emu.limitframerate(false); client.invisibleemulation(true)
local log=io.open(D.."/boot.log","w")
local at,no,nd=nil,0,0
event.onmemoryexecute(function() at="off" end,tonumber(os.getenv("T_OFF") or "FF87",16))
event.onmemoryexecute(function() at="def" end,tonumber(os.getenv("T_DEF") or "FF8E",16))
local function r(a) return memory.read_u8(a) end
local function step(p) joypad.set(p or {}) emu.frameadvance() end
local function press(b) for i=1,4 do step({[b]=true}) end for i=1,8 do step() end end
for i=1,400 do step() end
press("P1 Start") for i=1,190 do step() end
press("P1 Start") for i=1,190 do step() end
press("P1 A") for i=1,110 do step() end
press("P1 A") for i=1,110 do step() end
press("P1 A")
if os.getenv("PRESET") then memory.write_u8(0x6f8,0xA5) end   -- as if player 2 had joined in an earlier game
local last,dir,btn,at0=nil,"Up","A",nil local f=0 local shot=0
while f<(tonumber(os.getenv("FRAMES")) or 14000) and (no<N or nd<N) do
  at=nil
  local k=f%40
  local p={}
  if k==0 then dir=({"Up","Left","Down","Right"})[math.random(4)] btn=math.random(3)==1 and "B" or "A" end
  if r(0x71)<4 then p["P1 "..dir]=k<30 end   -- play call: direction + button
  if k>=10 and k<13 then p["P1 "..(r(0x71)<4 and at0==nil and btn or "A")]=true end
  if r(0x71)>=4 then p["P1 Right"]=true end   -- run
  step(p) f=f+1
  if at~=nil and last==nil then
    log:write(string.format("%d %s poss %02X type %02X q %d score %02X-%02X call %02X %02X joined %02X\n",f,at,r(0x70),r(0x75),r(0x76),r(0x399),r(0x39e),r(0x78),r(0x79),r(0x6f8))) log:flush()
    if at=="off" and no<N then no=no+1 savestate.save(D.."/off"..no..".State") client.screenshot(D.."/off"..no..".png")
    elseif at=="def" and nd<N then nd=nd+1 savestate.save(D.."/def"..nd..".State") client.screenshot(D.."/def"..nd..".png") end
  end
  last=at
  if f%600==0 then shot=shot+1 client.screenshot(string.format("%s/t%02d.png",D,shot)) end
end
log:write("end "..f.."\n") log:close() client.exit()
