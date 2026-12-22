"""Static 65816 code tracer (recursive descent) for LoROM SNES ROMs, seeded by execution traces.

    from sdis65 import CodeMap
    cm = CodeMap(rom)                       # LoROM, ROM banks $00-$7D / $80-$FF ($8000-$FFFF)
    cm.seed(pc, m, x, db, src='T')          # an instruction seen executing (db None = unknown)
    cm.run()
    cm.insns  -> {(rom_offset, m, x): Insn}
    or build(rom, seeds) which reruns without jump-table guesses that overlap real code.

From every seed it follows the control flow, tracking the accumulator/index widths (REP/SEP,
PHP/PLP pairs) and the data bank (PLB after a pushed constant: LDA #/PHA, PEA, PHK, PHB) along
each path. Sources: 'T' executed (seed), 'S' reached by control flow with a known state,
'A' reached after a JSR/JSL whose return point was never executed (assumed: the callee returns
with the widths and bank it was called with), 'G' guessed (jump-table entries read from ROM).
Stops, and reports as loose ends: unknown widths (PLP without a matching PHP, XCE to emulation),
indirect jumps through RAM, BRK/COP/WDM/STP outside executed code, jumps out of ROM.
Conflicts (one ROM byte decoded as two different instructions) are reported.
Source 'P' is code found by probing (codemap.py --probe): pointers in data validated as code.
"""
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from d65 import T, SZ, FMT  # noqa: E402

BRANCH = {'BPL', 'BMI', 'BVC', 'BVS', 'BCC', 'BCS', 'BNE', 'BEQ'}
END = {'RTS', 'RTL', 'RTI'}
SUSPECT = {'BRK', 'COP', 'WDM', 'STP'}
SRC_RANK = {'T': 0, 'S': 1, 'A': 2, 'P': 3, 'G': 4}


def lorom_offset(a):
    if (a & 0xFFFF) < 0x8000 or (a >> 16) in (0x7E, 0x7F):
        return None
    return ((a >> 16) & 0x7F) * 0x8000 + (a & 0x7FFF)


class Insn:
    __slots__ = ('pc', 'op', 'name', 'mode', 'n', 'val', 'm', 'x', 'dbs', 'src', 'text', 'origins')

    def __init__(self, pc, op, name, mode, n, val, m, x):
        self.pc, self.op, self.name, self.mode, self.n, self.val, self.m, self.x = pc, op, name, mode, n, val, m, x
        self.dbs = set()
        self.src = 'G'
        self.text = ''
        self.origins = set()    # jump-table entries ((site pc, index)) a guessed walk came from

    @property
    def size(self):
        return 1 + self.n


class CodeMap:
    def __init__(self, rom, offset=lorom_offset, banned=()):
        self.rom = rom
        self.banned = set(banned)  # jump-table entries ruled out by an earlier run (prune())
        self.offset = offset
        self.insns = {}            # (rom offset, m, x) -> Insn
        self.work = []
        self.seen = set()          # (pc, m, x, db, src rank)
        self.loose = defaultdict(set)   # reason -> pcs
        self.calls = defaultdict(set)   # target pc -> call sites
        self.traced_ctx = defaultdict(set)  # pc -> {(m, x, db)} from seeds
        # probing (optional): code already known, {rom offset: (m, x)} at instruction starts,
        # and every byte it covers. A walk that reaches a start with the same widths stops
        # there (joined); one that lands elsewhere in known code is a conflict.
        self.known = None
        self.known_cover = None
        self.joined = 0
        self.guess = True          # follow jump-table entries (guessed)

    # ---- input
    def seed(self, pc, m, x, db, src='T'):
        if src == 'T':
            self.traced_ctx[pc].add((m, x, db))
        self.work.append((pc, m, x, db, src, (), None))

    # ---- decoding
    def decode(self, pc, m, x):
        o = self.offset(pc)
        if o is None or o >= len(self.rom):
            return None
        op = self.rom[o]
        name, mode = T[op]
        n = (1 if m else 2) if mode == 'immM' else (1 if x else 2) if mode == 'immX' else SZ[mode]
        if o + 1 + n > len(self.rom):
            return None
        val = int.from_bytes(self.rom[o + 1:o + 1 + n], 'little') if n else 0
        return Insn(pc, op, name, mode, n, val, m, x)

    @staticmethod
    def same_bank(pc, a):
        return (pc & 0xFF0000) | (a & 0xFFFF)

    def text(self, i):
        if i.mode == 'rel':
            s = i.val - 256 if i.val > 127 else i.val
            arg = '%04X' % ((i.pc + 2 + s) & 0xFFFF)
        elif i.mode == 'rell':
            s = i.val - 65536 if i.val > 32767 else i.val
            arg = '%04X' % ((i.pc + 3 + s) & 0xFFFF)
        elif i.mode == 'bm':
            arg = '%02X,%02X' % (i.val >> 8, i.val & 0xFF)   # src, dst as written
        else:
            arg = ('%0' + str(i.n * 2) + 'X') % i.val if i.n else ''
        return i.name + (' ' + FMT[i.mode].format(arg) if FMT[i.mode] else '')

    # ---- main loop
    def run(self):
        while self.work:
            pc, m, x, db, src, stack, origin = self.work.pop()
            self.walk(pc, m, x, db, src, stack, origin)

    def push_work(self, pc, m, x, db, src, stack=(), origin=None):
        if self.offset(pc) is None:
            self.loose['jump out of ROM'].add(pc)
            return
        self.work.append((pc, m, x, db, src, stack, origin if src == 'G' else None))

    def walk(self, pc, m, x, db, src, stack, origin=None):
        """Follow one path from pc until it ends or joins code already walked in this state."""
        a_const = None             # known constant in A (low byte when m=1), from LDA #
        stack = list(stack)        # abstract stack: ints (known bytes), ('P', m, x), None
        while True:
            # a traced instruction overrides the walked state with what really ran there
            if src != 'T' and pc in self.traced_ctx:
                for (tm, tx, tdb) in self.traced_ctx[pc]:
                    if (tm, tx) == (m, x):
                        src = 'T'
                        if db is None:
                            db = tdb
            if src != 'G':
                origin = None
            key = (pc, m, x, db, SRC_RANK[src], origin)
            if key in self.seen:
                return
            # a better-ranked visit of the same (pc, m, x, db) already covers this one
            if any((pc, m, x, db, r, None) in self.seen for r in range(SRC_RANK[src])):
                return
            self.seen.add(key)
            i = self.decode(pc, m, x)
            if i is None:
                self.loose['jump out of ROM'].add(pc)
                return
            o = self.offset(pc)
            if self.known is not None:
                if o in self.known:
                    if (m, x) in self.known[o] or i.mode not in ('immM', 'immX'):
                        self.joined += 1
                    else:
                        self.loose['conflict'].add(pc)
                    return
                if any(b in self.known_cover for b in range(o, o + i.size)):
                    self.loose['conflict'].add(pc)
                    return
            k = (o, m, x)
            old = self.insns.get(k)
            if old is None:
                i.text = self.text(i)
                self.insns[k] = old = i
            if SRC_RANK[src] < SRC_RANK[old.src]:
                old.src = src
            old.dbs.add(db)
            if src == 'G':
                old.origins.add(origin)
            name, mode = i.name, i.mode
            if name in SUSPECT and src != 'T':
                self.loose['suspect opcode (data?)'].add(pc)
                return
            nxt = self.same_bank(pc, pc + i.size)
            # widths
            if name == 'REP':
                if i.val & 0x20: m = 0
                if i.val & 0x10: x = 0
            elif name == 'SEP':
                if i.val & 0x20: m = 1
                if i.val & 0x10: x = 1
            elif name == 'XCE':
                pass    # the game never runs in emulation mode after reset
            # constants and the abstract stack (for PLB / PLP)
            if name == 'LDA' and mode == 'immM':
                a_const = i.val
            elif name in ('PHA',):
                if a_const is not None and m:
                    stack.append(a_const & 0xFF)
                else:
                    stack += [None] * (1 if m else 2)
            elif name == 'PEA':
                stack += [(i.val >> 8) & 0xFF, i.val & 0xFF]
            elif name == 'PHK':
                stack.append((pc >> 16) & 0xFF)
            elif name == 'PHB':
                stack.append(db)
            elif name == 'PHP':
                stack.append(('P', i.m, i.x))
            elif name == 'PHD':
                stack += [None, None]
            elif name in ('PHX', 'PHY'):
                stack += [None] * (1 if x else 2)
            elif name == 'PLB':
                db = stack.pop() if stack else None
                if not isinstance(db, int):
                    db = None
            elif name == 'PLP':
                v = stack.pop() if stack else None
                if isinstance(v, tuple):
                    m, x = v[1], v[2]
                else:
                    # unknown flags: the trace may know the next instruction
                    if nxt in self.traced_ctx:
                        for (tm, tx, tdb) in self.traced_ctx[nxt]:
                            self.push_work(nxt, tm, tx, tdb, 'T')
                    else:
                        self.loose['PLP with unknown flags'].add(pc)
                    return
            elif name in ('PLA', 'PLX', 'PLY', 'PLD'):
                n = 2 if name == 'PLD' else (1 if (m if name == 'PLA' else x) else 2)
                for _ in range(n):
                    if stack:
                        stack.pop()
            # anything else that writes A forgets the constant
            if (name in ('PLA', 'TXA', 'TYA', 'TDC', 'TSC', 'XBA', 'ADC', 'SBC', 'AND', 'ORA', 'EOR')
                    or (name == 'LDA' and mode != 'immM')
                    or (name in ('INC', 'DEC', 'ASL', 'LSR', 'ROL', 'ROR') and mode == 'imp')):
                a_const = None
            # control flow
            if name in BRANCH:
                s = i.val - 256 if i.val > 127 else i.val
                self.push_work(self.same_bank(pc, pc + 2 + s), m, x, db, src, tuple(stack), origin)
                pc = nxt
                continue
            if name in ('BRA', 'BRL'):
                if name == 'BRA':
                    s = i.val - 256 if i.val > 127 else i.val
                    pc = self.same_bank(pc, pc + 2 + s)
                else:
                    s = i.val - 65536 if i.val > 32767 else i.val
                    pc = self.same_bank(pc, pc + 3 + s)
                continue
            if name == 'JMP' and mode == 'abs':
                pc = self.same_bank(pc, i.val)
                continue
            if name == 'JML' and mode == 'abl':
                pc = i.val
                continue
            if name in ('JSR', 'JSL') and mode in ('abs', 'abl'):
                t = self.same_bank(pc, i.val) if mode == 'abs' else i.val
                self.calls[t].add(pc)
                self.push_work(t, m, x, db, 'S' if src in ('T', 'S') else src, (), origin)
                self.after_call(nxt, m, x, db, src, origin)
                return
            if mode == 'iax' and name in ('JMP', 'JSR'):
                self.jump_table(i, m, x, db, src)
                if name == 'JSR':
                    self.after_call(nxt, m, x, db, src, origin)
                return
            if name in END:
                return
            if mode in ('ind', 'ial'):     # JMP (abs) / JML [abs]: through RAM
                self.loose['indirect jump (RAM vector)'].add(pc)
                return
            if name in ('STP',):
                return
            pc = nxt

    def after_call(self, nxt, m, x, db, src, origin=None):
        if nxt in self.traced_ctx:
            for (tm, tx, tdb) in self.traced_ctx[nxt]:
                self.push_work(nxt, tm, tx, tdb, 'T')
        else:
            self.push_work(nxt, m, x, db, src if src in ('G', 'P') else 'A', (), origin)

    def jump_table(self, i, m, x, db, src):
        """JMP/JSR (tbl,X): entries are words in the program bank. Read entries while they
        look like code pointers in this bank; mark them guessed ('G')."""
        if not self.guess:
            return
        tbl = self.same_bank(i.pc, i.val)
        o = self.offset(tbl)
        if o is None:
            self.loose['jump table in RAM'].add(i.pc)
            return
        for k in range(64):
            if o + 2 * k + 2 > len(self.rom):
                break
            w = int.from_bytes(self.rom[o + 2 * k:o + 2 * k + 2], 'little')
            if w < 0x8000:
                break
            t = self.same_bank(i.pc, w)
            if (i.pc, k) in self.banned:
                break           # this entry (and so the rest of the table) proved wrong
            self.push_work(t, m, x, db, 'G', (), (i.pc, k))

    def bad_origins(self):
        """Jump-table entries whose guessed code overlaps code that is not guessed."""
        cover = {}
        for (o, m, x), i in self.insns.items():
            if i.src != 'G':
                for b in range(i.size):
                    cover[o + b] = o
        bad = set()
        for (o, m, x), i in self.insns.items():
            if i.src == 'G':
                for b in range(i.size):
                    c = cover.get(o + b)
                    if c is not None and c != o:
                        bad |= i.origins
        return bad

    # ---- reports
    def conflicts(self):
        """ROM bytes covered by more than one distinct decoded instruction."""
        cover = defaultdict(set)
        for (o, m, x), i in self.insns.items():
            for b in range(i.size):
                cover[o + b].add((o, i.size))
        out = set()
        for o, s in cover.items():
            if len(s) > 1:
                out.add(tuple(sorted(s)))
        return out


def build(rom, seeds, offset=lorom_offset, rounds=8):
    """CodeMap from seeds [(pc, m, x, db)], dropping jump-table entries whose guessed code
    collides with executed/static code (a table read past its end) until none do."""
    banned = set()
    for _ in range(rounds):
        cm = CodeMap(rom, offset, banned)
        for s in seeds:
            cm.seed(*s)
        cm.run()
        bad = cm.bad_origins() - banned
        if not bad:
            return cm
        banned |= bad
    return cm
