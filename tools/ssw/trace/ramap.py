"""Merge trace.lua outputs and report what the SA-1 port has to rewrite.

usage: python ramap.py <rom> <trace_*.tsv...> [--sites sites.tsv]

Every executed instruction is decoded from the ROM (opcode at its PC) and, with the WRAM it was
seen to touch, sorted into how its WRAM address is formed:
  dp        direct page (D + operand)          -> fixed by moving D to I-RAM ($3000)
  abs       absolute, DB a system bank         -> operand rewrite ($0000-$1FFF moves)
  absDB     absolute with DB = $7E/$7F         -> the code that sets DB must change
  long      long operand $7E/$7F/$00-$3F       -> operand bank/address rewrite
  ind       through a pointer ((dp),Y, [dp]..)  -> the pointer's value must change where it is made
  stack     PHA/JSR/RTS/sr,S...                -> stack (stays per-CPU)
  move      MVN/MVP                            -> bank operands
Prints counts per class and region, the D and DB values seen, the WRAM address ranges in use,
the DMA register values, and the I/O (PPU/CPU register) users. --sites writes one line per
instruction site: pc, class, regions, opcode, M/X widths, DB values, range.
"""
import sys
import os
from collections import defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'common'))
from d65 import T  # noqa: E402

STACK_OPS = {'PHA', 'PHX', 'PHY', 'PHP', 'PHB', 'PHD', 'PHK', 'PEA', 'PEI', 'PER', 'PLA', 'PLX', 'PLY',
             'PLP', 'PLB', 'PLD', 'JSR', 'JSL', 'RTS', 'RTL', 'RTI', 'BRK', 'COP'}


def off(a):
    return ((a >> 16) & 0x7F) * 0x8000 + (a & 0x7FFF)


def classify(name, mode, ctxs):
    if name in ('MVN', 'MVP'):
        return 'move'
    if mode in ('sr', 'sry') or name in STACK_OPS:
        return 'stack'
    if mode in ('idp', 'idx', 'idy', 'idl', 'idly', 'ind', 'iax', 'ial'):
        return 'ind'
    if mode in ('dp', 'dpx', 'dpy'):
        return 'dp'
    if mode in ('abl', 'ablx'):
        return 'long'
    if mode in ('abs', 'absx', 'absy'):
        dbs = {(k >> 8) & 0xFF for k in ctxs}
        return 'absDB' if dbs & {0x7E, 0x7F} else 'abs'
    return 'other'


def main():
    rom = open(sys.argv[1], 'rb').read()
    files = [a for a in sys.argv[2:] if a.endswith('.tsv') and not a.startswith('--')]
    sites_out = sys.argv[sys.argv.index('--sites') + 1] if '--sites' in sys.argv else None
    files = [f for f in files if f != sites_out]
    ctx = defaultdict(lambda: defaultdict(int))
    acc = defaultdict(dict)
    vals = defaultdict(lambda: defaultdict(set))
    for fn in files:
        for line in open(fn):
            p = line.rstrip('\n').split('\t')
            pc = int(p[1], 16)
            if p[0] == 'X':
                ctx[pc][int(p[2], 16)] += int(p[3])
            elif p[0] == 'A':
                lo, hi, n = int(p[3], 16), int(p[4], 16), int(p[5])
                e = acc[pc].get(p[2])
                acc[pc][p[2]] = [min(e[0], lo), max(e[1], hi), e[2] + n] if e else [lo, hi, n]
            elif p[0] == 'V':
                vals[pc][int(p[2], 16)].update(p[3].split(','))

    def fold(pc):
        return pc | 0x800000 if pc < 0x400000 and (pc & 0xFFFF) >= 0x8000 else pc

    code = defaultdict(lambda: defaultdict(int))
    for pc, t in ctx.items():
        for k, n in t.items():
            code[fold(pc)][k] += n
    acc2 = defaultdict(dict)
    for pc, t in acc.items():
        for r, e in t.items():
            f = acc2[fold(pc)].get(r)
            acc2[fold(pc)][r] = [min(f[0], e[0]), max(f[1], e[1]), f[2] + e[2]] if f else list(e)

    banks = defaultdict(int)
    for pc in code:
        banks[pc >> 16] += 1
    print(f'{len(code)} instruction addresses executed in {len(files)} traces; by bank: ' +
          ' '.join(f'{b:02X}:{n}' for b, n in sorted(banks.items())))
    dvals, dbvals, ev = defaultdict(int), defaultdict(int), defaultdict(int)
    for pc, t in code.items():
        for k, n in t.items():
            dvals[(k >> 16) & 0xFFFF] += n
            dbvals[(k >> 8) & 0xFF] += n
            ev[k >> 32] += n
    print('D values (instructions executed): ' + ' '.join(f'${d:04X}:{n}' for d, n in sorted(dvals.items())))
    print('DB values: ' + ' '.join(f'${d:02X}:{n}' for d, n in sorted(dbvals.items())))
    print('emulation mode: ' + ' '.join(f'E={e}:{n}' for e, n in sorted(ev.items())))

    cls = defaultdict(lambda: defaultdict(int))
    sites = []
    used = {'WL': bytearray(0x2000), 'W7E': bytearray(0x10000), 'W7F': bytearray(0x10000)}
    io_users = defaultdict(set)
    for pc in sorted(acc2):
        t = acc2[pc]
        op = rom[off(pc)]
        name, mode = T[op]
        c = classify(name, mode, code.get(pc, {}))
        regs = sorted({r[:-1] for r in t})
        wr = [r for r in regs if r in ('WL', 'W7E', 'W7F')]
        for r in regs:
            if r in ('PPU', 'IO'):
                io_users[r].add(pc)
        if not wr:
            continue
        for r in wr:
            cls[c][r] += 1
            for rw in 'RW':
                e = t.get(r + rw)
                if e and c != 'stack':
                    lo, hi = e[0], e[1]
                    if r == 'W7F':
                        lo, hi = lo & 0xFFFF, hi & 0xFFFF
                    for a in range(lo, hi + 1):
                        if a < len(used[r]):
                            used[r][a] = 1
        mx = sorted({('m8' if k & 0x20 else 'm16') + ('x8' if k & 0x10 else 'x16') for k in code.get(pc, {})})
        dbs = sorted({(k >> 8) & 0xFF for k in code.get(pc, {})})
        rng = ' '.join(f'{r}{rw}:{t[r + rw][0]:05X}-{t[r + rw][1]:05X}' for r in wr for rw in 'RW' if r + rw in t)
        sites.append((pc, c, ','.join(wr), f'{op:02X} {name} {mode}', ','.join(mx), ','.join(f'{d:02X}' for d in dbs), rng))

    print('\nWRAM-touching instruction sites by class and region (WL = $0000-$1FFF):')
    for c in ('dp', 'abs', 'absDB', 'long', 'ind', 'stack', 'move', 'other'):
        if c in cls:
            print(f'  {c:6} ' + '  '.join(f'{r}:{n}' for r, n in sorted(cls[c].items())))
    print(f'  total {len(sites)} sites')

    def spans(bits, base, gap=16):
        out = []
        for a, b in enumerate(bits):
            if b:
                if out and a - out[-1][1] <= gap:
                    out[-1][1] = a
                else:
                    out.append([a, a])
        return ' '.join(f'{base + lo:06X}-{base + hi:06X}' for lo, hi in out)
    print('\nWRAM in use (non-stack accesses, ranges merged over gaps of 16 bytes; indexed accesses')
    print('count from their lowest to highest address):')
    print('  $0000-$1FFF: ' + spans(used['WL'], 0))
    print('  $7E:       ' + spans(used['W7E'], 0x7E0000))
    print('  $7F:       ' + spans(used['W7F'], 0x7F0000))
    print('  bytes: low %d, $7E %d, $7F %d' % (sum(used['WL']), sum(used['W7E']), sum(used['W7F'])))

    print('\nDMA register writes (PC reg: values):')
    for pc in sorted(vals):
        for a in sorted(vals[pc]):
            if (a & 0xF) in (2, 3, 4):
                print(f'  {pc:06X} {a:04X}: {",".join(sorted(vals[pc][a]))}')
    print(f'\nI/O users: {len(io_users["PPU"])} instructions touch PPU registers, {len(io_users["IO"])} CPU I/O ($42xx/$43xx)')

    if sites_out:
        with open(sites_out, 'w') as o:
            o.write('pc\tclass\tregions\topcode\twidths\tDB\tranges\n')
            for s in sites:
                o.write('%06X\t' % s[0] + '\t'.join(s[1:]) + '\n')


if __name__ == '__main__':
    main()
