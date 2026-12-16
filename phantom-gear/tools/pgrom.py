"""Phantom Gear (Mega Drive) level data parser."""
import struct

BASE = 0x21B23C            # stage descriptor table; room offsets are relative to this
CLASS_TABLE = 0x21B6CA     # linked list of object class descriptors
ROOM_TABLES = [0x32C9D2, 0x32CC7A, 0x32CF4E, 0x32D316, 0x32D34C, 0x32D6DC, 0x32D95C]


class Rom:
    def __init__(self, path):
        self.d = open(path, 'rb').read()

    def b(self, a): return self.d[a]
    def w(self, a): return struct.unpack('>H', self.d[a:a + 2])[0]
    def sw(self, a): return struct.unpack('>h', self.d[a:a + 2])[0]
    def l(self, a): return struct.unpack('>I', self.d[a:a + 4])[0]
    def p(self, a): return self.l(a) & 0xFFFFFF


def stage_desc(rom, i):
    a = BASE + 0x30 * i
    return dict(
        addr=a, id=rom.b(a), jobs=rom.p(a), base_tile=rom.w(a + 4),
        blk=[rom.p(a + 6), rom.p(a + 0xA), rom.p(a + 0xE)],
        gfx=rom.p(a + 0x12), anim=rom.p(a + 0x16), anim2=rom.p(a + 0x1A),
        start_room=rom.p(a + 0x1E), x22=rom.l(a + 0x22), x26=rom.w(a + 0x26),
        spawn=(rom.w(a + 0x28), rom.w(a + 0x2A), rom.w(a + 0x2C)))


def room_table(rom, p):
    """Stage room/spawn table: returns (records, names). record=(room_addr, main_spawn, extra_spawns)."""
    n = rom.b(p)
    q = p + 2
    recs = []
    for _ in range(n):
        c = rom.b(q)
        off = rom.l(q) & 0xFFFFFF
        main = (rom.w(q + 4), rom.w(q + 6), rom.w(q + 8))
        q += 10
        sp = [(rom.w(q + 6 * k), rom.w(q + 6 * k + 2), rom.w(q + 6 * k + 4)) for k in range(c)]
        q += 6 * c
        recs.append((BASE + off, main, sp))
    names = []
    while 0x41 <= rom.b(q) <= 0x7A:
        e = rom.d.index(b'\0', q)
        names.append(rom.d[q:e].decode())
        q = e + 1
    return recs, names


def parse_palette_list(rom, a, pal):
    """[count][start][count colors]... terminated by count 0. Writes into pal (64 MD color words)."""
    while True:
        n = rom.w(a); a += 2
        if n == 0:
            return a
        start = rom.w(a); a += 2
        for k in range(n):
            if start + k < 64:
                pal[start + k] = rom.w(a)
            a += 2


def parse_room(rom, stage, ra):
    r = dict(addr=ra)
    a = ra
    if rom.b(a) & 0x80:
        r['custom'] = True
        flags = rom.b(a)
        r['word_maps'] = bool(flags & 0x40)
        r['jobs'] = rom.p(a)
        r['jobs_base'] = rom.w(a + 4)
        r['blk'] = [rom.p(a + 6), rom.p(a + 10), rom.p(a + 14)]
        a += 18
        r['animw'] = [rom.w(a), rom.w(a + 2), rom.w(a + 4)]
        a += 6
    else:
        r['custom'] = False
        r['word_maps'] = False
        r['blk'] = list(stage['blk'])
        g = stage['gfx'] + 0xA
        r['animw'] = [rom.w(g), rom.w(g + 2), rom.w(g + 4)]
    r['maps'] = [rom.p(a), rom.p(a + 4), rom.p(a + 8)]
    r['x14'] = rom.l(a + 12)
    r['objs'] = rom.p(a + 16)
    r['w'] = rom.w(a + 20)
    r['h'] = rom.w(a + 22)
    r['x24'] = rom.w(a + 24)
    r['vdp'] = rom.w(a + 26)
    r['x26'] = rom.l(a + 28)
    r['x2a'] = rom.p(a + 32)
    r['flags'] = rom.w(a + 36)
    pal = [0] * 64
    for k in range(16):
        pal[k] = rom.w(0x32C6E6 + 2 * k)       # fixed player palette (line 0)
    parse_palette_list(rom, stage['gfx'] + 0x10, pal)
    r['pal_end'] = parse_palette_list(rom, a + 38, pal)
    r['pal'] = pal
    r['groups'], r['zones'] = parse_objects(rom, r['objs'])
    return r


def parse_objects(rom, a):
    """Object groups: header [n1][flag][class][size][n2][kind], then n1*size + n2*(size+8) bytes."""
    groups = []
    n = rom.w(a)
    a += 2 + 4 * n
    while rom.w(a) != 0:
        n1, flag, cls, size, n2, kind = rom.d[a:a + 6]
        a += 6
        inst = []
        for k in range(n1 + n2):
            sz = size if k < n1 else size + 8
            raw = rom.d[a:a + sz]
            inst.append(dict(raw=raw, x=struct.unpack('>h', raw[2:4])[0] if sz >= 6 else None,
                             y=struct.unpack('>h', raw[4:6])[0] if sz >= 6 else None, ext=k >= n1))
            a += sz
        groups.append(dict(cls=cls, flag=flag, size=size, kind=kind, n1=n1, n2=n2, inst=inst))
    a += 2
    zones = []
    while rom.w(a) != 0:
        c = rom.b(a); ln = rom.b(a + 1)
        zones.append(dict(cls=c, raw=rom.d[a + 2:a + 2 + ln]))
        a += 2 + ln
    return groups, zones


# ---------------- map decoding ----------------

def decode_row(d, q, width, words=False):
    out = []
    while len(out) < width:
        if words:
            c = struct.unpack('>H', d[q:q + 2])[0]; q += 2
            if c & 0x8000 == 0:
                n = (c & 0x7FFF) + 1
                out += list(struct.unpack('>%dH' % n, d[q:q + 2 * n])); q += 2 * n
            elif c & 0x4000 == 0:
                n = (c & 0x3FFF) + 1
                out += [struct.unpack('>H', d[q:q + 2])[0]] * n; q += 2
            else:
                out += [None] * ((c & 0x3FFF) + 1)
        else:
            c = d[q]; q += 1
            if c & 0x80 == 0:
                n = (c & 0x7F) + 1
                out += list(d[q:q + n]); q += n
            elif c & 0x40 == 0:
                n = (c & 0x3F) + 1
                out += [d[q]] * n; q += 1
            else:
                out += [None] * ((c & 0x3F) + 1)
    return out[:width]


def decode_map(rom, p, nrows, width, words=False):
    offs = struct.unpack('>%dH' % nrows, rom.d[p:p + 2 * nrows])
    return [decode_row(rom.d, p + o, width, words) for o in offs]


# ---------------- tiles ----------------

def apply_joblist(rom, vram, p, base_tile=0):
    while True:
        h = rom.l(p)
        if h == 0:
            return p + 4
        if h == 0x4064:
            src, dst, cnt = struct.unpack('>IHH', rom.d[p + 4:p + 12])
            src &= 0xFFFFFF
            dst += base_tile * 32
            vram[dst:dst + cnt * 32] = rom.d[src:src + cnt * 32]
            p += 12
        elif h == 0x4202:
            p += 4
        else:
            raise ValueError('unknown job handler %x at %x' % (h, p))


def apply_anim(rom, vram, p, vram_addr):
    """Load the first frame of each animated-tile group (format used by routine 0x5700)."""
    if p == 0 or rom.b(p) == 0:
        return
    ng = rom.b(p + 1)
    q = p + 2
    if ng > 1:
        starts = [q + 2 * k + rom.w(q + 2 * k) for k in range(ng)]
    else:
        starts = [q]
    dst = vram_addr
    for g in starts:
        nt = rom.b(g); ft = rom.b(g + 1)
        src = g + 2 + ft
        vram[dst:dst + nt * 32] = rom.d[src:src + nt * 32]
        dst += nt * 32


def build_vram(rom, stage, room):
    v = bytearray(0x10000)
    if room['custom']:
        if room['jobs_base'] != 1:
            apply_joblist(rom, v, stage['jobs'], stage['base_tile'])
        apply_joblist(rom, v, room['jobs'], room['jobs_base'])
    else:
        apply_joblist(rom, v, stage['jobs'], stage['base_tile'])
    if stage['anim'] and rom.w(stage['anim']) != 0:
        apply_anim(rom, v, stage['anim'], room['animw'][0])
    return v


def class_descriptor(rom, cls):
    a = CLASS_TABLE
    for _ in range(cls):
        a += 2 + rom.w(a)
    return a
