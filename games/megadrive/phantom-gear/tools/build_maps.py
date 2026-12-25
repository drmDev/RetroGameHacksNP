"""Build joined stage maps for Phantom Gear (Mega Drive ROM)."""
import sys, re, os, struct, json
sys.path.insert(0, os.path.dirname(__file__))
from pgrom import *
from render import tiles_array, render_layer, md_rgb
import numpy as np
from PIL import Image, ImageDraw, ImageFont

SPAWNISH = re.compile(r'^(From|SP_|sp_|Sp_|avatarSpawnPoint|cutsceneSpawnPoint|Spw\d)|(Out|Exit|Comeback|SpawnPoint)$|Out\d+$|LoopOut|Exit\d*$|^Upgrade$|^ShopOutRoom|spawn$', re.I)

# object class -> (category, label)
ITEM = {0x09: ('item', 'Heart tank'), 0x0b: ('item', 'Heart box +'), 0x0c: ('item', 'Health box'),
        0x0d: ('item', 'Health box (large)'), 0x34: ('item', 'Red gem'), 0x35: ('item', 'Energy orb'),
        0x36: ('pellet', 'Energy pellet'), 0x08: ('item', 'Chicken')}
SECRET = {c: ('secret', 'Hidden collectible') for c in range(1, 7)}
DOOR = {0x4d: ('door', 'Shop door'), 0x4e: ('door', 'Gate'), 0x4c: ('door', 'Capsule'),
        0x4b: ('door', 'Station'), 0x07: ('crate', 'Crate')}
PTR_CLASSES = {0x73, 0x13, 0x72, 0x47, 0x74, 0x75}

LETTER = {0x09: 'H', 0x0b: 'H+', 0x0c: 'M', 0x0d: 'M+', 0x34: 'G', 0x35: 'O', 0x08: 'C'}
SKIP_ROOM = re.compile(r'Demo|Test', re.I)
COL = {'exit': (0, 230, 255), 'secretexit': (255, 200, 0), 'item': (255, 70, 200), 'pellet': (120, 255, 120),
       'secret': (255, 215, 0), 'door': (90, 160, 255), 'crate': (210, 140, 60), 'spawn': (255, 255, 255)}


def font(sz):
    for f in ('arialbd.ttf', 'arial.ttf', 'DejaVuSans-Bold.ttf'):
        try:
            return ImageFont.truetype(f, sz)
        except OSError:
            pass
    return ImageFont.load_default()


def decode_map_auto(rom, p):
    nrows = rom.w(p) // 2
    offs = [rom.w(p + 2 * i) for i in range(nrows)]
    rows = []
    for i, o in enumerate(offs):
        q = p + o
        end = p + offs[i + 1] if i + 1 < nrows else None
        out = []
        while (end is None and len(out) < (len(rows[0]) if rows else 64)) or (end is not None and q < end):
            c = rom.d[q]; q += 1
            if c & 0x80 == 0:
                n = (c & 0x7F) + 1; out += list(rom.d[q:q + n]); q += n
            elif c & 0x40 == 0:
                n = (c & 0x3F) + 1; out += [rom.d[q]] * n; q += 1
            else:
                out += [None] * ((c & 0x3F) + 1)
        rows.append(out)
    w = max(len(r) for r in rows)
    return [r + [None] * (w - len(r)) for r in rows]


def room_names(rom, si, recs, names):
    rooms = [n for n in names[1:] if not SPAWNISH.search(n)]
    if len(rooms) != len(recs):
        rooms = ['Room@%06X' % r[0] for r in recs]
    return {r[0]: rooms[i] for i, r in enumerate(recs)}


def render_room_full(rom, st, r):
    v = build_vram(rom, st, r)
    tiles = tiles_array(v)
    W, H = r['w'], r['h']
    gridA = decode_map(rom, r['maps'][0], H, W, r['word_maps'])
    fg, fm, _ = render_layer(rom, gridA, r['blk'][0], tiles, r['pal'])
    bgp = r['maps'][2] if r['maps'][2] else rom.p(st['gfx'])
    img = np.zeros((H * 16, W * 16, 3), dtype=np.uint8)
    img[:] = md_rgb(r['pal'][(r['vdp'] & 0x3F) if (r['vdp'] >> 8) == 0x87 else 0])
    try:
        gridB = decode_map_auto(rom, bgp)
        bg, bm, _ = render_layer(rom, gridB, r['blk'][2], tiles, r['pal'])
        bh, bw = bg.shape[:2]
        if bh and bw:
            reps = (-(-H * 16 // bh), -(-W * 16 // bw))
            tb = np.tile(bg, (reps[0], reps[1], 1))[:H * 16, :W * 16]
            tm = np.tile(bm, reps)[:H * 16, :W * 16]
            img[tm] = tb[tm]
    except Exception as e:
        print('   bg fail', hex(r['addr']), e)
    img = (img.astype(np.float32) * 0.55).astype(np.uint8)     # dim background so the playfield reads
    img[fm] = fg[fm]
    im = Image.fromarray(img)
    if fm.mean() < 0.02:          # no playfield (shop screens are full-screen menus)
        im = Image.new('RGB', im.size, (40, 40, 52))
        dd = ImageDraw.Draw(im)
        dd.text((12, im.height // 2 - 20), 'menu screen', font=font(28), fill=(200, 200, 220))
    return im


def classify(g, inst, room_set):
    c = g['cls']
    raw = inst['raw']
    for k in range(6, len(raw) - 9, 2):
        v = int.from_bytes(raw[k:k + 4], 'big')
        if v in room_set:
            sx, sy = struct.unpack('>hh', raw[k + 4:k + 8])
            return ('exit', 'Exit', (v, sx, sy))
    if c in PTR_CLASSES:
        return None
    for tbl in (ITEM, SECRET, DOOR):
        if c in tbl:
            return tbl[c] + (None,)
    return None


def build_stage(rom, si, outdir):
    st = stage_desc(rom, si)
    recs, names = room_table(rom, ROOM_TABLES[si])
    stage_name = names[0]
    rname = room_names(rom, si, recs, names)
    room_set = set(rname)
    rname = {k: v for k, v in rname.items() if not SKIP_ROOM.search(v)}
    room_set = set(rname)
    rooms = {}
    for ra in rname:
        r = parse_room(rom, st, ra)
        objs = []
        for g in r['groups']:
            for i in g['inst']:
                k = classify(g, i, room_set)
                if k:
                    objs.append(dict(cat=k[0], label=k[1], x=i['x'], y=i['y'], cls=g['cls'], tgt=k[2]))
        for z in r['zones']:
            raw = z['raw']
            for k in range(0, len(raw) - 7, 2):
                v = int.from_bytes(raw[k:k + 4], 'big')
                if v in room_set:
                    sx, sy = struct.unpack('>hh', raw[k + 4:k + 8])
                    objs.append(dict(cat='exit', label='Maze: correct exit', x=r['w'] * 16 - 24, y=r['h'] * 8,
                                     cls=-1, tgt=(v, sx, sy), maze=True))
                    break
        r['objs_c'] = objs
        r['name'] = rname[ra]
        rooms[ra] = r
    # exits to secret rooms are secret exits
    for r in rooms.values():
        for o in r['objs_c']:
            if o['cat'] == 'exit' and 'secret' in rooms[o['tgt'][0]]['name'].lower() and 'secret' not in r['name'].lower():
                o['cat'] = 'secretexit'

    # ---------- layout ----------
    GAP = 96
    pos = {}
    order = [st['start_room']] + [r[0] for r in recs if r[0] != st['start_room'] and r[0] in rooms]
    comp_roots = []

    def rect(ra, x, y):
        return (x, y, x + rooms[ra]['w'] * 16, y + rooms[ra]['h'] * 16)

    def overlaps(a, pad=48):
        for rb, (bx, by) in pos.items():
            b = rect(rb, bx, by)
            if a[0] < b[2] + pad and a[2] + pad > b[0] and a[1] < b[3] + pad and a[3] + pad > b[1]:
                return True
        return False

    def place_near(ra, x, y, d):
        dx, dy = d
        if (dx, dy) == (0, 0):
            dx, dy = 0, 1
        for step in range(0, 400):
            for cand in ((x + dx * step * 64, y + dy * step * 64),):
                if not overlaps(rect(ra, *cand)):
                    return cand
        return (x, y)

    queue = []
    for root in order:
        if root in pos:
            continue
        if not pos:
            pos[root] = (0, 0)
        else:
            # disconnected component: put below everything
            maxy = max(rect(k, *v)[3] for k, v in pos.items())
            pos[root] = place_near(root, 0, maxy + GAP * 4, (1, 0))
            comp_roots.append(root)
        queue.append(root)
        while queue:
            a = queue.pop(0)
            ax, ay = pos[a]
            A = rooms[a]
            for o in A['objs_c']:
                if o['cat'] not in ('exit', 'secretexit'):
                    continue
                b, sx, sy = o['tgt']
                if b in pos:
                    continue
                ex, ey = o['x'], o['y']
                W, H = A['w'] * 16, A['h'] * 16
                if ex >= W - 64: d = (1, 0)
                elif ex < 64: d = (-1, 0)
                elif ey >= H - 64: d = (0, 1)
                elif ey < 64: d = (0, -1)
                else: d = (0, 1)
                bx = ax + ex - sx + d[0] * GAP
                by = ay + ey - sy + d[1] * GAP
                if d == (0, 1) and not (ey >= H - 64):      # door inside the room: hang target below
                    by = ay + H + GAP
                pos[b] = place_near(b, bx, by, d)
                o['tree'] = True
                queue.append(b)

    minx = min(v[0] for v in pos.values()) - 200
    miny = min(v[1] for v in pos.values()) - 260
    maxx = max(rect(k, *v)[2] for k, v in pos.items()) + 200
    maxy = max(rect(k, *v)[3] for k, v in pos.items()) + 200
    Wt, Ht = maxx - minx, maxy - miny
    scale = 1.0
    if Wt * Ht > 180e6:
        scale = (180e6 / (Wt * Ht)) ** 0.5
    print(f'  {stage_name}: {len(rooms)} rooms, canvas {Wt}x{Ht}, scale {scale:.2f}')

    canvas = Image.new('RGB', (Wt, Ht), (18, 18, 24))
    d = ImageDraw.Draw(canvas)
    f_room = font(40); f_small = font(16); f_title = font(90); f_item = font(18)
    rooms_dir = os.path.join(outdir, 'rooms', stage_name)
    os.makedirs(rooms_dir, exist_ok=True)
    for ra, (x, y) in pos.items():
        r = rooms[ra]
        img = render_room_full(rom, st, r)
        img.save(os.path.join(rooms_dir, '%s.png' % r['name']))
        X, Y = x - minx, y - miny
        canvas.paste(img, (X, Y))
        border = (255, 200, 0) if 'secret' in r['name'].lower() else (200, 200, 220)
        d.rectangle((X - 3, Y - 3, X + img.width + 2, Y + img.height + 2), outline=border, width=4)
        d.text((X, Y - 50), r['name'], font=f_room, fill=border)
    # markers
    for ra, (x, y) in pos.items():
        r = rooms[ra]
        X0, Y0 = x - minx, y - miny
        for o in r['objs_c']:
            X, Y = X0 + o['x'], Y0 + o['y']
            c = COL[o['cat']]
            if o['cat'] == 'pellet':
                d.ellipse((X - 4, Y - 4, X + 4, Y + 4), fill=c, outline=(0, 0, 0))
            elif o['cat'] == 'item':
                d.ellipse((X - 14, Y - 14, X + 14, Y + 14), fill=(0, 0, 0), outline=c, width=4)
                t = LETTER.get(o['cls'], '?')
                tw = d.textlength(t, font=f_item)
                d.text((X - tw / 2, Y - 11), t, font=f_item, fill=c)
            elif o['cat'] == 'secret':
                pts = []
                import math
                for k in range(10):
                    rr = 16 if k % 2 == 0 else 7
                    a = -math.pi / 2 + k * math.pi / 5
                    pts.append((X + rr * math.cos(a), Y + rr * math.sin(a)))
                d.polygon(pts, fill=c, outline=(0, 0, 0))
            elif o['cat'] == 'crate':
                d.rectangle((X - 9, Y - 9, X + 9, Y + 9), outline=c, width=3)
            elif o['cat'] == 'door':
                d.rectangle((X - 12, Y - 28, X + 12, Y + 4), outline=(0, 0, 0), width=6)
                d.rectangle((X - 12, Y - 28, X + 12, Y + 4), outline=c, width=4)
                d.text((X - 12, Y + 6), o['label'], font=f_small, fill=c, stroke_width=2, stroke_fill=(0, 0, 0))
            elif o['cat'] in ('exit', 'secretexit'):
                b, sx, sy = o['tgt']
                bx, by = pos[b][0] - minx + sx, pos[b][1] - miny + sy
                if o.get('tree') or ((X - bx) ** 2 + (Y - by) ** 2) ** 0.5 < 900:
                    d.line((X, Y, bx, by), fill=c, width=4)
                    d.ellipse((bx - 6, by - 6, bx + 6, by + 6), fill=(255, 255, 255), outline=c, width=3)
                d.rectangle((X - 10, Y - 20, X + 10, Y + 10), fill=c, outline=(0, 0, 0), width=2)
                d.text((X + 14, Y - 20), ('correct maze exit -> ' if o.get('maze') else '-> ') + rooms[b]['name'], font=f_small, fill=c,
                       stroke_width=2, stroke_fill=(0, 0, 0))
    for root in comp_roots:
        x, y = pos[root]
        d.text((x - minx, y - miny - 110), 'Not linked from the main path by any exit (entered by game logic)',
               font=font(34), fill=(255, 200, 0))
    d.text((40, 40), stage_name, font=f_title, fill=(255, 255, 255))
    draw_legend(d, 40, 150)
    if scale < 1:
        canvas = canvas.resize((int(Wt * scale), int(Ht * scale)), Image.LANCZOS)
    canvas.save(os.path.join(outdir, '%d_%s.png' % (si + 1, stage_name)), optimize=True)
    return dict(stage=stage_name, rooms=len(rooms), size=canvas.size)


def draw_legend(d, x, y):
    f = font(22)
    items = [('exit', 'Exit to the named room (line = to arrival point)'), ('secretexit', 'Exit to a secret room'),
             ('secret', 'Hidden collectible (invisible)'), ('item', 'Item: H heart tank, M health, G gem, O orb, C chicken'),
             ('pellet', 'Energy pellet'), ('door', 'Door: shop / gate / capsule'), ('crate', 'Breakable crate')]
    d.rectangle((x - 10, y - 10, x + 520, y + 34 * len(items) + 5), fill=(0, 0, 0), outline=(120, 120, 120))
    for k, (cat, txt) in enumerate(items):
        yy = y + k * 34
        d.rectangle((x, yy, x + 24, yy + 24), fill=COL[cat])
        d.text((x + 36, yy), txt, font=f, fill=(255, 255, 255))


if __name__ == '__main__':
    rom = Rom(sys.argv[1])
    out = sys.argv[2]
    os.makedirs(out, exist_ok=True)
    stages = [int(s) for s in sys.argv[3].split(',')] if len(sys.argv) > 3 else [0, 1, 2, 4, 5, 6]
    for si in stages:
        print(build_stage(rom, si, out))
