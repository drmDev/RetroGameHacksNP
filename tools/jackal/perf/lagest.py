"""Estimate lag frames of two ROMs on the same snapshots: cycles from $C2D7 to $C2E0 (the
frame's game logic after sound/pads) against thresholds near the frame budget.
usage: python lagest.py <ref.nes> <new.nes> <snap.bin>..."""
import sys
import sim
ref, new = open(sys.argv[1], 'rb').read(), open(sys.argv[2], 'rb').read()
TH = (24000, 25000, 26000, 27000)
for fn in sys.argv[3:]:
    a = []; b = []
    for snap in sim.snapshots(fn):
        a.append(sim.run(ref, snap, 0xC2D7, 0xC2E0)[2]); b.append(sim.run(new, snap, 0xC2D7, 0xC2E0)[2])
    n = len(a)
    print(fn.rsplit('/', 1)[-1], 'avg %d -> %d' % (sum(a) / n, sum(b) / n),
          ' '.join('>%dk: %.1f%% -> %.1f%%' % (t // 1000, 100 * sum(x > t for x in a) / n, 100 * sum(x > t for x in b) / n) for t in TH))
