-- Plays a play-test segment's pad input on any build from the segment's own savestate, following the partner (unlike playtest.py
-- goto, the ROM may differ: the run drifts once he behaves differently). Env: BH_DIR, PT (session folder), SEG, FROM/TO (frames
-- of the segment to log), EVERY (0 = only the summary and each time he falls or is beaten), SHOTS (a picture every n frames in that window), SAVEAT (saves at.State there and stops).
local dir,pt=os.getenv("BH_DIR").."/",os.getenv("PT") local seg=tonumber(os.getenv("SEG"))
local from,to,ev=tonumber(os.getenv("FROM") or 0),tonumber(os.getenv("TO") or 3600),tonumber(os.getenv("EVERY") or 10)
local shots,sv=tonumber(os.getenv("SHOTS") or 0),tonumber(os.getenv("SAVEAT") or -1)
client.speedmode(6400) client.invisibleemulation(true)
local function r(a) return memory.read_u8(a,"RAM") end
local B={} for l in io.lines(pt.."/info.txt") do local m=l:match("^buttons (.*)") if m then for b in m:gmatch("[^,]+") do B[#B+1]=b end end end
savestate.load(string.format("%s/seg_%04d.State",pt,seg)) local log=io.open(dir.."replay.txt","w") local n,lv,falls,warps,lw=0,r(0x433),0,0,0 local was=0
for l in io.lines(string.format("%s/seg_%04d.txt",pt,seg)) do if l:match("^%x+$") then
  local v=tonumber(l,16) local p={} for i,b in ipairs(B) do if (v>>(i-1))&1==1 then p[b]=true end end p["Power"]=nil p["Reset"]=nil joypad.set(p) emu.frameadvance() n=n+1
  local s=r(0x3D)&0x80 if n>=from then if s==0 and was==0x80 then falls=falls+1 log:write(string.format("GONE +%d area %d step %d x%d z%d piece %02X type %02X (player 1 x%d z%d piece %02X)\n",n,r(0x422),r(0x423),r(0x78)+256*r(0x81),r(0xAE),r(0x35A),r(0x362),r(0x77)+256*r(0x80),r(0xAD),r(0x359))) end if r(0x116)==0 and lw~=0 then warps=warps+1 end end was=s lw=r(0x116)
  if ev>0 and n>=from and n%ev==0 then log:write(string.format("+%d p1 x%d y%d z%d s%02X p%02X t%02X | p2 x%d y%d z%d s%02X p%02X t%02X on%02X | tail%d/%d ev%d doing%d far%d safe%d warp%d cam%d\n",n,r(0x77)+256*r(0x80),r(0x92),r(0xAD),r(0x43),r(0x359),r(0x361),r(0x78)+256*r(0x81),r(0x93),r(0xAE),r(0x44),r(0x35A),r(0x362),r(0x3D),r(0x11A),r(0x119),r(0x168+r(0x11A)),r(0x11E),r(0x117),r(0x179),r(0x116),r(0xD0)+256*r(0xD1))) end
  if shots>0 and n>=from then client.invisibleemulation(false) if n%shots==0 then client.screenshot(dir..string.format("r_%05d.png",n)) end end
  if n==sv then savestate.save(dir.."at.State") break end if n>=to then break end end end
log:write(string.format("END falls %d warps %d lives %d>%d\n",falls,warps,lv,r(0x433))) log:close() client.exit()
