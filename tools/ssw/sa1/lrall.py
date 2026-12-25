"""Title stage select check: for n = 0..14 Right presses, start a game and screenshot where it lands.
usage (from the repo root): python tools/ssw/sa1/lrall.py <rom> [outdir]"""
import sys; sys.path.insert(0,'tools/common/lr')
from lr import Core
from PIL import Image
import os
rom = sys.argv[1]
out = sys.argv[2] if len(sys.argv) > 2 else 'games/snes/ssw-original/prof-lr'
os.makedirs(out, exist_ok=True)
c=Core('s9x'); c.load(rom); c.run(1500)
base=c.save_state()
shots=[]
for n in range(15):
    c.load_state(base)
    for i in range(n): c.run(3,pad='Right'); c.run(12)
    c.run(3,pad='Start')
    f=0; path=[]
    while f<6000:
        c.run(60); f+=60
        w=bytes(c.ram('save')); ml=(w[0x4DA], w[0x368])
        if not path or path[-1]!=ml: path.append(ml)
        if ml[0] in (0,2,0xA) and f%120==0: c.run(3,pad='Start')
        if ml[0] in (4,0xC,0xE,0x10): break
    c.run(400)
    w=bytes(c.ram('save'))
    p=f'{out}/_a{n}.png'; c.shot(p); shots.append(Image.open(p).convert('RGB'))
    print(n+1, f, ' '.join('%02X%02X'%m for m in path), 'now %02X %02X char %02X lives %02X' % (w[0x4DA], w[0x368], w[0x112], w[0x8FB]), flush=True)
w0,h0=shots[0].size; g=Image.new('RGB',(w0*4//2*2,h0*4//2*2))
g=Image.new('RGB',(w0*8//2,h0*2//2))
for i,im in enumerate(shots): g.paste(im.resize((w0//2,h0//2)),((i%8)*w0//2,(i//8)*h0//2))
g.save(f'{out}/all.png')
