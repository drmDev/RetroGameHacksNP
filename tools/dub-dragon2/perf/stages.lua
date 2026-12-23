-- Where the time goes, per game pass (works on any build; both players driven by a simple script unless PAD=none).
-- Env: BH_DIR (holds start.State), FRAMES, INV=1. Output stages.txt:
--   passes by length in frames (the game waits for at least 2), average/worst cycles per main loop call (NMI/IRQ time taken out),
--   NMI and IRQ time, and for the HUD split and the scroll copy: where in the frame they happen.
local dir=os.getenv("BH_DIR").."/" local N=tonumber(os.getenv("FRAMES") or 1800)
client.speedmode(6400) client.invisibleemulation(true)
local cyc=emu.totalexecutedcycles
local function r(a) return memory.read_u8(a,"RAM") end
savestate.load(dir.."start.State")
local log=io.open(dir.."stages.txt","w")
local sites={0xED8C,0xED8F,0xED9C,0xED9F,0xEDA2,0xEDA5,0xEDA8,0xEDAB,0xEDAE,0xEDB1,0xEDB4,0xEDB7,0xEDBA,0xEDBD,0xEDC0,0xEDC3,0xEDC6,0xEDCD,0xEDD0,0xEDD3,0xEDD6,0xEDD9}
local tot,mx,n={},{},{} local cur,t0,stolen=nil,0,0 local int0,intk,intsum={},0,{nmi=0,irq=0}
local intmax={nmi=0,irq=0} local hist={} local seen=false local nmis,irqs=0,0 local nmi0=0
local work,workmax,passes=0,0,0 local ps,pst=nil,0
local over=0
local function start(a) if cur then local c=cyc()-t0-stolen tot[cur]=(tot[cur] or 0)+c mx[cur]=math.max(mx[cur] or 0,c) n[cur]=(n[cur] or 0)+1 end cur=a t0=cyc() stolen=0 end
for _,a in ipairs(sites) do event.onmemoryexecute(function()
  if a==0xED8C then ps=cyc() pst=0 end
  if a==0xEDD9 then if not seen then seen=true start(nil) if ps then local c=cyc()-ps-pst work=work+c workmax=math.max(workmax,c) passes=passes+1 ps=nil end end return end
  seen=false start(a) end,a) end
event.onmemoryexecute(function() local f=r(0xF1) hist[f]=(hist[f] or 0)+1 end,0xEDE9)
local depth={}
local function enter(k) depth[#depth+1]={k,cyc()} end
local lastk=nil
event.onmemoryexecute(function() enter("nmi") nmi0=cyc() nmis=nmis+1 end,0xFF50)
event.onmemoryexecute(function() enter("irq") irqs=irqs+1 end,0xEC34)
event.onmemoryexecute(function() local d=table.remove(depth) if d then local c=cyc()-d[2]+6 intsum[d[1]]=intsum[d[1]]+c intmax[d[1]]=math.max(intmax[d[1]],c) if #depth==0 then stolen=stolen+c pst=pst+c end end end,0xEC26)
local pos={} local function at(k) local c=(cyc()-nmi0)*3 local l=math.floor(c/341) pos[k]=pos[k] or {} local d=c%341 local e=pos[k][l] or {0,999,0} e[1]=e[1]+1 e[2]=math.min(e[2],d) e[3]=math.max(e[3],d) pos[k][l]=e end
for k,a in pairs{split_2000=0xF5FA,split_2006a=0xF608,split_2006b=0xF60D,irq=0xEC34,nmi_2005=0xEBF7} do event.onmemoryexecute(function() at(k) end,a) end
-- scroll copy / sprite bank writes made while the picture is drawn
local mid={scroll=0,scrollchg=0,flip=0,chr=0,chrchg=0} local old=nil
event.onmemoryexecute(function() mid.scroll=mid.scroll+1 local l=(cyc()-nmi0)*3/341 if r(0x3A)~=r(0x663) then mid.scrollchg=mid.scrollchg+1 if l>20 and l<205 then mid.flip=mid.flip+1 end end end,0xD9B9)
local c98,c99=r(0x498),r(0x499)
event.onmemoryexecute(function() local a,b=r(0x498),r(0x499) if a~=c98 or b~=c99 then local l=(cyc()-nmi0)*3/341 mid.chrchg=mid.chrchg+1 if l>20 and l<261 then mid.chr=mid.chr+1 end c98,c99=a,b end end,0xFF00)
local late=0
event.onmemoryexecute(function() if r(0xF0)>=0x80 then late=late+1 end end,0xEBB5)
local dirs={"Right","Right","Right","Left","Up","Down"} math.randomseed(tonumber(os.getenv("SEED") or 1)) local h={"",""} local t={0,0}
for f=1,N do local p={} if os.getenv("PAD")~="none" then for q=1,2 do if t[q]==0 then t[q]=math.random(8,40) h[q]=dirs[math.random(6)] end t[q]=t[q]-1 p["P"..q.." "..h[q]]=true if f%14<4 then p["P"..q..((f//60)%2==0 and " A" or " B")]=true end end end
 joypad.set(p) if os.getenv("INV") then for _,a in ipairs{0x41E,0x41F} do memory.write_u8(a,0x7F,"RAM") end end emu.frameadvance() end
local s="" local tp=0 for k,v in pairs(hist) do tp=tp+v end for k=1,12 do if hist[k] then s=s..string.format("%d:%.1f%% ",k,100*hist[k]/tp) end end
log:write("area "..r(0x422).." step "..r(0x423).." passes "..tp.." by frames "..s.."\n")
log:write(string.format("work per pass avg %.0f worst %.0f; NMI avg %.0f worst %.0f; IRQ avg %.0f worst %.0f, %.2f a frame; NMI found the last one unfinished %.0f\n",work/math.max(1,passes),workmax,intsum.nmi/math.max(1,nmis),intmax.nmi,intsum.irq/math.max(1,irqs),intmax.irq,irqs/nmis,late))
local o={} for k,v in pairs(tot) do o[#o+1]={k,v/passes,mx[k]} end table.sort(o,function(a,b) return a[2]>b[2] end)
for _,e in ipairs(o) do log:write(string.format("  %04X -> %04X avg %6.0f worst %6.0f\n",e[1],memory.read_u8(e[1]+1,"System Bus")+256*memory.read_u8(e[1]+2,"System Bus"),e[2],e[3])) end
for k,v in pairs(pos) do local ks={} for l in pairs(v) do ks[#ks+1]=l end table.sort(ks) local u=k..":" for _,l in ipairs(ks) do u=u..string.format(" line %.0f x%.0f dots %.0f-%.0f;",l,v[l][1],v[l][2],v[l][3]) end log:write(u.."\n") end
log:write(string.format("scroll copies %d, nametable changed %d, of them between NMI and the split %d; sprite bank changes %d, during the picture %d\n",mid.scroll,mid.scrollchg,mid.flip,mid.chrchg,mid.chr))
log:close() client.exit()
