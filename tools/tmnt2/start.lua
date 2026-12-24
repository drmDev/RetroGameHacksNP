-- From power-on to gameplay: STG=1-10 (Right presses on the title), P1=1 for one player, PT=Right presses for
-- the partner's turtle. Saves start.State and pictures in BH_DIR.
local dir=os.getenv("BH_DIR").."/"
local stg=tonumber(os.getenv("STG") or 1)
client.speedmode(6400)
local function rd(a) return memory.read_u8(a,"RAM") end
local function w(n,b) for i=1,n do if b then joypad.set({["P1 "..b]=true}) end emu.frameadvance() end end
local function tap(b) w(3,b) w(6) end
w(420) if os.getenv("P1")~="1" then tap("Select") end
for i=2,stg do tap("Right") end
w(5) client.screenshot(dir.."title.png") w(3,"Start")
local n=0 while rd(0x615)~=4 and n<900 do n=n+1 w(1) end
w(20) tap("A") w(10) for i=1,tonumber(os.getenv("PT") or 0) do tap("Down") end
client.screenshot(dir.."pick.png") tap("A")
n=0 while not(rd(0x18)==5 and rd(0x3c)==3) and n<4000 do n=n+1 w(1) if n%200==0 then client.screenshot(dir..string.format("card%02d.png",n/200)) end end
w(60) client.screenshot(dir.."start.png") savestate.save(dir.."start.State")
local f=io.open(dir.."start.txt","w") f:write(string.format("stage %d sel %d area %02X st %02X/%02X hum %02X turtles %d/%d lives %02X/%02X frames %d\n",stg,rd(0x1b6),rd(0x42),rd(0x18),rd(0x3c),rd(0x1b5),rd(0x33),rd(0x34),rd(0x4d),rd(0x4e),n)) f:close()
client.exit()
