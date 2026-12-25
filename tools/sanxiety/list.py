"""Lists what the spawn scripts bring into each stage: python tools/sanxiety/list.py <original.gen> [stage hex]
Stage record $30F50 + 4 * stage / 2 (word $10: its scroll boxes, 12 bytes each: left, right, script, ..). Script words:
$80xx = command (1 parameter word for those in PAR, $8000 / $8016 without); else an object: type (+$2000: an HP word follows,
+$4000: a word with the item it drops), types from $16 on have a state (+ a word for the states 1, 3, $A), then the place (its kind:
0-3 words). Items 2..$14 are the objects $1026 + n; helpers are $C.. $14 (count $20DE + n - $C)."""
import struct
import sys
D = open(sys.argv[1], 'rb').read()
NAMES = {2: 'item1028', 4: 'item102A', 6: 'item102C', 8: 'item102E', 0xA: 'item1030', 0xC: 'HELPER0', 0xE: 'HELPER1', 0x10: 'HELPER2',
         0x12: 'HELPER3', 0x14: 'HELPER4'}
PAR = {0x02, 0x04, 0x06, 0x0A, 0x0C, 0x0E, 0x10, 0x12, 0x14, 0x1A}
PLACE = {0: 0, 2: 3, 4: 3, 6: 2, 8: 2, 0xA: 1, 0xC: 1, 0xE: 2}


def w(a):
    return struct.unpack('>H', D[a:a + 2])[0]


def rel(v):
    return 0x38000 + v - (v >> 15 << 16)


def script(a):
    """yields (object type, drop or None, HP or None)"""
    while True:
        v = w(a); a += 2
        if v & 0x8000:
            if v == 0x8000:
                return
            a += 2 * ((v & 0x7FFF) in PAR)
            continue
        st = None
        if v >= 0x16:
            st = w(a); a += 2
            if st in (1, 3, 0xA):
                a += 2
        kind = w(rel(w(a))); a += 2
        a += 2 * PLACE[kind]
        hp = drop = None
        if v & 0x2000:
            hp = w(a); a += 2
        if v & 0x4000:
            drop = w(a); a += 2
        yield v & 0x8FFF, drop, hp


def boxes(stage):
    a = rel(w(struct.unpack('>I', D[0x30F50 + 2 * stage:0x30F54 + 2 * stage])[0] + 0x10))
    while w(a) != 0x8000:
        yield (w(a + 4) << 16 | w(a + 6))
        a += 12


for s in ([int(sys.argv[2], 16)] if len(sys.argv) > 2 else range(0, 0x38, 2)):
    items, foes = [], {}
    for b in dict.fromkeys(boxes(s)):
        try:
            for t, drop, hp in script(b):
                if t < 0x16:
                    items.append(NAMES.get(t, hex(t)))
                else:
                    foes[t] = foes.get(t, 0) + 1
                if drop is not None:
                    items.append('drop ' + NAMES.get(drop, hex(drop)))
        except (KeyError, struct.error) as e:
            print(f'  {s:x}: script {b:x} not understood ({e})')
    print(f'{s:02x}: items {", ".join(items)} | enemies {" ".join(f"{t:x}x{n}" for t, n in sorted(foes.items()))}')
