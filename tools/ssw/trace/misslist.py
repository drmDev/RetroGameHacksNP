"""List miss.lua results with the instruction that made each access.
usage: python misslist.py codemap.tsv miss_*.txt
miss.lua logs the CPU's PC at the access, which bsnes has already moved past the instruction
(or into the next one's operand), so the access belongs to the last mapped instruction that
starts before that PC (same bank)."""
import bisect
import sys
from collections import defaultdict

rows = {}
for l in open(sys.argv[1]).readlines()[1:]:
    p = l.rstrip('\n').split('\t')
    rows[int(p[0], 16)] = p
keys = sorted(rows)
seen = defaultdict(lambda: defaultdict(lambda: [1 << 30, -1, 0]))
for fn in sys.argv[2:]:
    for l in open(fn):
        if l.startswith('#'):
            continue
        k, pc, b, rng, n = l.split()
        lo, hi = (int(x, 16) for x in rng.split('-'))
        pc = int(pc, 16)
        if pc < 0x400000:
            pc |= 0x800000      # bank $00 mirror of $80
        i = bisect.bisect_left(keys, pc) - 1
        ins = keys[i] if i >= 0 and keys[i] >> 16 == pc >> 16 else pc
        e = seen[ins][k + b]
        e[0] = min(e[0], lo); e[1] = max(e[1], hi); e[2] += int(n)
for ins, v in sorted(seen.items()):
    r = rows.get(ins, ['', '', '', '?'])
    print(f'{ins:06X} {r[3]:18} ' + '  '.join(f'{k} {e[0]:06X}-{e[1]:06X} x{e[2]}' for k, e in v.items()))
