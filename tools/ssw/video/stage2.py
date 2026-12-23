"""Record stage 2 (the landspeeder) as a video, to compare the original's slowdown with the SA-1
hack: the same timed inputs from the moment the stage starts, every emulated frame and the
game's sound, no window (tools/common/lr).
usage (repo root): python tools/ssw/video/stage2.py <original|sa1> <rom> <out.mp4> [seconds] [core]
rom: for "original", a stage_rom.py copy that starts stage 2 (the original's code unchanged);
for "sa1", the hack (its stage select picks stage 2). core: s9x (default) or snes (bsnes; no RAM,
so the stage start is taken from an s9x run with the same inputs).
env PHASE=n shifts the left/right taps by n frames (a dumb run can die; use one value for both
ROMs that survives in both); SCAN=1 only reports deaths (black screens), no video.
Prints how often the scene moved: refreshes where over a fifth of the picture changed (sprites
alone can change a refresh later, so counting every different picture would count twice)."""
import os
import subprocess
import sys
import tempfile
import wave

PHASE = int(os.environ.get('PHASE', 0))

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'common', 'lr'))
from lr import Core  # noqa: E402


def boot_pad(f, kind):
    """Title -> stage 2, by frame since power-on (Start skips the scene before the stage)."""
    if f < 1500:
        return ''
    if kind == 'sa1':
        if f < 1503:
            return 'Right'
        f -= 15
        if f < 1500:
            return ''
    if f < 1503:
        return 'Start'
    return 'Start' if f % 120 < 3 else ''


def play_pad(t):
    """Inputs by frame since the stage started: drive and fire all the time, short jet
    bursts (fuel is limited), taps left and right."""
    b = ['Up', 'Y']
    if t % 300 >= 210:
        b.append('B')
    k = (t + PHASE) % 240
    if 40 <= k < 65:
        b.append('Right')
    elif 100 <= k < 125 or 160 <= k < 185:
        b.append('Left')
    elif 210 <= k < 235:
        b.append('Right')
    return '+'.join(b)


def main():
    kind, rom, out = sys.argv[1:4]
    secs = float(sys.argv[4]) if len(sys.argv) > 4 else 45
    core = sys.argv[5] if len(sys.argv) > 5 else 's9x'
    c = Core(core)
    c.load(rom)
    fps, rate = c.av_info()
    ram = 'wram' if kind == 'original' else 'save'

    def rd(a):
        m = c.ram(ram)
        return m[a] | m[a + 1] << 8

    f = 0
    start = int(os.environ.get('START', 0))     # stage start frame, when the core shows no RAM
    while True:
        if start and f == start or not start and rd(0x4DA) == 0x0E and rd(0x4DE) > 0:
            break
        if f > 9000:
            raise SystemExit('stage 2 did not start')
        c.run(1, boot_pad(f, kind))
        f += 1
    print(kind, core, 'stage starts at frame', f, 'fps %.4f' % fps, 'sound', rate)
    n = int(secs * fps)
    if os.environ.get('SCAN'):
        import numpy as np
        from PIL import Image
        black = []
        p = os.path.join(tempfile.mkdtemp(), 'f.bmp')
        for t in range(n):
            c.run(1, play_pad(t))
            if t % 20 == 0:
                c.shot(p)
                if np.asarray(Image.open(p).convert('L')).mean() < 60:
                    black.append(round(t / fps, 1))
        print(kind, 'PHASE', PHASE, 'dark at', black or 'never')
        return
    c.audio = bytearray()
    _, w, h, _ = c.frame
    tmp = tempfile.mkdtemp()
    raw = os.path.join(tmp, 'v.mkv')
    enc = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
                            '-s', f'{w}x{h}', '-r', f'{fps:.6f}', '-i', '-', '-c:v', 'ffv1', raw],
                           stdin=subprocess.PIPE)
    import numpy as np
    from PIL import Image
    gaps = {}
    since = 0
    last, changes, log = None, 0, []
    for t in range(n):
        c.run(1, play_pad(t))
        c.shot(os.path.join(tmp, 'f.bmp'))
        px = Image.open(os.path.join(tmp, 'f.bmp')).tobytes()
        a = np.frombuffer(px, np.uint8).reshape(h, w, 3)
        since += 1
        if last is not None and (a != last).any(2).mean() > 0.2:
            changes += 1
            gaps[since] = gaps.get(since, 0) + 1
            since = 0
        last = a
        enc.stdin.write(px)
        if core == 's9x' and t % 300 == 299:
            log.append((t + 1, rd(0x4DE), 'mode %X lives %d' % (rd(0x4DA), rd(0x8FB))))
    enc.stdin.close()
    enc.wait()
    wav = os.path.join(tmp, 'a.wav')
    with wave.open(wav, 'wb') as o:
        o.setnchannels(2)
        o.setsampwidth(2)
        o.setframerate(round(rate))
        o.writeframes(bytes(c.audio))
    # sharp 5x pixels, then the SNES's 4:3 picture at 1080p
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', raw, '-i', wav, '-vf',
                    f'scale={w * 5}:{h * 5}:flags=neighbor,scale=1440:1080:flags=lanczos,setsar=1',
                    '-c:v', 'libx264', '-crf', '16', '-preset', 'medium', '-pix_fmt', 'yuv420p',
                    '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', '-shortest', out], check=True)
    print(kind, core, f'{n} screen frames, {changes} scene updates = {changes / n * fps:.1f} per second; '
          'refreshes per update:', dict(sorted(gaps.items())))
    for x in log:
        print('  ', *x)


if __name__ == '__main__':
    main()
