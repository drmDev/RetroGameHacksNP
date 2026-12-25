"""Where the games are: games/<platform>/<game>/ (platforms: nes, snes, megadrive).

Every tool takes just the game's name ("jackal"); its folder name is also its release tag (jackal-v1.2), its folder in
tools/ and its work folders in release/, so a name is used once, whatever the platform.
A game folder at the repo's root (one with a make_*.py) is found too.

  python tools/common/games.py          list the games
  python tools/common/games.py jackal   print the game's folder
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def folders(root=None):
    """{name: folder} of every game."""
    root = Path(root or ROOT)
    found = [p for p in root.glob("games/*/*") if p.is_dir()]
    found += {p.parent for p in root.glob("*/make_*.py")}
    out = {}
    for p in sorted(found, key=lambda p: p.name):
        if p.name in out:
            raise ValueError(f"two folders for the game {p.name}: {out[p.name]} and {p}")
        out[p.name] = p
    return out


def find(game, root=None):
    """The folder of a game, given its name or a path to it; None if there is none."""
    name = str(game).replace("\\", "/").rstrip("/").split("/")[-1].lower()
    return next((p for n, p in folders(root).items() if n.lower() == name), None)


def main(argv):
    if not argv:
        for name, p in folders().items():
            print(f"{name:20} {p.relative_to(ROOT).as_posix()}")
        return
    p = find(argv[0])
    print(p.relative_to(ROOT).as_posix() if p else sys.exit(f"no game {argv[0]!r}: python tools/common/games.py lists them"))


if __name__ == "__main__":
    main(sys.argv[1:])
