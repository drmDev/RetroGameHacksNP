"""Run Jackal code on RAM snapshots in a 6502 emulator (py65) to compare two ROMs.

UNROM: $8000-$BFFF is bank (last value written to $8000-$FFFF) & 7, $C000- is bank 7.
Snapshots (snaps.lua): per record 1 byte (bank, $27) + 2 KiB RAM, taken before SNAP_PC.
Reads of I/O return 0 ($2002: $80); writes are logged ((addr, value) list) so both ROMs can be compared.
"""
from py65.devices.mpu6502 import MPU


class Mem:
    def __init__(self, rom, ram, bank):
        prg = rom[16:16 + 8 * 0x4000]
        self.banks = [prg[i:i + 0x4000] for i in range(0, len(prg), 0x4000)]
        self.ram = bytearray(ram)
        self.bank = bank
        self.io = []

    def __getitem__(self, a):
        if a < 0x2000:
            return self.ram[a & 0x7FF]
        if a < 0x8000:
            return 0x80 if a == 0x2002 else 0   # $2002: in vblank (screen-change waits)
        if a < 0xC000:
            return self.banks[self.bank][a - 0x8000]
        return self.banks[7][a - 0xC000]

    def __setitem__(self, a, v):
        if a < 0x2000:
            self.ram[a & 0x7FF] = v
        elif a < 0x8000:
            self.io.append((a, v))
        else:
            self.bank = v & 7


def snapshots(fn):
    data = open(fn, 'rb').read()
    rec = 1 + 0x800
    for i in range(0, len(data) - rec + 1, rec):
        yield data[i], data[i + 1:i + rec]


def run(rom, snap, start, stop, sp=0xF0, regs=None, max_steps=400000):
    """Run from start until PC == stop at the same stack depth. Returns (mem, cpu, cycles)."""
    bank, ram = snap
    mem = Mem(rom, ram, bank)
    cpu = MPU(memory=mem, pc=start)
    cpu.sp = sp
    if regs:
        cpu.a, cpu.x, cpu.y, cpu.p = regs
    c0 = cpu.processorCycles
    for _ in range(max_steps):
        if cpu.pc == stop and cpu.sp == sp:
            return mem, cpu, cpu.processorCycles - c0
        cpu.step()
    raise RuntimeError('no stop at $%04X from $%04X' % (stop, start))
