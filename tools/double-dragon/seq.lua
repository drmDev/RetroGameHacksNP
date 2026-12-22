-- SEQ="btn+btn:frames;..." on P1 from STATE, invincible both, log Billy every LOGN frames, shot at end
local dir = os.getenv("BH_DIR").."/"
local log = io.open(dir.."out.log","w")
client.speedmode(1600)
savestate.load(dir..os.getenv("STATE"))
local function r(a) return memory.read_u8(a,"RAM") end
local f=0
local LN=tonumber(os.getenv("LOGN") or 4)
for step in string.gmatch(os.getenv("SEQ"),"[^;]+") do
  local b,n=step:match("([^:]*):(%d+)")
  for i=1,tonumber(n) do
    local p={} for k in string.gmatch(b,"[^+]+") do if k~="none" then p[(k:sub(1,1)=="2" and "P2 "..k:sub(2) or "P1 "..k)]=true end end
    joypad.set(p) emu.frameadvance() f=f+1
    memory.write_u8(0x3B4,0x40,"RAM") memory.write_u8(0x3B5,0x40,"RAM") memory.write_u8(0x11,2,"RAM") memory.write_u8(0x12,2,"RAM")
    if f%LN==0 then log:write(string.format("%4d %-10s B x%d y%02x z%02x%02x st%02x 368 %02x 370 %02x 3ec %02x 9a %02x a2 %02x | J x%d y%02x z%02x%02x st%02x 369 %02x\n",f,b,r(0x5A)+256*r(0x62),r(0x72),r(0x92),r(0x8A),r(0x3A8),r(0x368),r(0x370),r(0x3EC),r(0x9A),r(0xA2),r(0x5B)+256*r(0x63),r(0x73),r(0x93),r(0x8B),r(0x3A9),r(0x369))) end
  end
end
client.screenshot(dir..(os.getenv("OUT") or "seq")..".png")
if os.getenv("SAVE") then savestate.save(dir..os.getenv("SAVE")) end
log:close() client.exit()
