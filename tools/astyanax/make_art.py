"""Turn the Astyanax box and cartridge art into Assyanax art.

  python tools/astyanax/make_art.py [src dir] [out dir]
  defaults: games/nes/astyanax/orig_art -> games/nes/astyanax/dist/art

The logo reads ASTYANAX in a stencil font whose S top bar runs on into the
T crossbar. For each picture we:
  1. erase the T stem: each row of the stem box is refilled by blending the
     paper (or bar edge) just left and right of it, plus paper grain;
  2. take the S body (below the shared top bar), squeeze it to fit where the
     T stem was, and paint it in. Its coverage is read from how red each
     source pixel is, so the anti-aliased edges carry over.
The top bar stays, so the new S hangs from it like the T did.

The back cover also names the game in its body text ("Astyanax takes you!",
"Astyanax is your game!", "ASTYANAX(tm) are trademarks"). There the t/T is
erased, the rest of the line slides right to make room, and a copy of the
s/S just before it is stamped in its place.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[2]

# Per picture, in source pixels:
#   s_box:  the S body to copy (x0, y0, x1, y1); y0 = just below the top bar
#   seed:   a point inside the S, to pick it out from neighbouring letters
#   t_box:  the T stem to erase (x0, y0, x1, y1)
#   dest_x: left edge of the new S; sx, sy: its horizontal / vertical scale
#   (the new S keeps y0 as its top)
ART = {
    "boxFront.jpg": dict(s_box=(326, 206, 464, 442), seed=(440, 350), t_box=(486, 204, 554, 396),
                         dest_x=461, sx=0.72, sy=0.88),
    "boxBack.jpg": dict(s_box=(380, 182, 494, 364), seed=(480, 280), t_box=(508, 182, 562, 326),
                        dest_x=484, sx=0.68, sy=0.83),
    "cart.png": dict(s_box=(505, 212, 551, 294), seed=(540, 265), t_box=(553, 211, 574, 268),
                     dest_x=551, sx=0.68, sy=0.85),
}


# Body text on the back cover, per word: line rows (y0, y1); the t/T boxes to
# erase; where the rest of the line starts and ends and how far it slides
# right; the s/S box to copy and how far right to stamp it.
TEXT = {
    "boxBack.jpg": [
        dict(rows=(925, 978), erase=[(96, 109)], rest=(109, 430), slide=2, s_x=(81, 96), stamp=15),
        dict(rows=(1636, 1680), erase=[(458, 471)], rest=(471, 850), slide=2, s_x=(443, 458), stamp=15),
        dict(rows=(1692, 1721), erase=[(250, 263)], rest=(263, 600), slide=2, s_x=(237, 250), stamp=14),
    ],
}


def redness(rgb):
    """0 = paper, 1 = solid logo red, from how far green falls below red."""
    r, g = rgb[..., 0], rgb[..., 1]
    return np.clip((r - g - 25) / 150.0, 0, 1)


def erase(img, box):
    x0, y0, x1, y1 = box
    left, right = img[y0:y1, x0 - 3:x0].mean(1), img[y0:y1, x1:x1 + 3].mean(1)
    # Where only one side is logo red (the stem's foot near the arc), use the other.
    lr, rr = redness(left)[:, None], redness(right)[:, None]
    left, right = np.where((lr > .3) & (rr <= .3), right, left), np.where((rr > .3) & (lr <= .3), left, right)
    t = np.linspace(0, 1, x1 - x0)[None, :, None]
    fill = left[:, None, :] * (1 - t) + right[:, None, :] * t
    # Paper grain: high-pass of the paper just left of the stem, tiled.
    src = img[y0:y1, x0 - 24:x0 - 4]
    grain = src - ndimage.uniform_filter(src, (5, 5, 1))
    grain = np.where(redness(src)[..., None] < 0.05, grain, 0)
    reps = -(-(x1 - x0) // grain.shape[1])
    fill += np.tile(grain, (1, reps, 1))[:, :x1 - x0]
    img[y0:y1, x0:x1] = fill


def paste_s(img, orig, p):
    x0, y0, x1, y1 = p["s_box"]
    crop = orig[y0:y1, x0:x1]
    a = redness(crop)
    lab, _ = ndimage.label(a > 0.5)
    sx, sy = p["seed"]
    keep = ndimage.binary_dilation(lab == lab[sy - y0, sx - x0], iterations=3)
    a = a * keep
    w, h = round((x1 - x0) * p["sx"]), round((y1 - y0) * p["sy"])
    a = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).resize((w, h), Image.BILINEAR)) / 255.0
    solid = orig[y0:y1, x0:x1][redness(crop) > 0.95].mean(0)
    dx = p["dest_x"]
    region = img[y0:y0 + h, dx:dx + w]
    img[y0:y0 + h, dx:dx + w] = region * (1 - a[..., None]) + solid * a[..., None]


def fix_text(img, t):
    y0, y1 = t["rows"]
    band = img[y0:y1]
    paper = np.median(band.reshape(-1, 3), 0)
    s = band[:, t["s_x"][0]:t["s_x"][1]].copy()
    for x0, x1 in t["erase"]:
        band[:, x0:x1] = paper
    r0, r1 = t["rest"]
    n = t["slide"]
    band[:, r0 + n:r1 + n] = band[:, r0:r1].copy()
    band[:, r0:r0 + n] = paper
    x = t["s_x"][0] + t["stamp"]
    band[:, x:x + s.shape[1]] = np.minimum(band[:, x:x + s.shape[1]], s)


def convert(src, dst, p):
    im = Image.open(src)
    alpha = im.getchannel("A") if im.mode == "RGBA" else None
    orig = np.asarray(im.convert("RGB"), dtype=np.float64)
    img = orig.copy()
    erase(img, p["t_box"])
    paste_s(img, orig, p)
    for t in TEXT.get(src.name, []):
        fix_text(img, t)
    out = Image.fromarray(np.clip(img + 0.5, 0, 255).astype(np.uint8))
    if alpha is not None:
        out.putalpha(alpha)
    if dst.suffix.lower() == ".jpg":
        out.save(dst, quality=92, subsampling=0)
    else:
        out.save(dst)


def main():
    src_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "games" / "nes" / "astyanax" / "orig_art"
    out_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "games" / "nes" / "astyanax" / "dist" / "art"
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, p in ART.items():
        convert(src_dir / name, out_dir / name, p)
        print(f"{src_dir / name} -> {out_dir / name}")


if __name__ == "__main__":
    main()
