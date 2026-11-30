#!/usr/bin/env python3
"""Measure how much space text needs, with the real font files, so PowerPoint and Word output can be
checked without opening Office.

Office has no layout engine we can call, so this estimates the way PowerPoint lays out a text box:
words are wrapped greedily at the box width using the glyph advances of the actual fonts (Arabic-script
letters in their joined initial/medial/final forms), and each line is as tall as the tallest font in it
(hhea ascent + descent + line gap) times the paragraph's line spacing. Estimates run a few percent high
on purpose: a false "tight" is cheap, a missed overflow reaches the projector.

  from textfit import Fit
  fit = Fit(("Inter", "Vazirmatn"))
  h = fit.height(["first paragraph", "second"], size_pt=23, width_pt=708, line=1.15, after_pt=4)

  python3 textfit.py "some text" --size 23 --width 708          # prints lines and height in pt
"""
import argparse
import functools
import os
import re
from pathlib import Path

from fontTools.ttLib import TTFont

SKILL = Path(__file__).resolve().parent.parent
CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "academic-presentation" / "fonts"
BUNDLED = {"inter": SKILL / "assets/fonts/Inter/Inter-variable.ttf",
           "vazirmatn": SKILL / "assets/fonts/Vazirmatn/Vazirmatn-variable.ttf"}
ARABIC = re.compile(r"[؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿]")
SECOND = re.compile(r"[\u0590-\u05FFיִ-ﭏ؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿]")  # set in the pair's second (non-Latin) family
RIGHT_JOINING = set("اآأإٱدذرزژوؤۀةۃۄۅۆۇۈۉۊۋۏ")
NON_JOINING = set(" ‌،؛؟«».:!()[]-–—/\n\t0123456789۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩")
SAFETY = 1.04            # widths: PowerPoint's own kerning and justification differ a little; err long
INK = 1.05               # glyph height of a line (ascenders to descenders), in em
BOLD_WIDEN = 1.05        # variable fonts are measured at their default (regular) instance


def font_file(family):
    """the family's TTF: the bundled pair, else the download cache, else the closest bundled fallback"""
    key = re.sub(r"[^a-z0-9]", "", family.lower())
    if key in BUNDLED:
        return BUNDLED[key]
    d = CACHE / re.sub(r"[^A-Za-z0-9]", "", family)
    if d.is_dir():
        files = sorted(p for p in d.rglob("*.ttf") if "Bold" not in p.name) or sorted(d.rglob("*.ttf"))
        if files:
            return files[0]
    return None


@functools.lru_cache(None)
class Face:
    def __init__(self, path):
        f = TTFont(path, lazy=True)
        self.upm = f["head"].unitsPerEm
        self.cmap = f.getBestCmap()
        self.adv = {g: m[0] for g, m in f["hmtx"].metrics.items()}
        h = f["hhea"]
        self.line = (h.ascent - h.descent + h.lineGap) / self.upm
        self.forms = {}
        if "GSUB" in f:
            g = f["GSUB"].table
            for fr in g.FeatureList.FeatureRecord:
                if fr.FeatureTag in ("init", "medi", "fina"):
                    m = self.forms.setdefault(fr.FeatureTag, {})
                    for li in fr.Feature.LookupListIndex:
                        for st in g.LookupList.Lookup[li].SubTable:
                            st = getattr(st, "ExtSubTable", st)
                            if hasattr(st, "mapping"):
                                m.update(st.mapping)
        self.space = self.adv.get(self.cmap.get(32), self.upm * 0.25)
        self.avg = self.adv.get(self.cmap.get(ord("n")), self.upm * 0.5)

    def width(self, word):
        """advance width of one word in em units, Arabic letters in their joined forms"""
        total = 0
        for i, ch in enumerate(word):
            g = self.cmap.get(ord(ch))
            if g is None:
                total += self.avg if not ch.isspace() and ch != "‌" else 0
                continue
            if ARABIC.match(ch):
                prev = i > 0 and ARABIC.match(word[i - 1]) and word[i - 1] not in RIGHT_JOINING | NON_JOINING
                nxt = i + 1 < len(word) and ARABIC.match(word[i + 1]) and ch not in RIGHT_JOINING
                form = {(True, True): "medi", (True, False): "fina", (False, True): "init"}.get((bool(prev), bool(nxt)))
                if form:
                    g = self.forms.get(form, {}).get(g, g)
            total += self.adv.get(g, self.avg)
        return total / self.upm


class Fit:
    def __init__(self, families=("Inter", "Vazirmatn"), office=False):
        """office=True: PowerPoint spaces every line by the Latin font's metrics, even Persian lines
        (measured: Vazirmatn at 23pt → 28.1pt pitch, i.e. Inter's 1.21, not Vazirmatn's 1.56)"""
        latin, arabic = families
        self.office = office
        self.latin = Face(str(font_file(latin) or BUNDLED["inter"]))
        self.arabic = Face(str(font_file(arabic) or BUNDLED["vazirmatn"]))

    def face(self, word):
        return self.arabic if SECOND.search(word) else self.latin

    @staticmethod
    def words(text, bold=False):
        """the paragraph's words, each as [(piece, is_bold)]: **…** runs are bold inside a regular paragraph, the
        way the builders set them (a word like «**MIS**،» is a bold piece and a regular one)"""
        out, glued = [], False
        for seg in re.split(r"(\*\*[^*]+\*\*)", str(text)):
            if not seg:
                continue
            b = bold or (seg.startswith("**") and seg.endswith("**") and len(seg) > 4)
            seg = seg[2:-2] if b and seg.startswith("**") else re.sub(r"\*", "", seg)
            if not seg:
                continue
            parts = seg.split()
            if not parts:
                glued = False
                continue
            for j, p in enumerate(parts):
                if j == 0 and glued and out and not seg[0].isspace():
                    out[-1].append((p, b))
                else:
                    out.append([(p, b)])
            glued = not seg[-1].isspace()
        return out

    def lines(self, text, size_pt, width_pt, bold=False):
        """wrapped lines of one paragraph, each as (text, uses_arabic_font)"""
        k = size_pt * SAFETY
        out, cur, cur_w = [], [], 0.0
        for pieces in self.words(text, bold):
            word = "".join(p for p, _ in pieces)
            face = self.face(word)
            w = sum(face.width(p) * (BOLD_WIDEN if b else 1) for p, b in pieces) * k

            sp = face.space / face.upm * k if cur else 0
            if cur and cur_w + sp + w > width_pt:
                out.append(cur)
                cur, cur_w = [word], w
            else:
                cur.append(word)
                cur_w += sp + w
            while cur_w > width_pt and len(cur) == 1 and len(cur[0]) > 1:   # one word wider than the box: it breaks
                out.append(cur)
                cur, cur_w = [], 0.0
        if cur or not out:
            out.append(cur)
        return [(" ".join(l), any(SECOND.search(x) for x in l)) for l in out]

    def height(self, paragraphs, size_pt, width_pt, line=1.0, after_pt=0, bold=False):
        """total height in pt of a list of paragraphs (or one string)"""
        if isinstance(paragraphs, str):
            paragraphs = [paragraphs]
        total, last = 0.0, 0.0
        for i, p in enumerate(paragraphs):
            for _, ar in self.lines(p, size_pt, width_pt, bold):
                face = self.latin if (self.office or not ar) else self.arabic
                last = size_pt * face.line * (line or 1.0)
                total += last
            if i < len(paragraphs) - 1:
                total += after_pt
        # the last line's leading below its glyphs is empty space, not overflow: count ~1 em of ink for it
        return total - last + size_pt * INK if total else 0.0

    def widest_word(self, text, size_pt, bold=False):
        k = size_pt * SAFETY * (BOLD_WIDEN if bold else 1)
        return max((self.face(w).width(w) * k for w in re.sub(r"\*\*?", "", str(text)).split()), default=0)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("text"); ap.add_argument("--size", type=float, default=20); ap.add_argument("--width", type=float, default=600)
    ap.add_argument("--line", type=float, default=1.0); ap.add_argument("--fonts", nargs=2, default=["Inter", "Vazirmatn"])
    a = ap.parse_args()
    f = Fit(tuple(a.fonts))
    ls = f.lines(a.text, a.size, a.width)
    print(f"{len(ls)} line(s), {f.height(a.text, a.size, a.width, a.line):.1f} pt")
