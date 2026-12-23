"""Package a hack's dist/ folder and publish it as a GitHub release.

  python tools/common/release.py <game folder> <version> [--dry-run]
  e.g. python tools/common/release.py rock-n-roll-racing 1.0

Each game has its own release line, tagged <folder>-v<version>
(rock-n-roll-racing-v1.0). Steps:
  1. Check: dist/ holds readme.txt and exactly one patch, .ips or .bps (parts of the hack as
     separate patches go in dist/optional/); the readme names that patch; the working tree is clean; the tag is not taken locally or on GitHub.
     (--dry-run only warns about uncommitted changes.)
  2. Verify: if a ROM matching the readme's CRC32 is in the game folder, apply
     the patch to it (catches a corrupt or mismatched patch). Skipped when the
     ROM is absent; ROMs are never committed.
  3. Build release/<folder>-v<version>.zip with everything in dist/: readme.txt,
     the patch and any extras such as dist/art/ (paths kept relative to dist/).
  4. Tag, push the tag, and `gh release create` with the zip attached (not
     marked "Latest": each game has its own release line). The
     title is the readme's first line plus the version; the notes are its
     WHAT'S CHANGED and ROM REQUIRED sections.
--dry-run stops after step 3 and prints the title and notes.
"""
import re
import subprocess
import sys
import zipfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))
import patches  # noqa: E402
import screenshots  # noqa: E402

ROM_EXTS = {".sfc", ".smc", ".nes", ".gen", ".bin", ".smd"}


def fail(msg):
    sys.exit(f"release: {msg}")


def run(*cmd, check=True):
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if check and r.returncode:
        fail(f"{' '.join(cmd)} failed:\n{r.stderr.strip()}")
    return r


def apply_patch(data, path):
    try:
        return patches.apply(data, path)
    except ValueError as e:
        fail(f"{path.name}: {e}")


def is_heading(lines, i):
    """A heading is an all-caps line (no lowercase, 3+ letters) after a blank line."""
    line = lines[i]
    return (i > 0 and not lines[i - 1].strip() and not line.startswith("-")
            and len(re.findall(r"[A-Z]", line)) >= 3 and not re.search(r"[a-z]", line))


def sections(text):
    """Map each all-caps HEADING line to its body text (up to the next heading)."""
    lines, out, name = text.splitlines(), {}, None
    for i, line in enumerate(lines):
        if is_heading(lines, i):
            name = line.strip()
            out[name] = []
        elif name:
            out[name].append(line)
    return {k: "\n".join(v).strip() for k, v in out.items()}


def format_problems(text):
    """The readme is pasted into romhacking.net, which collapses runs of spaces and
    drops indentation: so no layout may depend on them. See AGENTS.md."""
    probs = []
    for n, line in enumerate(text.splitlines(), 1):
        if "\t" in line or line != line.strip() or "  " in line:
            probs.append(f"line {n}: indent, tab or double space: {line!r}")
        elif re.fullmatch(r"[-=]{3,}", line):
            probs.append(f"line {n}: underline (write the heading in capitals instead)")
    return probs


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    dry = "--dry-run" in argv
    if len(args) != 2:
        sys.exit(__doc__)
    game, version = args[0].strip("/\\"), args[1].lstrip("v")
    game_dir, dist = ROOT / game, ROOT / game / "dist"
    tag = f"{game}-v{version}"

    # 1. Check inputs.
    if not dist.is_dir():
        fail(f"{dist} not found")
    readme = dist / "readme.txt"
    if not readme.is_file():
        fail(f"{readme} not found")
    found = patches.find(dist)
    if len(found) != 1:
        fail(f"expected exactly one .ips or .bps in {dist}, found {len(found)}")
    patch = found[0]
    text = readme.read_text(encoding="utf-8")
    if patch.name not in text:
        fail(f"readme.txt does not mention the patch file name '{patch.name}'")
    probs = format_problems(text)
    if probs:
        fail("readme.txt breaks the plain-text format:\n  " + "\n  ".join(probs))
    secs = sections(text)
    for need in ("WHAT'S CHANGED", "ROM REQUIRED"):
        if need not in secs:
            fail(f"readme.txt has no '{need}' section")

    if run("git", "status", "--porcelain").stdout.strip():
        if not dry:
            fail("working tree has uncommitted changes; commit them first")
        print("Warning: working tree has uncommitted changes (a real release would stop here)")
    if run("git", "rev-parse", "-q", "--verify", f"refs/tags/{tag}", check=False).returncode == 0:
        fail(f"tag {tag} already exists locally")
    if run("git", "ls-remote", "--tags", "origin", tag).stdout.strip():
        fail(f"tag {tag} already exists on origin")

    # 2. Verify the patch against the original ROM, if present.
    m = re.search(r"CRC32:\s*([0-9A-Fa-f]{8})", text)
    if not m:
        fail("readme.txt has no CRC32 line")
    want_crc = int(m.group(1), 16)
    roms = [p for p in game_dir.iterdir() if p.suffix.lower() in ROM_EXTS]
    orig = next((p for p in roms if zlib.crc32(p.read_bytes()) == want_crc), None)
    if orig:
        data = orig.read_bytes()
        patched = apply_patch(data, patch)
        if patched == data:
            fail("patch changes nothing")
        print(f"Verified: {patch.name} applies to {orig.name} (CRC32 {want_crc:08X}) "
              f"-> CRC32 {zlib.crc32(patched):08X}")
        built = [p for p in roms if p != orig and p.read_bytes() == patched]
        if built:
            print(f"Verified: result is identical to {built[0].name}")
        for extra in sorted(p for p in dist.rglob("*")
                            if p.suffix.lower() in patches.FORMATS and p.parent != dist):
            if apply_patch(data, extra) == data:
                fail(f"{extra.name} changes nothing")
            print(f"Verified: {extra.relative_to(dist).as_posix()} applies too")
    else:
        print(f"Note: no local ROM with CRC32 {want_crc:08X}; skipped patch check")

    # 2b. Regenerate the screenshots from screenshots/capture.txt, if the game has one.
    shots = screenshots.capture(game_dir, dist)
    if shots:
        changed = run("git", "status", "--porcelain", "--", f"{game}/screenshots").stdout.strip()
        if changed:
            msg = f"screenshots changed; review and commit them first:\n{changed}"
            if not dry:
                fail(msg)
            print(f"Warning: {msg}")
    for p, size in screenshots.check_sizes(game_dir):
        w, h = screenshots.expected_size(game_dir)
        print(f"Warning: {p.relative_to(ROOT).as_posix()} is {size[0]}x{size[1]}, not {w}x{h}")

    # 3. Build the zip.
    out_dir = ROOT / "release"
    out_dir.mkdir(exist_ok=True)
    zip_path = out_dir / f"{tag}.zip"
    files = sorted(p for p in dist.rglob("*") if p.is_file())
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(f, f.relative_to(dist).as_posix())
    print(f"Built {zip_path.relative_to(ROOT)}:")
    for f in files:
        print(f"  {f.relative_to(dist).as_posix()}")

    title = f"{text.splitlines()[0].strip()} v{version}"
    folders = [f"`{d.name}/`" for d in sorted(dist.iterdir()) if d.is_dir()]
    extras = f", plus {', '.join(folders)}" if folders else ""
    notes = (f"## What's changed\n\n{secs["WHAT'S CHANGED"]}\n\n"
             f"## ROM required\n\n{secs['ROM REQUIRED']}\n\n"
             f"Download `{zip_path.name}`: it holds the `{patch.suffix}` patch and `readme.txt` "
             f"with patching instructions{extras}.\n")

    if dry:
        print(f"\n[dry run] would tag {tag} and publish:\n\nTitle: {title}\n\n{notes}")
        return

    # 4. Tag, push, publish.
    notes_file = out_dir / f"{tag}-notes.md"
    notes_file.write_text(notes, encoding="utf-8")
    run("git", "tag", "-a", tag, "-m", title)
    run("git", "push", "origin", tag)
    r = run("gh", "release", "create", tag, str(zip_path), "--title", title,
            "--notes-file", str(notes_file), "--verify-tag",
            "--latest=false")  # one release line per game: no repo-wide "latest"
    print(f"Published {tag}: {r.stdout.strip()}")


if __name__ == "__main__":
    main(sys.argv[1:])
