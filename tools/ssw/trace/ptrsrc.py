"""Where do the game's pointers into WRAM come from?

usage: python ptrsrc.py <rom> codemap.tsv ptrs_*.tsv [--banks 7F] [--all]

Merges ptrs.lua logs; for every indirect site that reached WRAM (bank $7E/$7F, or a system bank
below $2000) it lists the pointer's direct-page bytes and, from the static code map, every
instruction that writes those bytes, with the value it writes when that is visible nearby:
  #imm         immediate loaded into the register just before
  tbl $xxxxxx  read from a ROM table (lists the distinct bank bytes found there when it's the
               pointer's bank byte)
  mem $xx      copied from another RAM location (followed one level)
  ?            not found in the same basic block
--banks limits the report to pointers whose target bank is in the list (e.g. 7F or 7E,7F).
"""
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'common'))
from d65 import T  # noqa: E402


def off(a):
    return ((a >> 16) & 0x7F) * 0x8000 + (a & 0x7FFF)


class Code:
    def __init__(self, fn):
        self.rows = []
        for line in open(fn).readlines()[1:]:
            p = line.rstrip('\n').split('\t')
            b = bytes.fromhex(p[2].replace(' ', ''))
            name, mode = T[b[0]]
            self.rows.append({'pc': int(p[0], 16), 'off': int(p[1], 16), 'b': b, 'name': name, 'mode': mode,
                              'val': int.from_bytes(b[1:], 'little'), 'm': int(p[4]), 'x': int(p[5]),
                              'db': p[6], 'text': p[3]})
        self.rows.sort(key=lambda r: r['off'])
        self.byoff = {r['off']: r for r in self.rows}
        self.targets = set()
        for r in self.rows:
            if r['mode'] == 'rel':
                s = r['val'] - 256 if r['val'] > 127 else r['val']
                self.targets.add(off((r['pc'] & 0xFF0000) | ((r['pc'] + 2 + s) & 0xFFFF)))
            elif r['mode'] == 'rell':
                s = r['val'] - 65536 if r['val'] > 32767 else r['val']
                self.targets.add(off((r['pc'] & 0xFF0000) | ((r['pc'] + 3 + s) & 0xFFFF)))
            elif r['name'] in ('JMP', 'JSR') and r['mode'] == 'abs':
                self.targets.add(off((r['pc'] & 0xFF0000) | r['val']))
            elif r['name'] in ('JML', 'JSL'):
                self.targets.add(off(r['val']))
        self.index = {r['off']: k for k, r in enumerate(self.rows)}

    def prev(self, r):
        """Instruction just before r in the same basic block, or None."""
        if r['off'] in self.targets:
            return None
        k = self.index[r['off']]
        if k == 0:
            return None
        p = self.rows[k - 1]
        if p['off'] + len(p['b']) != r['off']:
            return None
        if p['name'] in ('JMP', 'JML', 'BRA', 'BRL', 'RTS', 'RTL', 'RTI', 'JSR', 'JSL') or p['mode'] == 'rel':
            return None
        return p

    def writers(self, addr):
        """Instructions that store to direct-page/low RAM byte addr (non-indexed)."""
        out = []
        for r in self.rows:
            if r['name'] not in ('STA', 'STX', 'STY', 'STZ') or r['mode'] not in ('dp', 'abs', 'abl'):
                continue
            a = r['val']
            if r['mode'] == 'abl':
                if (a >> 16) not in (0x00, 0x7E, 0x80):
                    continue
                a &= 0xFFFF
            if r['mode'] == 'abs' and a >= 0x2000:
                continue
            wide = (r['m'] == 0) if r['name'] in ('STA', 'STZ') else (r['x'] == 0)
            if a == addr or (wide and a + 1 == addr):
                out.append((r, addr - a))     # byte 0 or 1 of the store
        return out

    def source(self, r, rom, depth=0):
        """Where the stored value comes from, looking back in the block."""
        if r['name'] == 'STZ':
            return '#0'
        reg = {'STA': 'A', 'STX': 'X', 'STY': 'Y'}[r['name']]
        p = self.prev(r)
        while p is not None:
            n = p['name']
            loads = {'A': ('LDA',), 'X': ('LDX',), 'Y': ('LDY',)}[reg]
            if n in loads:
                if p['mode'] in ('immM', 'immX'):
                    w = 1 if (p['m'] if reg == 'A' else p['x']) else 2
                    return '#$%0*X' % (2 * w, p['val'])
                if p['mode'] in ('abs', 'absx', 'absy') and p['val'] >= 0x8000:
                    return 'tbl $%06X%s' % ((p['pc'] & 0xFF0000) | p['val'], p['mode'][3:])
                if p['mode'] in ('abl', 'ablx') and (p['val'] >> 16) not in (0x7E, 0x7F):
                    return 'tbl $%06X%s' % (p['val'], p['mode'][3:])
                return 'mem %s' % p['text'].split(' ', 1)[1]
            if reg == 'A' and n in ('TXA', 'TYA', 'TDC', 'PLA', 'XBA', 'ADC', 'SBC', 'AND', 'ORA', 'EOR', 'ASL', 'LSR', 'ROL', 'ROR', 'INC', 'DEC') and (p['mode'] == 'imp' or n not in ('INC', 'DEC', 'ASL', 'LSR', 'ROL', 'ROR')):
                return 'calc (%s)' % p['text']
            if reg == 'A' and n == 'PHB':
                pass
            if reg == 'X' and n in ('TAX', 'TYX', 'TSX', 'PLX', 'INX', 'DEX'):
                return 'calc (%s)' % p['text']
            if reg == 'Y' and n in ('TAY', 'TXY', 'PLY', 'INY', 'DEY'):
                return 'calc (%s)' % p['text']
            p = self.prev(p)
        return '?'


def main():
    rom = open(sys.argv[1], 'rb').read()
    code = Code(sys.argv[2])
    files = [a for a in sys.argv[3:] if a.endswith('.tsv')]
    banks = None
    if '--banks' in sys.argv:
        banks = {int(b, 16) for b in sys.argv[sys.argv.index('--banks') + 1].split(',')}
    sites = defaultdict(lambda: defaultdict(lambda: [1 << 30, -1, 1 << 30, -1, 0]))
    for fn in files:
        for line in open(fn):
            pc, kind, bank, plo, phi, elo, ehi, n = line.rstrip('\n').split('\t')
            e = sites[int(pc, 16)][(kind, int(bank, 16))]
            e[0] = min(e[0], int(plo, 16)); e[1] = max(e[1], int(phi, 16))
            e[2] = min(e[2], int(elo, 16)); e[3] = max(e[3], int(ehi, 16)); e[4] += int(n)

    def wram(bank, lo):
        return bank in (0x7E, 0x7F) or ((bank < 0x40 or 0x80 <= bank < 0xC0) and lo < 0x2000)

    by_ptr = defaultdict(list)     # pointer dp address -> sites
    moves = []
    for pc, t in sorted(sites.items()):
        r = code.byoff.get(off(pc))
        if r is None:
            continue
        for (kind, bank), e in t.items():
            if kind == 'M':
                moves.append((pc, r, bank, e))
                continue
            if not wram(bank, e[2]) or (banks and bank not in banks):
                continue
            if r['mode'] in ('ind', 'ial'):
                ptr = r['val']
            elif r['mode'] == 'sry':
                ptr = None
            else:
                ptr = r['val']
            by_ptr[(r['mode'] in ('idl', 'idly', 'ial'), ptr)].append((pc, r, bank, e))

    print(f'{sum(len(v) for v in by_ptr.values())} WRAM-reaching indirect sites through {len(by_ptr)} pointers\n')
    for (long_, ptr), lst in sorted(by_ptr.items(), key=lambda kv: (kv[0][1] is None, kv[0][1] or 0)):
        tb = sorted({b for _, _, b, _ in lst})
        print(f'pointer ${ptr:02X} ({"24" if long_ else "16"}-bit), targets bank(s) {",".join("%02X" % b for b in tb)}, '
              f'{len(lst)} sites: ' + ' '.join(f'{pc:06X}' for pc, _, _, _ in lst[:10]))
        for pc, r, b, e in lst[:4]:
            print(f'    {pc:06X} {r["text"]:18} ptr {e[0]:06X}-{e[1]:06X}  EA {b:02X}:{e[2]:04X}-{e[3]:04X}')
        if ptr is None:
            continue
        for k in ([2] if long_ else []) + [0, 1]:
            ws = code.writers(ptr + k)
            srcs = defaultdict(list)
            for w, byte in ws:
                srcs[code.source(w, rom) + (' (hi byte)' if byte else '')].append(w['pc'])
            what = {0: 'lo', 1: 'hi', 2: 'bank'}[k]
            print(f'    {what} byte ${ptr + k:02X}: {len(ws)} writers: ' +
                  '; '.join(f'{s} x{len(p)} [{" ".join("%06X" % q for q in p[:4])}]' for s, p in
                            sorted(srcs.items(), key=lambda kv: -len(kv[1]))[:8]))
    print('\nblock moves:')
    for pc, r, bank, e in moves:
        print(f'  {pc:06X} {r["text"]:14} src {e[0]:06X}-{e[1]:06X} dst {bank:02X}:{e[2]:04X}-{e[3]:04X} x{e[4]}')


if __name__ == '__main__':
    main()
