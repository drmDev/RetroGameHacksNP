-- replays a segment; reports each vanish (HID), how long, where he comes back, and any real spike/pit death shown
local dir,pt,seg=os.getenv("BH_DIR").."/",os.getenv("PT"),tonumber(os.getenv("SEG")) client.speedmode(6400) client.invisibleemulation(true)
local function r(a) return memory.read_u8(a,"RAM") end
local B={} for l in io.lines(pt.."/info.txt") do local m=l:match("^buttons (.*)") if m then for b in m:gmatch("[^,]+") do B[#B+1]=b end end end
savestate.load(string.format("%s/seg_%04d.State",pt,seg)) for a=0x17B,0x17E do memory.write_u8(a,a==0x17D and 0x80 or 0,"RAM") end memory.write_u8(0x17E,r(0x41F),"RAM")
local log=io.open(dir.."ghost.txt","w") local n,ph,pon,v,d,st,from=0,0,r(0x3D)&0x80,0,0,0,0 local ps,hid=0,0 local la={0,0}
for l in io.lines(string.format("%s/seg_%04d.txt",pt,seg)) do if l:match("^%x+$") then local x=tonumber(l,16) n=n+1 local p={} for i,b in ipairs(B) do if (x>>(i-1))&1==1 then p[b]=true end end p.Power=nil p.Reset=nil joypad.set(p) emu.frameadvance()
 local h,on,s=r(0x17B),r(0x3D)&0x80,r(0x44)&0x7F
 local function w() return string.format("area %d step %d p1 x%d z%d s%02X | p2 x%d z%d s%02X t%02X hp%02X lives %d",r(0x422),r(0x423),r(0x77)+256*r(0x80),r(0xAD),r(0x43),r(0x78)+256*r(0x81),r(0xAE),r(0x44),r(0x362),r(0x41F),r(0x433)) end
 if h>0 and ph==0 then v=v+1 from=n log:write("+"..n.." HIDE "..w().."\n") elseif h==0 and ph>0 then log:write("+"..n.." BACK after "..(n-from).." "..w().."\n") end
 if h>0 then hid=hid+1 end for i=0,1 do local q=r(0x43+i)&0x7F if q>=3 and q<=5 then la[i+1]=la[i+1]+1 end end
 if on==0 and pon~=0 and h==0 then d=d+1 log:write("+"..n.." DEATH "..w().."\n") end if s==0x27 and h==0 then st=st+1 end ph=h pon=on end end
log:write(string.format("END frames %d vanishes %d hidden %d real deaths %d frames shown on spikes %d, on ladders: player 1 %d, he %d\n",n,v,hid,d,st,la[1],la[2])) log:close() client.exit()
