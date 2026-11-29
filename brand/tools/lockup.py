#!/usr/bin/env python3
"""Horizontal lockup: symbol + two-line Inter wordmark (outlined).

  python3 lockup.py symbol.svg out.svg --bbox x0 y0 x1 y1 [--weight 600] [--lines academic presentation]
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from textpath import outline  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("symbol"); ap.add_argument("out")
ap.add_argument("--bbox", type=float, nargs=4, required=True)
ap.add_argument("--weight", type=int, default=600)
ap.add_argument("--lines", nargs="+", default=["academic", "presentation"])
ap.add_argument("--size", type=float, default=76)
ap.add_argument("--color", default="#111")
a = ap.parse_args()

size = a.size
asc, desc, lead = 0.74 * size, 0.06 * size, 1.12 * size
top = 128 - (asc + lead * (len(a.lines) - 1) + desc) / 2
x0, y0, x1, y1 = a.bbox
H = asc + lead * (len(a.lines) - 1) + desc           # symbol matches the text block height
k = H / (y1 - y0)
inner = re.sub(r"^.*?<svg[^>]*>|</svg>\s*$", "", Path(a.symbol).read_text(), flags=re.S)
inner = re.sub(r"<title>.*?</title>", "", inner)
pad = 16
sym = f'<g id="symbol" transform="translate({pad - x0 * k:.2f} {top - y0 * k:.2f}) scale({k:.4f})">{inner}</g>'
tx = pad + (x1 - x0) * k + 0.42 * size
paths, width = [], 0
for i, line in enumerate(a.lines):
    d, w = outline(line, a.weight, size, tx, top + asc + lead * i)
    paths.append(f'<path fill="{a.color}" d="{d}"/>')
    width = max(width, w)
W = round(tx + width + pad)
Path(a.out).write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} 256" width="{W}" height="256"><title>academic presentation</title>{sym}<g id="wordmark">{"".join(paths)}</g></svg>\n')
print(f"wrote {a.out} {W}x256")
