-- From power-on to gameplay: STG = 1-8 (Right presses on the title), P1 = 1 for one player, PT = Right presses for the
-- partner's turtle, T1 = Right presses for player 1's. ORIG = 1: the original ROM (level poked). LVL = 1-14: any of the game's levels. Saves start.State and pictures in BH_DIR.
local dir=os.getenv("BH_DIR").."/" client.speedmode(6400)
local stg,orig=tonumber(os.getenv("STG") or 1),os.getenv("ORIG")=="1" local LV={0,1,3,4,6,8,10,12}
local function rd(a) return memory.read_u8(a,"RAM") end
local low=255 event.onmemoryexecute(function() local s=emu.getregister("S") if s<low then low=s end end,0x8000)
local function w(n,b,p) for i=1,n do if b then joypad.set({[(p or "P1 ")..b]=true}) end emu.frameadvance() end end
local function tap(b,p) w(3,b,p) w(8) end
w(700) w(2,"Start") w(60)
if os.getenv("P1")~="1" then tap("Select") end
if not orig then for i=2,stg do tap("Right") end end
w(5) client.screenshot(dir.."title.png") w(3,"Start")
local n=0 while rd(0x20)~=6 and n<900 do n=n+1 w(1) end
local lvl=tonumber(os.getenv("LVL") or (orig and LV[stg] or 0)) if lvl>0 then memory.write_u8(0x2D,lvl,"RAM") end
n=0 while rd(0x41)~=2 and n<900 do n=n+1 w(1) end w(40)
for i=1,tonumber(os.getenv("T1") or 0) do tap("Right") end tap("A") w(20)
if os.getenv("P1")~="1" then for i=1,tonumber(os.getenv("PT") or 0) do tap("Right",orig and "P2 " or nil) end client.screenshot(dir.."pick.png") tap("A",orig and "P2 " or nil) end
n=0 while rd(0x40)~=0x0E and n<4000 do n=n+1 w(1,n%20<2 and "Start" or nil) if n%200==0 then client.screenshot(dir..string.format("card%02d.png",n/200)) end end local wait=n
n=0 while (rd(0x505)~=0 or rd(0x4b4)~=rd(0x4c4)) and n<900 do n=n+1 w(1) end
w(30) client.screenshot(dir.."start.png") savestate.save(dir.."start.State")
local f=io.open(dir.."start.txt","w") f:write(string.format("stage %d level %02X state %02X/%02X hum %02X turtles %d/%d lives %02X/%02X hp %02X/%02X frames %d stack low %02X\n",stg,rd(0x58),rd(0x20),rd(0x40),rd(0x1b0),rd(0x68),rd(0x69),rd(0x6a),rd(0x6b),rd(0x4f1),rd(0x4f2),wait,low)) f:close()
client.exit()
