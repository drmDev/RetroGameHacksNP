"""python check.py <old.nes> <new.nes> <snaps.bin>...: runs the sprite builder ($CE07) of both ROMs on every snapshot in py65;
the sprite list and all RAM but its scratch ($00-$17, stack) must be the same. Prints the cycles."""
import sys
from py65.devices.mpu6502 import MPU
SCR = set(range(0, 0x18)) | set(range(0x100, 0x200))


class Mem:
    def __init__(s, rom, ram):
        s.rom = rom; s.ram = bytearray(ram); s.reg = 0; s.b = [28, 29, 30, 31]

    def __getitem__(s, a):
        if a < 0x2000: return s.ram[a & 0x7FF]
        if a >= 0x8000: return s.rom[16 + s.b[(a - 0x8000) >> 13] * 0x2000 + (a & 0x1FFF)]
        return 0

    def __setitem__(s, a, v):
        if a < 0x2000: s.ram[a & 0x7FF] = v
        elif a == 0x8000: s.reg = v & 7
        elif a == 0x8001 and s.reg in (6, 7): s.b[s.reg - 6] = v & 31


def run(rom, ram):
    m = Mem(rom, ram); c = MPU(memory=m); c.sp = 0xE0; m.ram[0x1E1] = 0xFF; m.ram[0x1E2] = 0xEF; c.pc = 0xCE07
    while c.pc != 0xF000:
        c.step()
        if c.processorCycles > 200000: raise SystemExit('runaway at $%04X' % c.pc)
    return m, c.processorCycles


old, new = (open(f, 'rb').read() for f in sys.argv[1:3])
bad = n = ca = cb = ma = mb = 0
for fn in sys.argv[3:]:
    d = open(fn, 'rb').read()
    for i in range(0, len(d), 2048):
        a, x = run(old, d[i:i + 2048]); b, y = run(new, d[i:i + 2048]); n += 1; ca += x; cb += y; ma = max(ma, x); mb = max(mb, y)
        df = [k for k in range(2048) if k not in SCR and a.ram[k] != b.ram[k]]
        if df or a.b != b.b:
            bad += 1
            if bad < 5: print(fn, i // 2048, ['%03X %02X/%02X' % (k, a.ram[k], b.ram[k]) for k in df[:8]], a.b, b.b)
print('%d snapshots, %d different; cycles avg %d -> %d, max %d -> %d' % (n, bad, ca // n, cb // n, ma, mb))
