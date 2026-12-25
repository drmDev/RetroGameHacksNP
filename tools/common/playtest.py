"""Play-test sessions: the user plays a hack in BizHawk while it is recorded, Claude reads it back.

  python tools/common/playtest.py start <game> [--rom ROM] [--name NAME] [--practice]
      (or double-click playtest.bat in the game's folder, or tools/common/playtest.bat <game>)
      Opens BizHawk (visible, sound as in the user's config) on the game's patched ROM with
      tools/common/bizhawk/playtest.lua recording into release/playtest/<game>/<name>/, which
      becomes the current session. The ROM is copied into the session, so replays use the exact
      build that was played; it runs as "<game> playtest", so each game has its own savestate
      slots, and slots saved on an older build are named on screen. ROM default: the newest
      ROM file in the game's folder (games.py finds it) that is not the original (the one whose CRC32 dist/readme.txt names). tools/<game>/watch.txt (lines
      "name hexaddr [domain]") picks the RAM bytes logged every second. Controller settings changed
      in BizHawk during a session are kept for the game's next one. --practice adds
      tools/<game>/practice.lua, which plays the other player (PT_EXTRA in playtest.lua).
  python tools/common/playtest.py status [session]
      What was played: segments, frames, marks, the last watch.log lines, and two contact sheets
      to look at: last10s.png (the last 10 s, 3 shots a second, oldest first) and timeline.png
      (one shot every 5 s, the last 24). Session: a folder, a name under the current game, or the
      current session (release/playtest/current.txt).
  python tools/common/playtest.py goto [session] (--mark N | --frame F | --seg S [--at K]) [--out NAME] [--shots K]
                                     [--log 5A,62,3A8 [--logn K]]
      Replays the recording headless (tools/common/bizhawk/replay.lua) to that point and writes
      replay/NAME.State and replay/NAME.png (default "at"), checking the recorded RAM hashes.
      The state then serves run.sh / lua.sh tests like any other. --shots K: a shot every K frames
      on the way; --log: those RAM bytes every --logn frames in replay/NAME.log.
  python tools/common/playtest.py list

Keyboard M in BizHawk marks a moment (mark_N.png and mark_N.State in the session, "MARKn" in
watch.log), so the user can say "mark 3: he fell in the water".
"""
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
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import games  # noqa: E402

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
ROOT = os.path.join(REPO, "release", "playtest")
CURRENT = os.path.join(ROOT, "current.txt")
BH = r"C:\Games\_MISC\BizHawk"
ROM_EXT = (".nes", ".sfc", ".smc", ".md", ".gen", ".bin", ".gb", ".gbc", ".gba", ".sms", ".pce")
LUA_SH = os.path.join(REPO, "tools", "common", "bizhawk", "lua.sh")


def fwd(p):
    return os.path.abspath(p).replace("\\", "/")


def game_dir(game):
    return str(games.find(game) or sys.exit(f"no game {game!r}: python tools/common/games.py lists them"))


def original_crc(game):
    try:
        txt = open(os.path.join(game_dir(game), "dist", "readme.txt"), encoding="utf-8").read()
    except OSError:
        return None
    m = re.search(r"^- CRC32: ([0-9A-Fa-f]{8})", txt, re.M)
    return int(m.group(1), 16) if m else None


def pick_rom(game):
    orig = original_crc(game)
    roms = []
    for p in glob.glob(os.path.join(glob.escape(game_dir(game)), "*")):
        if p.lower().endswith(ROM_EXT) and os.path.isfile(p):
            data = open(p, "rb").read()
            crcs = {zlib.crc32(data), zlib.crc32(data[16:]) if data[:4] == b"NES\x1a" else None}
            if orig not in crcs:
                roms.append(p)
    if not roms:
        sys.exit(f"no patched ROM in {game}/: build it or pass --rom")
    return max(roms, key=os.path.getmtime)


def session_dir(arg):
    if arg:
        if os.path.isdir(arg):
            return os.path.abspath(arg)
        cur = current()
        hits = glob.glob(os.path.join(ROOT, "*", arg))
        if cur:
            near = os.path.join(os.path.dirname(cur), arg)
            if os.path.isdir(near):
                return near
        if len(hits) == 1:
            return hits[0]
        sys.exit(f"no session {arg!r}")
    cur = current()
    if not cur:
        sys.exit("no current session: playtest.py start <game>")
    return cur


def current():
    try:
        p = open(CURRENT, encoding="utf-8").read().strip()
    except OSError:
        return None
    return p if os.path.isdir(p) else None


PAD_KEYS = ("AllTrollers", "AllTrollersAutoFire", "AllTrollersAnalog")


def keep_pads(cfg, sess):
    """Controller settings made during a play test live on: each controller type is taken from this
    game's last session, unless the user has since changed it in their own BizHawk config.
    base_pads.json in the session = what their own config said when it started."""
    json.dump({k: cfg.get(k, {}) for k in PAD_KEYS},
              open(os.path.join(sess, "base_pads.json"), "w", encoding="utf-8"))
    olds = [p for p in glob.glob(os.path.join(os.path.dirname(sess), "*", "play_config.ini"))
            if os.path.dirname(p) != sess]
    for path in sorted(olds, key=os.path.getmtime, reverse=True):
        try:
            last = json.load(open(path, encoding="utf-8-sig"))
        except (OSError, ValueError):
            continue
        try:
            base = json.load(open(os.path.join(os.path.dirname(path), "base_pads.json"), encoding="utf-8"))
        except (OSError, ValueError):
            base = {}
        for k in PAD_KEYS:
            for pad, keys in last.get(k, {}).items():
                mine = cfg.setdefault(k, {}).get(pad)
                if pad not in base.get(k, {}) or base[k][pad] == mine:
                    cfg[k][pad] = keys
        return


def old_states(game, stem, crc):
    """Names of the game's play-test savestates (BizHawk's <system>/State/<stem>.*) made on another
    build than crc. <game>/builds.json: "last" = build of the session before this one, "states" =
    {file: [mtime, build]}; a file that is new or rewritten since then was made in that session."""
    path = os.path.join(ROOT, game, "builds.json")
    try:
        b = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        b = {}
    known, now = b.get("states", {}), {}
    for p in glob.glob(os.path.join(BH, "*", "State", glob.escape(stem) + ".*.State")):
        n, t = os.path.basename(p), int(os.path.getmtime(p))
        now[n] = known[n] if n in known and known[n][0] == t else [t, b.get("last", "")]
    json.dump({"last": crc, "states": now}, open(path, "w", encoding="utf-8"), indent=1)
    return sorted(n for n, (_, c) in now.items() if c and c != crc)


def play_config(sess):
    """The user's BizHawk config with the cores the headless harness uses (so savestates load
    in replays): SNES on BSNESv115+. Sound and display stay as the user has them; controller
    settings changed in an earlier play test of the game are kept (keep_pads)."""
    src = open(os.path.join(BH, "config.ini"), encoding="utf-8-sig").read()
    src = src.replace('"SNES": "Snes9x"', '"SNES": "BSNESv115+"')
    cfg = json.loads(src)
    keep_pads(cfg, sess)
    path = os.path.join(sess, "play_config.ini")
    json.dump(cfg, open(path, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    return path


def cmd_start(a):
    game = os.path.basename(game_dir(a.game))
    rom = os.path.abspath(a.rom) if a.rom else pick_rom(game)
    name = a.name or datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    sess = os.path.join(ROOT, game, name)
    for d in ("", "shots", "timeline", "replay"):
        os.makedirs(os.path.join(sess, d), exist_ok=True)
    srom = os.path.join(sess, "rom" + os.path.splitext(rom)[1].lower())
    shutil.copyfile(rom, srom)
    # BizHawk names savestates and cartridge saves after the ROM file, so it plays a name of the
    # game's own (as rom.*, every game shared the same slots: a Jedi state loaded into Empire crashed
    # BizHawk). A second name for the same file: replays and tools keep using rom.*.
    stem = f"{game} playtest"
    played = os.path.join(sess, stem + os.path.splitext(srom)[1])
    if os.path.exists(played):
        os.remove(played)
    os.link(srom, played)
    watch = os.path.join(REPO, "tools", game, "watch.txt")
    if os.path.isfile(watch):
        shutil.copyfile(watch, os.path.join(sess, "watch.txt"))
    open(os.path.join(sess, "source_rom.txt"), "w", encoding="utf-8").write(rom + "\n")
    open(CURRENT, "w", encoding="utf-8").write(sess + "\n")
    cfg = play_config(sess)
    env = dict(os.environ, PT_DIR=fwd(sess))
    old = old_states(game, stem, f"{zlib.crc32(open(srom, 'rb').read()):08X}")
    if old:
        slots = ", ".join(re.sub(r".*QuickSave(\d+)\.State", r"slot \1", n) for n in old)
        env["PT_NOTE"] = f"Saved on an older build, may misbehave: {slots}"
        print(env["PT_NOTE"])
    if a.practice:
        extra = os.path.join(REPO, "tools", game, "practice.lua")
        if not os.path.isfile(extra):
            sys.exit(f"no {extra}")
        env["PT_EXTRA"] = fwd(extra)
    lua = os.path.join(REPO, "tools", "common", "bizhawk", "playtest.lua")
    # the user plays this one: a normal window, detached from this shell
    subprocess.Popen([os.path.join(BH, "EmuHawk.exe"), f"--config={cfg}", f"--lua={lua}", played],
                     cwd=BH, env=env, creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"session {sess}\nrom {rom}")


def segments(sess):
    out = []
    for p in sorted(glob.glob(os.path.join(sess, "seg_*.txt"))):
        n = int(re.search(r"seg_(\d+)", p).group(1))
        start, frames, marks = None, 0, []
        for line in open(p, encoding="utf-8"):
            if line.startswith("# frame"):
                start = int(line.split()[2])
            elif line.startswith("M "):
                marks.append((int(line.split()[1]), frames))
            elif line[:1] not in ("H", "#", ""):
                frames += 1
        out.append((n, start, frames, marks))
    return out


def sheet(files, path, cols=6):
    from PIL import Image
    if not files:
        return None
    ims = []
    for f in files:
        try:
            ims.append(Image.open(f).convert("RGB"))
        except OSError:
            pass
    if not ims:
        return None
    w, h = ims[0].size
    g = Image.new("RGB", (w * min(cols, len(ims)), h * ((len(ims) + cols - 1) // cols)))
    for i, im in enumerate(ims):
        g.paste(im, ((i % cols) * w, (i // cols) * h))
    g.save(path)
    return path


def cmd_status(a):
    sess = session_dir(a.session)
    print(f"session {sess}")
    info = os.path.join(sess, "info.txt")
    if os.path.isfile(info):
        for line in open(info, encoding="utf-8"):
            if not line.startswith("buttons"):
                print("  " + line.rstrip())
    total, empty = 0, 0
    for n, start, frames, marks in segments(sess):
        total += frames
        if frames == 0:
            empty += 1
            continue
        m = "".join(f", mark {k} at +{f}" for k, f in marks)
        print(f"  seg {n}: frame {start}, {frames} frames ({frames / 60:.0f} s){m}")
    print(f"  played {total} frames ({total / 3600:.1f} min)" + (f", {empty} empty segments" if empty else ""))
    wl = os.path.join(sess, "watch.log")
    if os.path.isfile(wl):
        lines = open(wl, encoding="utf-8").read().splitlines()
        marks = [l for l in lines if l.startswith("MARK")]
        print("watch.log marks:" if marks else "watch.log: no marks")
        for l in marks:
            print("  " + l)
        print(f"watch.log last {min(a.lines, len(lines))} lines:")
        for l in (lines[-a.lines:] if a.lines > 0 else []):
            print("  " + l)
    try:
        newest = int(open(os.path.join(sess, "latest.txt")).read().split()[0])
        ring = [os.path.join(sess, "shots", f"{(newest + i) % 30 + 1:02d}.png") for i in range(30)]
        ring = [p for p in ring if os.path.isfile(p)]
    except (OSError, ValueError, IndexError):
        ring = []
    tl = sorted(glob.glob(os.path.join(sess, "timeline", "*.png")))[-24:]
    for name, files in (("last10s.png", ring), ("timeline.png", tl)):
        p = sheet(files, os.path.join(sess, name))
        if p:
            print(f"{name}: {p} ({len(files)} shots)")
    for p in sorted(glob.glob(os.path.join(sess, "mark_*.png")), key=lambda s: int(re.findall(r"\d+", s)[-1])):
        print(f"mark shot: {p}")


def cmd_goto(a):
    sess = session_dir(a.session)
    segs = segments(sess)
    if not segs:
        sys.exit("no segments recorded")
    if a.mark is not None:
        hit = [s for s in segs if any(k == a.mark for k, _ in s[3])]
        if not hit:
            sys.exit(f"no mark {a.mark}")
        seg, to = hit[-1][0], f"mark:{a.mark}"
    elif a.frame is not None:
        hit = [s for s in segs if s[1] is not None and s[1] <= a.frame <= s[1] + s[2]]
        if not hit:
            sys.exit(f"frame {a.frame} is in no segment")
        seg, to = hit[-1][0], str(a.frame - hit[-1][1])
    elif a.seg is not None:
        seg, to = a.seg, (str(a.at) if a.at is not None else "end")
    else:
        sys.exit("give --mark, --frame or --seg")
    rd = os.path.join(sess, "replay")
    os.makedirs(rd, exist_ok=True)
    roms = glob.glob(os.path.join(sess, "rom.*"))
    env = dict(os.environ, PT_DIR=fwd(sess), SEG=str(seg), TO=to, OUT=a.out, SHOTS=str(a.shots or 0),
               LOGRAM=a.log or "", LOGN=str(a.logn))
    log = os.path.join(rd, "replay.log")
    n0 = len(open(log).read().splitlines()) if os.path.isfile(log) else 0
    subprocess.run(["sh", LUA_SH, fwd(os.path.join(REPO, "tools", "common", "bizhawk", "replay.lua")),
                    fwd(roms[0]), fwd(rd)], env=env, check=False)
    lines = open(log).read().splitlines() if os.path.isfile(log) else []
    print("\n".join(lines[n0:]) or "replay wrote nothing (see replay/)")
    for ext in ("State", "png"):
        p = os.path.join(rd, f"{a.out}.{ext}")
        if os.path.isfile(p):
            print(p)


def cmd_list(a):
    cur = current()
    for p in sorted(glob.glob(os.path.join(ROOT, "*", "*"))):
        if os.path.isdir(p):
            frames = sum(s[2] for s in segments(p))
            print(f"{'*' if p == cur else ' '} {os.path.relpath(p, ROOT)}  {frames / 3600:.1f} min")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("start")
    s.add_argument("game")
    s.add_argument("--rom")
    s.add_argument("--name")
    s.add_argument("--practice", action="store_true", help="also run tools/<game>/practice.lua (a scripted second player)")
    s.set_defaults(fn=cmd_start)
    s = sub.add_parser("status")
    s.add_argument("session", nargs="?")
    s.add_argument("--lines", type=int, default=10)
    s.set_defaults(fn=cmd_status)
    s = sub.add_parser("goto")
    s.add_argument("session", nargs="?")
    s.add_argument("--mark", type=int)
    s.add_argument("--frame", type=int)
    s.add_argument("--seg", type=int)
    s.add_argument("--at", type=int)
    s.add_argument("--out", default="at")
    s.add_argument("--shots", type=int)
    s.add_argument("--log", help="main-memory bytes to log on the way, hex, comma-separated: replay/NAME.log")
    s.add_argument("--logn", type=int, default=1, help="log every n frames")
    s.set_defaults(fn=cmd_goto)
    s = sub.add_parser("list")
    s.set_defaults(fn=cmd_list)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
