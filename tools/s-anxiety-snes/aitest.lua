-- What the partner does in a fight. Scenario for play.lua, FROM = S.State of start.lua. SECS (40), SEED = frames waited first (another
-- fight). Player 1 walks on and never hits, so all damage is the partner's; both keep their HP.
-- HUMAN=1: a second pad that walks and punches instead of the computer (also for the original ROM): to compare lost frames.
-- T0=14 T1=28: what he and the enemies do in those seconds, every EV (15) frames.
-- HITS=1: when he was hit.
-- One line (CRASH in front: the game stopped with its error screen): damage dealt, kills, hits he took, the most in a row (less than 1.5 s apart), worst = longest time (s) with an enemy on
-- the screen and none hurt, share of time he lies or is hit, frames lost, and what stood around at that worst moment.
local S, V = 0x9A4, 0xA1D
local sw = rd16(0x1A1B) >= 0x8000
local A, B = sw and V or S, sw and S or V
local human = os.getenv("HUMAN")
if human then wr16(0x1D00, 0) end
run(1 + tonumber(os.getenv("SEED") or "0"))
local st = rd16(0x15A2)
local crash = 0; event.on_bus_exec(function() crash = 1 end, 0x82BE4E)  -- the game's own RUN TIME ERROR screen
local dir = st == 8 and "Left" or "Right"
local T0, T1 = tonumber(os.getenv("T0") or "999"), tonumber(os.getenv("T1") or "0")
local dealt, kills, hits, row, most, last, idle, worst, down, what, h = 0, 0, 0, 0, 0, -999, 0, 0, 0, "", {}
local n, t0, mine, w0 = tonumber(os.getenv("SECS") or "40") * 60, rd16(8), s16(rd16(B + 0x3D)), 0
for f = 1, n do
  local p2 = human and (f % 120 < 70 and dir or f % 4 < 2 and "Y" or "") or ""
  local p1 = f % 240 < 180 and dir or (f % 480 < 240 and "Up+" .. dir or "Down+" .. dir)
  run(1, p1, p2)
  local hp = s16(rd16(B + 0x3D))
  if hp < mine then hits = hits + 1; row = f - last < 90 and row + 1 or 1; last = f; if row > most then most = row end
    if os.getenv("HITS") then log(string.format("%5.2f hit -%d row %d", f / 60, mine - hp, row)) end end
  if f % 30 == 0 then wr16(A + 0x3D, 0x30); wr16(B + 0x3D, 0x30); hp = 0x30 end
  mine = hp
  local s = rd16(B + 0x27); if s == 0x36 or s == 0x3C or s == 0x38 or s == 0x3A then down = down + 1 end
  local any, hit, d = false, false, ""
  for a = 0xA96, 0x14FB, 0x79 do
    local v = (rd16(a) & 1 == 1 and rd16(a + 4) >= 0x8000) and s16(rd16(a + 0x3D)) or 0
    local c = (h[a] or 0) - v
    if c > 0 and c < 48 then hit = true; dealt = dealt + c; if v <= 0 then kills = kills + 1 end end
    h[a] = v
    local x = rd16(a + 6) - rd16(0x5B)
    if v > 0 and x > 0 and x < 256 then any = true; d = d .. string.format(" t%x st%x fl%x/%x dx%d dy%d dz%d", rd16(a + 4), rd16(a + 0x27), rd16(a + 2), rd16(a + 0x2B), s16(rd16(a + 6) - rd16(B + 6)), s16(rd16(a + 10) - rd16(B + 10)), s16(rd16(a + 8) - rd16(B + 8))) end
  end
  if f >= T0 * 60 and f < T1 * 60 and f % (tonumber(os.getenv("EV") or "15")) == 0 then log(string.format("%5.2f st%x x%d pad %04x tgt %x hurt %d fol %d p1 dx%d dy%d st%x |%s", f / 60, s, rd16(B + 6), rd16(0x1D46), rd16(0x1D2A), rd16(0x1D0E), rd16(0x1D18),
    s16(rd16(A + 6) - rd16(B + 6)), s16(rd16(A + 10) - rd16(B + 10)), rd16(A + 0x27), d)) end
  if hit or not any then idle = 0 else idle = idle + 1; if idle > worst then worst = idle; w0 = f; what = d .. string.format(" me st%x", s) end end
end
log((crash > 0 and "CRASH " or "") .. string.format("%2X dealt %4d kills %2d hits %2d row %2d worst %2d at %2d down %2d%% lost %4d end %x:%x two %d |%s", st, dealt, kills, hits, most, worst // 60, w0 // 60, down * 100 // n,
  n - ((rd16(8) - t0) & 0xFFFF), rd16(0x15A2), rd16(0x5B), rd16(0x1A0D), what))
shot("A")
