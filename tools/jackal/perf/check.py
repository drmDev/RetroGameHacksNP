"""Compare two Jackal ROMs (original, speed-up) on RAM snapshots and on random inputs (py65).

usage: python check.py <reference.nes> <new.nes> snaps <snap.bin>... [-n N]
         runs $C2D7 (sprite builder) to $C2DA, then on to $C2E0 (the whole game logic of
         the frame: state machine, objects, terrain lookups, ...) with both ROMs; compares
         RAM (not the stack page), X/Y after the builder, A/X/Y/P and I/O writes at the end
       python check.py <reference.nes> <new.nes> fuzz [N]
         random inputs for the terrain lookup ($E366, $E2DB, $E2E8), divide ($F411) and
         sprite builder ($C2D7-$C2DA with random object slots)
"""
import random
import sys
import sim

STACK = range(0x100, 0x200)


def ramdiff(a, b, skip=STACK):
    return ['$%04X: %02X / %02X' % (i, a[i], b[i]) for i in range(0x800) if i not in skip and a[i] != b[i]]


def regs(c):
    return (c.a, c.x, c.y, c.p | 0x30)


def cmp_run(ref, new, snap, start, stop, regs_in=None, cmp_a=True, cmp_p=True):
    ma, ca, xa = sim.run(ref, snap, start, stop, regs=regs_in)
    mb, cb, xb = sim.run(new, snap, start, stop, regs=regs_in)
    d = ramdiff(ma.ram, mb.ram)
    ra, rb = list(regs(ca)), list(regs(cb))
    if not cmp_a:
        ra[0] = rb[0] = 0
    if not cmp_p:
        ra[3] = rb[3] = 0
    if ra != rb:
        d.append('regs A X Y P %s / %s' % (['%02X' % v for v in ra], ['%02X' % v for v in rb]))
    if ma.io != mb.io:
        d.append('I/O %s / %s' % (ma.io[:6], mb.io[:6]))
    if ma.bank != mb.bank:
        d.append('bank %d / %d' % (ma.bank, mb.bank))
    return d, xa, xb, ma


def snaps(ref, new, files, n):
    tot = {}
    for fn in files:
        bad = cnt = 0
        cyc = [0, 0, 0, 0]
        for i, snap in enumerate(sim.snapshots(fn)):
            if i >= n:
                break
            d1, a1, b1, ma = cmp_run(ref, new, snap, 0xC2D7, 0xC2DA, cmp_a=False, cmp_p=False)
            d2, a2, b2, _ = cmp_run(ref, new, snap, 0xC2D7, 0xC2E0)
            cnt += 1
            cyc[0] += a1; cyc[1] += b1; cyc[2] += a2; cyc[3] += b2
            d = d1 + d2
            if d:
                bad += 1
                if bad <= 3:
                    print('  %s #%d (state %02X/%02X): %s' % (fn, i, snap[1][0x18], snap[1][0x2C], '; '.join(d[:8])))
        print('%s: %d frames, %d differ; builder %.0f -> %.0f, builder + logic %.0f -> %.0f cycles/frame'
              % (fn, cnt, bad, cyc[0] / cnt, cyc[1] / cnt, cyc[2] / cnt, cyc[3] / cnt))


def fuzz(ref, new, n):
    rnd = random.Random(1)
    bad = 0
    cyc = {}

    def note(name, d, xa, xb):
        nonlocal bad
        c = cyc.setdefault(name, [0, 0, 0]); c[0] += xa; c[1] += xb; c[2] += 1
        if d:
            bad += 1
            if bad <= 10:
                print('  %s: %s' % (name, '; '.join(d[:6])))

    for i in range(n):
        ram = bytearray(rnd.randrange(256) for _ in range(0x800))
        p = rnd.randrange(256) & 0xC7         # no D: the 2A03 has no decimal mode
        rin = (rnd.randrange(256), rnd.randrange(0x10), rnd.randrange(256), p)
        # terrain lookup: X = slot 0-$0F; $0700,X = 0 half the time
        if rnd.random() < 0.5:
            ram[0x700 + rin[1]] = 0
        for entry in (0xE366, 0xE2DB, 0xE2E8):
            # JSR from a stub: run from the entry with a return address pushed
            snap = (1, bytes(ram))
            d, xa, xb = stub(ref, new, snap, entry, rin)
            note('%04X' % entry, d, xa, xb)
        d, xa, xb = stub(ref, new, (1, bytes(ram)), 0xF411, rin)
        note('F411', d, xa, xb)
        # sprite builder: random slots, some empty / hidden, any flips and positions
        r2 = bytearray(ram)
        for s in range(0x20):
            u = rnd.random()
            r2[0x500 + s] = 0 if u < 0.4 else rnd.randrange(1, 256)
            r2[0x520 + s] = rnd.randrange(256) if rnd.random() < 0.3 else rnd.randrange(0x80)
        r2[0x23] &= 0xFC
        r2[0x18] = rnd.choice([5, 5, 5, 1, 2, 7])
        r2[0x2C] = rnd.choice([3, 3, 0, 1])
        d, xa, xb, _ = cmp_run(ref, new, (1, bytes(r2)), 0xC2D7, 0xC2DA, cmp_a=False, cmp_p=False)
        note('builder', d, xa, xb)
    for k, (a, b, c) in cyc.items():
        print('%-8s %d runs: %.1f -> %.1f cycles' % (k, c, a / c, b / c))
    print('fuzz: %d differences' % bad)


def stub(ref, new, snap, entry, rin):
    """Call entry as a subroutine: push a return address to $FFFF... use a RAM stub."""
    bank, ram = snap
    ram = bytearray(ram)
    ram[0x7F0:0x7F3] = bytes([0x20, entry & 0xFF, entry >> 8])   # JSR entry at $07F0
    d, xa, xb, _ = cmp_run(ref, new, (bank, bytes(ram)), 0x07F0, 0x07F3, regs_in=rin)
    return d, xa, xb


def main():
    a = sys.argv[1:]
    ref, new = open(a[0], 'rb').read(), open(a[1], 'rb').read()
    n = 10 ** 9
    if '-n' in a:
        i = a.index('-n'); n = int(a[i + 1]); del a[i:i + 2]
    if a[2] == 'fuzz':
        fuzz(ref, new, int(a[3]) if len(a) > 3 else 2000)
    else:
        snaps(ref, new, a[3:], n)


if __name__ == '__main__':
    main()
