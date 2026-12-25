"""Try a NES ROM on every NES emulation core on this machine.

  python nescores.py play  <rom | game folder> [core]     play it: pick a core from a menu
  python nescores.py check <rom | game folder> [core...]  automatic: same button presses on every
                                                          core, no windows, no sound
A game folder means its newest .nes. Double-click version: <game>/test-cores.bat.

Cores: BizHawk's NesHawk, BizQuickNes, SubNesHawk; RetroArch's fceumm, nestopia, mesen, quicknes,
fixnes (RetroArch\\cores\\*_libretro.dll, from RetroArch's Online Updater > Core Downloader).

check plays PADS (title, Start, idle play, then aim + A), measures the brightness of every
frame and prints, per core, how often the picture jumps (> JUMP of 255 from one frame to the
next) while nothing is pressed and while A is tapped, and the most jumps within one second.
FLASHING = LIMIT or more jumps in one second with no button held. Output in
release/nescores/<rom>/: sheet.png (rows = cores; title, idle play, end), <core>.csv.
BizHawk runs on private config copies (release/nescores/), never the user's config.ini.
"""
import concurrent.futures as cf
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
COMMON = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(COMMON))
BH = r'C:\Games\_MISC\BizHawk'
RA = r'C:\Games\_MISC\RetroArch'
OUT = os.path.join(ROOT, 'release', 'nescores')
# label -> BizHawk's name; labels name folders, so they must differ by more than case
BIZ = {'NesHawk': 'NesHawk', 'BizQuickNes': 'QuickNes', 'SubNesHawk': 'SubNesHawk'}
LR = {'fceumm': 'fceumm', 'nestopia': 'nestopia', 'mesen': 'nes', 'quicknes': 'quicknes', 'fixnes': 'fixnes'}
CORES = list(BIZ) + list(LR)

TITLE, PLAY = 300, 900          # idle frames on the title and after Start
PADS = [('', TITLE), ('Start', 8), ('', PLAY)]
for _d in ('Left', 'Up', 'Right', 'Down') * 2:
    PADS += [(_d, 20), ('A', 6), ('', 54)]
FRAMES = sum(n for _, n in PADS)
SHOTS = (TITLE - 1, TITLE + 8 + 700, FRAMES - 1)
JUMP, LIMIT = 25, 4
SKIP = 60                       # power-on frames left out


def find_rom(arg):
    if os.path.isdir(arg):
        roms = [os.path.join(arg, f) for f in os.listdir(arg) if f.lower().endswith('.nes')]
        if not roms:
            sys.exit(f'no .nes file in {arg}')
        return os.path.abspath(max(roms, key=os.path.getmtime))
    if not os.path.isfile(arg):
        sys.exit(f'no such ROM: {arg}')
    return os.path.abspath(arg)


def biz_config(core, path, headless):
    s = open(os.path.join(BH, 'config.ini'), encoding='utf-8-sig').read()
    s, n = re.subn(r'"NES": "\w+"', f'"NES": "{BIZ[core]}"', s)
    if n != 1:
        sys.exit('BizHawk config.ini: preferred NES core not found')
    if headless:
        s = s.replace('"SoundEnabled": true', '"SoundEnabled": false')
        s = re.sub(r'"DispMethod": \d+', '"DispMethod": 1', s)
    open(path, 'w', encoding='utf-8').write(s)


# ---- play
def play(rom, core=None):
    if core is None:
        print(os.path.basename(rom) + '\n')
        for i, c in enumerate(CORES, 1):
            print(f'  {i}. {c:<11} ({"BizHawk" if c in BIZ else "RetroArch"})')
        while True:
            a = input('\nCore number (Enter to quit): ').strip()
            if not a:
                return
            if a.isdigit() and 1 <= int(a) <= len(CORES):
                launch(rom, CORES[int(a) - 1])
            else:
                print('?')
    launch(rom, core)


def launch(rom, core):
    if core in BIZ:
        os.makedirs(OUT, exist_ok=True)
        cfg = os.path.join(OUT, f'play_{core}.ini')
        biz_config(core, cfg, False)
        subprocess.Popen([os.path.join(BH, 'EmuHawk.exe'), f'--config={cfg}', rom], cwd=BH)
    else:
        subprocess.Popen([os.path.join(RA, 'retroarch.exe'), '-L',
                          os.path.join(RA, 'cores', core + '_libretro.dll'), rom], cwd=RA)
    print(f'opened in {core}')


# ---- check
def run_biz(core, rom, w):
    from PIL import Image, ImageStat
    fr = os.path.join(w, 'frames')
    shutil.rmtree(fr, ignore_errors=True)
    os.makedirs(fr)
    with open(os.path.join(w, 'pads.txt'), 'w') as f:
        for b, n in PADS:
            f.write(((b or '-') + '\n') * n)
    biz_config(core, os.path.join(w, 'config.ini'), True)
    env = dict(os.environ, BH_DIR=w.replace('\\', '/'))
    subprocess.run([sys.executable, os.path.join(COMMON, 'hidden.py'), '--timeout', '240',
                    os.path.join(BH, 'EmuHawk.exe'), '--config=' + os.path.join(w, 'config.ini'),
                    '--lua=' + os.path.join(HERE, 'bh.lua'), rom], cwd=BH, env=env,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    lum = []
    for i in range(FRAMES):
        p = os.path.join(fr, f'{i + 1:05d}.png')
        if not os.path.exists(p):
            raise RuntimeError(f'stopped at frame {i} of {FRAMES}')
        im = Image.open(p).convert('RGB')
        lum.append(ImageStat.Stat(im.convert('L')).mean[0])
        if i in SHOTS:
            im.save(os.path.join(w, f'shot{SHOTS.index(i)}.png'))
    shutil.rmtree(fr)
    return lum


def run_lr(core, rom, w):
    """In a process of its own: a crashing core only loses its own row."""
    r = subprocess.run([sys.executable, os.path.abspath(__file__), '--lr', core, rom, w],
                       capture_output=True, timeout=240)
    p = os.path.join(w, 'lum.txt')
    if not os.path.exists(p):
        err = r.stderr.decode(errors='replace').strip().splitlines()
        raise RuntimeError(err[-1] if err else f'exit code {r.returncode}')
    return [float(x) for x in open(p)]


def lr_job(core, rom, w):
    sys.path.insert(0, os.path.join(COMMON, 'lr'))
    import lr
    from PIL import Image, ImageStat
    c = lr.Core(LR[core])
    c.load(rom)
    lum, tmp = [], os.path.join(w, 'tmp.bmp')
    for b, n in PADS:
        for _ in range(n):
            c.run(1, b)
            c.shot(tmp)
            im = Image.open(tmp)
            lum.append(ImageStat.Stat(im.convert('L')).mean[0])
            if len(lum) - 1 in SHOTS:
                im.save(os.path.join(w, f'shot{SHOTS.index(len(lum) - 1)}.png'))
            im.close()
    os.remove(tmp)
    open(os.path.join(w, 'lum.txt'), 'w').write('\n'.join(f'{x:.2f}' for x in lum))
    sys.stdout.flush()
    os._exit(0)                 # some cores crash on unload


def worst(j):
    return max((sum(j[i:i + 60]) for i in range(max(1, len(j) - 59))), default=0)


def one(core, rom, base):
    w = os.path.join(base, core)
    shutil.rmtree(w, ignore_errors=True)
    os.makedirs(w)
    try:
        lum = (run_biz if core in BIZ else run_lr)(core, rom, w)
    except Exception as e:      # reported in the table
        return core, None, str(e)
    open(os.path.join(base, core + '.csv'), 'w').write('\n'.join(f'{i},{x:.2f}' for i, x in enumerate(lum)))
    j = [abs(b - a) > JUMP for a, b in zip(lum, lum[1:])]
    p0 = TITLE + 8
    idle = [j[SKIP:TITLE], j[p0 + 60:p0 + PLAY]]    # the title -> play change is left out
    return core, (sum(idle[0]), sum(idle[1]), max(map(worst, idle)), sum(j[p0 + PLAY:]),
                  worst(j[p0 + PLAY:])), ''


def check(rom, cores):
    from PIL import Image, ImageDraw
    base = os.path.join(OUT, re.sub(r'[^\w.-]+', '_', os.path.splitext(os.path.basename(rom))[0]))
    os.makedirs(base, exist_ok=True)
    print(f'{rom}\n{FRAMES} frames per core\n')
    with cf.ThreadPoolExecutor(4) as ex:
        res = list(ex.map(lambda c: one(c, rom, base), cores))
    print(f'{"core":<12}{"title":>6}{"idle":>6}{"max/s":>7}{"A taps":>8}{"max/s":>7}   (brightness jumps)')
    bad = 0
    sheet = Image.new('RGB', (110 + 3 * 256, 240 * len(res)))
    d = ImageDraw.Draw(sheet)
    for y, (c, r, err) in enumerate(res):
        d.text((8, y * 240 + 110), c, fill='white')
        if r is None:
            bad += 1
            print(f'{c:<12}FAILED: {err}')
            continue
        v = 'FLASHING' if r[2] >= LIMIT else 'ok'
        bad += v != 'ok'
        print(f'{c:<12}{r[0]:>6}{r[1]:>6}{r[2]:>7}{r[3]:>8}{r[4]:>7}   {v}')
        for x in range(3):
            sheet.paste(Image.open(os.path.join(base, c, f'shot{x}.png')).convert('RGB').resize((256, 240)),
                        (110 + x * 256, y * 240))
    sheet.save(os.path.join(base, 'sheet.png'))
    print('\n' + os.path.join(base, 'sheet.png'))
    return 1 if bad else 0


def main():
    a = sys.argv[1:]
    if len(a) == 4 and a[0] == '--lr':
        lr_job(*a[1:])
    if len(a) < 2 or a[0] not in ('play', 'check'):
        sys.exit(__doc__)
    names = {c.lower(): c for c in CORES}
    pick = []
    for c in a[2:]:
        c = names.get(c.lower())
        if not c:
            sys.exit(f'unknown core; cores: {" ".join(CORES)}')
        pick.append(c)
    rom = find_rom(a[1])
    if a[0] == 'play':
        play(rom, pick[0] if pick else None)
    else:
        sys.exit(check(rom, pick or CORES))


if __name__ == '__main__':
    main()
