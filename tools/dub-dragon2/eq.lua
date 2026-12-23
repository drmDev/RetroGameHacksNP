-- Same input from power-on on any build; dumps work RAM every 16 frames to eq.bin (compare two builds with eq.py).
-- MODE=0 1P, 1 2P A, 2 2P B; HUMAN=1 keeps the partner human (hack only); FRAMES; SEED of the random pads;
-- ST=file starts from a savestate instead (the fair comparison: menus shift the random numbers).
local dir=os.getenv("BH_DIR").."/" client.speedmode(6400) client.invisibleemulation(true)
local mode,N=tonumber(os.getenv("MODE") or 0),tonumber(os.getenv("FRAMES") or 4000)
local function r(a) return memory.read_u8(a,"RAM") end
local function w(n,b) for i=1,n do if b then joypad.set({["P1 "..b]=true}) end emu.frameadvance() end end
if os.getenv("ST") then savestate.load(dir..os.getenv("ST")) else
w(400) w(4,"Start") w(150) for i=1,mode do w(3,"Down") w(6) end w(10) w(4,"Start") w(90)
local n=0 while not(r(0xEC)==0xC0 and r(0x3C)>=0x80) and n<3000 do n=n+1 w(3,"Start") w(12) end end
math.randomseed(tonumber(os.getenv("SEED") or 1)) local o=io.open(dir.."eq.bin","wb") local lag=0
local L={"Right","Right","Right","Left","Up","Down","A","B","A","B",""} local h={"",""} local t={0,0}
for f=1,N do local p={} for q=1,2 do if t[q]==0 then t[q]=math.random(6,40) h[q]=L[math.random(#L)] end t[q]=t[q]-1 if h[q]~="" and (q==1 or mode>0) then p["P"..q.." "..h[q]]=true end end
 if os.getenv("HUMAN") then memory.write_u8(0x110,0xFF,"RAM") end
 joypad.set(p) emu.frameadvance() if emu.islagged() then lag=lag+1 end
 if f%16==0 then local b={} for a=0,0x7FF do b[#b+1]=string.char(r(a)) end o:write(table.concat(b)) end end o:close()
local g=io.open(dir.."eq.txt","w") g:write(string.format("lag %d of %d, area %d step %d lives %d/%d\n",lag,N,r(0x422),r(0x423),r(0x432),r(0x433))) g:close() client.exit()
