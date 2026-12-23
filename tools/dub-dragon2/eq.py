"""eq.py <a/eq.bin> <b/eq.bin>: compares two eq.lua dumps in the gameplay variables (objects, camera, area, lives, health).
Scratch bytes and the sprite buffer differ from build to build because the snapshot lands at another point of the frame."""
import sys
a, b = (open(p, 'rb').read() for p in sys.argv[1:3])
G = [x + i for x in (0x3C, 0x43, 0x4A, 0x63, 0x77, 0x80, 0x92, 0x9B, 0xAD, 0xB6, 0x359, 0x361, 0x41E) for i in range(4)]
G += [0x34, 0x422, 0x423, 0x432, 0x433, 0xD0, 0xD1, 0xD2, 0xD3]
n = min(len(a), len(b)) // 2048
bad = [(16 * (k + 1), [f'{g:03X}' for g in G if a[k*2048+g] != b[k*2048+g]]) for k in range(n)]
bad = [x for x in bad if x[1]]
print(f'{n} snapshots, {len(bad)} differ in gameplay', *bad[:3], sep='\n  ')
