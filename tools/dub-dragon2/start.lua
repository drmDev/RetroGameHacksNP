-- From power-on to gameplay of a mission through the menu; saves start.State.
-- MIS=1-9 (Right presses), DIFF=0-2, MODE=0-2 (1P, 2P A, 2P B). Env BH_DIR = work dir.
local dir=os.getenv("BH_DIR").."/"
local mis,diff,mode=tonumber(os.getenv("MIS") or 1),tonumber(os.getenv("DIFF") or 1),tonumber(os.getenv("MODE") or 1)
client.speedmode(6400)
local function rd(a) return memory.read_u8(a,"RAM") end
-- a state taken while bank 8 (our code) runs only loads on the same build: its return address $F4B9 is on the stack then
local function inours() for a=0x100+emu.getregister("S")+1,0x1FE do if rd(a)==0xB9 and rd(a+1)==0xF4 then return true end end return false end
local function w(n,b) for i=1,n do if b then joypad.set({["P1 "..b]=true}) end emu.frameadvance() end end
local function tap(b) w(3,b) w(6) end
w(400) w(4,"Start") w(150)
for i=1,mode do tap("Down") end
for i=1,(diff-1)%3 do tap("Select") end
for i=2,mis do tap("Right") end
w(10)
local log=io.open(dir.."start.txt","w")
log:write(string.format("menu sel %d area %d diff %d ",rd(0x111)+1,rd(0x422),rd(0x435)))
client.screenshot(dir.."menu.png")
w(4,"Start") w(90) client.screenshot(dir.."card.png")
local n=0
while not(rd(0xEC)==0xC0 and rd(0x3C)>=0x80) and n<3000 do n=n+1 w(3,"Start") w(12) end
w(30) for i=1,60 do if not inours() then break end w(1) end
log:write(string.format("-> area %d lives %d/%d hum %02X frames %d\n",rd(0x422),rd(0x432),rd(0x433),rd(0x110),n)) log:close()
client.screenshot(dir.."start.png") savestate.save(dir.."start.State") client.exit()
