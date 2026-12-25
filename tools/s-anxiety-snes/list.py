"""Lists what the spawn scripts bring into each stage: python tools/s-anxiety-snes/list.py <original.sfc> [stage hex]
Stage record: pointer (3 bytes) at $80:8300 + 3 * stage / 2; its word $10 = the scroll boxes in bank $80, 11 bytes each: left, right,
script (3 bytes), .. Script words: $80xx = command (1 parameter word for those in PAR), else an object: type (+$2000: an HP word
follows, +$4000: a word with the item it drops), types from $16 on have a state (+ a word for the states 1, 3, $A), then the place
(a pointer into bank $80 to its kind: 0-3 words). Same format as the Mega Drive game (tools/sanxiety/list.py)."""
import sys
D = open(sys.argv[1], 'rb').read()
NAMES = {2: 'item1028', 4: 'item102A', 6: 'item102C', 8: 'item102E', 0xA: 'item1030', 0xC: 'HELPER0', 0xE: 'HELPER1', 0x10: 'HELPER2',
         0x12: 'HELPER3', 0x14: 'HELPER4'}
PAR = {0x02, 0x04, 0x06, 0x0A, 0x0C, 0x0E, 0x10, 0x12, 0x14, 0x1A}
PLACE = {0: 0, 2: 3, 4: 3, 6: 2, 8: 2, 0xA: 1, 0xC: 1, 0xE: 2}


def w(a, n=2):
    o = ((a >> 16) & 0x7F) * 0x8000 + (a & 0x7FFF)
    return int.from_bytes(D[o:o + n], 'little')


def script(a):
    """yields (object type, drop or None, HP or None)"""
    while True:
        v = w(a); a += 2
        if v & 0x8000:
            if v == 0x8000:
                return
            a += 2 * ((v & 0x7FFF) in PAR)
            continue
        if v & 0xFFF >= 0x16:
            st = w(a); a += 2
            if st in (1, 3, 0xA):
                a += 2
        a, kind = a + 2, w(0x800000 | w(a))
        a += 2 * PLACE[kind]
        hp = drop = None
        if v & 0x2000:
            hp = w(a); a += 2
        if v & 0x4000:
            drop = w(a); a += 2
        yield v & 0x8FFF, drop, hp


def boxes(stage):
    a = 0x800000 | w(w(0x808300 + 3 * stage // 2, 3) + 0x10)
    while w(a) != 0x8000:
        yield w(a + 4, 3)
        a += 11


if __name__ == '__main__':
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
            except (KeyError, IndexError) as e:
                print(f'  {s:x}: script {b:x} not understood ({e!r})')
        print(f'{s:02x}: items {", ".join(items)} | enemies {" ".join(f"{t:x}x{n}" for t, n in sorted(foes.items()))}')
