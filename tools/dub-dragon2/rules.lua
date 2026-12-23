-- PASS/FAIL of the partner's rules. BH_DIR holds start.State of the mission named in M (1, 2, 4, 7).
local dir=os.getenv("BH_DIR").."/" local M=os.getenv("M") or "1"
client.speedmode(6400)
local function rd(a) return memory.read_u8(a,"RAM") end
local function wr(a,v) memory.write_u8(a,v,"RAM") end
local log=io.open(dir.."rules.txt","w")
local function ok(n,c,x) log:write((c and "PASS " or "FAIL ")..n.."  "..(x or "").."\n") log:flush() end
local keep=nil
local function w(n,b,f) for i=1,n do local p={} if b then for t in b:gmatch("[^+]+") do p[t:gsub("_"," ")]=true end end joypad.set(p)
  if keep then wr(0x41E,0x7F) wr(0x41F,0x7F) end if f then f() end emu.frameadvance() end end
local function st() savestate.load(dir.."start.State") keep=true w(4) end
local function lv() return string.format("lives %d/%d act %02X/%02X",rd(0x432),rd(0x433),rd(0x3C),rd(0x3D)) end
local function calm() wr(0x3E,0) wr(0x3F,0) end
if M=="1" then
  st() w(3,"P2_Start") w(4) local a=rd(0x110) local x=rd(0x78) w(30,"P2_Right",calm) local b=rd(0x78) w(3,"P2_Start") w(4)
  ok("pad 2 Start: human, pad 2 moves him, back to computer",a==0xFF and b>x+8 and rd(0x110)==0,string.format("%02X x %d>%d %02X",a,x,b,rd(0x110)))
  st() w(3,"P1_Start") w(6) local p=rd(0x35) w(3,"P2_Start") w(6) local h=rd(0x110) w(3,"P1_Start") w(6) ok("pause works, pad 2 Start ignored in it",p>=0x80 and h==0 and rd(0x35)<0x80)
  st() calm() wr(0x78,0xD0) w(20,nil,calm) wr(0x78,0xE0) w(3,"P1_Select",calm) local best=999 w(12,nil,function() calm() best=math.min(best,math.abs(rd(0x78)-rd(0x77))) end) ok("Select warps him",best<4,"dx "..best)
  st() calm() wr(0x3D,0) wr(0x433,0) w(60,nil,calm) local o=rd(0x3D) w(3,"P1_Select",calm) w(120,nil,calm) ok("Select revives him with 3 lives",o==0 and rd(0x3D)>=0x80 and rd(0x433)==4,lv()) client.screenshot(dir.."revive.png")
  st() calm() wr(0x3C,0) wr(0x432,0) w(120,nil,calm) ok("player 1 out takes a life",rd(0x3C)>=0x80 and rd(0x432)==1 and rd(0x433)==3,lv())
  st() wr(0x433,2) wr(0x3C,0) wr(0x432,0) w(120,nil,calm) ok("takes his second to last",rd(0x3C)>=0x80 and rd(0x432)==1 and rd(0x433)==1,lv())
  st() wr(0x433,1) wr(0x3C,0) wr(0x432,0) w(60,nil,calm) local g=rd(0x3D) w(400) ok("none to spare: game over",g==0 and rd(0x432)==0 and rd(0x433)==0 and rd(0xEC)~=0xC0,lv()) client.screenshot(dir.."over.png")
  st() w(3,"P2_Start") w(3) wr(0x3C,0) wr(0x432,0) w(120,nil,calm) ok("human player 2: no life taken, plays on",rd(0x3C)==0 and rd(0x433)==4 and rd(0x3D)>=0x80,lv())
  st() wr(0x3D,0) wr(0x433,0) wr(0x34,rd(0x34)|1) local n=0 while not(rd(0x422)==1 and rd(0xEC)==0xC0 and rd(0x3C)>=0x80) and n<2500 do n=n+15 w(3,"P1_Start") w(12) end w(30) ok("out: back next mission with 3",rd(0x422)==1 and rd(0x3D)>=0x80 and rd(0x433)==4,lv())
elseif M=="2" then
  for _,hum in ipairs{false,true} do st() if hum then w(3,"P2_Start") w(3) end
    calm() wr(0x78,0xA8) wr(0x4B,0x80) wr(0x44,7) local l=rd(0x433) local gone=false w(260,nil,function() calm() if rd(0x3D)<0x80 then gone=true end end)
    ok(hum and "human's fall costs a life" or "computer's fall is free, he comes back",gone and rd(0x3D)>=0x80 and rd(0x433)==(hum and l-1 or l),lv()) end
elseif M=="7" then -- the floor that kills (type 6) counts as a fall; a beating (health 0) costs a life
  for _,c in ipairs{{false,true},{true,true},{false,false}} do local hum,floor=c[1],c[2] st() keep=false if hum then w(3,"P2_Start") w(3) end
    calm() local l=rd(0x433) local gone=false
    wr(0x44,0x26) wr(0x41F,0) w(300,nil,function() calm() wr(0x41E,0x7F) if not gone then wr(0x362,floor and 6 or 2) end if rd(0x3D)<0x80 then gone=true end end)
    ok(floor and (hum and "human on a deadly floor loses a life" or "computer on a deadly floor: free, he comes back") or "computer beaten: costs him a life",gone and rd(0x3D)>=0x80 and rd(0x433)==((hum or not floor) and l-1 or l),lv()) end
elseif M=="4" then
  st() wr(0x3D,0) wr(0x433,0) wr(0x34,rd(0x34)|1) local n=0 while not(rd(0x422)==4 and rd(0xEC)==0xC0 and rd(0x3C)>=0x80) and n<2500 do n=n+15 w(3,"P1_Start") w(12) end w(30) ok("same mission, next area: still out",rd(0x422)==4 and rd(0x3D)==0 and rd(0x433)==0,lv())
end
log:close() client.exit()
