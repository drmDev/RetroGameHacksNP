-- Tecmo Super Bowl co-op: load a state at the line and play one play from a script of inputs.
-- SEQ = "P2 A:4;:20;P1 A:4;P2 Right:200" (buttons joined with +, frames). Env ST=<state file>,
-- SHOTS="10 60 120" (frames), LOG=n (a line every n frames). Prints to play.log.
local D=os.getenv("BH_DIR") memory.usememorydomain("RAM")
local ST=os.getenv("ST") client.speedmode(6400) emu.limitframerate(false)
local LOG=tonumber(os.getenv("LOG") or "4")
local shots={} for n in (os.getenv("SHOTS") or ""):gmatch("%d+") do shots[tonumber(n)]=true end
local log=io.open(D.."/play.log","w")
local function r(a) return memory.read_u8(a) end
local function w(a) return r(a)+256*r(a+1) end
savestate.load(ST) emu.frameadvance()
for kv in (os.getenv("POKE") or ""):gmatch("%x+=%x+") do local a,v=kv:match("(%x+)=(%x+)") memory.write_u8(tonumber(a,16),tonumber(v,16)) end
local f=0
local function pl(p) if p<0x300 or p>0x65f then return "-" end
  return string.format("%d@%d,%d mv%02X col%02X cnt%02X cmd%04X scr%04X",r(p+8)&0x7f,r(p+0x14)+256*r(p+0x15),r(p+0x17),r(p+1),r(p),r(p+2),w(p+3),w(p+9)) end
for part in ((os.getenv("SEQ") or ":60")..";"):gmatch("([^;]*);") do
  local b,n=part:match("^(.-):(%d+)$")
  for i=1,tonumber(n or 1) do
    local p={} for k in (b or ""):gmatch("[^+]+") do p[k]=true end
    joypad.set(p) if shots[f+1] or shots[f+2] then client.invisibleemulation(false) end
    emu.frameadvance() f=f+1
    if shots[f] then client.screenshot(string.format("%s/p%04d.png",D,f)) client.invisibleemulation(true) end
    if f%LOG==0 then
      local co=r(0x6f7)+256*r(0x65f)
      log:write(string.format("%4d poss%02X play%02X ball%02X call%02X/%02X on%02X ct%02X lk%02X t%02X P1=%s | CO=%s | m1 %02X m2 %02X,%02X\n",f,r(0x70),r(0x71),r(0x72),r(0x78),r(0x79),r(0x6f8),r(0x6fb),r(0x6fc),r(0x45),pl(w(0x84)),pl(co),r(0x200),r(0x204),r(0x207)))
    end
  end
end
log:close() client.exit()
