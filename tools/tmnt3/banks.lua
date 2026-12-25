-- Every bank number the game maps, title to stage 1 and T frames of play: R6/R7 writes with their PC ("low" = below $20: only mirrors in
-- the original), and the sound registers' writes per 300 frames ($4000-$4015 values not 0 volume). STG as in start.lua, P1=1.
local dir=os.getenv("BH_DIR").."/" client.speedmode(6400) local rd=function(a) return memory.read_u8(a,"RAM") end
local reg,seen,snd,fr=0,{},{},0
event.onmemorywrite(function(a,v) reg=v&7 end,0x8000)
event.onmemorywrite(function(a,v) if reg>=6 then local k=string.format("%s bank %02X pc %04X",v&0x3F<0x20 and "low" or "ok ",v,emu.getregister("PC")) if not seen[k] then seen[k]=fr end end end,0x8001)
for _,a in ipairs({0x4000,0x4004,0x400C}) do event.onmemorywrite(function(_,v) if v&15>0 then local b=fr//300 snd[b]=(snd[b] or 0)+1 end end,a) end
event.onmemorywrite(function() local b=fr//300 snd[b]=(snd[b] or 0)+1 end,0x4008)
local function w(n,b) for i=1,n do fr=fr+1 joypad.set(b and {["P1 "..b]=true} or {}) emu.frameadvance() end end
w(700) w(2,"Start") w(60) if os.getenv("P1")~="1" then w(3,"Select") w(8) end w(3,"Start") local n=0 while rd(0x40)~=0x0E and n<4000 do n=n+1 w(1,n%40<2 and "A" or n%40==20 and "Start" or nil) end
local play=fr for i=1,tonumber(os.getenv("T") or 1800) do memory.write_u8(0x4f1,0x7f,"RAM") w(1,i%16<2 and "B" or "Right") end
local f=io.open(dir.."banks.txt","w") f:write("play from frame "..play.."\nsound writes per 300 frames:") for b=0,fr//300 do f:write(" "..(snd[b] or 0)) end f:write("\n") local t={} for k,v in pairs(seen) do t[#t+1]=k.." first at "..v end table.sort(t) for _,l in ipairs(t) do f:write(l.."\n") end f:close() client.exit()
