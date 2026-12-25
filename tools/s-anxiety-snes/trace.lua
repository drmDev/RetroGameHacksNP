-- Code tracer: every executed PC with its widths and data bank. Env: BH_DIR; FROM a savestate (else power-on); N frames; SEED;
-- HEAL=1 keeps both heroes at full health; MENU=1 presses only Start/Down. Output trace_<SEED>.tsv (pc m x db count) for tools/mcarnage/list.py; both pads are mashed.
local W = os.getenv("BH_DIR") .. "/"
local N, SEED = tonumber(os.getenv("N") or "900"), tonumber(os.getenv("SEED") or "1")
math.randomseed(SEED); client.speedmode(6400)
if os.getenv("FROM") then savestate.load(os.getenv("FROM")) end
local get, seen, ctx = emu.getregister, {}, {}
event.onmemoryexecuteany(function(a)
  local n = seen[a] or 0
  seen[a] = n + 1
  if n < 6 then ctx[a .. " " .. (get("P") & 0x30) .. " " .. get("B")] = true end
end)
local btn = {"Y", "Y", "B", "A", "X", "L", "R", "Right", "Left", "Up", "Down", "Right", "Right"}
if os.getenv("MENU") then btn = {"Start", "Down"} end
local held, t = {}, 0
for f = 1, N do
  if t == 0 then
    held = {}; t = math.random(3, 25)
    for p = 1, 2 do for _ = 1, math.random(1, 3) do held["P" .. p .. " " .. btn[math.random(#btn)]] = true end end
  end
  t = t - 1
  if os.getenv("HEAL") then for _, a in ipairs{0x9E1, 0xA5A} do if memory.read_u8(a, "WRAM") > 0 then memory.write_u8(a, 48, "WRAM") end end end
  joypad.set(held); emu.frameadvance()
end
local o = io.open(W .. "trace_" .. SEED .. ".tsv", "w")
for k in pairs(ctx) do
  local a, p, b = k:match("(%S+) (%S+) (%S+)")
  p = tonumber(p)
  o:write(string.format("%06X %d %d %02X %d\n", tonumber(a), (p & 0x20) ~= 0 and 1 or 0, (p & 0x10) ~= 0 and 1 or 0, tonumber(b), seen[tonumber(a)]))
end
o:close(); client.screenshot(W .. "end_" .. SEED .. ".png"); client.exit()
