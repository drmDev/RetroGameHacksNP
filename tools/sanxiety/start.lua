-- Makes the test states in ST. BOOT=1: title.State and s1.State (stage 1, two players) from power-on, about 70 s.
-- LV="0 2 c": L<stage>.State for each stage (hex), from s1.State, through the game's own stage change.
local M=dofile(os.getenv("SX").."/lib.lua")
if os.getenv("BOOT") then
  M.adv("","",600)
  for _,w in ipairs({200,200,200,300,600}) do M.adv("Start","",5); M.adv("","",w) end
  savestate.save(os.getenv("ST").."/title.State")
  M.adv("Down","",5); M.adv("","",60); M.adv("Start","",5)
  for i=1,40 do M.adv("","",40); if M.r16(0x77e)&1==1 and M.r16(0x7a6)==2 then break end; M.adv("Start","",3) end
  M.adv("","",60); savestate.save(os.getenv("ST").."/s1.State")
  M.p("boot: two player %d, computer %d, stage %x",M.r16(0x1f22),M.r16(0xfe40),M.r16(0x139c)); M.shot("boot")
end
for l in (os.getenv("LV") or ""):gmatch("%S+") do
  local L=tonumber(l,16)
  savestate.load(os.getenv("ST").."/s1.State"); M.adv("","",2)
  M.w16(0x77c,0x2000+L)
  for i=1,25 do M.adv("","",40); if M.r16(0x139c)==L and M.r16(0x77e)&1==1 and M.r16(0x77c)==0 and i>4 and M.r16(0x20dc)<0x8000 and M.r16(0x7a6)<0x12 then break end; M.adv("Start","",3) end
  M.adv("","",200)
  M.p("== lvl %x cur %x scroll %x,%x 77c %x",L,M.r16(0x139c),M.r16(0x70),M.r16(0x74),M.r16(0x77c)); 
  for _,a in ipairs(M.SLOTS) do if M.r16(a)&1==1 then M.p(" %x: f%04x %04x t%04x x%x z%x y%x at%04x st%x hp%x tg%x",a,M.r16(a),M.r16(a+2),M.r16(a+4),M.r16(a+6),M.r16(a+8),M.r16(a+10),M.r16(a+0x16),M.r16(a+0x28),M.r16(a+0x3e),M.r16(a+0x50)) end end
  M.shot("L"..l); savestate.save(os.getenv("ST").."/L"..l..".State")
end
client.exit()
