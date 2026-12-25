-- Tecmo Super Bowl co-op practice partner: test both players with one controller. Loaded by playtest.lua
-- (`playtest.py start tsb --practice`, or games/nes/tsb/practice.bat), so everything is recorded as usual.
-- Your controller 1 plays the chosen seat and a script plays the other one:
--   seat 2 (start)  you are player 2 from the line of scrimmage to the end of the play; in between (menus,
--                   play calls, kicks) your pad is player 1's. The script snaps, hands off, passes (to your man if
--                   he is a target) and runs. Start at the line = snap now, else 2.5 s after your last A/B.
--                   If you press nothing on the play call screen, a play is picked after 6 s on offense, 3 s on defense.
--   seat 1          you are player 1, the script moves player 2's man. Real pad 2 buttons still work and win.
-- Keys: T other seat, R or Select on your controller = same play again from the line, your man kept, Y helper off/on.
-- It only presses buttons (no RAM writes), so recordings replay in sync. RAM map: games/nes/tsb/make_tsb_coop.py.
-- Tests: PR_FAKE=<lua returning function(ctx) -> {buttons}, {keys}> replaces the real pads, PR_ST loads a state first.
local r = function(a) return mainmemory.read_u8(a) end
local w = function(a) return r(a) + 256 * r(a + 1) end
local DIR = os.getenv("PT_DIR") or "."
local FAKE = os.getenv("PR_FAKE") and dofile(os.getenv("PR_FAKE"))
local HOST = PR_HOST                 -- tests: stands in for input.get
local BTN = {"Up", "Down", "Left", "Right", "A", "B", "Start", "Select"}
local SAVE = DIR .. "/practice.State"
local seat, on = tonumber(os.getenv("PR_SEAT") or "2"), true
local saved, season = false, nil     -- a state at the line exists; week and game it belongs to
local route, stale, prevkey = "", {}, {}
local idle, linet, livet, n = 0, 0, 0, 0
local out = false                    -- player 2 dropped out on purpose (seat 1, real pad 2)
local tries, lastdir = 0, "Up"
local redo = false
local line_man                       -- his address (low byte) in the saved state

if os.getenv("PR_ST") then savestate.load(os.getenv("PR_ST")) end

local function P1(i) return 0x39F + 32 * i end
local function P2(i) return 0x4FF + 32 * i end
local function X(p) return w(p + 0x14) end
local function Y(p) return r(p + 0x17) end
local function ball(p) return r(p + 1) & 0x20 > 0 end
local function carrier()
  for i = 0, 10 do
    if ball(P1(i)) then return P1(i) end
    if ball(P2(i)) then return P2(i) end
  end
end
local function dist(a, b) return math.max(math.abs(X(a) - X(b)), math.abs(Y(a) - Y(b))) end
local function nearest(to, side)
  local best, bd = nil, 9999
  for i = 0, 10 do local p = side(i) if r(p) & 0x10 == 0 and dist(p, to) < bd then best, bd = p, dist(p, to) end end
  return best, bd
end
local function toward(b, me, x, y)
  local dx, dy = x - X(me), y - Y(me)
  if dx > 2 then b.Right = true elseif dx < -2 then b.Left = true end
  if dy > 2 then b.Down = true elseif dy < -2 then b.Up = true end
end
local function run(me)               -- with the ball: to the right, around whoever is in the way
  local b = {Right = true}
  for i = 0, 10 do
    local p = P2(i)
    local dx, dy = X(p) - X(me), Y(p) - Y(me)
    if r(p) & 0x10 == 0 and dx > -8 and dx < 48 and math.abs(dy) < 24 then
      b[dy > 0 and "Up" or "Down"] = true
      break
    end
  end
  return b
end
local function chase(me)             -- defense: after the ball, dive when close
  local b, c = {}, carrier() or P2(0)
  toward(b, me, X(c), Y(c))
  if ball(c) and dist(me, c) < 20 and n % 30 < 2 then b.B = true end
  return b
end
local function quarterback(me, user)
  local b, t = {}, livet
  if t < 45 then b.Left = true return b end
  local cur = r(0x683)
  local target = r(0x683 + cur) & 15
  local want
  for i = 1, 5 do if P1(i) == user then want = i end end
  if want and target ~= want and tries < 6 then
    if n % 12 == 0 then b.A = true tries = tries + 1 end      -- next receiver
    return b
  end
  local _, rush = nearest(me, P2)
  local _, cover = nearest(P1(target), P2)
  if (t > 80 and cover > 20) or t > 170 or (t > 60 and rush < 18) then b.B = n % 4 < 2
  elseif t > 80 and target ~= want and n % 24 == 0 then b.A = true end
  return b
end

-- what the script presses for the man at `me` (player 1's or player 2's)
local function partner(me, who, user)
  local b = {}
  if me < 0x300 or me > 0x65F then return b end
  local offense = r(0x70) & 0x40 == 0
  local c = carrier()
  if ball(me) then
    if who == 1 and me == P1(0) and r(0x78) >= 4 and r(0x71) & 0x40 > 0 then b = quarterback(me, user)
    else b = run(me) end
  elseif not offense then b = chase(me)
  elseif who == 2 and (r(me + 8) & 15 >= 6 or r(0x78) < 4) then      -- block whoever is closest to the ball
    local e = nearest(c or P1(0), P2)
    if e then toward(b, me, X(e), Y(e)) end
  end                                                                -- receivers: leave them on their route
  if r(me) & 0x20 > 0 then b.A = n % 4 < 2 end                       -- grappling
  return b
end

-- the key settings, read through BizHawk's config: slow (ms), so one button every half second
local NAMES, KEYS, PADS = {}, {}, nil
for _, p in ipairs({"P1 ", "P2 "}) do for _, b in ipairs(BTN) do NAMES[#NAMES + 1] = p .. b end end
local function read_keys(i)
  PADS = PADS or client.getconfig().AllTrollers
  local t = {}
  for key in tostring(PADS["NES Controller"][NAMES[i]] or ""):gmatch("[^,]+") do t[#t + 1] = key:match("^%s*(.-)%s*$") end
  KEYS[NAMES[i]] = t
end
local function physical()
  if FAKE then return FAKE({n = n, co = w(0x65F), s = r(0x71), poss = r(0x70), call = r(0x78), seat = seat, r = r, w = w}) end
  -- not joypad.getimmediate(): it also holds what joypad.set pressed last frame, so presses would latch
  local k, j = (HOST or input.get)(), {}
  if n == 1 then for i = 1, #NAMES do read_keys(i) end
  elseif n % 30 == 0 then read_keys(n // 30 % #NAMES + 1) end
  for name, keys in pairs(KEYS) do
    for _, key in ipairs(keys) do if k[key] then j[name] = true end end
  end
  return j, k
end

local function before()
  n = n + 1
  local j, k = physical()
  k = k or {}
  local function hit(name, v) local e = v and not prevkey[name] prevkey[name] = v return e end
  if hit("T", k.T == true) then seat = 3 - seat gui.addmessage("You are player " .. seat) end
  if hit("Y", k.Y == true) then on = not on gui.addmessage(on and "Practice partner on" or "Practice partner off") end
  local again = hit("R", k.R == true)
  again = hit("Sel", j["P1 Select"] == true) or again
  if on and again then redo = true end
  if not on then gui.text(4, 4, "PRACTICE PARTNER OFF (Y)") return end

  local s, call = r(0x71), r(0x78)
  local co = r(0x65F) * 256 + r(0x6F7)
  if r(0x65F) < 3 or r(0x65F) > 6 then co = nil end
  local live = s & 0x84 == 4
  local types = r(0x75)
  local game = types == 2 or types == 3
  local me1, me2 = {}, {}
  for _, b in ipairs(BTN) do me1[b] = j["P1 " .. b] == true me2[b] = j["P2 " .. b] == true end
  me1.Select = false
  -- a button still held when the pad changes from one player to the other counts from its next press
  local rt = (seat == 2 and co and s & 0x80 == 0) and "2" or "1"
  if rt ~= route then route = rt for _, b in ipairs(BTN) do stale[b] = me1[b] end end
  local any = false
  for _, b in ipairs(BTN) do
    if me1[b] then any = true end
    if stale[b] then if me1[b] then me1[b] = false else stale[b] = nil end end
  end
  idle = (any or call ~= 0x80) and 0 or idle + 1      -- time on the play call screen without a button
  livet = live and livet + 1 or 0
  if not live then tries = 0 end

  local p1, p2 = me1, me2
  if rt == "2" then
    p2 = me1
    if not live then                                   -- at the line
      if me1.A or me1.B then linet = 0 end
      linet = linet + 1
      p1 = {}
      if r(0x70) & 0x40 == 0 and (me1.Start or linet > 150) then p1.A = n % 4 < 2 end
      p2.Start = false
    else
      linet = 0
      p1 = partner(w(0x84), 1, co)
    end
  elseif seat == 1 and co and live then
    local real = false
    for _, b in ipairs(BTN) do real = real or me2[b] end
    if not real then p2 = partner(co, 2) end
  elseif seat == 2 and game and call == 0x80 and idle > (r(0x70) & 0x40 == 0 and 360 or 180) then      -- pick a play
    local f = idle % 40
    if f == 1 then lastdir = BTN[math.random(4)] end
    p1 = {[lastdir] = f < 25, [math.random(2) == 1 and "A" or "B"] = f >= 14 and f < 17}
  end
  -- player 2 joins by himself: Select does nothing in the game's menus
  if me2.Start then out = true elseif me2.A or me2.B then out = false end
  if seat == 2 then out = false end
  if game and not out and r(0x6F8) ~= 0xA5 and s & 4 == 0 and n % 16 < 2 then p2.Select = true end

  local t = {}
  for _, b in ipairs(BTN) do t["P1 " .. b] = p1[b] == true t["P2 " .. b] = p2[b] == true end
  joypad.set(t)
  gui.text(4, 4, string.format("YOU: PLAYER %d%s   T: switch   Select/R: same play again", seat,
    seat == 2 and rt == "1" and " (now pad 1)" or ""))
end

local function after()
  local wk = memory.read_u8(0x758, "Battery RAM") * 256 + memory.read_u8(0x759, "Battery RAM")
  if wk ~= season then season = wk saved = false end                  -- never undo a finished season game
  if redo then
    redo = false
    if saved then savestate.load(SAVE) linet, livet, tries = 0, 0, 0 route = "" return end
  end
  if r(0x65F) == 0 then
    linet, line_man = 0, nil
  elseif r(0x71) & 4 == 0 and r(0x6F7) ~= line_man then       -- at the line, or another man picked there
    line_man = r(0x6F7)
    savestate.save(SAVE)
    saved = true
  end
end

return {before = before, after = after}
