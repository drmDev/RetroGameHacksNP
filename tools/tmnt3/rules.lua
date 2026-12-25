-- PASS/FAIL checks of the co-op rules. ST = a savestate in play (start.lua), R = 1-8 picks one test (all without it). Output rules.txt.
local dir=os.getenv("BH_DIR").."/" client.speedmode(6400)
local rd=function(a) return memory.read_u8(a,"RAM") end local wr=function(a,v) memory.write_u8(a,v,"RAM") end
local log=io.open(dir.."rules.txt","w") local only=tonumber(os.getenv("R") or 0)
local function ok(n,c,x) log:write((c and "PASS " or "FAIL ")..n.."  "..(x or "").."\n") log:flush() end
local keep1=true
local function w(n,b) for i=1,n do local t={} if b then for k in b:gmatch("[^+]+") do t[k]=true end end joypad.set(t) if keep1 and rd(0x505)==0 then wr(0x4f1,0x7f) end emu.frameadvance() end end
local function st() return string.format("lives %02X/%02X hum %02X p1 %02X,%02X p2 %02X,%02X,%02X hp %02X/%02X st %02X/%02X state %02X/%02X level %02X",rd(0x6a),rd(0x6b),rd(0x1b0),rd(0x478),rd(0x496),rd(0x479),rd(0x497),rd(0x4c5),rd(0x4f1),rd(0x4f2),rd(0x505),rd(0x506),rd(0x20),rd(0x40),rd(0x58)) end
local function load() savestate.load(os.getenv("ST")) keep1=true w(5) end
local function shot(n) client.screenshot(dir..n..".png") end
local function clear() for x=0,7 do wr(0x529+x,0) end end
local function untilf(f,n,b) local i=0 while not f() and i<n do i=i+1 w(1,b and i%20<2 and b or nil) end return i end
-- as the game's own $A487: player p (0/1) dies, l = lives left after this one
local function kill(p,l) wr(0x4f1+p,0xFF) wr(0x6a+p,0xC0|l) wr(0x505+p,2) wr(0x507+p,0) wr(0x4e9+p,0) wr(0x4fd+p,0) wr(0x4ff+p,0x80) end
local T={}
T[1]=function() load() clear() wr(0x479,0xE0) w(2) local d=rd(0x479)-rd(0x478) w(2,"P1 Select") w(6) ok("Select brings him to player 1",d>60 and math.abs(rd(0x479)-rd(0x478))<=40 and math.abs(rd(0x497)-rd(0x496))<8,"from "..d.." "..st()) shot("r1") end
T[2]=function() load() kill(1,3) local n=untilf(function() return rd(0x506)==0 end,900) ok("he dies and comes back by himself",rd(0x506)==0 and rd(0x6b)&31==2,st().." after "..n) shot("r2") end
T[3]=function() load() kill(1,0) local n=untilf(function() return rd(0x506)==0x0C or rd(0x6b)==0x80 end,900) w(150) shot("r3a") ok("he can be out, player 1 goes on",(rd(0x506)==0x0C or rd(0x6b)==0x80) and rd(0x40)==0x0E and rd(0x505)==0,st()) w(2,"P1 Select") n=untilf(function() return rd(0x506)==0 end,600) w(60) shot("r3b") ok("Select calls him back",rd(0x506)<4 and rd(0x6b)&31==2,st().." after "..n) end
T[4]=function() load() kill(0,0) wr(0x6b,0x02|(rd(0x6b)&0xC0)) keep1=false local n=untilf(function() return rd(0x505)==0 end,900,"P1 A") shot("r4") ok("player 1 out: takes one of his lives",n>60 and rd(0x505)==0 and rd(0x40)==0x0E and rd(0x6a)&31==0 and rd(0x6b)&31==1,st().." after "..n) end
T[5]=function() load() wr(0x6b,rd(0x6b)&0xC0) kill(1,0) untilf(function() return rd(0x506)==0x0C or rd(0x6b)==0x80 end,900) w(30) keep1=false kill(0,0) local n=untilf(function() return rd(0x40)~=0x0E end,1200) ok("both out: game over",rd(0x40)==0x12 or rd(0x40)==0x0F or rd(0x20)~=6,st().." after "..n) w(300) shot("r5a") w(3,"P1 Start") w(120) shot("r5b") n=untilf(function() return rd(0x40)==0x0E and rd(0x505)==0 end,3000,"P1 A") w(60) shot("r5c") ok("continue: both are back, computer drives",rd(0x40)==0x0E and rd(0x505)==0 and rd(0x6b)&31>0 and rd(0x506)<4 and rd(0x1b0)==0,st().." after "..n) end
T[6]=function() load() clear() w(2,"P2 Start") w(3) ok("pad 2 Start: human",rd(0x1b0)==255,st()) local x=rd(0x479) w(20,"P2 Right") ok("pad 2 moves him",rd(0x479)>x,st()) w(3) w(2,"P2 Start") w(3) ok("again: computer",rd(0x1b0)==0,st()) w(3,"P1 Start") w(3) ok("pause works",rd(0x45)~=0,st()) w(3,"P1 Start") w(3) ok("and ends",rd(0x45)==0,st()) end
T[7]=function() load() kill(1,0) untilf(function() return rd(0x506)==0x0C or rd(0x6b)==0x80 end,900) w(30) local a=st() wr(0x20,tonumber(os.getenv("NS") or "6",16)) wr(0x7b4,0) wr(0x7b5,0x0C) wr(0x40,tonumber(os.getenv("NG") or "11",16)) wr(0x41,tonumber(os.getenv("NT") or "8")) for i=1,8 do w(100,nil) shot("r7"..i) log:write(st(),string.format(" step %02X\n",rd(0x41))) end untilf(function() return rd(0x40)==0x0E and rd(0x505)==0 end,3000,"P1 Start") w(90) shot("r7") ok("next stage: he is back",rd(0x58)==1 and rd(0x40)==0x0E and rd(0x506)<4 and rd(0x6b)&31==2,a.." -> "..st()) end
T[8]=function() load() keep1=false wr(0x6b,rd(0x6b)&0xC0) kill(0,0) local n=untilf(function() return rd(0x40)~=0x0E end,900) shot("r8") ok("player 1 out, partner alive without a life to give: game over",rd(0x40)~=0x0E,st().." after "..n) end
-- R = 9 with ST in a boss fight: the boss dies, the game goes on to the next level by itself with both players
T[9]=function() load() local l=rd(0x58) local n=0 while not (rd(0x58)==l+1 and rd(0x40)==0x0E and rd(0x505)==0) and n<7000 do n=n+1 for x=0,7 do if rd(0x529+x)>0 and rd(0x621+x)>1 and rd(0x621+x)<0x80 then wr(0x621+x,1) end end if rd(0x505)==0 then wr(0x4f1,0x7f) end if rd(0x4f2)<0x40 and rd(0x506)==0 then wr(0x4f2,0x7f) end w(1,rd(0x40)~=0x0E and n%40<2 and "P1 Start" or (rd(0x40)==0x0E and (n%16<2 and "P1 B" or n%400<200 and "P1 Right" or "P1 Left")) or nil) if rd(0x45)~=0 then w(2) w(2,"P1 Start") w(2) end if n%700==0 then shot("r9"..n//700) end end w(60) shot("r9") ok("boss beaten: on to the next level",rd(0x58)==l+1 and rd(0x40)==0x0E,st().." after "..n) end
for i=1,8 do if only==0 or only==i then T[i]() end end
if only==9 then T[9]() end
log:close() client.exit()
