"""Run Silkworm's frame routine ($C87C) on RAM snapshots (snaps.lua) in py65. MMC1: PRG bank = 5 serial writes to $E000+."""
from py65.devices.mpu6502 import MPU
REC = 0x800


class Mem:
    def __init__(self, rom, ram):
        prg = rom[16:16 + 0x20000]
        self.banks = [prg[i:i + 0x4000] for i in range(0, 0x20000, 0x4000)]
        self.ram = bytearray(ram)
        self.bank = ram[0x36] & 7
        self.sh, self.n, self.io, self.reads = 0, 0, [], set()

    def __getitem__(self, a):
        if a < 0x2000:
            return self.ram[a & 0x7FF]
        if a >= 0xC000:
            return self.banks[7][a - 0xC000]
        if a >= 0x8000:
            return self.banks[self.bank][a - 0x8000]
        return 0xC0 if a == 0x2002 else 0     # vertical blank / sprite 0 hit: no wait hangs

    def __setitem__(self, a, v):
        if a < 0x2000:
            self.ram[a & 0x7FF] = v
        elif a < 0x8000:
            self.io.append((a, v))
        else:
            if v & 0x80:
                self.sh = self.n = 0
                return
            self.sh |= (v & 1) << self.n
            self.n += 1
            if self.n == 5:
                if a >= 0xE000:
                    self.bank = self.sh & 7
                self.sh = self.n = 0


def snapshots(fn):
    data = open(fn, 'rb').read()
    return [data[i:i + REC] for i in range(0, len(data) - REC + 1, REC)]


def run(rom, ram, start=0xC87C, prof=None, limit=120000):
    """JSR start; returns (mem, cycles). prof: dict (bank, pc) -> cycles."""
    mem = Mem(rom, ram)
    cpu = MPU(memory=mem, pc=start)
    cpu.sp = 0xF0
    mem.ram[0x1F1], mem.ram[0x1F2] = 0xFF, 0x01      # returns to $0200
    c0 = cpu.processorCycles
    while cpu.pc != 0x200:
        if prof is None:
            cpu.step()
        else:
            k, c = (7 if cpu.pc >= 0xC000 else mem.bank, cpu.pc), cpu.processorCycles
            cpu.step()
            prof[k] = prof.get(k, 0) + cpu.processorCycles - c
        if cpu.processorCycles - c0 > limit:
            raise RuntimeError('no return, pc $%04X' % cpu.pc)
    return mem, cpu.processorCycles - c0
