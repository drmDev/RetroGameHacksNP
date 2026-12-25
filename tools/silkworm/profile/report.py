"""python tools/silkworm/profile/report.py <workdir>... : cycles per game frame by routine (all frames / busiest 20%), averaged
over the pcs.txt of the work dirs. Routine = from one JSR/JMP target to the next (tools/silkworm/rd.py style labels)."""
import os, re, sys, bisect, collections
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')
rom = open(os.path.join(ROOT, 'games', 'nes', 'silkworm', 'Silk Worm (USA).nes'), 'rb').read()[16:]
lab = collections.defaultdict(set)
A, H = collections.Counter(), collections.Counter()
pcs = collections.Counter()
for w in sys.argv[1:]:
    L = open(w + '/pcs.txt').read().split('\n'); _, n, nh = L[0].split()
    for l in L[1:]:
        if l:
            k, b, p, a, h = l.split(); k = (k, int(b), int(p, 16))
            A[k] += int(a) / int(n) / len(sys.argv[1:]); H[k] += int(h) / int(nh) / len(sys.argv[1:])
for (_, b, p) in A:   # JSR targets among executed code
    o = b * 0x4000 + (p & 0x3FFF)
    if rom[o] == 0x20:
        t = rom[o + 1] | rom[o + 2] << 8; lab[7 if t >= 0xC000 else b].add(t)
RA, RH = collections.Counter(), collections.Counter()
S = {b: sorted(v) for b, v in lab.items()}
for (k, b, p), v in A.items():
    s = S.get(b, []); i = bisect.bisect_right(s, p) - 1
    r = (k, b, s[i] if i >= 0 else 0); RA[r] += v; RH[r] += H[(k, b, p)]
print('total', round(sum(RA.values())), round(sum(RH.values())))
for r, v in RH.most_common(40):
    print(f'{r[0]} bank {r[1]} ${r[2]:04X}: {RA[r]:6.0f} {v:6.0f}')
