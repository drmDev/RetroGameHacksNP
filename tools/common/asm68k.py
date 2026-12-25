"""Small two-pass 68000 assembler for patches (Motorola syntax, the subset the hacks need).

  code, labels = assemble(source, org, symbols)

Lines: `label:`, `; comment`, `op.size operands`, `dc.b/dc.w/dc.l ...` (numbers, labels, "text"), `even`.
Numbers: 12, $1F, -3, name, name+4, name-2, name*2. Sizes .b .w .l (.s on branches = 8 bit).
Operands: Dn An (An) (An)+ -(An) d(An) d(An,Xn.w|l) label(pc) label(pc,Xn) addr.w addr.l #imm, movem lists d0-d7/a0-a6.
A plain address is absolute long unless .w is given. Branches are 16 bit unless .s. Every value is range checked.
Tested against capstone in test_asm68k.py.
"""
import re

CC = dict(t=0, f=1, hi=2, ls=3, cc=4, hs=4, cs=5, lo=5, ne=6, eq=7, vc=8, vs=9, pl=10, mi=11, ge=12, lt=13, gt=14, le=15)
SZ = {'b': 0, 'w': 1, 'l': 2}


class AsmError(Exception):
    pass


class _Asm:
    def __init__(self, syms):
        self.s, self.final = dict(syms), False

    def val(self, t):
        t = t.strip()
        if not re.fullmatch(r'[-+*\w$. ]+', t):
            raise AsmError(f'bad expression {t!r}')
        total, sign = 0, 1
        for tok in re.findall(r'[+-]|[^+-]+', t):
            if tok in '+-':
                sign = -sign if tok == '-' else sign
                continue
            p = 1
            for f in tok.split('*'):
                f = f.strip()
                if f.startswith('$'):
                    p *= int(f[1:], 16)
                elif f.isdigit():
                    p *= int(f)
                elif f in self.s:
                    p *= self.s[f]
                elif self.final:
                    raise AsmError(f'unknown name {f!r}')
                else:
                    p *= self.pc
            total, sign = total + sign * p, 1
        return total

    def w(self, v, bits=16, signed_only=False):
        if self.final and not -(1 << bits - 1) <= v < (1 << (bits - 1 if signed_only else bits)):
            raise AsmError(f'value {v:#x} does not fit in {bits} bits')
        return v & (1 << bits) - 1

    def ea(self, t, size, at):
        """-> (mode, reg, extension words). at = address of the first extension word."""
        t = t.strip()
        lo = t.lower()
        if re.fullmatch(r'd[0-7]', lo):
            return 0, int(lo[1]), []
        if re.fullmatch(r'a[0-7]', lo):
            return 1, int(lo[1]), []
        if m := re.fullmatch(r'\(a([0-7])\)(\+?)', lo):
            return (3 if m[2] else 2), int(m[1]), []
        if m := re.fullmatch(r'-\(a([0-7])\)', lo):
            return 4, int(m[1]), []
        if t.startswith('#'):
            v = self.val(t[1:])
            if size == 'l':
                v = self.w(v, 32)
                return 7, 4, [v >> 16, v & 0xFFFF]
            return 7, 4, [self.w(v, 8 if size == 'b' else 16)]
        if m := re.fullmatch(r'(.*)\((a[0-7]|pc)(?:,\s*([ad])([0-7])\.([wl]))?\)', t, re.I):
            v, pc = self.val(m[1] or '0'), m[2].lower() == 'pc'
            if pc:
                v = v - at if self.final else 0
            if m[3]:
                x = (m[3].lower() == 'a') << 15 | int(m[4]) << 12 | (m[5].lower() == 'l') << 11
                return (7, 3) if pc else (6, int(m[2][1])), None, [x | self.w(v, 8, True)]
            return (7, 2, [self.w(v, 16, True)]) if pc else (5, int(m[2][1]), [self.w(v, 16, True)])
        if m := re.fullmatch(r'(.*)\.w', t, re.I):
            v = self.val(m[1])
            if self.final and not (v < 0x8000 or v >= 0xFF8000 or 0xFFFF8000 <= v):
                raise AsmError(f'{t} is not reachable with .w')
            return 7, 0, [v & 0xFFFF]
        v = self.val(re.sub(r'\.l$', '', t, flags=re.I))
        v = self.w(v, 32)
        return 7, 1, [v >> 16, v & 0xFFFF]

    def e(self, t, size, at, allow='all'):
        r = self.ea(t, size, at)
        if isinstance(r[0], tuple):
            r = (r[0][0], r[0][1], r[2])
        m, g, x = r
        kind = {0: 'd', 1: 'a', 7: {0: 'm', 1: 'm', 2: 'p', 3: 'p', 4: 'i'}.get(g)}.get(m, 'm')
        ok = {'all': 'dampi', 'data': 'dmpi', 'alt': 'dm', 'mem': 'm', 'ctl': 'mp', 'any_alt': 'dam'}[allow]
        if kind not in ok or allow == 'ctl' and m in (3, 4):
            raise AsmError(f'operand {t!r} not allowed here')
        return m, g, x

    def regs(self, t, rev):
        bits = 0
        for part in t.lower().split('/'):
            a, _, b = part.partition('-')
            n = lambda r: int(r[1]) + 8 * (r[0] == 'a')  # noqa: E731
            for i in range(n(a), n(b or a) + 1):
                bits |= 1 << (15 - i if rev else i)
        return bits

    def ins(self, op, sz, a):
        pc, e = self.pc, self.e
        s = sz or 'w'
        n = lambda r: int(r.strip()[1])  # noqa: E731
        isd = lambda r: re.fullmatch(r'd[0-7]', r.strip(), re.I)  # noqa: E731
        isa = lambda r: re.fullmatch(r'a[0-7]', r.strip(), re.I)  # noqa: E731
        z = SZ.get(s)
        if op in ('rts', 'nop', 'rte'):
            return [{'rts': 0x4E75, 'nop': 0x4E71, 'rte': 0x4E73}[op]]
        if op in ('bra', 'bsr') or op[0] == 'b' and op[1:] in CC:
            base = 0x6000 | {'bra': 0, 'bsr': 1}.get(op, CC.get(op[1:], 0)) << 8
            d = self.val(a[0]) - pc - 2
            if sz == 's':
                if self.final and d == 0:
                    raise AsmError('short branch to the next instruction')
                return [base | self.w(d, 8, True)]
            return [base, self.w(d, 16, True)]
        if op[:2] == 'db' and (op == 'dbra' or op[2:] in CC):
            return [0x50C8 | CC.get(op[2:], 1) << 8 | n(a[0]), self.w(self.val(a[1]) - pc - 2, 16, True)]
        if op[0] == 's' and op[1:] in CC:
            m, g, x = e(a[0], 'b', pc + 2, 'alt')
            return [0x50C0 | CC[op[1:]] << 8 | m << 3 | g] + x
        if op in ('move', 'movea'):
            m, g, x = e(a[0], s, pc + 2)
            m2, g2, y = e(a[1], s, pc + 2 + 2 * len(x), 'any_alt')
            if (m2 == 1 or m == 1) and s == 'b':
                raise AsmError('no byte moves with address registers')
            return [{'b': 1, 'w': 3, 'l': 2}[s] << 12 | g2 << 9 | m2 << 6 | m << 3 | g] + x + y
        if op == 'moveq':
            return [0x7000 | n(a[1]) << 9 | self.w(self.val(a[0].strip()[1:]), 8, True)]
        if op == 'lea':
            m, g, x = e(a[0], 'l', pc + 2, 'ctl')
            return [0x41C0 | n(a[1]) << 9 | m << 3 | g] + x
        if op in ('jsr', 'jmp'):
            m, g, x = e(a[0], 'l', pc + 2, 'ctl')
            return [(0x4E80 if op == 'jsr' else 0x4EC0) | m << 3 | g] + x
        if op == 'movem':
            store = not re.search(r'[()$]', a[0]) and re.match(r'[ad][0-7]', a[0].strip(), re.I)
            lst, tgt = (a[0], a[1]) if store else (a[1], a[0])
            m, g, x = e(tgt, s, pc + 4, 'mem')
            return [(0x4880 if store else 0x4C80) | (s == 'l') << 6 | m << 3 | g, self.regs(lst, m == 4)] + x
        if op in ('clr', 'neg', 'not', 'tst'):
            m, g, x = e(a[0], s, pc + 2, 'alt')
            return [{'clr': 0x4200, 'neg': 0x4400, 'not': 0x4600, 'tst': 0x4A00}[op] | z << 6 | m << 3 | g] + x
        if op == 'ext':
            return [(0x4880 if s == 'w' else 0x48C0) | n(a[0])]
        if op == 'swap':
            return [0x4840 | n(a[0])]
        if op in ('mulu', 'muls', 'divu', 'divs'):
            m, g, x = e(a[0], 'w', pc + 2, 'data')
            return [{'mulu': 0xC0C0, 'muls': 0xC1C0, 'divu': 0x80C0, 'divs': 0x81C0}[op] | n(a[1]) << 9 | m << 3 | g] + x
        if op in ('btst', 'bchg', 'bclr', 'bset'):
            k = ('btst', 'bchg', 'bclr', 'bset').index(op) << 6
            if isd(a[0]):
                m, g, x = e(a[1], 'b', pc + 2, 'alt')
                return [0x0100 | n(a[0]) << 9 | k | m << 3 | g] + x
            m, g, x = e(a[1], 'b', pc + 4, 'alt')
            return [0x0800 | k | m << 3 | g, self.w(self.val(a[0].strip()[1:]), 8)] + x
        if op in ('asl', 'asr', 'lsl', 'lsr', 'rol', 'ror'):
            t, left = {'as': 0, 'ls': 1, 'ro': 3}[op[:2]], op[2] == 'l'
            if a[0].startswith('#'):
                c = self.val(a[0][1:])
                if self.final and not 1 <= c <= 8:
                    raise AsmError('shift count 1-8')
                return [0xE000 | (c & 7) << 9 | left << 8 | z << 6 | t << 3 | n(a[1])]
            return [0xE020 | n(a[0]) << 9 | left << 8 | z << 6 | t << 3 | n(a[1])]
        if op in ('addq', 'subq'):
            c = self.val(a[0].strip()[1:])
            if self.final and not 1 <= c <= 8:
                raise AsmError('quick value 1-8')
            m, g, x = e(a[1], s, pc + 2, 'any_alt')
            return [0x5000 | (c & 7) << 9 | (op == 'subq') << 8 | z << 6 | m << 3 | g] + x
        base = {'or': 8, 'sub': 9, 'cmp': 11, 'and': 12, 'add': 13, 'eor': 11}
        imm = {'ori': 0, 'andi': 2, 'subi': 4, 'addi': 6, 'eori': 10, 'cmpi': 12}
        if op in ('cmpa', 'adda', 'suba'):
            op = op[:3]
        if op in base and isa(a[1]):
            if op in ('or', 'and', 'eor') or s == 'b':
                raise AsmError(f'{op} on an address register')
            m, g, x = e(a[0], s, pc + 2)
            return [base[op] << 12 | n(a[1]) << 9 | (3 if s == 'w' else 7) << 6 | m << 3 | g] + x
        if op in base and a[0].startswith('#') and (not isd(a[1]) or op == 'eor'):
            op += 'i'
        if op in imm:
            i = e(a[0], s, pc + 2)[2]
            m, g, x = e(a[1], s, pc + 2 + 2 * len(i), 'alt')
            return [imm[op] << 8 | z << 6 | m << 3 | g] + i + x
        if op in base:
            if isd(a[1]) and op != 'eor':
                m, g, x = e(a[0], s, pc + 2, 'data' if s == 'b' or op in ('or', 'and') else 'all')
                return [base[op] << 12 | n(a[1]) << 9 | z << 6 | m << 3 | g] + x
            if not isd(a[0]) or op == 'cmp':
                raise AsmError('one operand must be a data register')
            m, g, x = e(a[1], s, pc + 2, 'alt' if op == 'eor' else 'mem')
            return [base[op] << 12 | n(a[0]) << 9 | (4 + z) << 6 | m << 3 | g] + x
        raise AsmError(f'unknown instruction {op}')

    def line(self, text):
        op, _, rest = text.partition(' ')
        op, _, sz = op.lower().partition('.')
        rest = rest.strip()
        if op == 'even':
            return b'\0' * (self.pc & 1)
        if op == 'dc':
            out = b''
            for p in re.findall(r'"[^"]*"|[^,]+', rest):
                p = p.strip()
                if p.startswith('"'):
                    out += p[1:-1].encode('ascii')
                elif p:
                    k = {'b': 1, 'w': 2, 'l': 4}[sz]
                    out += self.w(self.val(p), 8 * k).to_bytes(k, 'big')
            return out
        if self.pc & 1:
            raise AsmError('code at an odd address (use even)')
        words = self.ins(op, sz, re.split(r',\s*(?![^()]*\))', rest) if rest else [])
        return b''.join(x.to_bytes(2, 'big') for x in words)


def assemble(src, org, symbols=()):
    a = _Asm(symbols)
    lines = []
    for i, l in enumerate(src.splitlines(), 1):
        l = re.sub(r';.*', '', l).strip()
        while m := re.match(r'(\w+):\s*', l):
            lines.append((i, m[1], None))
            l = l[m.end():]
        if l:
            lines.append((i, None, re.sub(r'\s+', ' ', l) if '"' not in l else l))
    for a.final in (False, True):
        a.pc, out, labels = org, b'', {}
        for i, lab, text in lines:
            try:
                if lab:
                    if lab in labels:
                        raise AsmError(f'label {lab} defined twice')
                    labels[lab] = a.s[lab] = a.pc
                    continue
                b = a.line(text)
            except (AsmError, ValueError, KeyError, IndexError) as ex:
                raise AsmError(f'line {i}: {text or lab}: {ex}') from None
            out += b
            a.pc += len(b)
    return out, labels
