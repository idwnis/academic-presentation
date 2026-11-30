#!/usr/bin/env python3
"""Equations as vector SVG (HTML deck) or transparent PNG (Word, PowerPoint), from TeX, with no LaTeX install.

Uses matplotlib's mathtext, which covers what slides and theses usually show: fractions, roots, sums,
integrals, limits, sub/superscripts, Greek, accents, \\left( \\right), \\mathbf, \\mathrm, \\hat, \\bar, \\cdot,
\\leq, \\approx, \\infty, \\partial, \\nabla. Not supported: environments (align, matrix, cases). Write a
multi-line derivation as a list of lines, one equation each.

  python3 mathrender.py "\\frac{dN}{dt} = rN\\left(1 - \\frac{N}{K}\\right)" out.png [--color "#19324D"] [--size 28]
  python3 mathrender.py "E = mc^2" out.svg

Equations stay left-to-right in RTL decks and documents, as in Persian and Arabic textbooks.
"""
import argparse
import hashlib
import io
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
from matplotlib import mathtext, rcParams  # noqa: E402
from matplotlib.font_manager import FontProperties  # noqa: E402

rcParams["mathtext.fontset"] = "cm"          # Computer Modern: what readers of papers expect an equation to look like
rcParams["svg.fonttype"] = "path"            # glyphs as outlines: the SVG needs no font


def _tex(tex):
    tex = str(tex).strip()
    if tex.startswith("$") and tex.endswith("$"):
        tex = tex.strip("$")
    return f"${tex}$"


def check(tex):
    """None if mathtext can typeset it, else the parser's message (use before building)"""
    try:
        mathtext.math_to_image(_tex(tex), io.BytesIO(), prop=FontProperties(size=20), dpi=72, format="png")
        return None
    except Exception as e:      # mathtext raises ValueError with the TeX position
        lines = [l for l in str(e).splitlines() if l.strip()]
        return (lines[-1] if lines else repr(e))[:200]


def svg(tex, color="#19324D", size_px=40):
    """inline <svg> markup, height in CSS px scaled to the font size"""
    buf = io.BytesIO()
    mathtext.math_to_image(_tex(tex), buf, prop=FontProperties(size=size_px * 0.75), dpi=96, format="svg", color=color)
    s = buf.getvalue().decode("utf-8")
    s = re.sub(r"^.*?(<svg\b)", r"\1", s, flags=re.S)
    s = re.sub(r"<metadata>.*?</metadata>", "", s, flags=re.S)
    m = re.search(r'width="([\d.]+)pt" height="([\d.]+)pt"', s)
    if m:     # matplotlib writes pt; at 96 dpi 1pt = 1.333px
        w, h = float(m.group(1)) * 4 / 3, float(m.group(2)) * 4 / 3
        s = s.replace(m.group(0), f'width="{w:.1f}" height="{h:.1f}"', 1)
    uid = hashlib.md5(tex.encode()).hexdigest()[:6]
    s = re.sub(r'id="([^"]+)"', lambda k: f'id="m{uid}-{k.group(1)}"', s)
    s = re.sub(r'(xlink:href|href)="#([^"]+)"', lambda k: f'{k.group(1)}="#m{uid}-{k.group(2)}"', s)
    s = re.sub(r"url\(#([^)]+)\)", lambda k: f"url(#m{uid}-{k.group(1)})", s)
    return s.replace("<svg ", '<svg class="math" role="img" aria-label="' + _aria(tex) + '" ', 1)


def _aria(tex):
    return re.sub(r'[\\{}$"<>&]', " ", str(tex)).strip()[:200]


def png(tex, out, color="#19324D", size_pt=28, dpi=300):
    """transparent PNG; returns (path, width_pt, height_pt) so builders can place it at true size"""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    fig = Figure(figsize=(0.01, 0.01))
    FigureCanvasAgg(fig)
    fig.text(0, 0, _tex(tex), fontproperties=FontProperties(size=size_pt), color=color)
    fig.savefig(str(out), dpi=dpi, transparent=True, bbox_inches="tight", pad_inches=0.02)
    from PIL import Image
    with Image.open(out) as im:
        w, h = im.size
    return out, w * 72 / dpi, h * 72 / dpi


def cached_png(tex, folder, color, size_pt):
    key = hashlib.md5(f"{tex}|{color}|{size_pt}".encode()).hexdigest()[:12]
    return png(tex, Path(folder) / f"eq-{key}.png", color, size_pt)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("tex"); ap.add_argument("out")
    ap.add_argument("--color", default="#19324D"); ap.add_argument("--size", type=float, default=28)
    a = ap.parse_args()
    err = check(a.tex)
    if err is not None:
        raise SystemExit(f"cannot typeset: {err}")
    if a.out.endswith(".svg"):
        Path(a.out).write_text(svg(a.tex, a.color, a.size * 4 / 3), encoding="utf-8")
        print(f"wrote {a.out}")
    else:
        _, w, h = png(a.tex, a.out, a.color, a.size)
        print(f"wrote {a.out} ({w:.0f}×{h:.0f} pt)")
