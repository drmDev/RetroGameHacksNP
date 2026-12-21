"""Compare the sprite build of two Bad Dudes ROMs on RAM snapshots (see sim.py, snaps.lua).

usage: python check.py <reference.nes> <new.nes> <snap.bin>... [-n N] [--pc START,STOP]
Runs $C8A9 (JSR sprite build) to $C8AC on each snapshot with both ROMs and compares the
results: OAM buffer $0700 (slots hidden in both, Y >= $EF, compare only Y), all other RAM
except the sprite build's scratch (SCRATCH) and the stack. Prints cycles per frame.
"""
import sys
import sim

SCRATCH = {0xC3, 0xC4, 0xE0, 0xE1, 0xE2, 0xE3, 0xE4} | set(range(0xF0, 0xF8)) | set(range(0xF9, 0x100))
SKIP = SCRATCH | set(range(0x180, 0x200)) | set(range(0x700, 0x800))


def diff(a, b):
    out = []
    for s in range(64):
        ya, yb = a[0x700 + 4 * s], b[0x700 + 4 * s]
        if ya >= 0xEF and yb >= 0xEF:
            continue
        if a[0x700 + 4 * s:0x704 + 4 * s] != b[0x700 + 4 * s:0x704 + 4 * s]:
            out.append('OAM slot %d: %s / %s' % (s, a[0x700 + 4 * s:0x704 + 4 * s].hex(), b[0x700 + 4 * s:0x704 + 4 * s].hex()))
    for i in range(0x700):
        if i not in SKIP and a[i] != b[i]:
            out.append('$%04X: %02X / %02X' % (i, a[i], b[i]))
    return out


def main():
    args = sys.argv[1:]
    n = 10 ** 9
    start, stop = 0xC8A9, 0xC8AC
    if '--pc' in args:
        i = args.index('--pc'); start, stop = (int(v, 16) for v in args[i + 1].split(',')); del args[i:i + 2]
    if '-n' in args:
        i = args.index('-n'); n = int(args[i + 1]); del args[i:i + 2]
    ref, new = open(args[0], 'rb').read(), open(args[1], 'rb').read()
    for fn in args[2:]:
        ca = cb = cnt = bad = 0
        for i, snap in enumerate(sim.snapshots(fn)):
            if i >= n:
                break
            ma, xa = sim.run(ref, snap, start, stop)
            mb, xb = sim.run(new, snap, start, stop)
            ca += xa; cb += xb; cnt += 1
            d = diff(ma.ram, mb.ram)
            if mb.io:
                d.append('I/O writes %s' % mb.io[:4])
            if d:
                bad += 1
                if bad <= 3:
                    print('  %s #%d: %s' % (fn, i, '; '.join(d[:8])))
        print('%s: %d frames, %d differ; %.0f -> %.0f cycles/frame' % (fn, cnt, bad, ca / cnt, cb / cnt))


if __name__ == '__main__':
    main()
