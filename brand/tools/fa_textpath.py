#!/usr/bin/env python3
"""Outline Persian text in Vazirmatn as SVG path data, without HarfBuzz.

Shaping is done the simple way, which is enough for a wordmark: each letter's joining form (isol/init/medi/fina)
comes from Unicode joining rules and the font's own GSUB lookups; glyphs are laid out right to left.
Use precomposed letters (ۀ for هٔ) because there is no mark positioning. Check the render by eye.

  python3 fa_textpath.py "ارائهٔ آکادمیک" --weight 600 --size 100
"""
import argparse
import functools
import re
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

VAR = Path(__file__).resolve().parents[2] / "assets/fonts/Vazirmatn/Vazirmatn-variable.ttf"
RIGHT_JOINING = set("اآأإدذرزژوؤۀةٱ")          # join only to the letter before them
NON_JOINING = set(" ‌،؛؟«».:")


@functools.lru_cache(None)
def font(weight):
    return instancer.instantiateVariableFont(TTFont(VAR), {"wght": weight})


@functools.lru_cache(None)
def forms(weight):
    f = font(weight)
    g = f["GSUB"].table
    out = {}
    for fr in g.FeatureList.FeatureRecord:
        if fr.FeatureTag not in ("init", "medi", "fina", "isol"):
            continue
        m = out.setdefault(fr.FeatureTag, {})
        for li in fr.Feature.LookupListIndex:
            for st in g.LookupList.Lookup[li].SubTable:
                st = getattr(st, "ExtSubTable", st)
                if hasattr(st, "mapping"):
                    m.update(st.mapping)
    return out


def joins_left(ch):      # can connect to the following letter (dual-joining)
    return ch not in RIGHT_JOINING and ch not in NON_JOINING


def joins(ch):
    return ch not in NON_JOINING


def outline(text, weight=600, size=100, x_right=0, y=0):
    """path d with the text ending (its left edge) wherever it ends; starts at x_right going left. Returns (d, width)."""
    text = text.replace("هٔ", "ۀ")
    f = font(weight)
    s = size / f["head"].unitsPerEm
    cmap, gs, hmtx, fm = f.getBestCmap(), f.getGlyphSet(), f["hmtx"], forms(weight)
    glyphs = []
    for i, ch in enumerate(text):
        g = cmap[ord(ch)]
        prev_joins = i > 0 and joins_left(text[i - 1]) and joins(ch)
        next_joins = i + 1 < len(text) and joins_left(ch) and joins(text[i + 1])
        form = {(True, True): "medi", (True, False): "fina", (False, True): "init"}.get((prev_joins, next_joins), "isol")
        glyphs.append(fm.get(form, {}).get(g, g))
    pen = SVGPathPen(gs)
    cx = 0
    for g in glyphs:
        cx += hmtx[g][0]
        gs[g].draw(TransformPen(pen, (s, 0, 0, -s, x_right - cx * s, y)))
    d = re.sub(r"-?\d+\.\d+", lambda m: f"{float(m.group()):.1f}".rstrip("0").rstrip("."), pen.getCommands())
    return d, cx * s


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("text"); ap.add_argument("--weight", type=int, default=600); ap.add_argument("--size", type=float, default=100)
    a = ap.parse_args()
    d, w = outline(a.text, a.weight, a.size, x_right=0)
    print(f"{w:.1f}\t{d[:80]}")
