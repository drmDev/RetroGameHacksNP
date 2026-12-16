"""6502 disassembler for iNES ROMs.

usage: python d6502.py <rom.nes> <cpu addr hex> <count> [prg bank]
  NROM-128 mirrors its 16 KiB at $8000 and $C000; for bigger ROMs give the
  16 KiB PRG bank that is mapped at the address (default: last bank for
  $C000-$FFFF, bank 0 for $8000-$BFFF).
"""
import sys

OPS = {}
def _def(mn, mode, codes):
    for c in codes.split():
        OPS[int(c, 16)] = (mn, mode)

# mode: imp acc imm zp zpx zpy abs abx aby ind izx izy rel
for mn, table in {
    'ORA': '09 imm 05 zp 15 zpx 0D abs 1D abx 19 aby 01 izx 11 izy',
    'AND': '29 imm 25 zp 35 zpx 2D abs 3D abx 39 aby 21 izx 31 izy',
    'EOR': '49 imm 45 zp 55 zpx 4D abs 5D abx 59 aby 41 izx 51 izy',
    'ADC': '69 imm 65 zp 75 zpx 6D abs 7D abx 79 aby 61 izx 71 izy',
    'SBC': 'E9 imm E5 zp F5 zpx ED abs FD abx F9 aby E1 izx F1 izy',
    'CMP': 'C9 imm C5 zp D5 zpx CD abs DD abx D9 aby C1 izx D1 izy',
    'LDA': 'A9 imm A5 zp B5 zpx AD abs BD abx B9 aby A1 izx B1 izy',
    'STA': '85 zp 95 zpx 8D abs 9D abx 99 aby 81 izx 91 izy',
    'LDX': 'A2 imm A6 zp B6 zpy AE abs BE aby',
    'LDY': 'A0 imm A4 zp B4 zpx AC abs BC abx',
    'STX': '86 zp 96 zpy 8E abs',
    'STY': '84 zp 94 zpx 8C abs',
    'CPX': 'E0 imm E4 zp EC abs',
    'CPY': 'C0 imm C4 zp CC abs',
    'BIT': '24 zp 2C abs',
    'ASL': '0A acc 06 zp 16 zpx 0E abs 1E abx',
    'LSR': '4A acc 46 zp 56 zpx 4E abs 5E abx',
    'ROL': '2A acc 26 zp 36 zpx 2E abs 3E abx',
    'ROR': '6A acc 66 zp 76 zpx 6E abs 7E abx',
    'INC': 'E6 zp F6 zpx EE abs FE abx',
    'DEC': 'C6 zp D6 zpx CE abs DE abx',
    'JMP': '4C abs 6C ind',
    'JSR': '20 abs',
}.items():
    t = table.split()
    for i in range(0, len(t), 2):
        OPS[int(t[i], 16)] = (mn, t[i + 1])
for mn, c in [('BPL', '10'), ('BMI', '30'), ('BVC', '50'), ('BVS', '70'),
              ('BCC', '90'), ('BCS', 'B0'), ('BNE', 'D0'), ('BEQ', 'F0')]:
    OPS[int(c, 16)] = (mn, 'rel')
for mn, c in [('BRK', '00'), ('RTI', '40'), ('RTS', '60'), ('PHP', '08'), ('PLP', '28'),
              ('PHA', '48'), ('PLA', '68'), ('DEY', '88'), ('TAY', 'A8'), ('INY', 'C8'),
              ('INX', 'E8'), ('CLC', '18'), ('SEC', '38'), ('CLI', '58'), ('SEI', '78'),
              ('TYA', '98'), ('CLV', 'B8'), ('CLD', 'D8'), ('SED', 'F8'), ('TXA', '8A'),
              ('TXS', '9A'), ('TAX', 'AA'), ('TSX', 'BA'), ('DEX', 'CA'), ('NOP', 'EA')]:
    OPS[int(c, 16)] = (mn, 'imp')
SIZE = {'imp': 1, 'acc': 1, 'imm': 2, 'zp': 2, 'zpx': 2, 'zpy': 2, 'izx': 2, 'izy': 2,
        'rel': 2, 'abs': 3, 'abx': 3, 'aby': 3, 'ind': 3}
FMT = {'imp': '', 'acc': 'A', 'imm': '#${:02X}', 'zp': '${:02X}', 'zpx': '${:02X},X',
       'zpy': '${:02X},Y', 'izx': '(${:02X},X)', 'izy': '(${:02X}),Y', 'abs': '${:04X}',
       'abx': '${:04X},X', 'aby': '${:04X},Y', 'ind': '(${:04X})'}


def disasm(mem, base, pc, count):
    """mem: bytes mapped at cpu address base. Yields (pc, bytes, text)."""
    for _ in range(count):
        o = pc - base
        if o >= len(mem):
            return
        op = mem[o]
        if op not in OPS:
            yield pc, mem[o:o + 1], f'.db ${op:02X}'
            pc += 1
            continue
        mn, mode = OPS[op]
        n = SIZE[mode]
        b = mem[o:o + n]
        if mode == 'rel':
            d = b[1] - 256 if b[1] > 127 else b[1]
            arg = f'${(pc + 2 + d) & 0xFFFF:04X}'
        elif n == 2:
            arg = FMT[mode].format(b[1])
        elif n == 3:
            arg = FMT[mode].format(b[1] | b[2] << 8)
        else:
            arg = FMT[mode]
        yield pc, b, f'{mn} {arg}'.rstrip()
        pc += n


def prg_window(rom, addr, bank=None):
    prg_n = rom[4]
    prg = rom[16:16 + prg_n * 0x4000]
    if bank is None:
        bank = 0 if addr < 0xC000 or prg_n == 1 else prg_n - 1
    base = 0x8000 if addr < 0xC000 else 0xC000
    return prg[bank * 0x4000:(bank + 1) * 0x4000], base


if __name__ == '__main__':
    rom = open(sys.argv[1], 'rb').read()
    addr = int(sys.argv[2], 16)
    count = int(sys.argv[3])
    bank = int(sys.argv[4]) if len(sys.argv) > 4 else None
    mem, base = prg_window(rom, addr, bank)
    for pc, b, t in disasm(mem, base, addr, count):
        print(f'{pc:04X}  {b.hex(" ").upper():9} {t}')
