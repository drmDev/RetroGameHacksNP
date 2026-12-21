local W = os.getenv("BH_DIR"); local ST=tonumber(os.getenv("ST") or "0"); local ONEP=os.getenv("ONEP")=="1"
local out = io.open(W.."/prof_"..ST..(ONEP and "_1p" or "_2p")..(os.getenv("TAG") or "")..".log","w")
local function f(n) for i=1,n do emu.frameadvance() end end
local function press(b,n) for i=1,n do joypad.set(b,1) emu.frameadvance() end end
local function rd(a) return memory.read_u8(a,"RAM") end
local cyc = emu.totalexecutedcycles
local names = {[0xC3EB]="p1upd_bank",[0xC3F2]="p1upd",[0xC3F5]="stage",[0xC3F8]="enemies",[0xC3FB]="bank8",
 [0xC470]="p1coll",[0xC473]="keep_chk",[0xC47A]="keep",[0xC47D]="p2_chk",[0xC484]="p2_in",[0xC487]="p2upd",[0xC48A]="p2coll",[0xC49B]="p2_out",
 [0xC405]="oamwait",[0xC8A4]="spr_pre",[0xC8A9]="spr_build",[0xC8AC]="spr_post",[0xC408]="D908",[0xC40B]="FB29",[0xC40E]="D286",[0xC411]="end"}
local seg={}; local last=nil; local lastc=0; local nmiacc=0; local nmistart=0; local nmilast=0
local frames=0; local on=false; local fcyc=0; local fstart=0; local fnmi=0; local over=0; local hist={}
for a,n in pairs(names) do
  event.onmemoryexecute(function()
    local c=cyc()
    if a==0xC3EB then frames=frames+1; fstart=c; fnmi=nmiacc end
    if last and on then local d=c-lastc-(nmiacc-nmilast); seg[last]=(seg[last] or 0)+d; if last=="oamwait" then waitf=d end end
    if a==0xC411 then if on then local w=c-fstart-(nmiacc-fnmi)-(waitf or 0); waitf=0; fcyc=fcyc+w; local b=math.floor(w/2000); hist[b]=(hist[b] or 0)+1 end; last=nil
    else last=n end
    lastc=c; nmilast=nmiacc
  end, a)
end
innmi=false; nmisb=0
event.onmemoryexecute(function() if innmi then nmisb=nmisb+1 end end, 0xF758)
event.onmemoryexecute(function() nmistart=cyc(); innmi=true end, 0xCA73)
event.onmemoryexecute(function() nmiacc=nmiacc+(cyc()-nmistart); innmi=false end, 0xCB35)
local irqstart=0; local irqacc=0
event.onmemoryexecute(function() irqstart=cyc() end, 0xD015)
event.onmemoryexecute(function() local d=cyc()-irqstart; irqacc=irqacc+d; nmiacc=nmiacc+d end, 0xD268)

local spans={}; local sp={}
local function span(name, entry, exits, useA)
  event.onmemoryexecute(function() local k=name; if useA then k=name..emu.getregister("A") end; sp[name]={k,cyc(),nmiacc} end, entry)
  for _,x in ipairs(exits) do event.onmemoryexecute(function() local s0=sp[name]; if s0 and on then local d=cyc()-s0[2]-(nmiacc-s0[3]); local t=spans[s0[1]] or {0,0}; t[1]=t[1]+d; t[2]=t[2]+1; spans[s0[1]]=t end; sp[name]=nil end, x) end
end
span("AI",0x9735,{0xBF36})
span("SWAPin",0xBBF2,{0xB90B})
span("FAR",0xFEDB,{0xFEED},true)
span("DRAW",0xFD8F,{0xFD19,0xFD30,0xFD43,0xFD5C})
span("SPRBUILD",0xC536,{0xC8AC})
savestate.load(W.."/title.State")
f(20); if ONEP then press({Select=true},2); f(10) end
memory.write_u8(0x109, ST, "RAM")
press({Start=true},2); f(300); press({A=true},2); f(60); press({Start=true},2)
f(800)
on=true; frames=0; local nmi0=nmiacc; local emuf=0
for i=1,4000 do
  local b={}
  if (i%400)<330 then b.Right=true elseif (i%400)<360 then b.Left=true end
  if i%14<2 then b.A=true end
  if i%20==7 then b.B=true end
  joypad.set(b,1)
  memory.write_u8(0x2AB,8,"RAM"); memory.write_u8(0x2BE,3,"RAM")
  emu.frameadvance(); emuf=emuf+1
end
out:write("SET_BANK inside NMI: "..nmisb.."\n"); out:write(string.format("emu frames %d, game frames %d (lag %.1f%%), avg work/game frame %d cyc, avg NMI+IRQ/emu frame %d (IRQ %d)\n", emuf, frames, 100*(1-frames/emuf), math.floor(fcyc/frames), math.floor((nmiacc-nmi0)/emuf), math.floor(irqacc/emuf)))
local ks={} for k,v in pairs(seg) do ks[#ks+1]={k,v} end table.sort(ks,function(a,b) return a[2]>b[2] end)
for _,kv in ipairs(ks) do out:write(string.format("  %-10s %6d\n", kv[1], math.floor(kv[2]/frames))) end
local sk={} for k,v in pairs(spans) do sk[#sk+1]={k,v} end table.sort(sk,function(a,b) return a[2][1]>b[2][1] end)
for _,kv in ipairs(sk) do out:write(string.format("  span %-10s %6d/frame  calls/frame %.2f  per call %d\n", kv[1], math.floor(kv[2][1]/frames), kv[2][2]/frames, math.floor(kv[2][1]/kv[2][2]))) end
local hs={} for k,v in pairs(hist) do hs[#hs+1]=k end table.sort(hs)
for _,k in ipairs(hs) do out:write(string.format("  work %5d-%5d: %d\n", k*2000, k*2000+1999, hist[k])) end
out:close(); client.exit()
