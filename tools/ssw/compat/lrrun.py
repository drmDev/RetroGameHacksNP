"""libretro driver of the compatibility run (scenario.lua's input script, in Python; keep in step).
usage: python tools/ssw/compat/lrrun.py <core: s9x> <rom> <workdir> <tag> <sel>
Env FRAMES / SHOT as scenario.lua. Outputs as bh.lua: <tag>.log, <tag>.pads, <tag>/NNNNN.png.
The snes9x core gives the cartridge RAM (SA-1 BW-RAM), so it can read the game's state."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'common', 'lr'))
from lr import Core  # noqa: E402

ADDR = {'mode': 0x04DA, 'level': 0x0368, 'lives': 0x08FB, 'hp': 0x0A79, 'nmi': 0x04DC, 'game': 0x04DE}
PAT = ['Y+Right', 'Y', 'Y+Left', 'B+Right', 'Y+Up', 'Y+Down', 'B+Left', 'Y+Right']
MENU = {0x00, 0x02, 0x0A, 0x0C}


def main():
    core, rom, w, tag, sel = sys.argv[1:6]
    sel = int(sel)
    frames = int(os.environ.get('FRAMES', 15000 if sel < 0 else 9000))
    shot = int(os.environ.get('SHOT', 300))
    t0 = 1500 + 15 * max(sel, 0) + 6
    d = os.path.join(w, tag)
    os.makedirs(d, exist_ok=True)
    c = Core(core)
    c.load(rom)
    log = open(os.path.join(w, tag + '.log'), 'w')
    pads = open(os.path.join(w, tag + '.pads'), 'w')
    cur = ''

    def rd(a):
        m = c.ram('save')
        return -1 if m is None else m[a] | m[a + 1] << 8

    for f in range(frames):
        b = ''
        if sel >= 0 and f >= 1500:
            if f < t0 - 6:
                b = 'Right' if (f - 1500) % 15 < 3 else ''
            elif f < t0:
                b = 'Start' if f - (t0 - 6) < 3 else ''
            else:
                p = f - t0
                if p % 6 == 0:
                    cur = 'Start' if rd(ADDR['mode']) in MENU and p % 120 == 0 else PAT[(p // 90) % len(PAT)]
                b = cur if p % 6 < 3 else ''
        if b:
            pads.write(f'{f} {b}\n')
        c.run(1, b)
        g = f + 1
        if g % 60 == 0:
            r = {k: rd(a) for k, a in ADDR.items()}
            log.write('%d mode %02X level %02X lives %d hp %04X nmi %d game %d\n' % (
                g, r['mode'], r['level'], r['lives'], r['hp'], r['nmi'], r['game']))
            log.flush()
        if g % shot == 0:
            c.shot(os.path.join(d, '%05d.png' % g))
    log.write('end\n')


if __name__ == '__main__':
    main()
