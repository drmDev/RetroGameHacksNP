"""MMC3 (8 KiB bank) disassembler for Bad Dudes.

usage: python tools/bad-dudes/dis.py <rom.nes> <cpu addr hex> <count> [8k bank]
  $C000-$FFFF is always banks 14/15. Below $C000 give the 8 KiB bank mapped at the
  address (R6 at $8000, R7 at $A000); each bank's last byte holds its own number.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'common'))
from d6502 import disasm  # noqa: E402


def window(rom, addr, bank=None):
    prg = rom[16:16 + rom[4] * 0x4000]
    if addr >= 0xC000:
        return prg[-0x4000:], 0xC000
    base = addr & 0xE000
    if bank is None:
        raise SystemExit('give the 8 KiB bank mapped at $%04X' % base)
    return prg[bank * 0x2000:(bank + 1) * 0x2000], base


if __name__ == '__main__':
    rom = open(sys.argv[1], 'rb').read()
    addr = int(sys.argv[2], 16)
    count = int(sys.argv[3])
    bank = int(sys.argv[4]) if len(sys.argv) > 4 else None
    mem, base = window(rom, addr, bank)
    for pc, b, t in disasm(mem, base, addr, count):
        print(f'{pc:04X}  {b.hex(" ").upper():9} {t}')
