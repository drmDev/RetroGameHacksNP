"""Games are found by name wherever they are, and the checks still reach them there.
Run: python -m unittest discover -s tools/common -p "test_*.py"
"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import check  # noqa: E402
import games  # noqa: E402


class Find(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name).resolve()
        for p in ("games/nes/jackal", "games/snes/mcarnage", "bad-dudes", "tools/jackal", "docs"):
            (self.root / p).mkdir(parents=True)
        (self.root / "bad-dudes" / "make_x.py").write_text('"""Doc."""')

    def test_by_name_or_path(self):
        jackal = self.root / "games" / "nes" / "jackal"
        for name in ("jackal", "Jackal", "jackal/", "games/nes/jackal", "games\\nes\\jackal\\"):
            self.assertEqual(games.find(name, self.root), jackal, name)
        self.assertEqual(games.find("mCarnage", self.root).name, "mcarnage")        # the name of the release tag
        self.assertEqual(games.find("bad-dudes", self.root), self.root / "bad-dudes")

    def test_not_a_game(self):
        for name in ("docs", "tools", "nes", "games", "nothing", ""):
            self.assertIsNone(games.find(name, self.root), name)

    def test_one_name_one_game(self):
        (self.root / "games" / "snes" / "jackal").mkdir()
        self.assertRaises(ValueError, games.folders, self.root)

    def test_checks_reach_games(self):
        bad = [self.root / p for p in ("games/nes/jackal/make_y.py", "games/nes/jackal/dist/readme.txt", "bad-dudes/make_z.py")]
        for f in bad:
            f.parent.mkdir(exist_ok=True)
            f.write_text("")
        with mock.patch.object(check, "ROOT", self.root):
            for f in bad:
                self.assertTrue(check.check_file(f), f)
            self.assertEqual(check.check_file(self.root / "bad-dudes" / "make_x.py"), [])
            with mock.patch.object(check, "report", return_value=0) as report, mock.patch("builtins.print"):
                check.main([])
            self.assertLessEqual(set(bad), set(report.call_args[0][0]))


if __name__ == "__main__":
    unittest.main()
