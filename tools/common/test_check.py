"""Every rule of check.py and release.py must fail on a violation and pass on good input.
Run: python -m unittest discover -s tools/common -p "test_*.py"
"""
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import check  # noqa: E402
import release  # noqa: E402

GOOD_README = """My Hack

CONTROLS
- Start: Begin game

WHAT'S CHANGED
Adds a thing.

ROM REQUIRED
- Game: Game (USA)
- Format: .nes with 16-byte iNES header
- Size: 262,160 bytes
- CRC32: A87F8344
- MD5: 126EE911B9FD35500A44FA77C36719E8
- SHA-1: 89F5206BF561352915F3F745227F98F008E66E86

HOW TO PATCH
Apply My Hack.ips to a copy of your original ROM.
"""
GOOD_LAUNCHER = """#!/bin/sh
sed -i 's/"SoundEnabled": true/"SoundEnabled": false/' "$W/config.ini"
HID=tools/common/hidden.py
python "$HID" --timeout 9 \\
  C:/Games/_MISC/BizHawk/EmuHawk.exe --lua=x.lua "$1"
"""


class Launchers(unittest.TestCase):
    def test_good(self):
        self.assertEqual(check.check_launcher(GOOD_LAUNCHER), [])
        self.assertEqual(check.check_launcher("sh lua.sh a b c  # not EmuHawk itself"), [])

    def test_visible_window(self):
        self.assertIn("focus", check.check_launcher(GOOD_LAUNCHER.replace('python "$HID" --timeout 9', "timeout 9"))[0])

    def test_sound(self):
        self.assertIn("sound", check.check_launcher(GOOD_LAUNCHER.replace("false", "true"))[0])


class Lua(unittest.TestCase):
    def test_terminal_window(self):
        self.assertIn("Terminal", check.check_lua("os.execute('mkdir x')")[0])
        self.assertIn("Terminal", check.check_lua("local p = io.popen('dir')")[0])

    def test_good(self):
        self.assertEqual(check.check_lua("CreateDirectory(dir)  -- (os.execute flashes a window)"), [])


class Commands(unittest.TestCase):
    def test_direct_launch_refused(self):
        for c in ("cd /c/BizHawk && ./EmuHawk.exe --lua=x.lua rom.nes", "C:/BizHawk/EmuHawk.exe rom",
                  'BH_DIR="a b" timeout 300 ./EmuHawk.exe rom', '& "C:\\BizHawk\\EmuHawk.exe" rom',
                  "Start-Process C:\\BizHawk\\EmuHawk.exe",
                  "cat > a.txt <<'E'\nwait 1\nE\n./EmuHawk.exe rom"):
            self.assertTrue(check.starts_emuhawk(c), c)

    def test_others_allowed(self):
        for c in ("python tools/common/hidden.py --timeout 9 C:/B/EmuHawk.exe --lua=x r", "grep -rn 'EmuHawk.exe' .",
                  "tasklist | grep EmuHawk.exe", 'git commit -m "run EmuHawk.exe via lua.sh"',
                  "cat > notes.txt <<'E'\n./EmuHawk.exe rom\nE\nls"):
            self.assertFalse(check.starts_emuhawk(c), c)


class AgentsFile(unittest.TestCase):
    def test_size_limit(self):
        old = check.ROOT
        with tempfile.TemporaryDirectory() as d:
            check.ROOT = Path(d).resolve()
            try:
                f = check.ROOT / "AGENTS.md"
                f.write_text("x" * check.AGENTS_MAX)
                self.assertEqual(check.check_file(f), [])
                f.write_text("x" * (check.AGENTS_MAX + 1))
                self.assertIn("docstring", check.check_file(f)[0])
            finally:
                check.ROOT = old


class Readme(unittest.TestCase):
    def test_good(self):
        self.assertEqual(release.readme_problems(GOOD_README, "My Hack.ips"), [])

    def test_violations(self):
        for old, new in (("My Hack\n\n", "My Hack\n"), ("WHAT'S CHANGED", "WHAT\u2019S CHANGED"),
                         ("- CRC32: ", "CRC32: "), ("- MD5: 1", "- MD5:  1"), ("Adds a", "\tAdds a"),
                         ("HOW TO PATCH\n", "HOW TO PATCH\n----\n"), ("My Hack.ips", "Other.ips"),
                         ("ROM REQUIRED\n", "")):
            self.assertTrue(release.readme_problems(GOOD_README.replace(old, new, 1), "My Hack.ips"), (old, new))


class Roms(unittest.TestCase):
    def setUp(self):
        self.orig = random.Random(1).randbytes(0x20000)

    def test_ips_with_moved_data(self):
        grown = self.orig[:0x100] + bytes(0x8000) + self.orig[0x100:]
        self.assertIn(".bps", release.rom_problems(self.orig, grown, ".nes", ".ips")[0])
        self.assertEqual(release.rom_problems(self.orig, grown, ".nes", ".bps"), [])
        self.assertEqual(release.rom_problems(self.orig, self.orig + b"\1" * 0x8000, ".nes", ".ips"), [])

    def test_snes_checksum(self):
        rom = bytearray(self.orig)
        rom[0x7FDC:0x7FE0] = b"\xff\xff\0\0"
        s = sum(rom) & 0xFFFF
        self.assertTrue(release.rom_problems(self.orig, bytes(rom), ".sfc", ".bps"))
        rom[0x7FDC:0x7FE0] = (s ^ 0xFFFF).to_bytes(2, "little") + s.to_bytes(2, "little")
        self.assertEqual(release.rom_problems(self.orig, bytes(rom), ".sfc", ".bps"), [])

    def test_genesis_checksum(self):
        rom = bytearray(self.orig)
        s = sum(int.from_bytes(rom[i:i + 2], "big") for i in range(0x200, len(rom), 2)) & 0xFFFF
        rom[0x18E:0x190] = s.to_bytes(2, "big")
        self.assertEqual(release.rom_problems(self.orig, bytes(rom), ".gen", ".bps"), [])
        rom[0x18F] ^= 1
        self.assertTrue(release.rom_problems(self.orig, bytes(rom), ".gen", ".bps"))


class Uncommitted(unittest.TestCase):
    """A release is blocked by changes in its own game's folder only."""

    def test_only_the_games_folder_counts(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(release, "ROOT", Path(d)):
            root = Path(d)
            for name in ("tmnt", "tmnt3", "tools"):
                (root / name).mkdir()
                (root / name / "a.txt").write_text("1")
            for cmd in (["init", "-q"], ["add", "."],
                        ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
                subprocess.run(["git", *cmd], cwd=d, check=True, capture_output=True)
            self.assertEqual(release.uncommitted("tmnt"), ([], []))
            (root / "tools" / "a.txt").write_text("22")
            (root / "tmnt3" / "new.txt").write_text("1")        # a name that starts the same
            own, other = release.uncommitted("tmnt")
            self.assertEqual((own, len(other)), ([], 2))
            (root / "tmnt" / "a.txt").write_text("22")          # changed
            (root / "tmnt" / "new.txt").write_text("1")         # untracked
            own, other = release.uncommitted("tmnt")
            self.assertEqual((len(own), len(other)), (2, 2))


if __name__ == "__main__":
    unittest.main()
