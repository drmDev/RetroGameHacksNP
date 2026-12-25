"""Maximum Carnage code listing from trace.lua outputs.
usage: python list.py <rom> <out.lst> <trace_*.tsv...>   (static flow from every traced instruction, tools/common/sdis65.py)
Columns: pc, m/x, source (T traced, S static, A after a call, G jump table guess), max count, text."""
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'common'))
from sdis65 import build  # noqa: E402

rom = open(sys.argv[1], 'rb').read()
seeds, cnt = set(), {}
for f in sys.argv[3:]:
    for ln in open(f):
        a, m, x, b, n = ln.split()
        a = int(a, 16) | 0x800000
        if (a & 0xFFFF) < 0x8000 or (a >> 16) >= 0xFE:
            continue
        seeds.add((a, int(m), int(x), int(b, 16)))
        cnt[a] = max(cnt.get(a, 0), int(n))
cm = build(rom, sorted(seeds))
callers = {t | 0x800000: s for t, s in cm.calls.items()}
with open(sys.argv[2], 'w') as o:
    for (off, m, x), i in sorted(cm.insns.items()):
        pc = i.pc | 0x800000
        if pc in callers:
            o.write('\n; %06X called from %s\n' % (pc, ' '.join('%06X' % (c | 0x800000) for c in sorted(callers[pc])[:14])))
        o.write('%06X %d%d %s %6s  %s\n' % (pc, m, x, i.src, cnt.get(pc, ''), i.text))
print(len(cm.insns), 'instructions', {k: len(v) for k, v in cm.loose.items()})
