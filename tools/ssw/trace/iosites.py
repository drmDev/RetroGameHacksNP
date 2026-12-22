"""I/O register accesses reachable from code entry points, over the static code map.

usage: python iosites.py <rom> <codemap.tsv> <entry hex>... [--stop pc,pc,...] [--tree]

Walks codemap.tsv's instructions from each entry (fall-through, branches, jumps, JSR/JSL calls,
JMP/JSR (abs,X) tables read from the ROM while their entries land on mapped code) and prints every
instruction that touches $2100-$21FF or $4200-$43FF (the registers the SA-1 can't reach), with the
call chain that first reached it. --stop names routines not to enter (already handled: remote or
native). Instructions outside the map (never executed, not found statically) are loose ends:
the count of calls into unmapped code is printed, since those could hide more I/O.
"""
import re
import sys
from collections import deque

ENDS = {'RTS', 'RTL', 'RTI', 'JMP', 'JML', 'BRA', 'BRL', 'STP'}
BR = {'BCC', 'BCS', 'BEQ', 'BNE', 'BMI', 'BPL', 'BVC', 'BVS', 'BRA', 'BRL'}


def lorom(a):
    return ((a >> 16) & 0x7F) * 0x8000 + (a & 0x7FFF)


def load(path):
    code = {}
    for ln in open(path):
        f = ln.rstrip('\n').split('\t')
        if f[0] == 'pc':
            continue
        code[int(f[0], 16)] = (len(f[2].split()), f[3], f[6])
    return code


def io_operand(text, dbs):
    m = re.search(r'\$([0-9A-F]{4,6})\b', text)
    if not m or '#' in text:
        return None
    v = int(m.group(1), 16)
    if len(m.group(1)) == 6:
        bank, a = v >> 16, v & 0xFFFF
        if not (bank < 0x40 or 0x80 <= bank < 0xC0):
            return None
    else:
        a = v
    return a if 0x2100 <= a < 0x2200 or 0x4200 <= a < 0x4400 else None


def succ(pc, n, text, code, rom):
    """(fallthrough/branch targets, call targets)"""
    op = text.split()[0]
    bank = pc & 0xFF0000
    nxt = (pc & 0xFF0000) | ((pc + n) & 0xFFFF)
    flow, calls = [], []
    m = re.search(r'\$([0-9A-F]{4,6})', text)
    tgt = None
    if m:
        v = int(m.group(1), 16)
        tgt = v if len(m.group(1)) == 6 else bank | v
    if op in BR:
        flow.append(tgt)
    elif op in ('JMP', 'JML') and '(' not in text and '[' not in text:
        flow.append(tgt)
    elif op in ('JSR', 'JSL') and '(' not in text:
        calls.append(tgt)
    elif op in ('JMP', 'JSR') and ',X)' in text:
        t = tgt & 0xFFFF
        for k in range(64):
            a = bank | t + 2 * k
            e = bank | int.from_bytes(rom[lorom(a):lorom(a) + 2], 'little')
            if e not in code:
                break
            (calls if op == 'JSR' else flow).append(e)
    if op not in ENDS:
        flow.append(nxt)
    return flow, calls


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    stop = set()
    for i, a in enumerate(sys.argv):
        if a == '--stop':
            stop = {int(x, 16) for x in sys.argv[i + 1].split(',')}
            args.remove(sys.argv[i + 1])
    rom = open(args[0], 'rb').read()
    code = load(args[1])
    for e in args[2:]:
        e = int(e, 16)
        seen = {e: ('entry',)}
        q = deque([e])
        hits, loose = [], set()
        while q:
            pc = q.popleft()
            if pc not in code:
                loose.add(pc)
                continue
            n, text, dbs = code[pc]
            a = io_operand(text, dbs)
            if a is not None:
                hits.append((pc, text, seen[pc]))
            flow, calls = succ(pc, n, text, code, rom)
            for t in flow:
                if t not in seen and t not in stop:
                    seen[t] = seen[pc]
                    q.append(t)
            for t in calls:
                if t in stop or t in seen:
                    continue
                seen[t] = seen[pc] + (f'{t:06X}',)
                q.append(t)
        print(f'== {e:06X}: {len(seen)} reached, {len(hits)} I/O sites, loose ends: '
              + ' '.join(f'{x:06X}' for x in sorted(loose)))
        for pc, text, chain in sorted(hits):
            print(f'  {pc:06X}  {text:22s} via {" > ".join(chain[1:]) or "-"}')


if __name__ == '__main__':
    main()
