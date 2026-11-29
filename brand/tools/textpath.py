#!/usr/bin/env python3
"""Outline Latin text in Inter (any weight) as SVG path data, so logo files carry no live text.

  python3 textpath.py "academic" --weight 600 --size 100        # prints: width<TAB>path-d
"""
import argparse
import functools
import re
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

VAR = Path(__file__).resolve().parents[2] / "assets/fonts/Inter/Inter-variable.ttf"


@functools.lru_cache(None)
def font(weight):
    f = TTFont(VAR)
    return instancer.instantiateVariableFont(f, {"wght": weight, "opsz": 32} if "opsz" in [a.axisTag for a in f["fvar"].axes] else {"wght": weight})


def kern_pairs(f):
    pairs = {}
    if "GPOS" not in f:
        return pairs
    for lookup in f["GPOS"].table.LookupList.Lookup:
        for st in lookup.SubTable:
            st = getattr(st, "ExtSubTable", st)
            if getattr(st, "LookupType", None) != 2:
                continue
            if st.Format == 1:
                for i, g1 in enumerate(st.Coverage.glyphs):
                    for pvr in st.PairSet[i].PairValueRecord:
                        v = pvr.Value1.XAdvance if pvr.Value1 and hasattr(pvr.Value1, "XAdvance") else 0
                        if v:
                            pairs.setdefault((g1, pvr.SecondGlyph), v)
            elif st.Format == 2:
                c1 = st.ClassDef1.classDefs; c2 = st.ClassDef2.classDefs
                for g1 in st.Coverage.glyphs:
                    rec = st.Class1Record[c1.get(g1, 0)]
                    for g2, k2 in list(c2.items()):
                        v = rec.Class2Record[k2].Value1
                        v = getattr(v, "XAdvance", 0) if v else 0
                        if v:
                            pairs.setdefault((g1, g2), v)
    return pairs


@functools.lru_cache(None)
def kerns(weight):
    return kern_pairs(font(weight))


def outline(text, weight=600, size=100, x=0, y=0, tracking=0):
    """path d for text with baseline at y; returns (d, advance width)"""
    f = font(weight)
    upm = f["head"].unitsPerEm
    s = size / upm
    cmap, gs, hmtx = f.getBestCmap(), f.getGlyphSet(), f["hmtx"]
    pen = SVGPathPen(gs)
    cx, prev = 0, None
    kp = kerns(weight)
    for ch in text:
        g = cmap[ord(ch)]
        if prev:
            cx += kp.get((prev, g), 0)
        gs[g].draw(TransformPen(pen, (s, 0, 0, -s, x + cx * s, y)))
        cx += hmtx[g][0] + tracking * upm
        prev = g
    d = re.sub(r"-?\d+\.\d+", lambda m: f"{float(m.group()):.1f}".rstrip("0").rstrip("."), pen.getCommands())
    return d, cx * s


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("text"); ap.add_argument("--weight", type=int, default=600); ap.add_argument("--size", type=float, default=100)
    a = ap.parse_args()
    d, w = outline(a.text, a.weight, a.size)
    print(f"{w:.1f}\t{d}")
