"""Super Star Wars static code map, seeded by trace.lua outputs.

usage: python codemap.py <rom> <trace_*.tsv...> [--out codemap.tsv]
                         [--probe [probe.txt]] [--sweep] [--ptrs]

Seeds every executed instruction (with the widths and data bank it ran with) plus the reset,
NMI and IRQ vectors into tools/common/sdis65.py, follows the control flow, then classifies every
decoded instruction by what memory its operand reaches (see classify()). Prints coverage,
loose ends, conflicts and the WRAM site counts the SA-1 relocation has to handle.
--out writes one line per instruction: pc, rom offset, bytes, text, m, x, data banks, source
(T executed, S static, A after an unexecuted call return, P probed, G jump-table guess), class,
region.
--probe adds code no trace reached. Candidate entries, most trusted first: the object AI
pointers of the object definitions; jump-table entries (JMP (tbl,X), and LDA tbl,X / STA v /
JMP (v)); the first byte after each known routine end; 3-byte pointers after a $0C byte in banks
$82/$9F (object lists give an object its own code that way, e.g. $82:A5A8); 3-byte pointers
after a $23 byte in banks $81/$82/$9F (object scripts call native code that way, e.g. $81:F916). Each is walked with each width pair and
data bank $80, stopping where it joins known code. A walk is accepted when it never hits
BRK/COP/WDM/STP, never leaves ROM, never overlaps known code with another decoding, and its
absolute low-RAM operands are mostly (2/3) variables the known code uses too: at least two,
or one for a table entry. After every find the search starts again from the most trusted
candidates; the accepted entries become seeds of source P, logged one per line to probe.txt.
--sweep then also tries every byte still unmapped in banks $80/$81 that follows bytes reading
as a routine end (RTS/RTL/RTI/JMP/BRA/JML). --ptrs also tries every 3-byte pointer in the ROM
into banks $80-$82/$9F (off by default: a stray pointer into the middle of an instruction
validates as well as a real one). Walks that use an opcode the traced code never does are
data. Then the 15 bytes after each routine end (tables between routines). A wrong entry's first instructions can be misaligned before
the decoding falls into step; check the probed sites lowsites.py lists.
"""
import os
import sys
from collections import defaultdict, Counter

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'common'))
from sdis65 import build, CodeMap  # noqa: E402

STACK_OPS = {'PHA', 'PHX', 'PHY', 'PHP', 'PHB', 'PHD', 'PHK', 'PEA', 'PEI', 'PER', 'PLA', 'PLX', 'PLY',
             'PLP', 'PLB', 'PLD', 'JSR', 'JSL', 'RTS', 'RTL', 'RTI'}
NO_DATA = {'JMP', 'JML', 'JSR', 'JSL', 'BRL', 'PEA', 'PER'}


def region(bank, addr):
    if bank in (0x7E, 0x7F):
        return 'W%02X' % bank
    sysb = bank < 0x40 or 0x80 <= bank < 0xC0
    if sysb and addr < 0x2000:
        return 'WL'
    if sysb and 0x2100 <= addr < 0x2200:
        return 'PPU'
    if sysb and 0x4000 <= addr < 0x4400:
        return 'IO'
    if sysb and addr >= 0x8000 or 0x40 <= bank < 0x7E or bank >= 0xC0:
        return 'ROM'
    return 'other'


def classify(i):
    """(class, region): how the operand's address is formed and where it lands."""
    n, md = i.name, i.mode
    if n in ('MVN', 'MVP'):
        return 'move', 'W?'
    if md in ('sr', 'sry') or n in STACK_OPS and md in ('imp',):
        return 'stack', 'stack'
    if n == 'PEI':
        return 'dp', 'WL'
    if md in ('imp', 'immM', 'immX', 'imm8', 'rel', 'rell') or n in NO_DATA and md in ('abs', 'abl', 'rell'):
        return '-', ''
    if md in ('idp', 'idx', 'idy', 'idl', 'idly'):
        return 'ind', 'ptr'
    if md in ('ind', 'iax', 'ial'):
        return 'jmpind', 'ROM' if md == 'iax' else 'WL'
    if md in ('dp', 'dpx', 'dpy'):
        return 'dp', 'WL'
    if md in ('abl', 'ablx'):
        return 'long', region(i.val >> 16, i.val & 0xFFFF)
    if md in ('abs', 'absx', 'absy'):
        dbs = {d for d in i.dbs if d is not None}
        if not dbs:
            return 'abs?', 'WL?' if i.val < 0x2000 else region(0x80, i.val) + '?'
        regs = {region(d, i.val) for d in dbs}
        cls = 'absDB' if dbs & {0x7E, 0x7F} else 'abs'
        if len(regs) > 1:
            cls += '!'      # one site, several banks
        return cls, '/'.join(sorted(regs))
    return '?', ''


TERM = {'RTS', 'RTL', 'RTI', 'BRA', 'BRL', 'JML', 'STP'}
PROBE_BANKS = (0x80, 0x81, 0x82, 0x9F)
WIDTHS = ((0, 0), (1, 1), (0, 1), (1, 0))


def low_abs(i):
    return (i.mode in ('abs', 'absx', 'absy') and i.name not in NO_DATA and i.val < 0x2000)


def probe(rom, cm, log, do_sweep=False, use_ptrs=False):
    """Entries [(pc, m, x, db, 'P')] for code the seeds never reached (see the docstring)."""
    known, cover, kvars = defaultdict(set), set(), set()
    terms, allins = [], []
    off = cm.offset

    def add(insns):
        for i in insns:
            o = off(i.pc)
            known[o].add((i.m, i.x))
            cover.update(range(o, o + i.size))
            allins.append(i)
            if low_abs(i):
                kvars.add(i.val)
            if i.name in TERM or i.name == 'JMP':
                if (i.pc & 0xFFFF) + i.size <= 0xFFFF:
                    terms.append(i.pc + i.size)

    def w(a):
        return rom[off(a)] | rom[off(a) + 1] << 8

    def table(bank, tbl, cls, m, x, out):
        o = off(tbl)
        if o is None:
            return
        for k in range(64):
            v = w(tbl + 2 * k)
            if v < 0x8000:
                break
            out.setdefault(bank << 16 | v, (cls, m, x))

    def table_cands():
        """Entries of jump tables in known code: JMP/JSR (tbl,X), and LDA tbl,X / STA v /
        JMP (v) (a vector built in RAM)."""
        out = {}
        byoff = sorted(allins, key=lambda i: off(i.pc))
        idx = {off(i.pc): n for n, i in enumerate(byoff)}
        for i in byoff:
            if i.mode == 'iax' and i.name in ('JMP', 'JSR'):
                table(i.pc >> 16, (i.pc & 0xFF0000) | i.val, 'jtab', i.m, i.x, out)
            elif i.mode == 'ind' and i.name == 'JMP':
                n = idx[off(i.pc)]
                sta = None
                for j in byoff[max(0, n - 6):n][::-1]:
                    if sta is None and j.name == 'STA' and j.val == i.val:
                        sta = j
                    elif sta is not None and j.name == 'LDA' and j.mode in ('absx', 'ablx'):
                        if j.mode == 'ablx':
                            tbl = j.val
                        else:
                            dbs = [d for d in j.dbs if d is not None]
                            if len(dbs) != 1:
                                break
                            tbl = dbs[0] << 16 | j.val
                        if off(tbl) is not None and (tbl & 0xFFFF) >= 0x8000:
                            table(i.pc >> 16, tbl, 'vtab', i.m, i.x, out)
                        break
        return out

    add(i for i in cm.insns.values() if i.src != 'G')
    ops = {i.op for i in cm.insns.values() if i.src in ('T', 'S')}
    objdef = {}
    t = 2
    while True:      # object definitions: word table $82:FDCD, AI pointer bank +$31, word +$32
        v = w(0x82FDCD + t)
        if not 0x8000 <= v < 0xFDCD:
            break
        d = 0x820000 | v
        objdef.setdefault(rom[off(d) + 0x31] << 16 | w(d + 0x32), ('objdef', 0, 0))
        t += 2
    ptrs, op0c, op23 = {}, {}, {}
    for o in range(len(rom) - 3):
        b = rom[o + 2]
        if b in PROBE_BANKS and rom[o + 1] >= 0x80:
            a = b << 16 | rom[o + 1] << 8 | rom[o]
            ptrs.setdefault(a, ('ptr@%06X' % o, 0, 0))
            if rom[o - 1] == 0x0C and o >> 15 in (0x02, 0x1F):
                op0c.setdefault(a, ('op0C@%06X' % o, 0, 0))
            if rom[o - 1] == 0x23 and o >> 15 in (0x01, 0x02, 0x1F):
                op23.setdefault(a, ('op23@%06X' % o, 0, 0))

    accepted, tried = [], set()

    def ends_before(o):
        """The bytes before o read as a routine end (RTS, RTL, RTI, JMP, BRA, JML)."""
        return (rom[o - 1] in (0x60, 0x6B, 0x40) or rom[o - 3] in (0x4C, 0x6C, 0x7C) or rom[o - 2] == 0x80
                or rom[o - 4] == 0x5C)

    def attempt(a, why, m0, x0):
        o = off(a)
        if o is None or o in cover or (a, why) in tried:
            return False
        tried.add((a, why))
        for m, x in ((m0, x0),) + tuple(wx for wx in WIDTHS if wx != (m0, x0)):
            t = CodeMap(rom, off)
            t.known, t.known_cover = known, cover
            t.guess = False     # jump tables it reaches are candidates of their own
            t.seed(a, m, x, 0x80, 'P')
            t.run()
            dbg = '%06X' % a in os.environ.get('PROBE_WHY', '').split(',')
            if dbg:
                print('probe', hex(a), why, m, x, dict(t.loose), t.conflicts(), file=sys.stderr)
            if t.loose.get('suspect opcode (data?)'):
                continue
            if any(t.loose.get(k) for k in ('jump out of ROM', 'conflict', 'jump table in RAM')):
                continue
            if t.conflicts():
                continue
            ins = list(t.insns.values())
            if dbg:
                la = [i.val for i in ins if low_abs(i)]
                print('  ops not used:', sorted({'%02X' % i.op for i in ins if i.op not in ops}),
                      'low', sum(v in kvars for v in la), len(la), [hex(v) for v in la if v not in kvars],
                      file=sys.stderr)
            if any(i.op not in ops for i in ins):
                continue        # an opcode the game's known code never uses: data
            la = [i.val for i in ins if low_abs(i)]
            hit = sum(v in kvars for v in la)
            # evidence: at least two absolute low-RAM operands, two thirds of them known
            # variables (one, and half, for an entry the game's own tables point at). Code without such
            # operands needs no patch, and a wrong guess would patch data.
            strong = why in ('objdef', 'jtab', 'vtab')
            # an entry the game's own tables give needs half of them known (the stage 6 Bantha's
            # AI, $9F:C99D, uses 5 variables only it and its IRQ split touch)
            # an op $0C/$23 target whose every low-RAM operand is a known variable may have
            # just one (the stage 13 tractor beam's natives, e.g. $9F:D212 SBC $0FC9 / STA $F4)
            script = why.startswith(('op0C', 'op23')) and la and hit == len(la)
            if not script and (hit < (1 if strong else 2)
                               or hit * (2 if strong else 3) < len(la) * (1 if strong else 2)):
                continue
            accepted.append((a, m, x, 0x80, 'P'))
            log.append(f'{a:06X} m{m} x{x} {why:14} {len(ins):4} insns, low abs {hit}/{len(la)} known, '
                       f'joins {t.joined}')
            add(ins)
            return True
        return False

    # most trusted sources first; after any find, start again from the top (an entry the
    # game's tables give wins over a stray pointer into the middle of the same routine)
    def tiers():
        yield objdef
        yield table_cands()
        yield {a: ('after end', 0, 0) for a in terms if (a >> 16) in PROBE_BANKS}
        # object lists in banks $82/$9F give an object its own code as op $0C + 3-byte pointer
        yield op0c
        # object scripts in banks $81/$82/$9F call native code with op $23 + 3-byte pointer
        # (e.g. $81:F916, a destroyed X-wing stage tower: LDA $0888 / DEC $0888)
        yield op23
        # data between routines: the first 16 bytes after an end
        yield {a + k: ('near end', 0, 0) for a in terms if (a >> 16) in PROBE_BANKS
               for k in range(1, 16) if ((a + k) & 0xFFFF) >= 0x8000}
        if use_ptrs:
            yield ptrs
        if do_sweep:
            yield {a: ('sweep', 0, 0) for b in (0x80, 0x81) for a in range(b << 16 | 0x8000, b << 16 | 0x10000)
                   if off(a) not in cover and ends_before(off(a))}

    while True:
        for cands in tiers():
            found = False
            for a, (why, m, x) in sorted(cands.items()):
                found |= attempt(a, why, m, x)
            if found:
                break
        else:
            return accepted


def main():
    rom = open(sys.argv[1], 'rb').read()
    out = sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else None
    files = [a for a in sys.argv[2:] if a.endswith('.tsv') and a != out]
    seeds = set()
    for fn in files:
        for line in open(fn):
            if line.startswith('X\t'):
                _, pc, k, _n = line.split('\t')
                pc, k = int(pc, 16), int(k, 16)
                if (k >> 32) & 1:
                    continue        # emulation-mode instructions at reset
                seeds.add((pc, 1 if k & 0x20 else 0, 1 if k & 0x10 else 0, (k >> 8) & 0xFF))
    seeds.add((0x008006, 1, 1, 0x00))    # after the reset's XCE (8-bit, DB 0)
    cm = build(rom, sorted(seeds))
    if '--probe' in sys.argv:
        k = sys.argv.index('--probe') + 1
        plog = sys.argv[k] if k < len(sys.argv) and sys.argv[k].endswith('.txt') else None
        log = []
        extra = probe(rom, cm, log, '--sweep' in sys.argv, '--ptrs' in sys.argv)
        print(f'probe: {len(extra)} entries accepted')
        if plog:
            open(plog, 'w').write('\n'.join(log) + '\n')
        cm = build(rom, sorted(seeds) + extra)

    insns = sorted(cm.insns.values(), key=lambda i: (cm.offset(i.pc), i.m, i.x))
    src = Counter(i.src for i in insns)
    offs = set()
    for i in insns:
        o = cm.offset(i.pc)
        offs.update(range(o, o + i.size))
    banks = Counter((cm.offset(i.pc) >> 15) | 0x80 for i in insns)
    print(f'{len(insns)} instructions ({", ".join(f"{k}:{v}" for k, v in sorted(src.items()))}), '
          f'{len(offs)} ROM bytes of code')
    print('by bank: ' + ' '.join(f'{b:02X}:{n}' for b, n in sorted(banks.items())))
    multi = Counter()
    byoff = defaultdict(list)
    for i in insns:
        byoff[cm.offset(i.pc)].append(i)
    for o, l in byoff.items():
        if len({(i.n, i.op) for i in l}) > 1:
            multi['decoded in two widths'] += 1
    conf = cm.conflicts()
    print(f'conflicts (overlapping decodings): {len(conf)}; {multi["decoded in two widths"]} addresses decode with two widths')
    for r, s in sorted(cm.loose.items()):
        print(f'loose ends, {r}: {len(s)}' + ('  e.g. ' + ' '.join(f'{p:06X}' for p in sorted(s)[:8]) if s else ''))

    cls = Counter()
    by_src = defaultdict(Counter)
    for i in insns:
        c, r = classify(i)
        if r and r not in ('ROM', 'PPU', 'IO', 'other', 'ROM?') and c not in ('-', 'stack'):
            cls[(c, r)] += 1
            by_src[(c, r)][i.src] += 1
    print('\nRAM-reaching sites (class, region: count; by source):')
    for (c, r), n in sorted(cls.items()):
        print(f'  {c:7} {r:10} {n:5}   ' + ' '.join(f'{s}:{k}' for s, k in sorted(by_src[(c, r)].items())))
    io = Counter()
    for i in insns:
        c, r = classify(i)
        if r.rstrip('?') in ('PPU', 'IO'):
            io[(r.rstrip('?'), i.src)] += 1
    print('I/O sites: ' + ' '.join(f'{r}/{s}:{n}' for (r, s), n in sorted(io.items())))

    if out:
        with open(out, 'w') as f:
            f.write('pc\toffset\tbytes\ttext\tm\tx\tDB\tsrc\tclass\tregion\n')
            for i in insns:
                o = cm.offset(i.pc)
                c, r = classify(i)
                dbs = ','.join('%02X' % d if d is not None else '?' for d in sorted(i.dbs, key=lambda d: -1 if d is None else d))
                f.write(f'{i.pc:06X}\t{o:06X}\t{rom[o:o + i.size].hex(" ")}\t{i.text}\t{i.m}\t{i.x}\t{dbs}\t{i.src}\t{c}\t{r}\n')


if __name__ == '__main__':
    main()
