#!/usr/bin/env python3
"""Handouts from the slide PDF: notes pages, 3 per page with writing lines, or 6 per page.

  python3 handout.py slides.pdf slides.json handout.pdf --layout notes|3up|6up [--paper a4|letter]

slides.pdf  the deck's PDF (export_slides.py for HTML, to_pdf.py for PowerPoint), one slide per page
slides.json the same spec: notes, language, title, presenter (from the cover's facts)

notes  one slide per page, its speaker notes below: for the presenter, or a professor who wants the script
3up    three slides per page with ruled lines beside them (on the left in RTL): for the audience
6up    six slides per page with slide numbers: the compact version for the professor

Pages are laid out by Chrome (real text, the deck's fonts, correct RTL), then the slide pages are
placed into them as vectors with PyMuPDF, so slides stay sharp at any zoom.
"""
import argparse
import html
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    import pymupdf as fitz  # PyMuPDF ≥ 1.24
except ImportError:
    import fitz

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fonts as F                 # noqa: E402
from export_slides import browser  # noqa: E402

RTL = {"fa", "ar", "he", "ur", "ps", "ckb", "ug", "yi", "dv", "sd"}
NATIVE = {"fa": "۰۱۲۳۴۵۶۷۸۹", "ur": "۰۱۲۳۴۵۶۷۸۹", "ps": "۰۱۲۳۴۵۶۷۸۹", "ar": "٠١٢٣٤٥٦٧٨٩"}
PAPER = {"a4": (210, 297), "letter": (215.9, 279.4)}
MM = 72 / 25.4
LABEL = {"fa": {"slide": "اسلاید", "notes": "یادداشت‌ها", "page": "صفحه"},
         "ar": {"slide": "الشريحة", "notes": "ملاحظات", "page": "صفحة"},
         "en": {"slide": "Slide", "notes": "Notes", "page": "Page"}}


def plain(s):
    return re.sub(r"\*\*?", "", str(s or ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf"); ap.add_argument("spec"); ap.add_argument("out")
    ap.add_argument("--layout", choices=["notes", "3up", "6up"], default="3up")
    ap.add_argument("--paper", choices=list(PAPER), default="a4")
    a = ap.parse_args()
    deck = fitz.open(a.pdf)
    spec = json.loads(Path(a.spec).read_text(encoding="utf-8"))
    slides = spec["slides"]
    if len(deck) != len(slides):
        print(f"! the PDF has {len(deck)} pages and the spec {len(slides)} slides; notes may not line up", file=sys.stderr)
    n = min(len(deck), len(slides)) if a.layout == "notes" else len(deck)
    lang = spec.get("lang", "en")
    prim = lang.split("-")[0]
    rtl = prim in RTL
    L = LABEL.get(prim, LABEL["en"])
    dig = NATIVE.get(prim)
    num = (lambda x: re.sub(r"\d", lambda m: dig[int(m.group())], str(x))) if dig else str
    cover = next((s for s in slides if s["layout"] == "cover"), {})
    title = plain(cover.get("title", ""))
    who = " · ".join(plain(v) for k, v in cover.get("facts", [])[:2])
    pw, ph = PAPER[a.paper]
    r0 = deck[0].rect
    aspect = r0.height / r0.width
    m = 15                                         # page margin, mm
    head_h = 12

    boxes, pages = [], []                          # boxes: (page_index, x, y, w, h, slide_index) in mm
    if a.layout == "notes":
        w = pw - 2 * m
        h = w * aspect
        for i in range(n):
            boxes.append((i, m, m + head_h, w, h, i))
            notes = html.escape(plain(slides[i].get("notes", ""))) if i < len(slides) else ""
            pages.append(f'<div class="frame" style="left:{m}mm;top:{m + head_h}mm;width:{w}mm;height:{h}mm"></div>'
                         f'<div class="notes" style="top:{m + head_h + h + 8}mm"><h3>{L["notes"]} · {L["slide"]} {num(i + 1)}</h3>'
                         f'<p>{notes}</p></div>')
    elif a.layout == "3up":
        w = 95
        h = w * aspect
        gap = (ph - 2 * m - head_h - 3 * h) / 3
        per = 3
        for p in range((n + per - 1) // per):
            parts = []
            for k in range(per):
                i = p * per + k
                if i >= n:
                    break
                y = m + head_h + k * (h + gap) + 2
                x_slide = pw - m - w if rtl else m           # slide on the start side
                x_lines = m if rtl else m + w + 8
                lw = pw - 2 * m - w - 8
                boxes.append((p, x_slide, y, w, h, i))
                lines = "".join(f'<i style="top:{y + 6 + j * 8}mm;left:{x_lines}mm;width:{lw}mm"></i>' for j in range(int(h // 8)))
                parts.append(f'<div class="frame" style="left:{x_slide}mm;top:{y}mm;width:{w}mm;height:{h}mm"></div>'
                             f'<span class="no" style="top:{y + h + 1}mm;left:{x_slide}mm;width:{w}mm">{L["slide"]} {num(i + 1)}</span>{lines}')
            pages.append("".join(parts))
    else:  # 6up
        cols, rows = 2, 3
        gapx = 8
        w = (pw - 2 * m - gapx) / cols
        h = w * aspect
        gapy = (ph - 2 * m - head_h - rows * h) / rows
        per = cols * rows
        for p in range((n + per - 1) // per):
            parts = []
            for k in range(per):
                i = p * per + k
                if i >= n:
                    break
                c, r = k % cols, k // cols
                if rtl:
                    c = cols - 1 - c                      # reading order runs right to left
                x = m + c * (w + gapx)
                y = m + head_h + r * (h + gapy) + 2
                boxes.append((p, x, y, w, h, i))
                parts.append(f'<div class="frame" style="left:{x}mm;top:{y}mm;width:{w}mm;height:{h}mm"></div>'
                             f'<span class="no" style="top:{y + h + 1}mm;left:{x}mm;width:{w}mm">{num(i + 1)}</span>')
            pages.append("".join(parts))

    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        F.cmd_css(argparse.Namespace(quiet=True, pair=spec.get("font_pair", 1), dest=str(td / "fonts"), out=str(td / "fonts.css")))
        body = "".join(
            f'<section class="page"><header>{html.escape(title)}<span>{html.escape(who)}</span></header>{pg}'
            f'<footer>{L["page"]} {num(k + 1)} / {num(len(pages))}</footer></section>' for k, pg in enumerate(pages))
        doc = f"""<!doctype html><html lang="{lang}" dir="{'rtl' if rtl else 'ltr'}"><head><meta charset="utf-8">
<title>{html.escape(title)}</title>
<link rel="stylesheet" href="fonts.css"><style>
@page {{ size: {pw}mm {ph}mm; margin: 0; }}
body {{ margin: 0; font-family: var(--font-body); color: #222; }}
.page {{ position: relative; width: {pw}mm; height: {ph}mm; break-after: page; overflow: hidden; }}
header {{ position: absolute; top: {m - 4}mm; left: {m}mm; right: {m}mm; display: flex; justify-content: space-between;
  font-size: 9pt; color: #555; border-bottom: .3mm solid #ccc; padding-bottom: 1.5mm; }}
header span {{ color: #888; }}
footer {{ position: absolute; bottom: 8mm; left: 0; right: 0; text-align: center; font-size: 8pt; color: #888; }}
.frame {{ position: absolute; border: .25mm solid #c8c8c8; box-sizing: border-box; }}
.no {{ position: absolute; font-size: 8pt; color: #777; text-align: center; }}
i {{ position: absolute; border-bottom: .2mm solid #d6d6d6; height: 0; }}
.notes {{ position: absolute; left: {m}mm; right: {m}mm; bottom: 20mm; overflow: hidden; }}
.notes h3 {{ font-size: 10pt; font-weight: 600; color: #555; margin: 0 0 3mm; }}
.notes p {{ font-size: 11pt; line-height: 1.8; margin: 0; text-align: justify; }}
</style></head><body>{body}</body></html>"""
        (td / "h.html").write_text(doc, encoding="utf-8")
        exe = browser()
        if not exe:
            raise SystemExit("handout.py needs Chrome/Chromium/Edge")
        base_pdf = td / "base.pdf"
        subprocess.run([exe, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--virtual-time-budget=6000",
                        f"--print-to-pdf={base_pdf}", (td / "h.html").as_uri()], capture_output=True, timeout=180)
        out = fitz.open(base_pdf)
        for p, x, y, w, h, i in boxes:
            inset = 0.25
            rect = fitz.Rect((x + inset) * MM, (y + inset) * MM, (x + w - inset) * MM, (y + h - inset) * MM)
            out[p].show_pdf_page(rect, deck, i, keep_proportion=True)
        out.set_metadata({"title": f"{title} — handout", "author": who, "subject": a.layout})
        out.save(a.out, garbage=3, deflate=True)
    print(f"wrote {a.out}: {len(pages)} page(s), layout {a.layout}, {'RTL' if rtl else 'LTR'}")


if __name__ == "__main__":
    main()
