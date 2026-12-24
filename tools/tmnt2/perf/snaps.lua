-- RAM snapshots at the sprite builder ($CE07) for check.py: ST, N snapshots, EVERY logic frames; SD + SEG = play-test inputs
local d=os.getenv("BH_DIR").."/" client.speedmode(6400) savestate.load(os.getenv("ST")) local f=io.open(d.."snaps.bin","wb")
local R=function(a) return memory.read_u8(a,"RAM") end local ev,N=tonumber(os.getenv("EVERY") or 7),tonumber(os.getenv("N") or 200) local n,k=0,0
event.onmemoryexecute(function() k=k+1 if k%ev==0 and n<N then n=n+1 local r=memory.read_bytes_as_array(0,2048,"RAM") local b=r[0] and 0 or 1 local c={} for i=0,2047 do c[i+1]=string.char(r[i+b]) end f:write(table.concat(c)) end end,0xCE07)
local inp,B={},{} if os.getenv("SD") then local S=os.getenv("SD") for b in io.open(S.."/info.txt"):read("*a"):match("buttons ([^\n]*)"):gmatch("[^,]+") do B[#B+1]=b end
 for l in io.lines(string.format("%s/seg_%04d.txt",S,os.getenv("SEG"))) do if l:match("^%x+$") then inp[#inp+1]=tonumber(l,16) end end end
for i=1,ev*N*2 do local t={} if #inp>0 then if i>#inp then break end for q,x in ipairs(B) do t[x]=(inp[i]>>(q-1))&1==1 end else
 if R(0x568)>0 and R(0x412)&4==0 then memory.write_u8(0x568,0x3C,"RAM") end t["P1 Right"]=(i//60)%3~=2 if i%16<2 then t["P1 B"]=true end end joypad.set(t) emu.frameadvance() if n>=N then break end end
f:close() client.exit()
