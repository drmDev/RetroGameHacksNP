-- Counts the original's visible glitches (any build). Env: BH_DIR (start.State), FRAMES, SEED, PAD=none, SHOTS=n (first n frames of
-- each kind as pictures). Output glitch.txt:
--   half-drawn: the sprite list is copied to the screen (NMI $FE52) while $E7A2 is still filling it, with the entries still missing
--   strip: pixels of a not yet loaded map column showing right of the 8 masked ones on the left (window $D8 against scroll $0662)
--   right: the same at the right edge; crowded: frames with more than 8 sprites on a line
local dir=os.getenv("BH_DIR").."/" local N,S=tonumber(os.getenv("FRAMES") or 1500),tonumber(os.getenv("SHOTS") or 0)
client.speedmode(6400) if S==0 then client.invisibleemulation(true) end
local function r(a) return memory.read_u8(a,"RAM") end
savestate.load(dir.."start.State") local log=io.open(dir.."glitch.txt","w")
local drawing=false local half,frames,passes=0,0,0 local lost={} local strip,right,crowd={}, {},0 local shot=nil local ns={}
event.onmemoryexecute(function() drawing=true passes=passes+1 end,0xE7A2) event.onmemoryexecute(function() drawing=false end,0xE867)
event.onmemoryexecute(function() if drawing then half=half+1 local d=(r(0x0D)-r(0x0E)+1) lost[d]=(lost[d] or 0)+1 shot="half" end end,0xFE52)
local dirs={"Right","Right","Right","Left","Up","Down"} math.randomseed(tonumber(os.getenv("SEED") or 1)) local h={"",""} local t={0,0}
for f=1,N do local p={} if os.getenv("PAD")~="none" then for q=1,2 do if t[q]==0 then t[q]=math.random(8,40) h[q]=dirs[math.random(6)] end t[q]=t[q]-1 p["P"..q.." "..h[q]]=true if f%14<4 then p["P"..q..((f//60)%2==0 and " A" or " B")]=true end end end
 joypad.set(p) for _,a in ipairs{0x41E,0x41F} do memory.write_u8(a,0x7F,"RAM") end emu.frameadvance() frames=frames+1
 local d=(r(0xD8)-r(0x662))&0xFF if d>=128 then d=d-256 end
 if d>0 then strip[d]=(strip[d] or 0)+1 shot=shot or "strip" elseif d<0 then right[-d]=(right[-d] or 0)+1 end
 local n={} local c=false for i=0,63 do local y=memory.read_u8(4*i,"OAM") if y<0xEF then for l=y+1,y+16 do n[l]=(n[l] or 0)+1 if n[l]>8 then c=true end end end end if c then crowd=crowd+1 end
 if shot and S>0 then ns[shot]=(ns[shot] or 0)+1 if ns[shot]<=S then client.screenshot(dir..string.format("%s_%05d.png",shot,f)) end end shot=nil end
local function hs(t) local k={} for x in pairs(t) do k[#k+1]=x end table.sort(k) local s="" for _,x in ipairs(k) do s=s..x..":"..t[x].." " end return s=="" and "none" or s end
log:write(string.format("area %d frames %d passes %d | half-drawn %d (fighters missing: %s) | strip px %s | right px %s | crowded %.0f%%\n",r(0x422),frames,passes,half,hs(lost),hs(strip),hs(right),100*crowd/frames)) log:close() client.exit()
