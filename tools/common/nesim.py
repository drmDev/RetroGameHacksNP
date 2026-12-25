"""Where does an NES game lose frames, and does a faster version of it still do the same?

Recorded play tests (playtest.py) run in a copy of BizHawk's NES core, on any version of the ROM, some 25,000 frames a second. It takes the
cartridge types NROM, MMC1, UxROM, CNROM, MMC3, AxROM and GxROM. What it has to know about a game is in tools/<game>/nesim.txt.

  python tools/common/nesim.py <game> sims [session ...]      play tests -> recordings for the simulator (default: all of the game's)
  python tools/common/nesim.py <game> <mode> [ROM ...] [...] [-r TEXT]
  python tools/common/nesim.py help                           every mode with its options, and the lines of nesim.txt

ROM: "orig" (the original), "new" (the newest build in <game>/), "old" (release/speed/<game>/old.nes: a copy of the version that "new" must
do the same as) or a path. Without one: "new"; for `verify` the ROM of each recording. Modes for two ROMs take "old" and "new", or "old" and
the one that is given.
-r TEXT: only recordings with this in their name (<session>/<segment>). Options are environment variables (TOP=20, THREADS=4 ...).

  first steps       boot (the same as BizHawk from power-on?), wait (the loop in which the game waits), watch (RAM over time),
                    verify (the same as BizHawk in every recording?)
  where it goes     bench (lost frames), prof (by routine), hot (by instruction), ram, after, at, flow
  is it right?      poison (the `ignore` line), lock (all recorded frames), call (one routine, any input), fuzz (random changes),
                    nest (interrupts), play (whole games by a bot), mutate (would these tests notice a mistake?)
  was it worth it?  rank (what each routine saved), bench, run (whole games with real timing)

A frame whose work seems to take several pictures (`bench`) mostly means a second wait loop: LIST=1 shows where the CPU was; add it to the
`wait` line. Waiting for sprite 0 or a line of the picture inside a frame counts as work, although it is spare time.
Not in the simulator: the sound chip's frame interrupt and length counters, Power and Reset, games that never use the NMI. Where a game needs
something that is missing, `boot` or `verify` fails.
Needs cargo (rustup.rs); BizHawk for `boot` and `sims`.
"""
import argparse
import contextlib
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import playtest  # noqa: E402

REPO = playtest.REPO
SRC = os.path.join(HERE, "nesim")
TARGET = os.path.join(REPO, "release", "nesim")     # (ignored by git)
TWO = ("lock", "call", "mutate", "fuzz", "rank", "nest", "play")     # modes that compare two ROMs
# what the simulator reads from a savestate (nesim/src/sim.rs)
KEEP = {
    "NES": """ram CIRAM PALRAM OAM soam evenOddDestiny idleSynch vtoggle VRAMBuffer fv v h vt ht _fv _v _h _vt _ht fh status.cycle status.sl
        reg_2000.Value reg_2001.Value reg_2003 cpu_stepcounter install_2006 install_2001 show_bg_new show_obj_new nmi_destiny
        NMI_PendingInstructions Reg2002_vblank_active Reg2002_objhit Reg2002_objoverflow cpu_deadcounter oam_dma_exec oam_dma_index
        oam_dma_addr oam_dma_byte dmc_dma_exec dmc_dma_countdown dmc_realign dmc_reload_countdown DMC_RDY_check call_from_write
        reread_trigger do_the_reread_2002 do_the_reread_2007 do_the_reread_cont_1 do_the_reread_cont_2 reread_opp_4016 reread_opp_4017""".split(),
    "MOS6502X": "A X Y P PC S opcode mi TotalExecutedCycles iflag_pending NMI RDY rdy_freeze branch_irq_hack alu_temp".split(),
    "DMC": """loop_flag timer_reload timer user_address user_length sample_address sample_length sample_buffer sample_buffer_filled
        out_bits_remaining out_silence fill_glitch fill_glitch_2 fill_glitch_2_end pending_disable delay""".split(),
    "Board": """_wram _vram mirroring0 mirroring1 mirroring2 mirroring3 cmd regs mirror a12_old irq_reload irq_counter irq_pending irq_enable
        separator_counter irq_countdown irq_reload_flag just_cleared just_cleared_pending prg chr prg_mode prg_slot chr_mode chr_0 chr_1
        shift_count shift_val""".split(),
}


def facts(game):
    path = os.path.join(REPO, "tools", game, "nesim.txt")
    if not os.path.isfile(path):
        sys.exit(f"{path} is missing. `nesim.py {game} wait` finds its first line, `nesim.py help` has all that can be in it")
    return path


def build():
    """Compiles the simulator if its source has changed. What runs is a copy: Windows can't replace a program that is running."""
    subprocess.run(["cargo", "build", "--release", "-q"], cwd=SRC, env=dict(os.environ, CARGO_TARGET_DIR=TARGET), check=True)
    exe = os.path.join(TARGET, "release", "nesim.exe" if os.name == "nt" else "nesim")
    copy = os.path.join(TARGET, f"nesim-{os.stat(exe).st_mtime_ns}" + os.path.splitext(exe)[1])
    if not os.path.isfile(copy):
        for old in glob.glob(os.path.join(TARGET, "nesim-*")):
            with contextlib.suppress(OSError):
                os.remove(old)
        shutil.copy2(exe, copy)
    return copy


def rom_path(game, name):
    if name == "new":
        return playtest.pick_rom(game)
    if name == "old":
        path = os.path.join(REPO, "release", "speed", game, "old.nes")
        return path if os.path.isfile(path) else sys.exit(f"{path} is missing: copy the ROM there that the new one must be like")
    if name == "orig":
        crc = playtest.original_crc(game)
        for p in glob.glob(os.path.join(playtest.game_dir(game), "*.nes")):
            if zlib.crc32(open(p, "rb").read()) == crc:
                return p
        sys.exit(f"no ROM with the CRC32 of {game}/dist/readme.txt")
    return name


def bizhawk(script, rom, work, **env):
    """Runs a Lua script hidden, with settings of its own in work: text savestates, and saved games that aren't the user's."""
    os.makedirs(work, exist_ok=True)
    cfg = json.load(open(os.path.join(playtest.BH, "config.ini"), encoding="utf-8-sig"))
    cfg["Savestates"]["Type"] = 1
    for p in cfg["PathEntries"]["Paths"]:
        if p["System"] == "NES" and p["Type"] == "Save RAM":
            p["Path"] = os.path.abspath(work)
    json.dump(cfg, open(os.path.join(work, "config.ini"), "w", encoding="utf-8"), indent=2)
    subprocess.run(["sh", playtest.LUA_SH, playtest.fwd(os.path.join(SRC, script)), playtest.fwd(rom), playtest.fwd(work)],
                   env=dict(os.environ, **env), check=False)


def read_state(path):
    """The fields of a text savestate that the simulator needs, as lines "Section.name hexvalue"."""
    with zipfile.ZipFile(path) as z:
        text = z.read("CoreText.txt").decode("latin1")
    section, out = [], []
    for line in text.split("\n"):
        line = line.rstrip("\r")
        m = re.match(r"\[(/?)(.*)\]$", line)
        if m:
            section.pop() if m[1] else section.append(m[2])
        elif section and " " in line:
            k, v = line.split(" ", 1)
            if k in KEEP.get(section[-1], ()):
                out.append(f"{section[-1]}.{k} " + ({"True": "1", "False": "0"}.get(v) or v.removeprefix("0x")))
    return out


def sims_of(session):
    """play-test session -> <session>/sim/sNNNN.sim: a state, the pads that follow it, the recorded RAM hashes"""
    game = os.path.basename(os.path.dirname(session))
    segs = [str(n) for n, _, frames, _ in playtest.segments(session) if frames > 60 and os.path.isfile(os.path.join(session, f"seg_{n:04d}.State"))]
    wait = re.findall(r"^wait +([^#\n]+)", open(facts(game), encoding="utf-8").read(), re.M)
    out = os.path.join(session, "sim")
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)

    def part(i):
        work = os.path.join(out, f"states{i}")
        bizhawk("states.lua", os.path.join(session, "rom.nes"), work, SESSION=playtest.fwd(session), SEGS=" ".join(segs[i::4]), WAIT=" ".join(wait))
        n = 0
        for line in open(os.path.join(work, "states.txt"), encoding="utf-8"):
            seg, skip = map(int, line.split()[:2])
            pads, hashes, played = [], [], 0
            for x in open(os.path.join(session, f"seg_{seg:04d}.txt"), encoding="utf-8"):
                if x.startswith("H "):
                    hashes.append((played - skip, x[2:].strip()))
                elif re.fullmatch(r"[0-9A-Fa-f]+", x.strip()):
                    if int(x, 16) > 0xFFFF:
                        break       # Power or Reset
                    if played >= skip:
                        pads.append(x.strip())
                    played += 1
            lines = read_state(os.path.join(work, f"seg_{seg:04d}.State"))
            lines += ["input " + " ".join(pads)] + [f"hash {k} {h}" for k, h in hashes if k > 0]
            open(os.path.join(out, f"s{seg:04d}.sim"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
            n += 1
        shutil.rmtree(work)
        return n

    with ThreadPoolExecutor(4) as ex:
        n = sum(ex.map(part, range(min(4, len(segs)))))
    print(f"{os.path.basename(session)}: {n} of {len(segs)} segments")


def boot(exe, rom):
    frames = os.environ.get("FRAMES", "3000")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as work:
        ram = playtest.fwd(os.path.join(work, "ram.bin"))
        bizhawk("boot.lua", rom, work, RAM=ram, FRAMES=frames)
        return subprocess.run([exe, "-", "boot", rom], env=dict(os.environ, RAM=ram), check=False).returncode


def show_help():
    print(__doc__)
    for f in sorted(glob.glob(os.path.join(SRC, "src", "*.rs"))):
        # what the modes do is written above the functions that do it
        for block in re.findall(r"(?:^//[/!] .*\n)+", open(f, encoding="utf-8").read(), re.M):
            text = re.sub(r"^//[/!] ?", "", block, flags=re.M)
            if re.match(r"`[a-z]+ <", text):
                print(text)
    print(re.sub(r"^//! ?", "", "".join(x for x in open(os.path.join(SRC, "src", "game.rs"), encoding="utf-8") if x.startswith("//!")), flags=re.M))


def main():
    if len(sys.argv) < 3:
        return show_help() if sys.argv[1:] == ["help"] else print(__doc__)
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("game")
    ap.add_argument("mode")
    ap.add_argument("rest", nargs="*")
    ap.add_argument("-r", dest="only", default="")
    a = ap.parse_intermixed_args()
    root = os.path.join(playtest.ROOT, a.game)
    if a.mode == "sims":
        for s in a.rest or sorted(os.listdir(root)):
            s = os.path.join(root, s)
            if os.path.isfile(os.path.join(s, "rom.nes")):
                sims_of(s)
        return None
    exe = build()
    sims = [p.replace("\\", "/") for p in sorted(glob.glob(os.path.join(root, "*", "sim", "*.sim")))]
    # (their names in what the simulator prints: <session>/<segment>)
    sims = [p for p in sims if a.only in p.replace("/sim/", "/")]
    more = [x for x in a.rest if x not in ("old", "new", "orig") and not x.lower().endswith(".nes")]
    roms = [rom_path(a.game, x) for x in a.rest if x not in more]
    if a.mode in TWO and len(roms) < 2:
        roms = [rom_path(a.game, "old")] + (roms or [rom_path(a.game, "new")])
    if a.mode == "boot":
        return boot(exe, (roms or [rom_path(a.game, "new")])[0])
    if a.mode == "wait":
        return subprocess.run([exe, "-", "wait"] + (roms or [rom_path(a.game, "new")]), check=False).returncode
    if a.mode not in ("play", "run") and not sims:
        sys.exit(f"no recordings: `nesim.py {a.game} sims` (play tests are made with playtest.py)")
    if a.mode == "verify" and not roms:
        for s in sorted({p.rsplit("/sim/", 1)[0] for p in sims}):
            print(os.path.basename(s) + ": ", end="", flush=True)
            subprocess.run([exe, facts(a.game), "verify", s + "/rom.nes"] + [p for p in sims if p.startswith(s + "/")], check=False)
        return None
    return subprocess.run([exe, facts(a.game), a.mode] + (roms or [rom_path(a.game, "new")]) + more + sims, check=False).returncode


if __name__ == "__main__":
    sys.exit(main())
