"""Play TMNT III in BizHawk and get an MP4 of it, for the promotional video: double-click "games/nes/tmnt3-nes/Record original.bat" or
"games/nes/tmnt3-nes/Record AI Co-op hack.bat".

It skips to the title with the stage already set (2, the surfing one): press Start, pick a turtle, play, close BizHawk. BizHawk records every
frame and the sound losslessly at its own speed, so slowdown in the video is the game's own. The recording is then cut to start at the
stage's first frame (record.lua notes it) and made into a 1440x1080 MP4 in games/nes/tmnt3-nes/prof-video/, which opens in Explorer.
Keyboard M while playing: also makes a clip from 5 s before that moment to the next M (or the end).

usage: python tools/tmnt3-nes/record.py <original|hack> [--stage 1-8] [--test FRAMES]   (--test: hidden, muted, plays itself)
The original has no stage select: record.lua writes the level number where the game's own stage menu would. Its ROM isn't changed."""
import argparse
import datetime
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import zlib

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
GAME = os.path.join(REPO, "games", "nes", "tmnt3-nes")
OUT = os.path.join(GAME, "prof-video")
BH = r"C:\Games\_MISC\BizHawk"
ROM = {"original": "Teenage Mutant Ninja Turtles III - The Manhattan Project (USA).nes",
       "hack": "Teenage Mutant Ninja Turtles III - AI Co-op.nes"}
NAME = {"original": "original", "hack": "AI Co-op hack"}
LEVEL = [0, 1, 3, 4, 6, 8, 10, 12]      # of stages 1-8
FPS = 39375000 / 655171                 # BizHawk's NES frame rate, 60.0988
LEAD = 5                                # seconds of a clip before the M press


def config(path, test):
    """The user's BizHawk config, with the controller settings of the newest play test of this game."""
    cfg = json.load(open(os.path.join(BH, "config.ini"), encoding="utf-8-sig"))
    plays = glob.glob(os.path.join(REPO, "release", "playtest", "tmnt3-nes", "*", "play_config.ini"))
    if plays:
        last = json.load(open(max(plays, key=os.path.getmtime), encoding="utf-8-sig"))
        for k in ("AllTrollers", "AllTrollersAutoFire", "AllTrollersAnalog"):
            cfg.setdefault(k, {}).update(last.get(k, {}))
    cfg.update(FFmpegFormat="AVI Lossless AVC", VideoWriter="ffmpeg", SoundEnabled=not test,
               AviCaptureOsd=False, AviCaptureLua=False)
    if test:
        cfg["DispMethod"] = 1
    json.dump(cfg, open(path, "w", encoding="utf-8"), indent=1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kind", choices=ROM)
    ap.add_argument("--stage", type=int, choices=range(1, 9), default=2)
    ap.add_argument("--test", type=int, default=0)
    a = ap.parse_args()
    ff = shutil.which("ffmpeg")
    if not ff:
        raise SystemExit("ffmpeg is not installed (winget install Gyan.FFmpeg)")
    bhff = os.path.join(BH, "dll", "ffmpeg.exe")        # where BizHawk looks for it
    if not os.path.exists(bhff):
        shutil.copyfile(os.path.realpath(ff), bhff)
    rom = os.path.join(GAME, ROM[a.kind])
    if not os.path.exists(rom):
        raise SystemExit(f"missing {rom}")
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H%M%S")
    raw = os.path.join(OUT, f"raw stage {a.stage} {a.kind} {stamp}")
    os.makedirs(raw)
    ini, start, marks = (os.path.join(raw, f) for f in ("config.ini", "start.txt", "marks.txt"))
    config(ini, a.test)
    env = dict(os.environ, REC_KIND=a.kind, REC_LEVEL=str(LEVEL[a.stage - 1]), REC_STAGE=str(a.stage), REC_TEST=str(a.test),
               REC_START=start.replace("\\", "/"), REC_MARKS=marks.replace("\\", "/"),
               REC_LOST=os.path.join(raw, "lost.txt").replace("\\", "/"))
    cmd = [os.path.join(BH, "EmuHawk.exe"), "--config=" + ini, "--dump-type=ffmpeg", "--dump-name=" + os.path.join(raw, "v.avi"),
           "--lua=" + os.path.join(REPO, "tools", "tmnt3-nes", "record.lua"), rom]
    if a.test:
        cmd = [sys.executable, os.path.join(REPO, "tools", "common", "hidden.py"), "--cwd", BH, "--timeout", "280"] + cmd
    print(f"{NAME[a.kind]}, stage {a.stage} (ROM {zlib.crc32(open(rom, 'rb').read()):08X})\n"
          "BizHawk is opening and skips to the title. Press Start, pick a turtle, play.\n"
          "Close the BizHawk window when you are done: the MP4 is made then.")
    subprocess.run(cmd, cwd=BH, env=env)
    parts = sorted(glob.glob(os.path.join(raw, "v*.avi")),      # a new file whenever the picture's size changes
                   key=lambda p: int((re.findall(r"_(\d+)\.avi$", p) or ["0"])[0]))
    parts = [p for p in parts if os.path.getsize(p)]
    if not parts:
        raise SystemExit("BizHawk recorded nothing")
    if not os.path.exists(start):
        raise SystemExit(f"Stage {a.stage} was never reached, so no video was made. The recording is in {raw}")
    first = int(open(start).read().split()[0])
    ms = [int(x) for x in open(marks)] if os.path.exists(marks) else []
    name = os.path.join(OUT, f"Stage {a.stage} - {NAME[a.kind]} - {stamp}")
    jobs, lead = [(name + ".mp4", first, None)], round(LEAD * FPS)
    for i, m in enumerate(ms):
        end = ms[i + 1] - lead if i + 1 < len(ms) else None
        if end is None or end > m:      # two quick presses: the later one counts
            jobs.append((f"{name} - clip {len(jobs)}.mp4", max(first, m - lead), end))
    n = len(parts)
    # sharp pixels, then the TV's 4:3 picture
    fc = "".join(f"[{i}:v]scale=1536:1344:flags=neighbor,setsar=1[v{i}];" for i in range(n))
    fc += "".join(f"[v{i}][{i}:a]" for i in range(n)) + f"concat=n={n}:v=1:a=1[cv][ca];"
    fc += "[cv]scale=1440:1080:flags=lanczos,setsar=1,format=yuv420p[v]"
    for out, a0, a1 in jobs:
        print("Making", os.path.basename(out))
        ss = ["-ss", f"{a0 / FPS:.4f}"]
        cmd = [ff, "-y", "-loglevel", "error", "-stats"]
        for p in parts:
            cmd += (ss if n == 1 else []) + ["-i", p]       # one file: jump there (quick)
        cmd += ["-filter_complex", fc, "-map", "[v]", "-map", "[ca]"] + (ss if n > 1 else [])
        if a1:
            cmd += ["-t", f"{(a1 - a0) / FPS:.4f}"]
        cmd += ["-c:v", "libx264", "-crf", "16", "-preset", "fast", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out]
        subprocess.run(cmd, check=True)
    if not a.test:
        shutil.rmtree(raw)
        subprocess.run(f'explorer /select,"{jobs[0][0]}"')
    print("Done:", *[j[0] for j in jobs], sep="\n  ")


if __name__ == "__main__":
    main()
