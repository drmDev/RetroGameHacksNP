"""python sound.py <original.nes> <hack.nes> [ticks]: plays every sound number (0-255) in both ROMs in py65 ($919E, then the driver $9155 once a
frame) and compares every write to the sound chip; also lists the music banks used and DMC samples outside the fixed bank."""
import sys
from multiprocessing import Pool
from py65.devices.mpu6502 import MPU


class Mem:
    def __init__(s, rom):
        s.prg = rom[16:16 + rom[4] * 0x4000]; s.ram = bytearray(2048); s.reg = 0; s.b = [0x26, 0x27]; s.mask = len(s.prg) // 0x2000 - 1; s.log = []; s.banks = set()

    def __getitem__(s, a):
        if a < 0x2000: return s.ram[a & 0x7FF]
        if a < 0x8000: return 0
        return s.prg[([0x3E, s.b[0], s.b[1], 0x3F][(a - 0x8000) >> 13] & s.mask) * 0x2000 + (a & 0x1FFF)]

    def __setitem__(s, a, v):
        if a < 0x2000: s.ram[a & 0x7FF] = v
        elif 0x4000 <= a < 0x4018: s.log.append((a, v))
        elif a == 0x8000: s.reg = v & 7
        elif a == 0x8001 and s.reg > 5: s.b[7 - s.reg] = v; s.banks.add(v)


def play(args):
    rom, n, ticks = args
    m = Mem(rom); c = MPU(memory=m)

    def call(pc, a=0):
        c.sp = 0xF0; m.ram[0x1F1] = 0xFF; m.ram[0x1F2] = 0xEF; c.pc = pc; c.a = a; k = c.processorCycles
        while c.pc != 0xF000:
            c.step()
            if c.processorCycles - k > 60000: m.log.append('hang'); return False
        return True
    ok = call(0x919E, n)
    for t in range(ticks):
        if not ok: break
        m.log.append(t); ok = call(0x9155)
    return m.log, m.banks


if __name__ == '__main__':
    old, new = (open(f, 'rb').read() for f in sys.argv[1:3]); T = int(sys.argv[3]) if len(sys.argv) > 3 else 400
    with Pool(8) as p: R = p.map(play, [(r, n, T) for n in range(256) for r in (old, new)], 4)
    bad = [n for n in range(256) if R[2 * n][0] != R[2 * n + 1][0]]; hang = [n for n in range(256) if 'hang' in R[2 * n][0]]
    loud = sum(1 for n in range(256) if sum(1 for w in R[2 * n][0] if isinstance(w, tuple)) > 20)
    print('256 sounds (%d with output, %d not valid in the original), %d different %s' % (loud, len(hang), len(bad), ['%02X' % n for n in bad]))
    print('banks', sorted('%02X' % b for b in set().union(*(r[1] for r in R[::2]))))
    print('DMC samples at', sorted({'%04X+%X' % (0xC000 + w[1] * 64, 0) for r in R[::2] for w in r[0] if isinstance(w, tuple) and w[0] == 0x4012 and w[1]}))
    print('DMC samples below $E000:', sorted({w[1] for r in R[::2] for w in r[0] if isinstance(w, tuple) and w[0] == 0x4012 and w[1] < 0x80}))
