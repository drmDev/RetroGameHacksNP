"""Dashboard: downloads of this repo's GitHub releases, comments and reviews in the RetroGameTalk repo.

    python tools/common/downloads.py [--no-open] [--dir stats]

Each run reads the counts from GitHub (through the logged-in `gh`) and
  1. adds them to <dir>/history.json (the only copy of past counts),
  2. writes everything the page needs to <dir>/dashboard.json,
  3. puts that data into the built React page (tools/dashboard, see its README)
     and saves it as <dir>/downloads.html, then opens it.

GitHub keeps only a running total per release file, so growth comes from
comparing runs; the page does that (tools/dashboard/src/stats.ts). Page views,
referring sites and the 10 most viewed pages are kept by GitHub for 14 days only
and need push access to the repo; without it the downloads still work.

If the download counts can't be read, nothing is written.

Comments and reviews come from rgt.py, which needs a login cookie. If that fails, the page
says why and shows the last known numbers. Which comments are read is remembered by
the browser, not here (tools/dashboard/src/components/Comments.tsx).
"""
import argparse
import base64
import json
import os
import re
import subprocess
import sys
import webbrowser
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import games  # noqa: E402
import rgt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
BUILT_PAGE = ROOT / "tools" / "dashboard" / "dist" / "index.html"
PLACEHOLDER = "__DASHBOARD_DATA__"
CONSOLES = {".nes": "NES", ".fds": "NES", ".sfc": "SNES", ".smc": "SNES",
            ".md": "Mega Drive", ".gen": "Mega Drive", ".bin": "Mega Drive"}


def gh(*args):
    r = subprocess.run(["gh", "api", *args], cwd=ROOT, capture_output=True,
                       text=True, encoding="utf-8",
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode:
        raise RuntimeError(r.stderr.strip() or f"gh api {args[0]} failed")
    return r.stdout


def fetch_releases():
    out = gh("repos/{owner}/{repo}/releases?per_page=100", "--paginate", "-q",
             ".[] | select(.draft | not) | {tag: .tag_name, title: .name, url: .html_url,"
             " published: .published_at, count: ([.assets[].download_count] | add // 0)}")
    return [json.loads(line) for line in out.splitlines() if line.strip()]


def fetch_traffic():
    base = "repos/{owner}/{repo}/traffic/"
    return [json.loads(gh(base + p)) for p in ("views", "popular/referrers", "popular/paths")]


def console(readme):
    """The console, from the ROM format in a hack's readme ("- Format: .nes with ...")."""
    m = re.search(r"^(?:- )?Format: (\.\w+)", readme, re.M)
    return CONSOLES.get(m.group(1).lower(), "Other") if m else "Other"


def hack_info(folder):
    """What the repo knows about a hack: its console and a gameplay screenshot."""
    game = games.find(folder) or ROOT / folder
    readme = game / "dist" / "readme.txt"
    shots = [p for p in sorted((game / "screenshots").glob("*.png"))
             if not p.name.startswith("title")]
    return {
        "console": console(readme.read_text(encoding="utf-8")) if readme.exists() else "Other",
        "screenshot": "data:image/png;base64," + base64.b64encode(shots[0].read_bytes()).decode()
                      if shots else None,
    }


def write(path, text):
    """Write through a temporary file, so a crash can't leave half a file."""
    tmp = path.with_suffix(".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def main():
    ap = argparse.ArgumentParser(description="Download dashboard for the GitHub releases")
    ap.add_argument("--dir", type=Path, default=ROOT / "stats")
    ap.add_argument("--no-open", action="store_true", help="update without opening the page")
    args = ap.parse_args()

    history_file = args.dir / "history.json"
    history = {"snapshots": [], "views": {}}
    if history_file.exists():
        history = json.loads(history_file.read_text(encoding="utf-8"))

    try:
        releases = fetch_releases()
    except (RuntimeError, OSError) as e:
        sys.exit(f"Could not read the download counts, nothing changed: {e}")
    if not releases:
        sys.exit("GitHub returned no releases, nothing changed.")

    now = datetime.now(timezone.utc).replace(microsecond=0)
    snapshot = {"time": now.isoformat(), "counts": {r["tag"]: r["count"] for r in releases}}
    problem = None
    try:
        views, snapshot["referrers"], snapshot["paths"] = fetch_traffic()
        for v in views["views"]:
            history["views"][v["timestamp"][:10]] = {"count": v["count"], "uniques": v["uniques"]}
    except RuntimeError as e:
        problem = str(e)
    rgt_problem = None
    try:
        hacks = rgt.read_hacks()
        history["rgt"] = {"time": now.isoformat(), "hacks": hacks}
        snapshot["rgt"] = {h["url"]: [h["downloads"], h["comments"]] for h in hacks}
    except rgt.RgtError as e:
        rgt_problem = str(e)
    history["snapshots"].append(snapshot)

    # The history comes first: whatever goes wrong with the page, the counts are safe.
    args.dir.mkdir(parents=True, exist_ok=True)
    write(history_file, json.dumps(history, indent=1))
    print(f"{sum(r['count'] for r in releases)} downloads saved to {history_file}")
    if problem:
        print(f"Page views and referrers not available: {problem}")
    if rgt_problem:
        print(rgt_problem)

    folders = {re.sub(r"-v[^-]*$", "", r["tag"]) for r in releases}
    data = json.dumps({
        "updated": now.isoformat(),
        "problem": problem,
        "rgt": {"time": None, "hacks": [], **history.get("rgt", {}), "problem": rgt_problem},
        "releases": releases,
        "snapshots": [{k: v for k, v in s.items() if k != "paths"} for s in history["snapshots"]],
        "hacks": {f: hack_info(f) for f in sorted(folders)},
    })
    write(args.dir / "dashboard.json", data)

    if not BUILT_PAGE.exists():
        sys.exit("The page isn't built yet. In tools/dashboard run: npm install, then npm run build")
    page = args.dir / "downloads.html"
    # "<" is escaped so no text in the data can close the <script> it sits in.
    write(page, BUILT_PAGE.read_text(encoding="utf-8").replace(
        PLACEHOLDER, data.replace("<", "\\u003c")))
    if not args.no_open:
        webbrowser.open(page.resolve().as_uri())


if __name__ == "__main__":
    main()
