"""python tools/tmnt2/report.py <workdir with prof.txt, pcs.txt> [n] [heavy]: cycles per routine (a routine = from one JSR target to the next)."""
import os, re, sys, collections
here = os.path.dirname(os.path.abspath(__file__)); dis = os.path.join(here, '..', '..', 'games', 'nes', 'tmnt-2-nes', 'prof', 'dis')
d = sys.argv[1]; n = int(sys.argv[2]) if len(sys.argv) > 2 else 25; col = 1 if 'heavy' in sys.argv else 0
tg = collections.defaultdict(set)
for f in os.listdir(dis):
    pair = 0 if f.startswith('fixed') else int(f[4:6], 16)
    for l in open(os.path.join(dis, f)):
        m = re.search(r'^([0-9A-F]{4}).*JSR \$([0-9A-F]{4})', l)
        if m:
            a = int(m[2], 16)
            if a >= 0xC000: tg[0].add(a)
            elif pair: tg[pair].add(a)
print(open(d + '/prof.txt').read().strip())
L = open(d + '/pcs.txt').read().split('\n'); nf = [int(x) for x in L[0].split()[1:]][col]
R = collections.Counter(); T = 0
import bisect
S = {k: sorted(v) for k, v in tg.items()}
for l in L[1:]:
    if not l: continue
    p, a, c, h = l.split(); p = int(p, 16) if int(a, 16) < 0xC000 else 0; a = int(a, 16); v = int((c, h)[col])
    if a >= 0xC000: s = S[0]
    else: s = S.get(p, [])
    i = bisect.bisect_right(s, a) - 1
    R[(p, s[i] if i >= 0 else (a & 0xFF00))] += v; T += v
print('cycles per frame %d (%s frames)' % (T // nf, 'heaviest 15%% of' if col else 'all'))
for (p, a), v in R.most_common(n): print('%s$%04X %6d  %4.1f%%' % ('%02X:' % p if p else '   ', a, v // nf, 100 * v / T))
