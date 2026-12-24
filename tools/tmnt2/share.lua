-- who gets the kills: replays play-test segment SEG of session SD (the user's own input) on any build; score gained by each,
-- damage both took, dropped frames, how long the partner had no target. Both are kept alive.
local d=os.getenv("BH_DIR").."/" client.speedmode(6400) local S=os.getenv("SD") local k=tonumber(os.getenv("SEG"))
local rd=function(a) return memory.read_u8(a,"RAM") end local wr=function(a,v) memory.write_u8(a,v,"RAM") end
local B={} for b in io.open(S.."/info.txt"):read("*a"):match("buttons ([^\n]*)"):gmatch("[^,]+") do B[#B+1]=b end
savestate.load(string.format("%s/seg_%04d.State",S,k)) local pts=function(a) return tonumber(string.format("%02X%02X",rd(a+1),rd(a))) or 0 end
local a1,a2,h1,h2,lag,n,idle,ar=pts(0x3f0),pts(0x3f3),0,0,0,0,0,rd(0x42)
for l in io.lines(string.format("%s/seg_%04d.txt",S,k)) do if l:match("^%x+$") then local v=tonumber(l,16) local t={} for i,x in ipairs(B) do t[x]=(v>>(i-1))&1==1 end
 for _,o in ipairs{0,2} do if rd(0x568+o)>0 and rd(0x568+o)<0x18 and rd(0x412+o)&4==0 then wr(0x568+o,0x3C) end end
 local p,q,f=rd(0x568),rd(0x56a),rd(0x1b) joypad.set(t) emu.frameadvance() n=n+1 if rd(0x1b)==f then lag=lag+1 end if rd(0x1be)==0 then idle=idle+1 end
 if rd(0x568)<p then h1=h1+p-rd(0x568) end if rd(0x56a)<q then h2=h2+q-rd(0x56a) end end end
local f=io.open(d.."share.txt","w") f:write(string.format("area %X-%X kills you %d partner %d, hurt you %d partner %d, dropped %d, no target %d%%",ar,rd(0x42),pts(0x3f0)-a1,pts(0x3f3)-a2,h1,h2,lag,idle*100//n)) f:close() client.exit()
