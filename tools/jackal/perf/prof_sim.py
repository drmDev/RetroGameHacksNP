"""Cycles per region of a ROM's code between two PCs on snapshots (py65).
usage: python prof_sim.py <rom> <snap.bin> START STOP [N]"""
import sys
import sim
from py65.devices.mpu6502 import MPU
rom = open(sys.argv[1], 'rb').read()
start, stop = int(sys.argv[3], 16), int(sys.argv[4], 16)
n = int(sys.argv[5]) if len(sys.argv) > 5 else 300
acc = {}; cnt = {}; frames = 0
for i, (bank, ram) in enumerate(sim.snapshots(sys.argv[2])):
    if i >= n:
        break
    m = sim.Mem(rom, ram, bank); c = MPU(memory=m, pc=start); c.sp = 0xF0
    while not (c.pc == stop and c.sp == 0xF0):
        pc = c.pc; c0 = c.processorCycles; c.step()
        k = (m.bank if 0x8000 <= pc < 0xC000 else 7, pc)
        acc[k] = acc.get(k, 0) + c.processorCycles - c0; cnt[k] = cnt.get(k, 0) + 1
    frames += 1
for k in sorted(acc):
    if acc[k] / frames >= 15:
        print('b%d:%04X %7.1f cyc/frame  %6.2f exec/frame' % (k[0], k[1], acc[k] / frames, cnt[k] / frames))
