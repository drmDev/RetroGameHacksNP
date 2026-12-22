-- Combat bench (Double Dragon AI Partner). STATES=a.State,b.State! (! = Billy idle), FRAMES, OUTLOG.
-- Billy is invincible, walks right a little every 5 s and never attacks; Jimmy (CPU) gets lives refilled.
-- Prints per state Jimmy's HP lost, deaths, damage dealt to enemies, A+B presses (jumps) and
-- frames Jimmy spends within 40 px of the screen's sides (edge; camera left = $DB/$DC).
local dir = os.getenv("BH_DIR").."/"
local log = io.open(dir..(os.getenv("OUTLOG") or "out.log"),"w")
client.speedmode(6400)
local function r(a) return memory.read_u8(a,"RAM") end
local N=tonumber(os.getenv("FRAMES") or "6000")
local tl,td,tdealt,tx=0,0,0,0
for st in string.gmatch(os.getenv("STATES"),"[^,]+") do
  local idle=st:sub(-1)=="!" if idle then st=st:sub(1,-2) end
  savestate.load(dir..st)
  local lost,deaths,dealt,jumps,lastj,edge=0,0,0,0,false,0
  local php=r(0x3B5) local ehp={} for s=2,7 do ehp[s]=r(0x3B4+s) end
  local x0=r(0x5A)+256*r(0x62)
  for f=1,N do
    local p={}
    p["P1 Right"]=(not idle) and (f%300)<90
    joypad.set(p)
    emu.frameadvance()
    memory.write_u8(0x3B4,0x40,"RAM") memory.write_u8(0x11,2,"RAM")
    local j=(r(0xF8)&0xC0)==0xC0 if j and not lastj then jumps=jumps+1 end lastj=j
    local sx=r(0x5B)+256*r(0x63)-r(0xDB)-256*r(0xDC)
    if r(0x4B)>=0x80 and (sx<40 or sx>=216) then edge=edge+1 end
    local hp=r(0x3B5)
    if hp<php then lost=lost+(php-hp) end
    php=hp
    if r(0x12)~=2 then deaths=deaths+1 memory.write_u8(0x12,2,"RAM") end
    for s=2,7 do local h=r(0x3B4+s) local a=r(0x4A+s)
      if a>=0x80 and (a&0x60)==0x20 and h<ehp[s] then dealt=dealt+(ehp[s]-h) end
      ehp[s]=h end
  end
  local dx=r(0x5A)+256*r(0x62)-x0
  log:write(string.format("%-12s lost %4d deaths %d dealt %4d jumps %3d edge %4d billy dx %d\n",st,lost,deaths,dealt,jumps,edge,dx))
  tl=tl+lost td=td+deaths tdealt=tdealt+dealt tx=tx+dx
end
log:write(string.format("TOTAL lost %d deaths %d dealt %d ratio %.2f progress %d\n",tl,td,tdealt,tdealt/math.max(tl,1),tx))
log:close() client.exit()
