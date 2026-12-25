"""Checks the repo's rules that a program can judge, so AGENTS.md doesn't have to repeat them.

  python tools/common/check.py              check every launcher, Lua script, build script and readme
  python tools/common/check.py FILE...      check these files only
  python tools/common/check.py --hook       Claude Code hook: tool call as JSON on stdin; exit 2 = refused

Rules (each message says how to fix it):
  *.sh              EmuHawk runs through hidden.py (it steals the focus otherwise), with the sound off
  *.lua             no os.execute / io.popen: each call opens a Terminal window on the user's screen, hidden desktop or not
  <game>/make_*.py  has a docstring (it records the patches)
  AGENTS.md         stays under AGENTS_MAX bytes: it is loaded into every session
  <game>/dist/readme.txt  release.py's readme_problems()
  shell commands    EmuHawk.exe is not started directly (hook only)
<game>: games/<platform>/<game>/ or a folder at the root, as in games.py.
Python and .bat launchers are not checked: some open a visible window on purpose (the user plays).
"""
import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))
import games  # noqa: E402
import patches  # noqa: E402
import release  # noqa: E402

AGENTS_MAX = 2500
USE_LUA_SH = "use tools/common/bizhawk/lua.sh <script.lua> <rom> <workdir> (or run.sh), which does both"

# EmuHawk.exe where a command starts: after a separator, env assignments, `timeout N`, `&`, Start-Process
DIRECT = re.compile(r"""(?:^|[;&|(\n]|\b(?:then|do)\s)\s*(?:\w+=(?:"[^"]*"|'[^']*'|\S*)\s+)*"""
                    r"""(?:(?:timeout|nohup|exec|start|Start-Process(?:\s+-FilePath)?)\s+(?:\d+\w?\s+)?)?"""
                    r"""(?:"[^"\n]*EmuHawk\.exe"|'[^'\n]*EmuHawk\.exe'|[^\s"';|&]*EmuHawk\.exe)""", re.I)


HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1[^\n]*\n.*?^\s*\2\s*$", re.S | re.M)


def starts_emuhawk(command):
    """Does a shell command start EmuHawk.exe itself? Heredoc bodies are data, not commands."""
    return bool(DIRECT.search(HEREDOC.sub("", command)))


def check_launcher(text):
    text = text.replace("\\\n", " ")
    lines = [s for s in text.splitlines() if "EmuHawk.exe" in s and not s.lstrip().startswith("#")]
    if not lines:
        return []
    probs = []
    if "hidden.py" not in text or any(not re.search(r"\bpython\b.*EmuHawk\.exe", s) for s in lines):
        probs.append(f"starts EmuHawk without hidden.py, so its window takes the focus: {USE_LUA_SH}")
    if '"SoundEnabled": false' not in text:
        probs.append(f"does not turn the sound off in the work dir's config.ini: {USE_LUA_SH}")
    return probs


def check_lua(text):
    code = re.sub(r"--.*", "", text)
    return ["os.execute / io.popen opens a Terminal window over the user's work. A folder without it: "
            'luanet.load_assembly("mscorlib"); luanet.import_type("System.IO.Directory").CreateDirectory(dir)'
            ] if re.search(r"\bos\.execute\b|\bio\.popen\b", code) else []


def in_game(rel):
    """The parts of a path inside its game's folder ("dist", "readme.txt")."""
    return rel.parts[3:] if rel.parts[0] == "games" else rel.parts[1:]


def check_file(path):
    """The problems of one file ([] if no rule covers it)."""
    path = Path(path).resolve()
    if not path.is_file() or ROOT not in path.parents:
        return []
    rel = path.relative_to(ROOT)
    if any(p.startswith("prof") or p in ("node_modules", "release") for p in rel.parts[:-1]):
        return []  # work dirs, not tools
    if rel.as_posix() == "AGENTS.md":
        size = path.stat().st_size
        return [] if size <= AGENTS_MAX else [
            f"{size} bytes, the limit is {AGENTS_MAX}. Take your addition out again and put it where it is read when "
            "needed: facts about a hack in its make_*.py docstring, about a tool in the tool's docstring, "
            "a rule as a check here or in release.py"]
    if path.suffix == ".sh":
        return check_launcher(path.read_text(encoding="utf-8"))
    if path.suffix == ".lua":
        return check_lua(path.read_text(encoding="utf-8"))
    if len(in_game(rel)) == 1 and path.match("make_*.py"):
        try:
            doc = ast.get_docstring(ast.parse(path.read_text(encoding="utf-8")))
        except SyntaxError as e:
            return [f"syntax error: {e}"]
        return [] if doc else ["no docstring: record every patch there (ROM offset, old bytes, new bytes, why)"]
    if in_game(rel) == ("dist", "readme.txt"):
        found = patches.find(path.parent)
        return release.readme_problems(path.read_text(encoding="utf-8"),
                                       found[0].name if len(found) == 1 else None)
    return []


def report(files):
    bad = 0
    for f in files:
        for p in check_file(f):
            print(f"{Path(f).resolve().relative_to(ROOT).as_posix()}: {p}", file=sys.stderr)
            bad += 1
    return bad


def hook():
    call = json.load(sys.stdin)
    args = call.get("tool_input", {})
    if "command" in args and call.get("hook_event_name") == "PostToolUse":  # shell edits of AGENTS.md
        return 2 if "AGENTS.md" in args["command"] and report([ROOT / "AGENTS.md"]) else 0
    if "command" in args:
        if starts_emuhawk(args["command"]):
            print(f"EmuHawk.exe started directly takes the user's focus and plays sound: {USE_LUA_SH}. "
                  "For the user to play: python tools/common/playtest.py start <game>", file=sys.stderr)
            return 2
        return 0
    return 2 if args.get("file_path") and report([args["file_path"]]) else 0


def main(argv):
    if argv == ["--hook"]:
        return hook()
    files = argv or sorted([*ROOT.glob("AGENTS.md"), *ROOT.glob("tools/**/*.sh"), *ROOT.glob("tools/**/*.lua"),
                            *(f for g in games.folders(ROOT).values() for f in [*g.glob("make_*.py"), *g.glob("dist/readme.txt")])])
    bad = report(files)
    print(f"check: {bad} problem(s) in {len(files)} files")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
