"""Recursive-descent listing of Silk Worm (USA): python tools/silkworm/rd.py <outdir>  (bank0.txt..bank7.txt; bank 7 = fixed $C000)
Jump tables are found as LDA tbl,X / STA zp / LDA tbl+1,X / STA zp / JMP (zp); extra seeds as bank:addr arguments."""
import os, sys, re
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
sys.path.insert(0, os.path.join(ROOT, 'tools', 'common'))
from d6502 import OPS, SIZE, FMT
rom = open(os.path.join(ROOT, 'games', 'nes', 'silkworm', 'Silk Worm (USA).nes'), 'rb').read()[16:]
def rb(b, a): return rom[(7 if a >= 0xC000 else b) * 0x4000 + (a & 0x3FFF)]
def rw(b, a): return rb(b, a) | rb(b, a + 1) << 8
ins = [dict() for _ in range(8)]
todo = [(7, rw(7, v)) for v in (0xFFFA, 0xFFFC, 0xFFFE)]
todo += [(7, rw(7, 0xC7D1 + 2 * i) + 1 - 1) for i in range(8)]
for s in sys.argv[2:]:
    b, a = s.split(':'); todo.append((int(b), int(a, 16)))
while todo:
    b, pc = todo.pop()
    while 0x8000 <= pc < 0xFFFA:
        bb = 7 if pc >= 0xC000 else b
        if pc < 0xC000 and b == 7: break
        if pc in ins[bb]: break
        op = rb(bb, pc)
        if op not in OPS: break
        mn, mode = OPS[op]; n = SIZE[mode]
        v = rb(bb, pc + 1) if n == 2 else rw(bb, pc + 1) if n == 3 else 0
        tgt = (pc + 2 + (v ^ 0x80) - 0x80) & 0xFFFF if mode == 'rel' else v
        if mode == 'rel' or (mn in ('JMP', 'JSR') and mode == 'abs'): todo.append((b, tgt))
        txt = '' if n == 1 else ('$%04X' % tgt if mode == 'rel' else FMT[mode].format(tgt))
        raw = bytes(rb(bb, pc + i) for i in range(n)).hex(' ').upper()
        ins[bb][pc] = f'{pc:04X}  {raw:9} {mn} {txt}'
        pc += n
        if mn in ('RTS', 'RTI', 'JMP', 'BRK'): break
os.makedirs(sys.argv[1], exist_ok=True)
for b in range(8):
    with open(f'{sys.argv[1]}/bank{b}.txt', 'w') as f:
        last = None
        for a in sorted(ins[b]):
            if last is not None and a != last: f.write('\n')
            f.write(ins[b][a] + '\n'); last = a + len(ins[b][a][6:15].split())
    print(b, len(ins[b]))
