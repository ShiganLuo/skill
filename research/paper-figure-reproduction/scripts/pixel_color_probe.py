#!/usr/bin/env python3
"""Row/column color probes for pixel forensics on source figures.

Settle color/semantics questions by measurement instead of eyeballing:

  # horizontal color runs along one row (block widths, boundaries)
  python3 pixel_color_probe.py runs fig.png --row 120 --x0 0 --x1 2000
  # vertical runs down one column (band structure of a stacked track)
  python3 pixel_color_probe.py runs fig.png --col 800 --y0 0 --y1 400
  # palette histogram of a region
  python3 pixel_color_probe.py hist fig.png --box 600 100 900 400
  # per-row majority color (band boundaries; sample EVERY row)
  python3 pixel_color_probe.py stack fig.png --box 600 100 900 400

Coordinates are relative to --box when given.
"""
import argparse
from collections import Counter
from PIL import Image


def runs(seq):
    out = []
    for v in seq:
        if out and out[-1][0] == v:
            out[-1][1] += 1
        else:
            out.append([v, 1])
    return out


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("runs", "hist", "stack"):
        s = sub.add_parser(name)
        s.add_argument("image")
        s.add_argument("--box", nargs=4, type=int, default=None,
                       metavar=("X0", "Y0", "X1", "Y1"))
        if name == "runs":
            s.add_argument("--row", type=int)
            s.add_argument("--col", type=int)
            s.add_argument("--x0", type=int)
            s.add_argument("--x1", type=int)
            s.add_argument("--y0", type=int)
            s.add_argument("--y1", type=int)
    a = p.parse_args()
    im = Image.open(a.image).convert("RGB")
    if a.box:
        im = im.crop(tuple(a.box))
    w, h = im.size
    if a.cmd == "runs":
        if a.row is not None:
            y = a.row
            seq = [im.getpixel((x, y))
                   for x in range(a.x0 or 0, a.x1 or w)]
            print(f"row {y}  x from {a.x0 or 0}")
        elif a.col is not None:
            x = a.col
            seq = [im.getpixel((x, y))
                   for y in range(a.y0 or 0, a.y1 or h)]
            print(f"col {x}  y from {a.y0 or 0}")
        else:
            p.error("runs needs --row or --col")
        for color, n in runs(seq):
            print(f"  {color}  x{n}")
    elif a.cmd == "hist":
        for color, n in Counter(im.getdata()).most_common(15):
            print(f"  {color}  {n}")
    else:  # stack: per-row majority color
        for y in range(h):
            color, n = Counter(im.crop((0, y, w, y + 1)).getdata()).most_common(1)[0]
            print(f"  y={y}  {color}  x{n}")


if __name__ == "__main__":
    main()
