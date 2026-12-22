"""Compare two equiv.lua dumps: python equiv.py a.bin b.bin [--ignore 1F00-1FFF,...]

Each record is the game frame number and the RAM image at the start of that frame. Prints, for
the first records that differ, the differing address ranges (WRAM addresses $00000-$1FFFF),
and a one-line verdict. Bytes that legitimately differ between builds (the stack below the main
loop, frame counters that count vblanks) can be left out with --ignore (hex ranges).
--banks: a byte that is $7E/$7F in a and $40/$41 in b counts as equal (relocated WRAM banks).
--first N: list the differing ranges of the first N differing frames (default 5).
"""
import sys

import numpy as np

SIZE = 0x20000


def load(fn):
    d = open(fn, 'rb').read()
    rec = 4 + SIZE
    return {int.from_bytes(d[i:i + 4], 'little'): d[i + 4:i + rec] for i in range(0, len(d) - rec + 1, rec)}


def ranges(addrs):
    out = []
    for a in addrs:
        if out and a == out[-1][1] + 1:
            out[-1][1] = a
        else:
            out.append([a, a])
    return out


def main():
    a, b = load(sys.argv[1]), load(sys.argv[2])
    ignore = set()
    if '--ignore' in sys.argv:
        for r in sys.argv[sys.argv.index('--ignore') + 1].split(','):
            lo, hi = (int(x, 16) for x in r.split('-'))
            ignore.update(range(lo, hi + 1))
    common = sorted(set(a) & set(b))
    print(f'{len(a)} / {len(b)} records, {len(common)} frames in common')
    keep = np.ones(SIZE, bool)
    keep[list(ignore)] = False
    first = int(sys.argv[sys.argv.index('--first') + 1]) if '--first' in sys.argv else 5
    bad = 0
    for f in common:
        x = np.frombuffer(a[f], np.uint8)
        y = np.frombuffer(b[f], np.uint8)
        d = (x != y) & keep
        if '--banks' in sys.argv:
            d &= ~(((x == 0x7E) & (y == 0x40)) | ((x == 0x7F) & (y == 0x41)))
        diff = np.nonzero(d)[0].tolist()
        if diff:
            bad += 1
            if bad <= first:
                rs = ranges(diff)
                print(f'frame {f}: {len(diff)} bytes differ in {len(rs)} ranges: ' +
                      ' '.join(f'{lo:05X}' + (f'-{hi:05X}' if hi > lo else '') for lo, hi in rs[:24]))
    print('IDENTICAL' if bad == 0 and common else f'{bad} of {len(common)} frames differ')


if __name__ == '__main__':
    main()
