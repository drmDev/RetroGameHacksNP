"""hidden.py runs at most MOST programs at once, the others wait, and a killed run gives its place back.
Run: python -m unittest discover -s tools/common -p "test_*.py"
"""
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
if sys.platform != "win32":
    raise unittest.SkipTest("hidden.py uses Windows desktops")
import hidden  # noqa: E402

RUN = "import sys; sys.path.insert(0, sys.argv[1]); import hidden; hidden.PLACE = sys.argv[2]; hidden.MOST = 2; " \
      "sys.exit(hidden.run(sys.argv[3:]))"
JOB = "import sys, time; a = time.time(); open(sys.argv[1] + '.on', 'w').close(); time.sleep(float(sys.argv[2])); " \
      "open(sys.argv[1], 'w').write(f'{a} {time.time()}')"


class Places(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        self.place = f"test{os.getpid()}{self.id()}"

    def start(self, name, seconds):
        return subprocess.Popen([sys.executable, "-c", RUN, str(HERE), self.place,
                                 sys.executable, "-c", JOB, str(self.dir / name), str(seconds)])

    def wait_for(self, *names):
        end = time.time() + 20
        while not all((self.dir / n).exists() for n in names):
            self.assertLess(time.time(), end, names)
            time.sleep(0.02)

    def test_never_more_than_allowed(self):
        runs = [self.start(str(i), 0.4) for i in range(5)]
        self.assertEqual([r.wait(30) for r in runs], [0] * 5)
        times = [[float(x) for x in (self.dir / str(i)).read_text().split()] for i in range(5)]
        self.assertEqual(max(sum(a <= t < b for a, b in times) for t, _ in times), 2)

    def test_killed_run_gives_its_place_back(self):
        stuck = [self.start(n, 2) for n in "ab"]
        self.wait_for("a.on", "b.on")
        for r in stuck:
            r.kill()
            r.wait()
        self.assertEqual(self.start("c", 0).wait(10), 0)
        self.wait_for("a", "b")     # (their programs go on without them: let them end)

    def test_limit(self):
        self.assertEqual(hidden.MOST, 10)


if __name__ == "__main__":
    unittest.main()
