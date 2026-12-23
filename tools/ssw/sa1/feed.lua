-- shared: feed recorded inputs. SPANS="72:2400-3456,73:0-1301"; calls step(k) after each frame
local M = {}
function M.run(step)
  local DIR = os.getenv("PT_DIR"):gsub("\\", "/")
  local function rd(p) local f = io.open(p, "r") local s = f:read("*a") f:close() return s end
  local BTN = {}
  for b in (rd(DIR .. "/info.txt"):match("buttons ([^\n]*)") or ""):gmatch("[^,]+") do BTN[#BTN + 1] = b end
  savestate.load(os.getenv("ST"))
  if PRE then PRE() end
  local k = 0
  for seg, a, b in os.getenv("SPANS"):gmatch("(%d+):(%d+)-(%d+)") do
    seg, a, b = tonumber(seg), tonumber(a), tonumber(b)
    local n = 0
    for l in io.lines(string.format("%s/seg_%04d.txt", DIR, seg)) do
      local c = l:sub(1, 1)
      if c ~= "H" and c ~= "M" and c ~= "#" then
        if n >= b then break end
        if n >= a then
          local v, t = tonumber(l, 16), {}
          for i, bt in ipairs(BTN) do t[bt] = (v >> (i - 1)) & 1 == 1 end
          joypad.set(t)
          emu.frameadvance()
          k = k + 1
          step(k)
        end
        n = n + 1
      end
    end
  end
end
return M
