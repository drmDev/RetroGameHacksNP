-- PASS/FAIL checks of the co-op rules. ST = a savestate in stage 1 (start.State), R = 1..6 picks the test (all without it).
local dir=os.getenv("BH_DIR").."/" client.speedmode(6400)
local rd=function(a) return memory.read_u8(a,"RAM") end local wr=function(a,v) memory.write_u8(a,v,"RAM") end
local log=io.open(dir.."rules.txt","w") local only=tonumber(os.getenv("R") or 0)
local function ok(n,c,x) log:write((c and "PASS " or "FAIL ")..n.."  "..(x or "").."\n") log:flush() end
local function w(n,b) for i=1,n do local t={} if b then for k in b:gmatch("[^+]+") do t[k]=true end end joypad.set(t) wr(0x568,rd(0x568)) emu.frameadvance() end end
local function st() return string.format("lives %02X/%02X hum %02X p1 %02X,%02X p2 %02X,%02X,%02X hp %02X/%02X st %02X/%02X area %02X act %02X",rd(0x4d),rd(0x4e),rd(0x1b5),rd(0x47e),rd(0x4a2),rd(0x480),rd(0x4a4),rd(0x4c8),rd(0x568),rd(0x56a),rd(0x18),rd(0x3c),rd(0x42),rd(0x57c)) end
local function load() savestate.load(os.getenv("ST") or dir.."start.State") w(5) end
local function shot(n) client.screenshot(dir..n..".png") end
local function clear() for x=7,17 do wr(0x424+x,0) wr(0x400+x,0) end end
local T={}
T[1]=function() load() clear() wr(0x480,0xD0) w(2) w(2,"P1 Select") w(20) ok("Select brings him to player 1",math.abs(rd(0x480)-rd(0x47e))<=24 and math.abs(rd(0x4a4)-rd(0x4a2))<8,st()) shot("r1") end
T[2]=function() load() wr(0x4e,0) wr(0x56a,0) wr(0x57c,5) wr(0x86,0) wr(0x414,4) w(200) local o=rd(0x4e) shot("r2a") ok("he can be out",o==255,st()) w(120) ok("player 1 goes on alone",rd(0x3c)==3 and rd(0x18)==5,st()) w(2,"P1 Select") w(30) shot("r2b") ok("Select brings him back",rd(0x4e)==2 and rd(0x56a)>0x20,st()) w(200) shot("r2c") ok("and he plays",rd(0x57c)~=5 and rd(0x400+2)>0,st()) end
T[3]=function() load() wr(0x4d,0) wr(0x4e,2) wr(0x568,0) wr(0x57a,5) wr(0x85,0) wr(0x412,4) w(220) shot("r3") ok("player 1 out takes a life of his",rd(0x4d)==0 and rd(0x4e)==1 and rd(0x568)>0x20 and rd(0x3c)==3,st()) end
T[4]=function() load() wr(0x4d,0) wr(0x4e,0) wr(0x568,0) wr(0x57a,5) wr(0x85,0) wr(0x412,4) local n=0 while rd(0x3c)==3 and n<400 do n=n+1 w(1) end ok("player 1 out, no life to take: game over",rd(0x3c)==7,st().." after "..n) w(400) shot("r4a") w(300) shot("r4b") w(3,"P1 Start") w(200) shot("r4c") n=0 while rd(0x3c)~=3 and n<1500 do n=n+1 w(1) if n%60==0 then w(3,"P1 Start") end end w(100) shot("r4d") ok("continue: both are back, computer drives",rd(0x3c)==3 and rd(0x4d)<128 and rd(0x4e)<128 and rd(0x1b5)==0,st()) end
T[5]=function() load() clear() w(2,"P2 Start") w(3) ok("pad 2 Start: human",rd(0x1b5)==255,st()) local x=rd(0x480) w(30,"P2 Left") ok("pad 2 moves him",rd(0x480)<x,st()) w(3) w(2,"P2 Start") w(3) ok("again: computer",rd(0x1b5)==0,st()) w(30,"P1 Start") w(3) ok("pause works",rd(0x3d)==1,st()) end
T[6]=function() load() wr(0x4e,255) wr(0x3c,5) wr(0x4b,0) wr(0x639,0) local n=0 while rd(0x42)==0 and n<1500 do n=n+1 w(1) end w(1) ok("next stage: he is back",rd(0x4e)==2,st().." after "..n) n=0 while rd(0x3c)~=3 and n<1500 do n=n+1 w(1) end w(90) shot("r6") ok("and in play",rd(0x3c)==3 and rd(0x402)>0,st()) end
for i=1,6 do if only==0 or only==i then T[i]() end end
log:close() client.exit()
