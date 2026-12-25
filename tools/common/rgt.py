"""Reads the author's hacks in the RetroGameTalk repo (retrogametalk.com/repo), which needs a login.

    python tools/common/rgt.py login    take the xf_user cookie from the clipboard, test it, keep it
    python tools/common/rgt.py          print the hacks with their comments, downloads and rating

downloads.py calls read_hacks() on every run and shows the comments on the dashboard.
The numbers come from the cards of the search page LIST_URL (<article class="rgt-card">, 30 a page).
From 1,000 on the site shortens them ("1.7k"), so growth then shows in steps of 100. Each hack's own
page has the reviews and the address of its comments: these are a forum thread, which the site made
and which is not the author's release thread. "Watch" on that thread gives forum notifications.
The threads are not read here: the forum has a bot check, and opening one marks it as read.
The list page as last received is kept in stats/rgt_page.html, to see what changed if reading fails.

xf_user is the forum's (XenForo) "stay logged in" cookie; xf_session alone dies within hours.
It works like a password: it is kept only in stats/rgt_cookies.txt (stats/ is not in git), sent
only to retrogametalk.com over https, and never printed. If the site sends a renewed cookie, it is saved.
A cookie that the site refuses is never saved.
"""
import re
import subprocess
import sys
import time
import urllib.request
from html.parser import HTMLParser
from http.cookiejar import Cookie, LoadError, MozillaCookieJar
from pathlib import Path

STATS = Path(__file__).resolve().parents[2] / "stats"
COOKIES = STATS / "rgt_cookies.txt"
PAGE = STATS / "rgt_page.html"
HOST = "retrogametalk.com"
LIST_URL = f"https://{HOST}/repo/?search=drmDev"
XF_USER = re.compile(r"\d+(?:,|%2C)[\w-]{16,}", re.I)


class RgtError(Exception):
    """The list could not be read; the message is for the user."""


class Cards(HTMLParser):
    """Collects the cards: cover link (title, url) and the texts of the three counters."""
    FIELDS = {"rgt-card-dl": "downloads", "rgt-card-star": "rating", "rgt-card-com": "comments"}

    def __init__(self):
        super().__init__()
        self.cards, self.field, self.tag = [], None, None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = (attrs.get("class") or "").split()
        if tag == "article" and "rgt-card" in classes:
            self.cards.append({"downloads": "", "rating": "", "comments": ""})
        elif self.cards and "rgt-card-cover" in classes:
            self.cards[-1].update(title=attrs.get("title") or "", url=attrs.get("href") or "")
        elif self.cards:
            for c in classes:
                if c in self.FIELDS:
                    self.field, self.tag = self.FIELDS[c], tag

    def handle_endtag(self, tag):
        if tag == self.tag:
            self.field = self.tag = None

    def handle_data(self, data):
        if self.field:
            self.cards[-1][self.field] += data.strip()


def count(text):
    """214, "1,214" or "1.7k"."""
    m = re.fullmatch(r"([\d.,]+)([km]?)", text.strip().lower())
    if not m:
        raise ValueError(f"not a number: {text!r}")
    return round(float(m[1].replace(",", "")) * {"": 1, "k": 1e3, "m": 1e6}[m[2]])


def parse_page(html):
    """What a hack's own page adds: its comment thread and how many reviews it has."""
    thread = re.search(rf'data-thread-url="(https://{re.escape(HOST)}/threads/[^"]*)"', html)
    section = re.search(r'<section[^>]*id="rgt-reviews".*?</section>', html, re.S)
    total = section and re.search(r"from ([\d.,]+[kKmM]?) reviews?", re.sub(r"<[^>]+>", "", section[0]))
    if not section or not (total or "rgt-reviews-empty" in section[0]):
        raise RgtError("RetroGameTalk's review section has changed, rgt.py needs an update")
    return {"thread": thread[1] if thread else None, "reviews": count(total[1]) if total else 0}


def parse(html):
    p = Cards()
    p.feed(html)
    hacks = []
    try:
        for c in p.cards:
            if not c["url"].startswith(f"https://{HOST}/"):
                raise ValueError(f"unexpected link {c['url']!r}")
            hacks.append({"title": c["title"], "url": c["url"],
                          "downloads": count(c["downloads"]),
                          "rating": float(c["rating"]) if re.fullmatch(r"[\d.]+", c["rating"]) else None,
                          "comments": count(c["comments"])})
    except (KeyError, ValueError) as e:
        raise RgtError(f"RetroGameTalk's page has changed, rgt.py needs an update ({e})")
    if not hacks:
        raise RgtError("RetroGameTalk's page shows no hacks, rgt.py may need an update")
    return hacks


def clipboard(command):
    r = subprocess.run(["powershell", "-NoProfile", "-Command", command], capture_output=True,
                       text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return r.stdout.strip()


def jar_with(value):
    jar = MozillaCookieJar(COOKIES)
    jar.set_cookie(Cookie(0, "xf_user", value, None, False, HOST, False, False, "/", True, True,
                          int(time.time()) + 30 * 86400, False, None, None, {}))
    return jar


def fetch(jar, url=LIST_URL):
    """The page as a logged-in member sees it. Renewed cookies end up in the jar."""
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    opener.addheaders = [("User-Agent", "Mozilla/5.0")]
    with opener.open(url, timeout=30) as r:
        html = r.read().decode("utf-8", "replace")
        if f"{HOST}/login" in r.url:
            raise RgtError("RetroGameTalk refused the login. Copy a fresh xf_user cookie and run: "
                           "python tools/common/rgt.py login")
    return html


def read_hacks(jar=None):
    """[{title, url, downloads, rating, comments, reviews, thread}], newest first. Raises RgtError."""
    if jar is None:
        jar = MozillaCookieJar(COOKIES)
        try:
            jar.load()
        except (FileNotFoundError, LoadError):
            raise RgtError("No RetroGameTalk login yet. Copy the xf_user cookie and run: "
                           "python tools/common/rgt.py login")
    html = None
    try:
        html = fetch(jar)
        hacks = parse(html)
        pages = re.search(r'"maxPages":"?(\d+)', html)
        for n in range(2, int(pages[1]) + 1 if pages else 2):
            hacks += parse(fetch(jar, f"{LIST_URL}&game_page={n}"))
        for h in hacks:
            time.sleep(0.3)  # easy on the site
            h.update(parse_page(fetch(jar, h["url"])))
    except OSError as e:  # includes URLError and timeouts
        raise RgtError(f"Could not reach RetroGameTalk: {e}")
    finally:
        if html:  # the login worked: keep it (and the page) even if a later step failed
            STATS.mkdir(exist_ok=True)
            jar.save()
            PAGE.write_text(html, encoding="utf-8")
    return hacks


def main():
    sys.stdout.reconfigure(errors="replace")  # titles may not fit the console's code page
    login = sys.argv[1:] == ["login"]
    if sys.argv[1:] and not login:
        sys.exit(__doc__)
    jar = None
    if login:
        value = clipboard("Get-Clipboard -Raw")
        if not XF_USER.fullmatch(value):
            sys.exit("The clipboard does not hold an xf_user value (a number, a comma or %2C, then "
                     "a long code). Copy the Value column of the xf_user row and run this again.")
        jar = jar_with(value)
    try:
        hacks = read_hacks(jar)
    except RgtError as e:
        sys.exit(str(e))
    if login:
        clipboard("Set-Clipboard -Value ' '")
        print("Logged in.")
    for h in hacks:
        print(f"{h['comments']:4} comments {h['reviews']:3} reviews {h['downloads']:6} downloads  {h['rating'] or '-':>4}  {h['title']}")


if __name__ == "__main__":
    main()
