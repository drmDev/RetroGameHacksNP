-- Super Star Wars SA-1 compatibility run: the input script shared by bh.lua (BizHawk) and
-- mesen.lua (Mesen). lrrun.py has the same logic in Python; keep them in step.
-- Env: SEL = Right presses on the title stage select (0-14), or -1 for the attract mode with no
-- input; FRAMES (default 9000, attract 15000); SHOT = screenshot period (300); LOG period 60.
local S = {}
S.SEL = tonumber(os.getenv("SEL") or "-1")
S.FRAMES = tonumber(os.getenv("FRAMES") or (S.SEL < 0 and "15000" or "9000"))
S.SHOT = tonumber(os.getenv("SHOT") or "300")
S.LOG = 60
S.FROM = tonumber(os.getenv("FROM") or "0")   -- no screenshots before this frame
-- RAM read each frame (game's low RAM = BW-RAM offset): mode, level, lives, hp, NMI count, game frame counter
S.ADDR = {mode = 0x04DA, level = 0x0368, lives = 0x08FB, hp = 0x0A79, nmi = 0x04DC, game = 0x04DE}
local PAT = {"Y+Right", "Y", "Y+Left", "B+Right", "Y+Up", "Y+Down", "B+Left", "Y+Right"}
local MENU = {[0x00] = true, [0x02] = true, [0x0A] = true, [0x0C] = true}
local T0 = 1500 + 15 * math.max(S.SEL, 0) + 6
local cur = ""
-- buttons ("Y+Right", "" for none) for frame f (0 = power-on), mode = RAM $04DA before it (-1 unknown)
function S.pad(f, mode)
  if S.SEL < 0 or f < 1500 then return "" end
  if f < T0 - 6 then return ((f - 1500) % 15 < 3) and "Right" or "" end
  if f < T0 then return (f - (T0 - 6) < 3) and "Start" or "" end
  local p = f - T0
  if p % 6 == 0 then
    -- menus, scenes and the hero select take Start every 120 frames; gameplay gets a fixed pattern
    if MENU[mode] and p % 120 == 0 then cur = "Start" else cur = PAT[(p // 90) % #PAT + 1] end
  end
  return (p % 6 < 3) and cur or ""
end
-- the held pattern entry, for runs split into parts (mesen.lua)
function S.getcur() return cur end
function S.setcur(v) cur = v end
function S.logline(f, r)
  return string.format("%d mode %02X level %02X lives %d hp %04X nmi %d game %d\n", f, r.mode,
    r.level, r.lives, r.hp, r.nmi, r.game)
end
return S
