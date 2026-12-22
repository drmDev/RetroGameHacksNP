"""Minimal two-pass 65816 assembler for ROM-hack routines (SNES build scripts).

    from asm65816 import assemble
    code, labels = assemble(src, org=0x208000, symbols={'CCNT': 0x2200}, m=1, x=1)

org is a 24-bit address; labels are 24-bit. Accumulator/index width for immediates:
start from m/x (1 = 8-bit), REP/SEP with a constant follow it, and the directives
.a8 .a16 .i8 .i16 set it (needed after a branch target reached in another width).

Syntax, one statement per line, ';' starts a comment, 'label:' may share a line:
    LDA #$12 / #$1234     immediate (width from the current m/x)
    LDA $12               direct page (1-2 hex digits)
    LDA $1234             absolute    (3-4 hex digits; also labels and decimal)
    LDA $7E1234           long        (5-6 hex digits)
    LDA.b / .w / .l expr  force dp / absolute / long
    ,X ,Y  (dp) (dp,X) (dp),Y [dp] [dp],Y  sr,S (sr,S),Y  (abs) (abs,X) [abs]
    MVN $src,$dst         block move (assembled as op, dst, src)
    BRA/BNE.. label       8-bit relative (range-checked); BRL / PER 16-bit
    JSL / JML label       always long; JMP / JSR label absolute (same bank)
    .db .dw .dl           data (bytes, words, 24-bit)
Expressions: number ($hex, %bin, decimal) or symbol, optionally +/- terms;
<e = low byte, >e = high byte, ^e = bank byte, !e = low 16 bits.
"""
import re
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from d65 import T  # noqa: E402

ENC = {}
for _c, (_n, _m) in T.items():
    ENC[(_n, _m)] = _c
BRANCH = {'BPL', 'BMI', 'BVC', 'BVS', 'BCC', 'BCS', 'BNE', 'BEQ', 'BRA'}


def _atom(t, syms, labels, final):
    t = t.strip()
    if t.startswith('$'):
        return int(t[1:], 16)
    if t.startswith('%'):
        return int(t[1:], 2)
    if t[0].isdigit():
        return int(t)
    if t in syms:
        return syms[t]
    if t in labels:
        return labels[t]
    if final:
        raise ValueError('unknown symbol ' + t)
    return 0


def _expr(tok, syms, labels, final):
    tok = tok.strip()
    op = None
    if tok[:1] in '<>^!':
        op, tok = tok[0], tok[1:]
    parts = re.split(r'(?<=[^+\-])([+-])', tok)
    v = _atom(parts[0], syms, labels, final)
    for i in range(1, len(parts), 2):
        a = _atom(parts[i + 1], syms, labels, final)
        v = v + a if parts[i] == '+' else v - a
    if op == '<':
        v &= 0xFF
    elif op == '>':
        v = (v >> 8) & 0xFF
    elif op == '^':
        v = (v >> 16) & 0xFF
    elif op == '!':
        v &= 0xFFFF
    return v


def _width(tok):
    """Operand width implied by how it is written: 1, 2 or 3 bytes, or None (symbol)."""
    t = tok.strip().lstrip('<>^!')
    if re.fullmatch(r'\$[0-9A-Fa-f]+', t):
        n = len(t) - 1
        return 1 if n <= 2 else 2 if n <= 4 else 3
    return None


def _mode(arg):
    """Split an operand into (mode family, expression[, expression])."""
    a = arg.strip()
    if a == '' or a.upper() == 'A':
        return 'imp', None
    if a.startswith('#'):
        return 'imm', a[1:]
    m = re.fullmatch(r'\((.+),\s*[sS]\)\s*,\s*[yY]', a)
    if m:
        return 'sry', m.group(1)
    m = re.fullmatch(r'\((.+),\s*[xX]\)', a)
    if m:
        return 'idx', m.group(1)
    m = re.fullmatch(r'\((.+)\)\s*,\s*[yY]', a)
    if m:
        return 'idy', m.group(1)
    m = re.fullmatch(r'\((.+)\)', a)
    if m:
        return 'idp', m.group(1)
    m = re.fullmatch(r'\[(.+)\]\s*,\s*[yY]', a)
    if m:
        return 'idly', m.group(1)
    m = re.fullmatch(r'\[(.+)\]', a)
    if m:
        return 'idl', m.group(1)
    m = re.fullmatch(r'(.+),\s*[sS]', a)
    if m:
        return 'sr', m.group(1)
    m = re.fullmatch(r'(.+),\s*[xX]', a)
    if m:
        return 'x', m.group(1)
    m = re.fullmatch(r'(.+),\s*[yY]', a)
    if m:
        return 'y', m.group(1)
    return 'plain', a


def _pick(name, fam, size, expr):
    """Opcode mode for a mnemonic, operand family and size (1/2/3 or None)."""
    has = lambda md: (name, md) in ENC  # noqa: E731
    if fam == 'imp':
        return 'imp'
    if fam == 'imm':
        for md in ('immM', 'immX', 'imm8'):
            if has(md):
                return md
    if name in BRANCH:
        return 'rel'
    if name in ('BRL', 'PER'):
        return 'rell'
    if name in ('JSL', 'JML') and fam == 'plain':
        return 'abl'
    if name in ('JMP', 'JML') and fam == 'idl':
        return 'ial'
    if name in ('JMP', 'JSR') and fam == 'idp':
        return 'ind'
    if name in ('JMP', 'JSR') and fam == 'idx':
        return 'iax'
    if name in ('MVN', 'MVP'):
        return 'bm'
    if fam in ('idp', 'idx', 'idy', 'idl', 'idly', 'sr', 'sry'):
        return fam
    if name in ('JMP', 'JSR'):
        return 'abs'
    table = {'plain': ['dp', 'abs', 'abl'], 'x': ['dpx', 'absx', 'ablx'], 'y': ['dpy', 'absy', None]}[fam]
    if size is None:
        size = 2
    order = {1: [0, 1, 2], 2: [1, 2], 3: [2]}[size]
    for i in order:
        md = table[i]
        if md and has(md):
            return md
    raise ValueError(f'no addressing mode for {name} {expr}')


def assemble(src, org, symbols=None, m=1, x=1):
    syms = dict(symbols or {})
    labels = {}
    for final in (False, True):
        out = bytearray()
        pc = org
        mm, xx = m, x
        for lineno, raw in enumerate(src.split('\n'), 1):
            line = raw.split(';')[0].strip()
            try:
                while True:
                    lm = re.match(r'([A-Za-z_][A-Za-z0-9_]*):\s*(.*)', line)
                    if not lm:
                        break
                    if not final:
                        if lm.group(1) in labels:
                            raise ValueError('duplicate label ' + lm.group(1))
                        labels[lm.group(1)] = pc
                    line = lm.group(2)
                if not line:
                    continue
                parts = line.split(None, 1)
                mn = parts[0]
                arg = parts[1] if len(parts) > 1 else ''
                low = mn.lower()
                if low in ('.a8', '.a16', '.i8', '.i16'):
                    if low == '.a8': mm = 1
                    if low == '.a16': mm = 0
                    if low == '.i8': xx = 1
                    if low == '.i16': xx = 0
                    continue
                if low in ('.db', '.dw', '.dl'):
                    n = {'.db': 1, '.dw': 2, '.dl': 3}[low]
                    for t in arg.split(','):
                        v = _expr(t, syms, labels, final)
                        out += (v & ((1 << (8 * n)) - 1)).to_bytes(n, 'little')
                        pc += n
                    continue
                force = None
                if '.' in mn:
                    mn, suf = mn.split('.', 1)
                    force = {'b': 1, 'w': 2, 'l': 3}[suf.lower()]
                name = mn.upper()
                fam, ex = _mode(arg)
                if name in ('MVN', 'MVP'):
                    s, d = arg.split(',')
                    sv = _expr(s, syms, labels, final) & 0xFF
                    dv = _expr(d, syms, labels, final) & 0xFF
                    out += bytes([ENC[(name, 'bm')], dv, sv])
                    pc += 3
                    continue
                size = force or (_width(ex) if ex else None)
                md = _pick(name, fam, size, ex)
                op = ENC[(name, md)]
                if md == 'imp':
                    n = 0
                elif md == 'immM':
                    n = 1 if mm else 2
                elif md == 'immX':
                    n = 1 if xx else 2
                elif md in ('imm8', 'dp', 'dpx', 'dpy', 'idp', 'idx', 'idy', 'idl', 'idly', 'sr', 'sry', 'rel'):
                    n = 1
                elif md in ('abl', 'ablx'):
                    n = 3
                else:
                    n = 2
                v = _expr(ex, syms, labels, final) if ex is not None else 0
                if md == 'rel':
                    d = v - (pc + 2)
                    if final and not -128 <= d <= 127:
                        raise ValueError('branch out of range')
                    v = d & 0xFF
                elif md == 'rell':
                    v = (v - (pc + 3)) & 0xFFFF
                if md == 'imp' and ex is not None:
                    raise ValueError('unexpected operand')
                out.append(op)
                out += (v & ((1 << (8 * n)) - 1)).to_bytes(n, 'little') if n else b''
                if name == 'REP':
                    if v & 0x20: mm = 0
                    if v & 0x10: xx = 0
                if name == 'SEP':
                    if v & 0x20: mm = 1
                    if v & 0x10: xx = 1
                pc += 1 + n
            except Exception as e:
                raise ValueError(f'line {lineno}: {raw.strip()}: {e}') from None
    return bytes(out), labels


if __name__ == '__main__':
    code, lab = assemble('''
start:  SEI
        CLC
        XCE
        SEP #$20
        LDA #$80
        STA $2220
        STA.l $002222
        REP #$30
        LDA #$1FFF
        LDA $12
        LDA [$10],Y
        LDA ($05,S),Y
        STA $7E2000,X
        JSL start
        JML $008006
        JMP (tbl,X)
        MVN $7E,$40
        BRA start
        BRL start
tbl:    .dw start, !start
''', 0x208000)
    print(code.hex(' '))
    print({k: hex(v) for k, v in lab.items()})
