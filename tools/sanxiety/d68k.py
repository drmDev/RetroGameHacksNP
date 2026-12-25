"""Disassembles the ROM (68000, needs `pip install capstone`).
  python tools/sanxiety/d68k.py <rom> <start hex> <end hex>
Undecodable words are printed as dc.w. The game's code is compiled: a4 = $FF0000 (data), a3 = $38000 (code base)."""
import sys, struct, capstone
md = capstone.Cs(capstone.CS_ARCH_M68K, capstone.CS_MODE_M68K_000)
def dis(d, a, e):
    while a < e:
        i = next(md.disasm(d[a:a + 10], a, 1), None)
        if i is None or i.mnemonic.startswith('dc'):
            yield a, 2, 'dc.w $%04x' % struct.unpack('>H', d[a:a + 2]); a += 2; continue
        yield a, i.size, (i.mnemonic + ' ' + i.op_str).strip(); a += i.size
if __name__ == '__main__':
    d = open(sys.argv[1], 'rb').read()
    for a, n, t in dis(d, int(sys.argv[2], 16), int(sys.argv[3], 16)):
        print('%06x  %-20s %s' % (a, d[a:a + n].hex(), t))
