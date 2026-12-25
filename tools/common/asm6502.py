"""Minimal two-pass 6502 assembler for small ROM-hack routines.

    from asm6502 import assemble
    code, labels = assemble(src, org=0xF3B0, symbols={'CX': 0x07F0})

Syntax, one statement per line, ';' starts a comment:
    label:              define a label (may share a line with an instruction)
    LDA #$10            immediate ($hex, %bin or decimal; symbols allowed)
    LDA $07F0,X         absolute / zero page (zero page chosen when < $100
                        and the opcode has a zero-page form), ,X / ,Y
    LDA ($10),Y         indirect modes; JMP (addr)
    ASL / ASL A         accumulator
    BNE label           relative branches (range-checked)
    .db $01, 2, sym     raw bytes
Expressions: a symbol or number, optionally +/- a number; <expr / >expr for
the low / high byte.

assemble(..., far=True): a branch that doesn't reach its label becomes the opposite branch over a JMP (else: ValueError).
"""
import re
from d6502 import OPS, SIZE

ENC = {(mn, mode): op for op, (mn, mode) in OPS.items()}


def _num(tok, syms):
    tok = tok.strip()
    lo_hi = None
    if tok[:1] in '<>':
        lo_hi, tok = tok[0], tok[1:]
    m = re.fullmatch(r'([^+-]+)(?:([+-])(.+))?', tok)
    base, sign, off = m.group(1).strip(), m.group(2), m.group(3)

    def atom(t):
        t = t.strip()
        if t.startswith('$'):
            return int(t[1:], 16)
        if t.startswith('%'):
            return int(t[1:], 2)
        if t[0].isdigit():
            return int(t)
        if t in syms:
            return syms[t]
        raise KeyError(t)
    v = atom(base)
    if sign:
        v = v + atom(off) if sign == '+' else v - atom(off)
    if lo_hi == '<':
        v &= 0xFF
    elif lo_hi == '>':
        v = (v >> 8) & 0xFF
    return v


def _parse(operand):
    """Return (mode-family, expr). family: imp imm abs abx aby ind izx izy."""
    o = operand.strip()
    if o in ('', 'A'):
        return ('acc' if o == 'A' else 'imp'), None
    if o.startswith('#'):
        return 'imm', o[1:]
    m = re.fullmatch(r'\((.+),\s*X\)', o, re.I)
    if m:
        return 'izx', m.group(1)
    m = re.fullmatch(r'\((.+)\),\s*Y', o, re.I)
    if m:
        return 'izy', m.group(1)
    m = re.fullmatch(r'\((.+)\)', o)
    if m:
        return 'ind', m.group(1)
    m = re.fullmatch(r'(.+),\s*([XY])', o, re.I)
    if m:
        return ('abx' if m.group(2).upper() == 'X' else 'aby'), m.group(1)
    return 'abs', o


OPPOSITE = {'BEQ': 'BNE', 'BCC': 'BCS', 'BMI': 'BPL', 'BVC': 'BVS'}
OPPOSITE.update({b: a for a, b in OPPOSITE.items()})


class TooFar(ValueError):
    pass


def assemble(src, org, symbols=None, far=False):
    long = set()
    while True:
        try:
            return _assemble(src, org, symbols, long)
        except TooFar as e:
            if not far:
                raise
            long.add(e.args[1])


def _assemble(src, org, symbols, long):
    syms = dict(symbols or {})
    lines = []
    for raw in src.splitlines():
        line = raw.split(';', 1)[0].strip()
        while True:
            m = re.match(r'([A-Za-z_]\w*):\s*(.*)', line)
            if not m:
                break
            lines.append(('label', m.group(1)))
            line = m.group(2)
        if line:
            lines.append(('stmt', line))

    def encode(stmt, pc, final):
        mn, _, operand = stmt.partition(' ')
        mn = mn.upper()
        if mn == '.DB':
            out = []
            for t in operand.split(','):
                out.append(_num(t, syms) & 0xFF if final else 0)
            return bytes(out)
        fam, expr = _parse(operand)
        if (mn, 'rel') in ENC:
            if not final:
                return bytes(5 if cur[0] in long else 2)
            if cur[0] in long:
                v = _num(expr, syms)
                return bytes([ENC[(OPPOSITE[mn], 'rel')], 3, ENC[('JMP', 'abs')], v & 0xFF, v >> 8])
            d = _num(expr, syms) - (pc + 2)
            if not -128 <= d <= 127:
                raise TooFar(f'branch out of range at ${pc:04X}: {stmt}', cur[0])
            return bytes([ENC[(mn, 'rel')], d & 0xFF])
        if fam in ('imp', 'acc'):
            mode = fam if (mn, fam) in ENC else ('imp' if fam == 'acc' else 'acc')
            return bytes([ENC[(mn, mode)]])
        try:
            v = _num(expr, syms)
        except KeyError:
            if final:
                raise
            v = None  # forward label: assume absolute
        if fam == 'imm':
            return bytes([ENC[(mn, 'imm')], (v or 0) & 0xFF])
        if fam in ('izx', 'izy'):
            return bytes([ENC[(mn, fam)], (v or 0) & 0xFF])
        if fam == 'ind':
            return bytes([ENC[(mn, 'ind')], (v or 0) & 0xFF, (v or 0) >> 8])
        zp = {'abs': 'zp', 'abx': 'zpx', 'aby': 'zpy'}[fam]
        if v is not None and v < 0x100 and (mn, zp) in ENC and (stmt, cur[0]) not in forward:
            return bytes([ENC[(mn, zp)], v])
        return bytes([ENC[(mn, fam)], (v or 0) & 0xFF, (v or 0) >> 8])

    # Forward references are sized as absolute in pass 1; remember those
    # statements so pass 2 keeps the same size.
    forward = set()
    cur = [0]

    for final in (False, True):
        pc = org
        out = bytearray()
        for i, (kind, val) in enumerate(lines):
            cur[0] = i
            if kind == 'label':
                if not final:
                    syms[val] = pc
                continue
            if not final and not val.upper().startswith('.DB'):
                fam, expr = _parse(val.partition(' ')[2])
                if expr is not None and fam in ('abs', 'abx', 'aby'):
                    try:
                        _num(expr, syms)
                    except KeyError:
                        forward.add((val, i))
            b = encode(val, pc, final)
            out += b
            pc += len(b)
    return bytes(out), syms
