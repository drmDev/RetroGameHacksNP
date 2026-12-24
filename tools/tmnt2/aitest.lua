-- Partner watcher. ST=start state, BOT=idle|walk (scripted player 1, kept alive unless MORTAL=1), T=frames, SHOTS=every n,
-- CSV=1 logs positions every 30 frames. END line: enemy damage dealt while player 1 does nothing is the partner's own.
local dir=os.getenv("BH_DIR").."/" client.speedmode(6400)
local T=tonumber(os.getenv("T") or 5400) local bot=os.getenv("BOT") or "walk" local SH=tonumber(os.getenv("SHOTS") or 900)
local rd=function(a) return memory.read_u8(a,"RAM") end local wr=function(a,v) memory.write_u8(a,v,"RAM") end
savestate.load(os.getenv("ST") or dir.."start.State")
if os.getenv("ZERO") then for a=0x1b5,0x1cb do wr(a,0) end end
local log=io.open(dir.."ai.txt","w")
local V={HUM=0x1b5,WARP=0x1b7,TGT=0x1be,LOST=0x1c7}
local dmg,kills,hurt,deaths,warps,lag,turns,far,stuck=0,0,0,0,0,0,0,0,0
local ph,plv,pw,pf={},rd(0x4e),0,rd(0x1b) local hp=rd(0x56a) local pface,lastturn=rd(0x438),-99 local px,py,still=0,0,0
local nsp,nat,pj=0,0,0 local cam=rd(0xb4)*256+rd(0xb1)
local by={} local acts={} if os.getenv('HUMAN') then wr(0x1b5,255) end
local pts=function(a) return tonumber(string.format("%02X%02X",rd(a+1),rd(a))) or 0 end local s1,s2=pts(0x3f0),pts(0x3f3)
math.randomseed(1)
for i=1,T do
 local t={}
 if i<=(tonumber(os.getenv("DELAY")) or 0) then elseif rd(0x3c)==3 then
  if bot=="walk" then
   local tg=nil local bd=999 for x=7,17,2 do if rd(0x424+x)>0 and rd(0x400+x)>0 and rd(0x568+x)>0 and rd(0x568+x)<255 and rd(0x556+x)&3==0 and rd(0x47e+x)>8 and rd(0x47e+x)<0xF8 then local d=math.abs(rd(0x47e+x)-rd(0x47e)) if d<bd then bd=d tg=x end end end
   if tg then local dx=rd(0x47e+tg)-rd(0x47e) local dy=rd(0x4a2+tg)-rd(0x4a2)
     if math.abs(dx)>22 then t[dx>0 and "P1 Right" or "P1 Left"]=true end if math.abs(dy)>5 then t[dy>0 and "P1 Down" or "P1 Up"]=true end
     local h=rd(0x4c6+tg) if h>127 and h<0xD8 then if rd(0x412)&1==1 then if rd(0x532)>=0xFD then t["P1 B"]=true end elseif math.abs(dx)<=26 and i%8<2 then t["P1 A"]=true end
     elseif math.abs(dx)<=26 and i%16<2 then t["P1 B"]=true t[dx>0 and "P1 Right" or "P1 Left"]=true end
   else t["P1 Right"]=true if os.getenv("PLAIN") then elseif i%200<40 then t["P1 Down"]=true elseif i%200>100 and i%200<140 then t["P1 Up"]=true end if i%150<3 then t["P1 A"]=true end end
  end
 else if i%60<3 then t["P1 A"]=true end end
 if os.getenv("MORTAL")~="1" then if rd(0x568)>0 and rd(0x412)&4==0 then wr(0x568,0x3C) end if rd(0x4d)<2 then wr(0x4d,2) end end
 joypad.set(t) emu.frameadvance()
 if emu.islagged() then end
 if rd(0x1b)==pf then lag=lag+1 end pf=rd(0x1b)
 if i<=(tonumber(os.getenv("DELAY")) or 0) then elseif rd(0x3c)==3 then
 for x=7,17,2 do local h=rd(0x568+x) if ph[x] and h<ph[x] and ph[x]<255 then dmg=dmg+ph[x]-h if h==0 then kills=kills+1 end end ph[x]=(rd(0x424+x)>0) and h or nil end
 local j=rd(0x57c) if j~=pj then if j==4 and rd(0x414)&8==8 then nsp=nsp+1 elseif j==3 and rd(0x414)&2==2 then nat=nat+1 end end pj=j
 local h=rd(0x56a) if h<hp then hurt=hurt+hp-h local bd,bt=999,0 for x=7,17 do local ty=rd(0x424+x) if ty>0 and ty~=1 and rd(0x400+x)>0 and rd(0x556+x)&3==0 and rd(0x4a2+x)>0 then local d=math.abs(rd(0x47e+x)-rd(0x480))+2*math.abs(rd(0x4a2+x)-rd(0x4a4)) if d<bd then bd=d bt=ty end end end
  local k=string.format("%02X",bt) by[k]=(by[k] or 0)+hp-h end hp=h
 local lv=rd(0x4e) if lv~=plv then deaths=deaths+1 log:write(string.format("%d lives %02X->%02X\n",i,plv,lv)) if lv==255 or lv==0 then wr(0x4e,2) lv=2 end end plv=lv
 local w=rd(V.WARP) if w>0 and pw==0 then warps=warps+1 log:write(string.format("%d WARP asked p1 %02X,%02X,%02X p2 %02X,%02X,%02X tgt %d\n",i,rd(0x47e),rd(0x4a2),rd(0x4c6),rd(0x480),rd(0x4a4),rd(0x4c8),rd(V.TGT))) client.screenshot(dir..string.format("warp%d.png",warps)) end pw=w
 local f=rd(0x438)&0x40 if f~=pface and rd(0x414)&15==0 then if i-lastturn<30 then turns=turns+1 end lastturn=i pface=f end
 if math.abs(rd(0x480)-rd(0x47e))>0x90 then far=far+1 end
 for x=7,17,2 do if rd(0x424+x)>0 then local k=string.format("%02X",rd(0x424+x)) acts[k]=acts[k] or string.format("hp%02X t%02X s%02X",rd(0x568+x),rd(0x57a+x),rd(0x556+x)) end end
 end
 if i%SH==0 then client.screenshot(dir..string.format("ai%02d.png",i/SH)) end
 if os.getenv("BALLS") then local s=string.format("%d p1 %02X p2 %02X,%02X,%02X st%02X act%02X hp%02X out%02X hit%02X dir%02X blk%02X",i,rd(0x47e),rd(0x480),rd(0x4a4),rd(0x4c8),rd(0x414),rd(0x57c),rd(0x56a),rd(0x1c1),rd(0x1c2),rd(0x1cc),rd(0x1cd)) for x=7,17,2 do if rd(0x424+x)==0x81 then s=s..string.format(" |%d: %02X,%02X,%02X pg%d",x,rd(0x47e+x),rd(0x4a2+x),rd(0x4c6+x),rd(0x556+x)&3) end end log:write(s,"\n") end
 if os.getenv("CSV") and i%tonumber(os.getenv("CSV"))==0 then log:write(string.format("%d p1 %02X,%02X,%02X p2 %02X,%02X,%02X st %02X act %02X/%02X hp %02X out %02X hit %02X tgt %02X e(%02X,%02X,%02X hp%02X) area %02X st %02X cam %02X%02X\n",i,rd(0x47e),rd(0x4a2),rd(0x4c6),rd(0x480),rd(0x4a4),rd(0x4c8),rd(0x414),rd(0x57c),rd(0x86),rd(0x56a),rd(0x1c1),rd(0x1c2),rd(V.TGT),rd(0x47e+rd(V.TGT)),rd(0x4a2+rd(V.TGT)),rd(0x4c6+rd(V.TGT)),rd(0x568+rd(V.TGT)),rd(0x42),rd(0x3c),rd(0xb4),rd(0xb1))) end
end
local s="" for k,v in pairs(acts) do s=s..k.."["..v.."] " end
log:write("types ",s,"\n") s="" for k,v in pairs(by) do s=s..k.."="..v.." " end log:write("hurt by (nearest object type) ",s,"\n")
log:write(string.format("END area %02X st %02X cam %02X%02X dmg %d kills %d hurt %d deaths %d warps %d lag %d quickturns %d far %d specials %d punches %d score %d:%d\n",rd(0x42),rd(0x3c),rd(0xb4),rd(0xb1),dmg,kills,hurt,deaths,warps,lag,turns,far,nsp,nat,pts(0x3f0)-s1,pts(0x3f3)-s2)) savestate.save(dir.."end.State") log:close() client.exit()
