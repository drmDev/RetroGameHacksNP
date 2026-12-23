"""Count refreshes where half of the landspeeder is missing (its black underside on one side only)
in stage 2, with stage2.py's inputs.
usage: START=<frame> python tools/ssw/video/halfspeeder.py <original|sa1> <rom> <s9x|snes> [seconds]"""
import os
import sys
import tempfile

import numpy as np
from PIL import Image

import stage2 as s

kind, rom, core = sys.argv[1:4]
start = int(os.environ['START'])
c = s.Core(core)
c.load(rom)
fps = c.av_info()[0]
for f in range(start):
    c.run(1, s.boot_pad(f, kind))
p = os.path.join(tempfile.mkdtemp(), 'f.bmp')
bad = []
for t in range(int(float(sys.argv[4]) * fps) if len(sys.argv) > 4 else 2704):
    c.run(1, s.play_pad(t))
    c.shot(p)
    im = Image.open(p).convert('RGB')
    a = np.asarray(im.resize((256, im.height), 0)).max(2)[110:182] < 12
    l, r = int(a[:, 88:128].sum()), int(a[:, 128:168].sum())
    if max(l, r) > 100 and min(l, r) < max(l, r) * 0.5:
        bad.append(t)
print(os.path.basename(rom), core, 'half a speeder on', len(bad), 'refreshes; first:', bad[:24])
