-- CPU profile of the NMI (all of the game's logic): ST start state, SD+SEG+OFF = inputs of a play-test segment (else player 1
-- walks and hits), SKIP, N frames. prof.txt: cycles per NMI and late ones; pcs.txt: "pair pc cycles_all cycles_heavy".
local d=os.getenv("BH_DIR").."/" client.speedmode(6400)
savestate.load(os.getenv("ST")) local R=function(a) return memory.read_u8(a,"RAM") end
local cyc=emu.totalexecutedcycles local SKIP,N=tonumber(os.getenv("SKIP") or 0),tonumber(os.getenv("N") or 400)
local inp,B={},{} if os.getenv("SD") then local S=os.getenv("SD") for b in io.open(S.."/info.txt"):read("*a"):match("buttons ([^\n]*)"):gmatch("[^,]+") do B[#B+1]=b end
 for l in io.lines(string.format("%s/seg_%04d.txt",S,os.getenv("SEG"))) do if l:match("^%x+$") then inp[#inp+1]=tonumber(l,16) end end end
local off=tonumber(os.getenv("OFF") or 0) local fr=0
local function step() fr=fr+1 local t={} if #inp>0 then local v=inp[off+fr] or 0 for i,x in ipairs(B) do t[x]=(v>>(i-1))&1==1 end
 else if R(0x568)>0 and R(0x412)&4==0 then memory.write_u8(0x568,0x3C,"RAM") end t["P1 Right"]=(fr//60)%3~=2 if fr%16<2 then t["P1 B"]=true end end joypad.set(t) emu.frameadvance() end
for i=1,SKIP do step() end
local frames,cur,last,lc,start,late,pair={},nil,nil,0,0,0,0x3C
event.onmemoryexecuteany(function(a) local c=cyc()
 if a==0xFE0C then if cur then late=late+1 cur.late=true else cur={} start=c last=nil end end
 if a==0xDB18 then pair=emu.getregister("A") end
 if cur then if last then cur[last]=(cur[last] or 0)+c-lc end last=(a>=0x8000 and a<0xC000 and pair or 0)*65536+a lc=c
  if a==0xFE7F then cur.n=c-start frames[#frames+1]=cur cur=nil end end end)
for i=1,N do step() end
local s={} for i,f in ipairs(frames) do s[i]=f.n end table.sort(s) local cut=s[math.max(1,math.floor(#s*0.85))] local all,heavy,nh={},{},0
for i,f in ipairs(frames) do local h=f.n>=cut if h then nh=nh+1 end for k,v in pairs(f) do if type(k)=="number" then all[k]=(all[k] or 0)+v if h then heavy[k]=(heavy[k] or 0)+v end end end end
local o=io.open(d.."prof.txt","w") o:write(string.format("%d frames of logic, %d late; cycles median %d, 85%% %d, 95%% %d, max %d (a frame is 29780) area %02X\n",#s,late,s[#s//2],cut,s[math.floor(#s*.95)],s[#s],R(0x42))) o:close()
o=io.open(d.."pcs.txt","w") o:write(string.format("frames %d %d\n",#s,nh)) for k,v in pairs(all) do o:write(string.format("%02X %04X %d %d\n",k>>16,k&65535,v,heavy[k] or 0)) end o:close() client.exit()
