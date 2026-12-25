"""6502 disassembly of Cabal (USA): python tools/cabal/dis.py <cpu addr hex> <count> [32 KiB bank, default 0]"""
import os
import sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
sys.path.insert(0, os.path.join(ROOT, 'tools', 'common'))
import d6502

rom = open(os.path.join(ROOT, 'games', 'nes', 'cabal', 'Cabal (USA).nes'), 'rb').read()[16:]
bank = int(sys.argv[3]) if len(sys.argv) > 3 else 0
for pc, b, t in d6502.disasm(rom[bank * 0x8000:(bank + 1) * 0x8000], 0x8000, int(sys.argv[1], 16), int(sys.argv[2])):
    print(f'{pc:04X}  {b.hex(" ").upper():9} {t}')
