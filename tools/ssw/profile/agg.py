"""Summarise prof.lua output: python agg.py <tag> [tag...]  (run in the work dir).

Per tag (gframes_<tag>.csv, gameplay only; frames_<tag>.csv for the NMI share):
  game frames, vblanks, lag %, average/95th/max logic cost of one game frame in vblanks,
  NMI share of a vblank, and the lag left if the game logic ran K times faster
  (K = 2, 3: rough SA-1 range; the NMI stays on the S-CPU at its current cost).
Then the routines over all tags (calls_<tag>.log), per game frame: inclusive and exclusive
master clocks and % of a frame (357366 clocks), and 256-byte code blocks (pcs_<tag>.log).
"""
import sys, math

FRAME = 357366


def nmi_share(tag):
    """Average NMI+IRQ clocks per gameplay vblank, from frames_<tag>.csv."""
    v = n = 0
    for l in open(f'frames_{tag}.csv').read().split('\n')[1:]:
        if l:
            p = l.split(',')
            if p[2] == '0':
                v += int(p[5]) + int(p[6]); n += 1  # n,lag,blank,gf,logic,nmi,irq,idle,pc
    return v / n if n else 0


def game_frames(tag):
    """(logic clocks, vblanks spanned) per gameplay frame; long frames (> 8 vblanks) are
    mid-stage loads (decompression with the screen on), reported apart."""
    out = []
    for l in open(f'gframes_{tag}.csv').read().split('\n')[1:]:
        if l:
            logic, vb, counted = map(int, l.split(','))
            if counted:
                out.append((logic, vb))
    return out


def remaining_lag(gf, nmi, k):
    vb = lag = 0
    for cost, n in gf:
        need = max(1, math.ceil((cost / k) / (FRAME - nmi)))
        vb += need; lag += need - 1
    return 100 * lag / vb if vb else 0


tags = sys.argv[1:]
print(f'{"tag":8} {"gframes":>7} {"vblanks":>7} {"lag%":>6} {"avg":>5} {"p95":>5} {"max":>5} {"nmi%":>5} {"lag@x2":>6} {"lag@x3":>6} {"loads":>5}')
allgf, alln = [], []
for t in tags:
    gfa = game_frames(t)
    gf = [g for g in gfa if g[1] <= 8]
    loads = len(gfa) - len(gf)
    if not gf:
        print(f'{t:8} no gameplay frames'); continue
    nmi = nmi_share(t)
    allgf += gf; alln += [nmi] * len(gf)
    vb = sum(n for _, n in gf)
    cost = sorted(c / FRAME for c, _ in gf)
    print(f'{t:8} {len(gf):7} {vb:7} {100 * (vb - len(gf)) / vb:5.1f}% '
          f'{sum(cost) / len(cost):5.2f} {cost[int(0.95 * (len(cost) - 1))]:5.2f} {cost[-1]:5.2f} '
          f'{100 * nmi / FRAME:4.1f}% {remaining_lag(gf, nmi, 2):5.1f}% {remaining_lag(gf, nmi, 3):5.1f}% {loads:5}')
print('(lag% = vblanks without a new game frame; avg/p95/max = game logic per frame in vblanks of')
print(' 357366 master clocks, NMI and idle spins left out; loads = frames over 8 vblanks, left out)')
if len(tags) > 1 and allgf:
    vb = sum(n for _, n in allgf); nmi = sum(alln) / len(alln)
    print(f'all: {len(allgf)} game frames over {vb} vblanks, lag {100 * (vb - len(allgf)) / vb:.1f}%, '
          f'at x2 {remaining_lag(allgf, nmi, 2):.1f}%, at x3 {remaining_lag(allgf, nmi, 3):.1f}%')

incl, excl, calls, blocks, nf = {}, {}, {}, {}, 0
for t in tags:
    for l in open(f'calls_{t}.log'):
        p = l.split()
        if p[0] == 'frames':
            nf += int(p[1]); continue
        incl[p[0]] = incl.get(p[0], 0) + int(p[1])
        excl[p[0]] = excl.get(p[0], 0) + int(p[2])
        calls[p[0]] = calls.get(p[0], 0) + int(p[3])
    for l in open(f'pcs_{t}.log'):
        p = l.split()
        if p[0] == 'frames':
            continue
        b = int(p[0], 16) & 0xFFFF00
        blocks[b] = blocks.get(b, 0) + int(p[1])
nf = max(nf, 1)


def show(title, d, extra):
    print(f'\n{title} (per gameplay vblank, {nf} vblanks)')
    for k, v in sorted(d.items(), key=lambda kv: -kv[1])[:25]:
        print(f'  {k:8} {v / nf:9.0f} {100 * v / nf / FRAME:5.1f}%  {extra(k)}')


show('routines by inclusive clocks', incl, lambda k: f'excl {excl.get(k, 0) / nf:8.0f}  calls/vb {calls.get(k, 0) / nf:6.1f}')
show('routines by exclusive clocks', excl, lambda k: f'incl {incl.get(k, 0) / nf:8.0f}  calls/vb {calls.get(k, 0) / nf:6.1f}')
print(f'\n256-byte code blocks by clocks (per gameplay vblank)')
for k, v in sorted(blocks.items(), key=lambda kv: -kv[1])[:20]:
    print(f'  {k:06X} {v / nf:9.0f} {100 * v / nf / FRAME:5.1f}%')
