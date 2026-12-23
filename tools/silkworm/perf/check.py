"""python check.py <reference.nes> <new.nes> <snaps.bin>...   (env HACK=1 for two AI builds)
Runs the frame routine of both ROMs on every snapshot and compares RAM (not: stack page, scratch bytes, lists) and the sprite list;
prints the cycles saved. With the score bar the new ROM's sprites sit one slot further (slot 0 = the split's dot)."""
import os
import sys
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim  # noqa: E402

SKIP = set(range(0x100, 0x300)) | set(range(0, 6)) | set(range(0xD0, 0xDF)) - {0xD0 + 15}
ROMS = [open(f, 'rb').read() for f in sys.argv[1:3]]


def oam(r, first):
    o = [bytes(r[0x200 + i:0x204 + i]) for i in range(first, 256, 4)]
    return [s if s[0] < 0xF0 else b'' for s in o]


def job(a):
    fn, i, m = a
    try:
        (x, cx), (y, cy) = (sim.run(r, m) for r in ROMS)
    except RuntimeError as e:
        return fn, i, 0, 0, [str(e)], m[0x23]
    d = ['$%04X: %02X / %02X' % (k, x.ram[k], y.ram[k]) for k in range(0x800) if k not in SKIP and x.ram[k] != y.ram[k]]
    bar = m[0x3F] and y.ram[0x201] == 0x94 and y.ram[0x200] == 30
    p, q = oam(x.ram, 0), oam(y.ram, 4 if bar else 0)
    if p[:len(q)] != q:
        d.append('sprites differ')
    if x.io != y.io or x.bank != y.bank:
        d.append('I/O or bank')
    return fn, i, cx, cy, d, m[0x23]


if __name__ == '__main__':
    jobs = [(f, i, m) for f in sys.argv[3:] for i, m in enumerate(sim.snapshots(f)) if m[0x20] == 2]
    with Pool(9) as p:
        res = p.map(job, jobs, chunksize=20)
    bad = [r for r in res if r[4]]
    print(len(res), 'frames,', len(bad), 'different')
    for r in bad[:8]:
        print(' ', r[0][-20:], r[1], 'state', r[5], r[4][:8])
    ok = [r for r in res if not r[4] and r[5] == 1]
    for k, n in ((2, 'reference'), (3, 'new')):
        c = sorted(r[k] for r in ok)
        print(f'{n:10} avg {sum(c) // len(c)} median {c[len(c) // 2]} 95% {c[len(c) * 95 // 100]} 99% {c[len(c) * 99 // 100]} max {c[-1]}')
