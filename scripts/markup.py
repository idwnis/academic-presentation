"""Inline markup shared by every builder (HTML deck, PowerPoint, Word, document PDF), so they agree on it.

  **bold**        bold (the first one in a slide title becomes the marker-stroke key term)
  *title*         italic (titles in references)
  word^1, x^{2}   superscript: vocabulary markers, footnote numbers, exponents
A line written wholly in Latin script inside an RTL document or deck is set left to right (latin_only).
"""
import re

RTL_SCRIPT = re.compile(r"[֐-׿יִ-ﭏ؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿]")
LATIN = re.compile(r"[A-Za-z]")
SUP = r"\^\{[^}]+\}|(?<=\S)\^[0-9۰-۹٠-٩]+"
SUP_RE = re.compile(r"\^\{([^}]+)\}|(?<=\S)\^([0-9۰-۹٠-٩]+)")
# runs for the Office builders: **bold**, *italic*, superscript, plain
RUNS_RE = re.compile(r"(\*\*[^*]+\*\*|\*[^*\s][^*]*\*|" + SUP + r")")


def latin_only(s):
    """Latin letters and no Hebrew/Arabic script: an English passage, term or reference"""
    s = str(s or "")
    return bool(LATIN.search(s) and not RTL_SCRIPT.search(s))


def sup_html(s):
    """superscript markup → <sup> (run on already-escaped HTML)"""
    return SUP_RE.sub(lambda m: f"<sup>{m.group(1) or m.group(2)}</sup>", s)


def runs(s):
    """[(text, bold, italic, superscript)] for Word and PowerPoint runs"""
    out = []
    for part in RUNS_RE.split(str(s)):
        if not part:
            continue
        b = part.startswith("**") and part.endswith("**") and len(part) > 4
        it = not b and len(part) > 2 and part.startswith("*") and part.endswith("*")
        sup = part.startswith("^")
        text = part[2:-2] if b else part[1:-1] if it else part.lstrip("^").removeprefix("{").removesuffix("}") if sup else part
        out.append((text, b, it, sup))
    return out


def strip(s):
    """plain text for measuring and alt text: markup removed"""
    return "".join(t for t, *_ in runs(s))
