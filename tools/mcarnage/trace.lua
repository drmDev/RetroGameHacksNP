-- Maximum Carnage code tracer: every executed PC with its widths and data bank, while a savestate is played blind.
-- Env: BH_DIR work dir, STATE savestate (relative to BH_DIR), N frames, SEED. Output trace_<SEED>.tsv (pc m x db count)
-- plus callers: "C callee caller". Run through tools/common/bizhawk/lua.sh; feed the output to list.py.
local W = os.getenv("BH_DIR") .. "/"
local N, SEED = tonumber(os.getenv("N") or "900"), tonumber(os.getenv("SEED") or "1")
math.randomseed(SEED)
client.speedmode(6400)
if os.getenv("STATE") then savestate.load(W .. os.getenv("STATE")) end
local get, seen, ctx = emu.getregister, {}, {}
event.onmemoryexecuteany(function(a)
  local n = seen[a] or 0
  seen[a] = n + 1
  if n < 6 then ctx[a .. " " .. (get("P") & 0x30) .. " " .. get("B")] = true end
end)
local btn = {"Y", "Y", "B", "A", "X", "L", "R", "Right", "Left", "Up", "Down", "Right"}
local held, t = {}, 0
for f = 1, N do
  if t == 0 then
    held = {}; t = math.random(3, 25)
    for _ = 1, math.random(1, 3) do held["P1 " .. btn[math.random(#btn)]] = true end
  end
  t = t - 1
  joypad.set(held); emu.frameadvance()
end
local o = io.open(W .. "trace_" .. SEED .. ".tsv", "w")
for k in pairs(ctx) do
  local a, p, b = k:match("(%S+) (%S+) (%S+)")
  p = tonumber(p)
  o:write(string.format("%06X %d %d %02X %d\n", tonumber(a), (p & 0x20) ~= 0 and 1 or 0, (p & 0x10) ~= 0 and 1 or 0, tonumber(b), seen[tonumber(a)]))
end
o:close(); client.screenshot(W .. "end.png"); client.exit()
