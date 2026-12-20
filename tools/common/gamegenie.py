"""Decode Game Genie codes to CPU address, new value and (8-letter NES codes) compare value.

Usage: python gamegenie.py CODE [CODE ...]
  NES: 6 or 8 letters from APZLGITYEOXUKSVN (e.g. PEETLIAA)
  SNES: XXXX-XXXX hex-like codes from DF4709156BC8A23E (e.g. DD62-3B1D)

NES codes patch $8000-$FFFF; in a bank-switched game the same address exists in every bank that
maps there, and the compare byte (8 letters) picks the bank. Find the ROM offset by searching each
bank for the compare value at that address, or disassemble the fixed bank first.
"""
import sys

NES = 'APZLGITYEOXUKSVN'
SNES = 'DF4709156BC8A23E'


def nes(code):
    n = [NES.index(c) for c in code.upper()]
    addr = 0x8000 | ((n[3] & 7) << 12) | ((n[5] & 7) << 8) | ((n[4] & 8) << 8) \
        | ((n[2] & 7) << 4) | ((n[1] & 8) << 4) | (n[4] & 7) | (n[3] & 8)
    if len(n) == 6:
        return addr, ((n[1] & 7) << 4) | ((n[0] & 8) << 4) | (n[0] & 7) | (n[5] & 8), None
    val = ((n[1] & 7) << 4) | ((n[0] & 8) << 4) | (n[0] & 7) | (n[7] & 8)
    cmp = ((n[7] & 7) << 4) | ((n[6] & 8) << 4) | (n[6] & 7) | (n[5] & 8)
    return addr, val, cmp


def snes(code):
    bits = 0
    for c in code.upper().replace('-', ''):
        bits = (bits << 4) | SNES.index(c)
    val, s = bits >> 24, bits & 0xFFFFFF
    # scrambled ijklqrst opabcduv wxefghmn -> abcdefgh ijklmnop qrstuvwx
    src = 'ijklqrstopabcduvwxefghmn'
    addr = 0
    for i, ch in enumerate(src):
        if s >> (23 - i) & 1:
            addr |= 1 << (23 - (ord(ch) - ord('a')))
    return addr, val, None


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for code in sys.argv[1:]:
        c = code.upper().replace('-', '')
        if len(c) in (6, 8) and all(ch in NES for ch in c):
            addr, val, cmp = nes(c)
            extra = f' if ${cmp:02X}' if cmp is not None else ''
            print(f'{code}: NES ${addr:04X} = ${val:02X}{extra}')
        elif len(c) == 8:
            addr, val, _ = snes(c)
            print(f'{code}: SNES ${addr:06X} = ${val:02X}')
        else:
            print(f'{code}: not a NES or SNES Game Genie code')


if __name__ == '__main__':
    main()
