local W = os.getenv("BH_DIR"); local ST=tonumber(os.getenv("ST") or "0"); local ONEP=os.getenv("ONEP")=="1"
local out = io.open(W.."/profpc_"..ST..(ONEP and "_1p" or "_2p")..(os.getenv("TAG") or "")..".log","w")
local function f(n) for i=1,n do emu.frameadvance() end end
local function press(b,n) for i=1,n do joypad.set(b,1) emu.frameadvance() end end
local cyc = emu.totalexecutedcycles
local rdb = memory.read_u8
savestate.load(W.."/title.State")
f(20); if ONEP then press({Select=true},2); f(10) end
memory.write_u8(0x109, ST, "RAM")
press({Start=true},2); f(300); press({A=true},2); f(60); press({Start=true},2)
f(800)
local function step(i)
  local b={}
  if (i%400)<330 then b.Right=true elseif (i%400)<360 then b.Left=true end
  if i%14<2 then b.A=true end
  if i%20==7 then b.B=true end
  joypad.set(b,1)
  memory.write_u8(0x2AB,8,"RAM"); memory.write_u8(0x2BE,3,"RAM")
  emu.frameadvance()
end
for i=1,1200 do step(i) end
local acc={}; local lastk=nil; local lastc=cyc()
local id = event.onmemoryexecuteany(function(addr)
  local c=cyc()
  if lastk then acc[lastk]=(acc[lastk] or 0)+(c-lastc) end
  local k
  if addr<0x8000 then k=addr elseif addr<0xA000 then k=rdb(0x9FFF,"System Bus")*65536+addr elseif addr<0xC000 then k=rdb(0xBFFF,"System Bus")*65536+addr else k=addr end
  lastk=k; lastc=c
end)
local N=tonumber(os.getenv("N") or "300")
for i=1201,1200+N do step(i) end
event.unregisterbyid(id)
for k,v in pairs(acc) do out:write(string.format("%d %d\n",k,v)) end
out:write(string.format("frames %d\n",N))
out:close(); client.exit()
