"""Make a copy of Super Star Wars (USA) (Rev 1) whose title (START GAME) goes straight to stage n,
for tracing and play recordings of the later stages (the original has no stage select). Only
the scene dispatcher's title entry changes ($80:9D4A: 0A 20 -> 00 07, the opening crawl):
it gets the scene that follows the stage before n, as the SA-1 build's stage select does, so
the code is the original's byte for byte and traces of it seed the code map as they are.

usage: python stage_rom.py <original.sfc> <stage 1-15> [out.sfc]
       (default out: orig_stage<n>.sfc next to the original)
"""
import os
import sys

STAGES = [(0x04, 0x10), (0x0E, 0x04), (0x04, 0x0B), (0x04, 0x01), (0x04, 0x09), (0x04, 0x0A),
          (0x0E, 0x05), (0x04, 0x0D), (0x04, 0x0C), (0x04, 0x0E), (0x04, 0x00), (0x04, 0x11),
          (0x04, 0x12), (0x0E, 0x14), (0x10, 0x06)]
TABLE = 0x1D4A      # file offset of $80:9D4A

src, n = sys.argv[1], int(sys.argv[2])
out = sys.argv[3] if len(sys.argv) > 3 else os.path.join(os.path.dirname(os.path.abspath(src)), f'orig_stage{n}.sfc')
rom = bytearray(open(src, 'rb').read())
assert rom[TABLE:TABLE + 4] == bytes([0x0A, 0x20, 0x00, 0x07]), 'not Super Star Wars (USA) (Rev 1)'
if n > 1:
    o = TABLE
    while rom[o] != 0xFF and tuple(rom[o:o + 2]) != STAGES[n - 2]:
        o += 4
    assert rom[o] != 0xFF
    rom[TABLE + 2:TABLE + 4] = rom[o + 2:o + 4]
open(out, 'wb').write(rom)
print(f'{out}: title -> {rom[TABLE + 2]:02X} {rom[TABLE + 3]:02X}')
