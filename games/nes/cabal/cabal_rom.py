"""Shared by the Cabal build scripts: loading the ROM, patching bytes, and the extra PRG banks.

Banks 4-7 don't exist in the original (128 KiB PRG). grow() adds them: header byte 4 08 -> 10, four
zero-filled banks whose last page is the bank-switch page $FF98-$FFFF of bank 1 with its NMI mask
FC -> F8 (so that an NMI selects bank 0 from banks 4-7 too), and an RTI at $FF97 as IRQ vector.
Still, code in them must not be interrupted by an NMI: $A5D0 would then switch banks under itself.
Bank 4 holds the AI partner, bank 5 the stage select. Each patch that needs a bank does the same
grow(), and sparse_ips() leaves out the zeros, so the patches never touch each other's bank.
"""
import os
import sys
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools', 'common'))
import ips  # noqa: E402

CRC_ORIGINAL = 0x4D5F2EB0
BANK = 0x8000
SIZE = 0x10 + 4 * BANK


def offset(bank, addr):
    return 0x10 + bank * BANK + addr - 0x8000


def load(path):
    rom = bytearray(open(path, 'rb').read())
    if zlib.crc32(rom) != CRC_ORIGINAL:
        sys.exit(f'Expected Cabal (USA).nes with CRC32 {CRC_ORIGINAL:08X}, got {zlib.crc32(rom):08X}.')
    return rom


def save(path, rom):
    open(path, 'wb').write(rom)
    print(f'{path}: CRC32 {zlib.crc32(rom):08X}')


def replace(rom, bank, addr, old, new):
    o, old, new = offset(bank, addr), bytes.fromhex(old), bytes.fromhex(new)
    assert len(old) == len(new)
    if rom[o:o + len(old)] != old:
        sys.exit(f'bank {bank} ${addr:04X}: unexpected bytes {rom[o:o + len(old)].hex(" ")}')
    rom[o:o + len(new)] = new


def grow(rom):
    if len(rom) == SIZE + 4 * BANK:
        return
    assert len(rom) == SIZE and rom[4] == 8
    page = bytearray(rom[offset(1, 0xFF98):offset(2, 0x8000)])
    mask = b'\xA5\x03\x29\xFC\xA8'  # LDA $03 / AND #$FC / TAY in the NMI
    assert page.count(mask) == 1 and page[-4:-2] == b'\xEE\xFF'
    page[page.index(mask) + 3] = 0xF8
    page[-2:] = b'\x97\xFF'
    rom[4] = 16
    rom += (bytes(0x7F97) + b'\x40' + page) * 4


def put_code(rom, bank, code):
    grow(rom)
    o = offset(bank, 0x8000)
    assert len(code) < 0x7F00 and not any(rom[o:o + 0x7F97])
    rom[o:o + len(code)] = code


def sparse_ips(original, rom):
    """IPS that skips the zeros of the added banks; patchers fill the gaps with zeros."""
    patch = ips.make(original + bytes(len(rom) - len(original)), rom)
    assert ips.apply(original, patch) == rom
    return patch
