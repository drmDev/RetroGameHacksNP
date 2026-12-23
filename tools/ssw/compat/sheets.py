"""Contact sheets and summary of a compatibility run (run.sh).
usage: python tools/ssw/compat/sheets.py <workdir> [reference emulator, default bsnes115]
Writes <workdir>/sheet_<tag>.png (a row per emulator, ~10 shots across the run) and
<workdir>/summary.txt: per tag and emulator, the scenes reached (mode/level), lives and the
game's pace (game frames per 100 vblanks), the first RAM log line that differs from the
reference, and how many screenshots differ from the reference's while the RAM still agreed
("pixdiff": same game state, different picture; a fade one frame apart counts too)."""
import glob
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

ORDER = ['bsnes115', 'subbsnes115', 'bsnes087', 'faust', 'lr-snes9x', 'snes9x', 'mesen', 'mesen-zero']


def read_log(p):
    rows = []
    if not os.path.exists(p):
        return rows, False
    end = False
    for line in open(p):
        t = line.split()
        if t == ['end']:
            end = True
        elif len(t) == 13:
            rows.append({'f': int(t[0]), 'mode': t[2], 'level': t[4], 'lives': t[6], 'hp': t[8],
                         'nmi': int(t[10]), 'game': int(t[12]), 'raw': line.strip()})
    return rows, end


def scenes(rows):
    out = []
    for r in rows:
        s = r['mode'] + '/' + r['level']
        if not out or out[-1] != s:
            out.append(s)
    return out


def img(p):
    return np.asarray(Image.open(p).convert('RGB').resize((256, 224)), dtype=np.int16)


def main():
    w = sys.argv[1]
    ref = sys.argv[2] if len(sys.argv) > 2 else 'bsnes115'
    emus = [e for e in ORDER if os.path.isdir(os.path.join(w, e))]
    tags = sorted({os.path.basename(p)[:-4] for e in emus for p in glob.glob(os.path.join(w, e, '*.log'))})
    out = open(os.path.join(w, 'summary.txt'), 'w')
    for tag in tags:
        out.write(f'== {tag}\n')
        refrows, _ = read_log(os.path.join(w, ref, tag + '.log'))
        refshots = sorted(glob.glob(os.path.join(w, ref, tag, '*.png')))
        for e in emus:
            rows, end = read_log(os.path.join(w, e, tag + '.log'))
            shots = sorted(glob.glob(os.path.join(w, e, tag, '*.png')))
            if not rows:
                out.write(f'{e:12} NO LOG (crashed or never started)\n')
                continue
            known = rows[-1]['nmi'] >= 0
            div = None
            if known and e != ref:
                for a, b in zip(rows, refrows):
                    if a['raw'] != b['raw']:
                        div = a['f']
                        break
            # pace: game frames per 100 vblanks in the platform stages (mode 4), and NMI/game stalls
            pace = []
            stall = 0
            for a, b in zip(rows, rows[1:]):
                if known and b['game'] == a['game'] and b['mode'] == a['mode']:
                    stall = max(stall, b['f'] - a['f'])
                if known and a['mode'] == b['mode'] == '04' and b['game'] >= a['game']:
                    pace.append((b['game'] - a['game']) % 65536 / (b['f'] - a['f']))
            # picture difference while the RAM log still agreed with the reference
            pix = 0
            for p in shots:
                f = int(os.path.basename(p)[:-4])
                q = os.path.join(w, ref, tag, os.path.basename(p))
                if e == ref or not os.path.exists(q) or (div is not None and f >= div) or not known:
                    continue
                pix += float(np.abs(img(p) - img(q)).mean()) > 2
            line = f'{e:12} {"" if end else "UNFINISHED "}shots {len(shots)}'
            if known:
                line += (f' lives {rows[-1]["lives"]} pace {100 * np.mean(pace):.0f}' if pace else
                         f' lives {rows[-1]["lives"]} pace -')
                line += f' stall {stall}' if stall >= 300 else ''
                line += '' if e == ref else (f' diverges@{div}' if div is not None else ' same RAM as ref')
                line += f' pixdiff {pix}' if e != ref else ''
                line += ' scenes ' + ' '.join(scenes(rows))
            else:
                line += ' (no RAM access: pictures only)'
            out.write(line + '\n')
        # contact sheet: ~10 columns
        allf = sorted({int(os.path.basename(p)[:-4]) for p in refshots}) or \
            sorted({int(os.path.basename(p)[:-4]) for e in emus for p in glob.glob(os.path.join(w, e, tag, '*.png'))})
        if not allf:
            continue
        cols = allf[len(allf) // 10 - 1::max(1, len(allf) // 10)][:10] if len(allf) >= 10 else allf
        lw = 90
        sheet = Image.new('RGB', (lw + 256 * len(cols), 14 + 224 * len(emus)), (40, 40, 40))
        d = ImageDraw.Draw(sheet)
        for j, f in enumerate(cols):
            d.text((lw + 256 * j + 4, 1), str(f), fill=(255, 255, 255))
        for i, e in enumerate(emus):
            d.text((4, 14 + 224 * i + 100), e, fill=(255, 255, 255))
            for j, f in enumerate(cols):
                p = os.path.join(w, e, tag, '%05d.png' % f)
                if os.path.exists(p):
                    sheet.paste(Image.open(p).convert('RGB').resize((256, 224)), (lw + 256 * j, 14 + 224 * i))
                else:
                    d.text((lw + 256 * j + 100, 14 + 224 * i + 100), 'missing', fill=(255, 80, 80))
        sheet.save(os.path.join(w, f'sheet_{tag}.png'))
    out.close()
    print(open(os.path.join(w, 'summary.txt')).read())


if __name__ == '__main__':
    main()
