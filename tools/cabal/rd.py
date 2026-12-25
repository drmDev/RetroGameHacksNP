"""Recursive-descent listing of Cabal (USA): python tools/cabal/rd.py <outdir>
Writes bank0.txt..bank3.txt. Follows the bank call (LDX #fn / LDY #bank / BRK or JMP-JSR $FFA2;
fn indexes the pointer table at $8000 of banks 1-3, $CF2B of bank 0) and extra seeds below."""
import os
import sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
sys.path.insert(0, os.path.join(ROOT, 'tools', 'common'))
from d6502 import OPS, SIZE, FMT
rom = open(os.path.join(ROOT, 'games', 'nes', 'cabal', 'Cabal (USA).nes'), 'rb').read()[16:]
B = [rom[i * 0x8000:(i + 1) * 0x8000] for i in range(4)]
w = lambda b, a: B[b][a - 0x8000] | B[b][a - 0x7FFF] << 8
seeds = {0: {0x8000, 0xA45C, 0xB165}, 1: set(), 2: set(), 3: set()}
seeds[2] |= {w(2, 0x905A + i * 2) for i in range(64)}
calls = {}
ins = [dict() for _ in range(4)]
todo = [(b, a) for b in seeds for a in seeds[b]]
while todo:
    b, pc = todo.pop()
    x = y = None
    while 0x8000 <= pc < 0xFFFA and pc not in ins[b]:
        op = B[b][pc - 0x8000]
        if op not in OPS:
            break
        mn, mode = OPS[op]
        n = SIZE[mode]
        v = B[b][pc - 0x7FFF] if n == 2 else w(b, pc + 1) if n == 3 else 0
        note = ''
        tgt = (pc + 2 + (v ^ 0x80) - 0x80) & 0xFFFF if mode == 'rel' else v
        if (mn, mode) == ('LDX', 'imm'): x = v
        if (mn, mode) == ('LDY', 'imm'): y = v
        if mn == 'BRK' or (mn in ('JSR', 'JMP') and v == 0xFFA2):
            if x is not None and y is not None and y < 4:
                t = w(y, 0x8000 + 2 * x) if y else w(0, 0xCF2B + 2 * x)
                note = f'  ; CALL bank{y} fn{x} = ${t:04X}'
                calls.setdefault((y, x, t), []).append((b, pc))
                if t >= 0x8000: todo.append((y, t))
        elif mode == 'rel' or (mn in ('JMP', 'JSR') and mode == 'abs'):
            if v >= 0x8000 or mode == 'rel': todo.append((b, tgt))
        txt = FMT[mode].format(tgt) if n > 1 and mode != 'rel' else (f'${tgt:04X}' if mode == 'rel' else FMT[mode])
        ins[b][pc] = f'{pc:04X}  {B[b][pc-0x8000:pc-0x8000+n].hex(" ").upper():9} {mn} {txt}{note}'
        pc += n
        if mn in ('RTS', 'RTI') or mn == 'JMP':
            break
os.makedirs(sys.argv[1], exist_ok=True)
for b in range(4):
    with open(f'{sys.argv[1]}/bank{b}.txt', 'w') as f:
        last = None
        for a in sorted(ins[b]):
            if last is not None and a != last: f.write('\n')
            f.write(ins[b][a] + '\n')
            last = a + len(ins[b][a][6:15].split())
    print(b, len(ins[b]))
for k in sorted(calls): print('bank%d fn%d $%04X' % k, ' '.join('%d:%04X' % c for c in calls[k]))
