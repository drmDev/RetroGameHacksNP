"""python tools/common/test_rgt.py: the card reader of rgt.py, on the site's markup."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import rgt  # noqa: E402

URL = "https://retrogametalk.com/repo/nes-roms/x-hack/"


def card(downloads="1,214", rating="5", comments="5", url=URL):
    return f"""<article class="rgt-card" data-id="337349" data-lib="1">
      <a class="rgt-card-cover" href="{url}" title="Tom &amp; Jerry"><img src="a.png"></a>
      <div class="console nes-roms" title="Console">NES</div>
      <div class="rgt-card-body"><a href="{url}">Tom</a> 99</div>
      <div class="rgt-card-stats">
        <span class="rgt-card-dl" title="Total downloads"><svg><path d="M0"/></svg>{downloads}</span>
        <span class="rgt-card-star" title="Users rating"><svg></svg> {rating} </span>
        <a class="rgt-card-com" href="{url}?xf-comments=1" title="Comments"><svg></svg>
          {comments}
        </a></div></article>"""


class Parse(unittest.TestCase):
    def test_card(self):
        self.assertEqual(rgt.parse(card()), [
            {"title": "Tom & Jerry", "url": URL, "downloads": 1214, "rating": 5.0, "comments": 5}])

    def test_several_and_no_rating(self):
        hacks = rgt.parse(card() + card(rating="", comments="0"))
        self.assertEqual([(h["rating"], h["comments"]) for h in hacks], [(5.0, 5), (None, 0)])

    def test_short_counts(self):
        h = rgt.parse(card(downloads="1.7k", comments="1,002"))[0]
        self.assertEqual((h["downloads"], h["comments"]), (1700, 1002))

    def test_hack_page(self):
        thread = '<a data-thread-url="https://retrogametalk.com/threads/x.1/">Load 7 Comments</a>'
        none = '<section id="rgt-reviews"><p class="rgt-reviews-empty">No reviews yet.</p></section>'
        one = '<section id="rgt-reviews"><span>★</span> <strong>5</strong> from 1 review</section>'
        self.assertEqual(rgt.parse_page(none + thread),
                         {"thread": "https://retrogametalk.com/threads/x.1/", "reviews": 0})
        self.assertEqual(rgt.parse_page(one), {"thread": None, "reviews": 1})
        with self.assertRaises(rgt.RgtError):
            rgt.parse_page("<p>new design</p>")

    def test_changed_page_is_an_error(self):
        for html in ("<p>nothing</p>", card(comments=""), card(url="javascript:alert(1)")):
            with self.assertRaises(rgt.RgtError):
                rgt.parse(html)


if __name__ == "__main__":
    unittest.main()
