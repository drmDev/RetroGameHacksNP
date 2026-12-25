"""Play a stage in BizHawk and get an MP4 of it (double-click "games/snes/ssw-original/Record stage 1 - original.bat",
"Record stage 1 - SA-1 hack.bat"; stage 2, the landspeeder: "Record original.bat", "Record SA-1 hack.bat").
BizHawk records every emulated frame and the sound losslessly while you play; after you close it,
the recording is cut to start at the stage's first frame (record.lua notes it) and made into a
1440x1080 MP4 in games/snes/ssw-original/prof-video/, which opens in Explorer.
Keyboard M while playing: also makes a clip from 5 s before that moment to the next M (or the end).
usage: python tools/ssw/video/record.py <original|sa1> [--stage 1|2] [--test FRAMES]   (--test: hidden, muted, plays itself)
Original, stage 2: a copy whose START GAME goes to stage 2 (stage_rom.py; the original has no stage select)."""
import argparse
import datetime
import glob
import json
import os
import re
import shutil
import subprocess
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
SSW = os.path.join(REPO, 'games', 'snes', 'ssw-original')
OUT = os.path.join(SSW, 'prof-video')
BH = r'C:\Games\_MISC\BizHawk'
FPS = 10738636 / 178683             # BizHawk's SNES frame rate, 60.0988


SCENE = {1: '4,10', 2: 'E,4'}      # mode $04DA, level $0368
LEAD = 5                            # seconds of a clip before the M press


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('kind', choices=['original', 'sa1'])
    ap.add_argument('--stage', type=int, choices=SCENE, default=2)
    ap.add_argument('--test', type=int, default=0)
    a = ap.parse_args()
    kind, stage, test = a.kind, a.stage, a.test
    ff = shutil.which('ffmpeg')
    if not ff:
        raise SystemExit('ffmpeg is not installed (winget install Gyan.FFmpeg)')
    bhff = os.path.join(BH, 'dll', 'ffmpeg.exe')      # where BizHawk looks for it
    if not os.path.exists(bhff):
        shutil.copyfile(os.path.realpath(ff), bhff)
    os.makedirs(OUT, exist_ok=True)
    if kind == 'original' and stage == 1:
        rom = os.path.join(SSW, 'Super Star Wars (USA) (Rev 1).sfc')
    elif kind == 'original':
        rom = os.path.join(OUT, 'orig2.sfc')
        if not os.path.exists(rom):
            subprocess.run([sys.executable, os.path.join(REPO, 'tools', 'ssw', 'trace', 'stage_rom.py'),
                            os.path.join(SSW, 'Super Star Wars (USA) (Rev 1).sfc'), '2', rom], check=True)
    else:
        rom = os.path.join(SSW, 'Super Star Wars (SA-1).sfc')
    stamp = datetime.datetime.now().strftime('%Y-%m-%d %H%M%S')
    raw = os.path.join(OUT, f'raw stage {stage} {kind} {stamp}')
    os.makedirs(raw)
    cfg = json.load(open(os.path.join(BH, 'config.ini'), encoding='utf-8-sig'))
    cfg['PreferredCores']['SNES'] = 'BSNESv115+'
    cfg.update(FFmpegFormat='AVI Lossless AVC', VideoWriter='ffmpeg', SoundEnabled=not test,
               AviCaptureOsd=False, AviCaptureLua=False)
    if test:
        cfg['DispMethod'] = 1
    ini = os.path.join(raw, 'config.ini')
    json.dump(cfg, open(ini, 'w', encoding='utf-8'), indent=1)
    start = os.path.join(raw, 'start.txt')
    marks = os.path.join(raw, 'marks.txt')
    env = dict(os.environ, REC_KIND=kind, REC_START=start.replace('\\', '/'), REC_TEST=str(test),
               REC_SCENE=SCENE[stage], REC_MARKS=marks.replace('\\', '/'))
    cmd = [os.path.join(BH, 'EmuHawk.exe'), '--config=' + ini, '--dump-type=ffmpeg',
           '--dump-name=' + os.path.join(raw, 'v.avi'),
           '--lua=' + os.path.join(REPO, 'tools', 'ssw', 'video', 'record.lua'), rom]
    if test:
        cmd = [sys.executable, os.path.join(REPO, 'tools', 'common', 'hidden.py'), '--cwd', BH, '--timeout', '280'] + cmd
    print('BizHawk is opening. It records from the start; close its window when you are done.')
    subprocess.run(cmd, cwd=BH, env=env)
    parts = sorted(glob.glob(os.path.join(raw, 'v*.avi')),
                   key=lambda p: int((re.findall(r'_(\d+)\.avi$', p) or ['0'])[0]))
    parts = [p for p in parts if os.path.getsize(p)]
    if not parts:
        raise SystemExit('BizHawk recorded nothing')
    if not os.path.exists(start):
        raise SystemExit(f'Stage {stage} was never reached, so no video was made. The recording is in {raw}')
    first = int(open(start).read())
    ms = [int(x) for x in open(marks)] if os.path.exists(marks) else []
    name = os.path.join(OUT, f'Stage {stage} - ' + ('original' if kind == 'original' else 'SA-1 hack') + ' - ' + stamp)
    jobs = [(name + '.mp4', first, None)]
    lead = round(LEAD * FPS)
    for i, m in enumerate(ms):
        end = ms[i + 1] - lead if i + 1 < len(ms) else None
        if end is None or end > m:      # two quick presses: the later one counts
            jobs.append((f'{name} - clip {len(jobs)}.mp4', max(first, m - lead), end))
    n = len(parts)
    # all parts to one size, sharp pixels, then the SNES's 4:3 picture
    fc = ''.join(f'[{i}:v]scale=1536:1344:flags=neighbor,setsar=1[v{i}];' for i in range(n))
    fc += ''.join(f'[v{i}][{i}:a]' for i in range(n)) + f'concat=n={n}:v=1:a=1[cv][ca];'
    fc += '[cv]scale=1440:1080:flags=lanczos,setsar=1,format=yuv420p[v]'
    for out, a0, a1 in jobs:
        print('Making', os.path.basename(out))
        cmd = [ff, '-y', '-loglevel', 'error', '-stats']
        ss = ['-ss', f'{a0 / FPS:.4f}']
        for p in parts:
            cmd += (ss if n == 1 else []) + ['-i', p]      # one file: jump there (quick)
        cmd += ['-filter_complex', fc, '-map', '[v]', '-map', '[ca]'] + (ss if n > 1 else [])
        if a1:
            cmd += ['-t', f'{(a1 - a0) / FPS:.4f}']
        cmd += ['-c:v', 'libx264', '-crf', '16', '-preset', 'fast', '-c:a', 'aac', '-b:a', '192k',
                '-movflags', '+faststart', out]
        subprocess.run(cmd, check=True)
    if not test:
        shutil.rmtree(raw)
        subprocess.run(f'explorer /select,"{jobs[-1][0]}"')
    print('Done:', *[j[0] for j in jobs], sep='\n  ')


if __name__ == '__main__':
    main()
