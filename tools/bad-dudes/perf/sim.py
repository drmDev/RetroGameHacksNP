"""Run Bad Dudes code on RAM snapshots in a 6502 emulator (py65) to compare two ROMs.

Snapshots come from snaps.lua (BizHawk): per record 2 bytes (banks read at $9FFF/$BFFF) + 2 KiB
RAM, taken just before the instruction at SNAP_PC. run() executes from a PC until another PC,
with MMC3 R6/R7 bank switching; PPU/APU writes are logged (none expected in the sprite build).
"""
import os
import sys

try:
    from py65.devices.mpu6502 import MPU
except ImportError:
    sys.path.insert(0, os.environ.get('PY65', ''))
    from py65.devices.mpu6502 import MPU


class Mem:
    def __init__(self, rom, ram, b6, b7):
        nprg = rom[4] * 0x4000
        prg = rom[16:16 + nprg]
        self.banks = [prg[i:i + 0x2000] for i in range(0, nprg, 0x2000)]
        self.ram = bytearray(ram)
        self.r = [0, 0, 0, 0, 0, 0, b6, b7]
        self.sel = 0
        self.io = []
        self.reads = set()

    def __getitem__(self, a):
        if a < 0x2000:
            return self.ram[a & 0x7FF]
        if a < 0x8000:
            return 0
        if a < 0xA000:
            return self.banks[self.r[6]][a - 0x8000]
        if a < 0xC000:
            return self.banks[self.r[7]][a - 0xA000]
        if a < 0xE000:
            return self.banks[-2][a - 0xC000]
        return self.banks[-1][a - 0xE000]

    def __setitem__(self, a, v):
        if a < 0x2000:
            self.ram[a & 0x7FF] = v
        elif a < 0x8000:
            self.io.append((a, v))
        elif a < 0xA000:
            if a & 1:
                self.r[self.sel & 7] = v
            else:
                self.sel = v
        # other MMC3 registers: ignored


def bank_of(v):
    return {0x94: 0}.get(v, v)


def snapshots(fn):
    data = open(fn, 'rb').read()
    rec = 2 + 0x800
    for i in range(0, len(data) - rec + 1, rec):
        yield bank_of(data[i]), bank_of(data[i + 1]), data[i + 2:i + rec]


def run(rom, snap, start, stop, max_steps=200000, prof=None):
    """prof: dict to add cycles per (R7 bank, PC) into."""
    b6, b7, ram = snap
    mem = Mem(rom, ram, b6, b7)
    mem.ram[0x04CD] = 0     # HUD IRQ flag: the original bank switch waits for the NMI to clear it
    cpu = MPU(memory=mem, pc=start)
    cpu.sp = 0xEF
    steps = 0
    while cpu.pc != stop:
        if prof is not None:
            pc = cpu.pc
            key = (mem.r[6] if pc < 0xA000 else mem.r[7] if pc < 0xC000 else -1, pc)
            c0 = cpu.processorCycles
            cpu.step()
            prof[key] = prof.get(key, 0) + cpu.processorCycles - c0
        else:
            cpu.step()
        steps += 1
        if steps > max_steps:
            raise RuntimeError('runaway at $%04X' % cpu.pc)
    return mem, cpu.processorCycles
