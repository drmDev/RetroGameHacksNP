"""Patch the 81CC30/809B6B/8194FD S-CPU hooks of make_ssw_sa1.py into a played build (5FCA2185
layout) so its play-test states load: each stub copies an existing remote hook's SA-1 side."""
import sys
SITES={0x82C60A,0x82C6C0,0x82C739,0x82DEB8,0x9FC077,0x9FC803,0x9FD135,0x9FD216,0x9FD267,0x9FE10D,0x9FF023,0x9FF1EF}
src, dst = sys.argv[1], sys.argv[2]
d = bytearray(open(src, 'rb').read())
def off(a): return ((a >> 16) & 0x7F) * 0x8000 + (a & 0x7FFF)
def stub_of(hook):
    t = int.from_bytes(d[off(hook) + 1:off(hook) + 4], 'little')
    blk = bytes(d[off(t):off(t) + 300])
    return blk
def sa_part(blk, s_len):
    # prologue (12) + S text (s_len) then SA-1 part up to the next hook prologue
    rest = blk[12 + s_len:]
    end = rest.index(bytes.fromhex('08e22048af000000'))
    return rest[:end]
free = [0xA0F300]
while d[off(free[0]):off(free[0])+256] != b'\xff'*256: free[0] += 16
def add(addr, old, s_text, model, model_s_len, model_addr, bank_from=None, bank_to=None):
    sa = sa_part(stub_of(model), model_s_len)
    a_old = bytes([0xA9, model_addr & 0xFF, (model_addr >> 8) & 0xFF])
    assert sa.count(a_old) == 1
    sa = sa.replace(a_old, bytes([0xA9, addr & 0xFF, (addr >> 8) & 0xFF]))
    if bank_from:
        assert sa.count(bank_from) == 1; sa = sa.replace(bank_from, bank_to)
    s = bytes.fromhex('08e22048af000000d0') + bytes([2 + len(s_text)]) + bytes.fromhex('6828') + s_text + sa
    o = off(free[0]); assert d[o:o + len(s)] == b'\xff' * len(s)
    d[o:o + len(s)] = s
    j = bytes([0x5C, free[0] & 0xFF, (free[0] >> 8) & 0xFF, free[0] >> 16])
    o = off(addr); assert d[o:o + len(old)] == old, hex(addr)
    d[o:o + len(old)] = j + b'\xEA' * (len(old) - 4)
    free[0] += (len(s) + 15) & ~15

add(0x9FD25E, bytes.fromhex('a9f2002259ce80'), bytes.fromhex('a9f200 2259ce80 5c65d29f'.replace(' ','')), 0x81D546, 8, 0xD546,
    bytes.fromhex('a98101'), bytes.fromhex('a99f01'))
add(0x9FC7F3, bytes.fromhex('e220a90b'), bytes.fromhex('e220a90b5cf7c79f'), 0x81D546, 8, 0xD546,
    bytes.fromhex('a98101'), bytes.fromhex('a99f01'))
n = 0
for l in open('games/snes/ssw-original/sa1_lowram.txt'):
    if l.startswith('#'): continue
    f = l.split()
    a = int(f[0], 16); b = bytes.fromhex(''.join(f[1:4]))
    o = off(a)
    if d[o:o+3] == b and a in SITES:
        v = int.from_bytes(b[1:3], 'little') + 0x6000
        d[o+1:o+3] = v.to_bytes(2, 'little'); n += 1
print('sites', n)
open(dst, 'wb').write(d)
print('ok')
