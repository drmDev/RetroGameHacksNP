"""Regenerate a hack's representative screenshots with the BizHawk harness.

  python tools/common/screenshots.py <game>

Each game may have <game>/screenshots/capture.txt: harness commands (see
tools/common/bizhawk/run.lua) that load a savestate and take `shot NAME` frames.
Every shot is copied to <game>/screenshots/NAME.png at the system's size:
  NES:  256x240, the full frame as the harness takes it.
  SNES: 512x478 (what romhacking.net expects): the harness's 256x224 frame scaled
        2x with sharp pixels to 512x448, then smoothly stretched to 478 lines.
The system comes from the original ROM's extension in the game folder. Steps:
  1. Patched ROM: the original ROM (found by the CRC32 in dist/readme.txt, in the
     game folder, never committed) with the patch in dist/ applied, written to the work folder.
  2. Run tools/common/bizhawk/run.sh with capture.txt. The work folder
     release/shot-work/<folder>/ keeps the savestates (`load`/`save` paths are
     relative to it) and a fresh shots/ folder for each run.
  3. Copy, scale (SNES) and size-check the shots named in capture.txt.

Savestates are made once, by the hack-screenshots skill, from the patched ROM.
release.py calls capture() before it publishes. With no capture.txt, or no
original ROM, capture() does nothing and says so.
"""
import re
import shutil
import subprocess
import sys
import zlib
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))
import games  # noqa: E402
import patches  # noqa: E402

HARNESS = ROOT / "tools" / "common" / "bizhawk" / "run.sh"
ROM_EXTS = {".sfc", ".smc", ".nes", ".gen", ".bin", ".smd"}
# system: (frame the harness takes, size of the published screenshot)
SYSTEMS = {
    "nes": ((256, 240), (256, 240)),
    "snes": ((256, 224), (512, 478)),
}
SYSTEM_OF_EXT = {".nes": "nes", ".sfc": "snes", ".smc": "snes"}


def system_of(game_dir):
    """The game's system, from the extension of the ROMs in its folder (NES if none)."""
    found = {SYSTEM_OF_EXT[p.suffix.lower()] for p in Path(game_dir).iterdir()
             if p.suffix.lower() in SYSTEM_OF_EXT}
    if len(found) > 1:
        fail(f"{game_dir} holds ROMs of several systems: {sorted(found)}")
    return found.pop() if found else "nes"


def expected_size(game_dir):
    return SYSTEMS[system_of(game_dir)][1]


def to_published(im, system):
    """The harness frame as the published screenshot (see the module docstring)."""
    frame, size = SYSTEMS[system]
    if im.size != frame:
        return None
    if frame == size:
        return im
    im = im.convert("RGB")
    sharp = im.resize((frame[0] * 2, frame[1] * 2), Image.NEAREST)
    return sharp.resize(size, Image.LANCZOS)


def fail(msg):
    sys.exit(f"screenshots: {msg}")


def shot_names(cmds_file):
    names = []
    for line in cmds_file.read_text(encoding="utf-8").splitlines():
        words = line.split()
        if words[:1] == ["shot"]:
            if len(words) != 2:
                fail(f"{cmds_file}: 'shot' needs exactly one name: {line!r}")
            names.append(words[1])
    return names


def capture(game_dir, dist=None):
    """Regenerate game_dir/screenshots/*.png from capture.txt. Returns the PNG paths."""
    game_dir = Path(game_dir)
    dist = Path(dist) if dist else game_dir / "dist"
    cmds_file = game_dir / "screenshots" / "capture.txt"
    if not cmds_file.is_file():
        return []

    # Find the original ROM from the readme's CRC32 and apply the patch to it.
    readme = dist / "readme.txt"
    m = re.search(r"CRC32:\s*([0-9A-Fa-f]{8})", readme.read_text(encoding="utf-8")) if readme.is_file() else None
    if not m:
        fail(f"{readme} has no CRC32 line; cannot find the original ROM")
    want = int(m.group(1), 16)
    found = patches.find(dist)
    if len(found) != 1:
        fail(f"expected exactly one .ips or .bps in {dist}, found {len(found)}")
    orig = next((p for p in game_dir.iterdir()
                 if p.suffix.lower() in ROM_EXTS and zlib.crc32(p.read_bytes()) == want), None)
    if orig is None:
        print(f"Note: no local ROM with CRC32 {want:08X}; skipped screenshots for {game_dir.name}")
        return []

    work = ROOT / "release" / "shot-work" / game_dir.name
    work.mkdir(parents=True, exist_ok=True)
    rom = work / f"patched{orig.suffix.lower()}"
    rom.write_bytes(patches.apply(orig.read_bytes(), found[0]))

    shots = work / "shots"
    shutil.rmtree(shots, ignore_errors=True)  # a missing shot must not reuse an old file
    names = shot_names(cmds_file)
    if not names:
        fail(f"{cmds_file} has no 'shot' lines")

    # The harness writes into the work folder; run.sh needs forward-slash paths.
    cmd = ["sh", HARNESS.as_posix(), rom.resolve().as_posix(),
           cmds_file.resolve().as_posix(), work.resolve().as_posix()]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        fail(f"harness failed:\n{r.stderr.strip()}")

    out = []
    for name in names:
        src = shots / f"{name}.png"
        if not src.is_file():
            fail(f"harness produced no {name}.png; check the savestates in {work} and the run.log there")
        system = SYSTEM_OF_EXT.get(orig.suffix.lower(), "nes")
        dst = game_dir / "screenshots" / f"{name}.png"
        with Image.open(src) as im:
            pub = to_published(im, system)
            if pub is None:
                frame = SYSTEMS[system][0]
                fail(f"{name}.png is {im.size[0]}x{im.size[1]}, expected {frame[0]}x{frame[1]} from the harness")
            if pub is im:
                shutil.copyfile(src, dst)
            else:
                pub.save(dst, optimize=True)
        out.append(dst)
        print(f"Captured {dst.relative_to(ROOT).as_posix()}")
    return out


def check_sizes(game_dir):
    """Return the screenshots in game_dir/screenshots that are not the system's size."""
    bad = []
    size = expected_size(game_dir)
    for p in sorted((Path(game_dir) / "screenshots").glob("*.png")):
        with Image.open(p) as im:
            if im.size != size:
                bad.append((p, im.size))
    return bad


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    game = games.find(sys.argv[1]) or fail(f"no game {sys.argv[1]!r}: python tools/common/games.py lists them")
    if not capture(game):
        print("Nothing to capture (no screenshots/capture.txt, or no original ROM).")
    for p, size in check_sizes(game):
        w, h = expected_size(game)
        print(f"Warning: {p.relative_to(ROOT).as_posix()} is {size[0]}x{size[1]}, not {w}x{h}")
