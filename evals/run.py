#!/usr/bin/env python3
"""Regression evals for the academic-presentation skill. Run after every change to the skill.

  python3 evals/run.py            # everything this machine can run (Office/LibreOffice steps if present)
  python3 evals/run.py --quick    # no network
  python3 evals/run.py --office   # also drive Word/PowerPoint/LibreOffice (macOS asks to allow it)
  python3 evals/run.py --keep     # keep the work folder and print its path
  python3 evals/run.py -k fonts   # only tests whose name contains "fonts"

Builds Persian and English fixture "books" (evals/fixtures/*.html → PDF with Chrome; no copyrighted
material ships with the skill), then drives every script the way the workflow does and checks the
results: extraction offsets, figure/table detection, normalizer cases, contrast of all 80 styles,
HTML decks passing check.py, PowerPoint/Word builds (with a generated faculty template), diagrams,
handouts, rehearsal pack, accessibility, citations, project state. Agent-behavior scenarios (gates,
resume, templates) are in evals/scenarios.md and run with a sub-agent.
"""
import fnmatch
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
S = ROOT / "scripts"
FIX = Path(__file__).resolve().parent / "fixtures"
sys.path.insert(0, str(S))
QUICK = "--quick" in sys.argv
import os  # noqa: E402
os.environ["AP_NO_DIAGRAM_CACHE"] = "1"            # render diagrams for real, never from the cache
ONLY = sys.argv[sys.argv.index("-k") + 1] if "-k" in sys.argv else None
results = []


def sh(*args, ok=(0,), stdout_only=False):
    r = subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True, cwd=W)
    if r.returncode not in ok:
        raise AssertionError(f"{Path(str(args[0])).name} exited {r.returncode}\n{(r.stdout + r.stderr)[-1500:]}")
    return r.stdout if stdout_only else r.stdout + r.stderr


def test(name, needs=None):
    def deco(fn):
        if ONLY and ONLY not in name:
            return fn
        if needs and not needs():
            results.append((name, "skip", 0, "requirement missing"))
            return fn
        t = time.time()
        try:
            note = fn() or ""
            results.append((name, "pass", time.time() - t, note))
        except Exception as e:
            msg = str(e) if isinstance(e, AssertionError) else traceback.format_exc(limit=2)
            results.append((name, "FAIL", time.time() - t, msg.strip().splitlines()[-1][:160] if msg else ""))
            if "-v" in sys.argv:
                print(msg)
        return fn
    return deco


def has_browser():
    from export_slides import browser
    return bool(browser())


def has_office():
    if QUICK or "--office" not in sys.argv:      # Office automation needs the user's permission: opt-in only
        return False
    return bool(shutil.which("soffice") or Path("/Applications/LibreOffice.app").exists()
                or Path("/Applications/Microsoft Word.app").exists())


def fitz():
    try:
        import pymupdf as f
    except ImportError:
        import fitz as f
    return f


# ---------------------------------------------------------------- setup
# /tmp rather than the per-user temp folder: sandboxed Word for Mac cannot open files under /var/folders
W = Path(tempfile.mkdtemp(prefix="ap-evals-", dir="/tmp" if Path("/tmp").is_dir() else None))
for f in FIX.iterdir():
    shutil.copy2(f, W / f.name)
(W / "fixtures").mkdir()


def make_images():
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (900, 520), "white")
    d = ImageDraw.Draw(im)
    d.line([(60, 470), (860, 470)], fill="black", width=3)
    d.line([(60, 470), (60, 40)], fill="black", width=3)
    d.line([(60, 450), (300, 360), (520, 250), (840, 90)], fill=(40, 80, 160), width=6)
    im.save(W / "chart.png")
    logo = Image.new("RGBA", (300, 300), (0, 0, 0, 0))
    ld = ImageDraw.Draw(logo)
    ld.ellipse([20, 20, 280, 280], fill=(32, 87, 175, 255))
    ld.rectangle([120, 60, 180, 240], fill=(255, 255, 255, 255))
    logo.save(W / "logo.png")


def make_books():
    from export_slides import browser
    exe = browser()
    for lang in ("fa", "en"):
        html = (W / f"book-{lang}.html").read_text(encoding="utf-8").replace("../../assets", str(ROOT / "assets"))
        (W / f"book-{lang}.html").write_text(html, encoding="utf-8")
        subprocess.run([exe, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--virtual-time-budget=5000",
                        f"--print-to-pdf={W / f'book-{lang}.pdf'}", (W / f"book-{lang}.html").as_uri()],
                       capture_output=True, timeout=120)


def make_template():
    import copy
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.oxml.ns import qn
    from pptx.util import Inches
    prs = Presentation()                       # 4:3 Office default, the awkward case
    m = prs.slide_masters[0]
    tmp = prs.slides.add_slide(prs.slide_layouts[6])
    band = tmp.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, Inches(0.45))
    band.fill.solid(); band.fill.fore_color.rgb = RGBColor(0x8B, 0x1E, 0x3F); band.line.fill.background()
    pic = tmp.shapes.add_picture(str(W / "logo.png"), prs.slide_width - Inches(0.9), prs.slide_height - Inches(0.85), height=Inches(0.7))
    _, rid = m.part.get_or_add_image_part(str(W / "logo.png"))
    for el in (band._element, pic._element):
        e = copy.deepcopy(el)
        for b in e.iter(qn("a:blip")):
            b.set(qn("r:embed"), rid)
        m.shapes._spTree.append(e)
    sid = prs.slides._sldIdLst[0]; prs.part.drop_rel(sid.rId); prs.slides._sldIdLst.remove(sid)
    prs.save(W / "faculty.pptx")


make_images()
if has_browser():
    make_books()
make_template()
sh(S / "styles.py", "theme", "--style", "14", "--accent-from-logo", "logo.png", "--out-json", "theme.json")


# ---------------------------------------------------------------- tests
@test("extract_source: printed page offset (fa)", has_browser)
def _():
    out = sh(S / "extract_source.py", "book-fa.pdf", "--pages", "12-13", "--printed", "--out", "ex.txt")
    assert "PDF page + 10" in out, out
    txt = (W / "ex.txt").read_text(encoding="utf-8")
    assert "=== page 12 (pdf 2) ===" in txt and "سه رکن" in txt, txt[:200]


@test("extract_source: printed page offset (en)", has_browser)
def _():
    out = sh(S / "extract_source.py", "book-en.pdf", "--pages", "42", "--printed", "--out", "ex-en.txt")
    assert "PDF page + 40" in out, out


@test("extract_figures: table cells + chart + captions (fa)", has_browser)
def _():
    sh(S / "extract_figures.py", "book-fa.pdf", "--pages", "11-16", "--printed", "--out", "figs")
    f = json.loads((W / "figs" / "figures.json").read_text(encoding="utf-8"))
    tables = [x for x in f if x["kind"] == "table" and x.get("table")]
    figures = [x for x in f if x["kind"] == "figure" and x.get("path")]
    assert tables, f"no table with data: {f}"
    rows = tables[0]["table"]
    assert len(rows) >= 4 and rows[0][0] == "رشته", rows[:2]
    assert figures and any("شکل" in (x.get("caption") or "") for x in figures), figures
    return f"{len(tables)} table, {len(figures)} figure"


@test("extract_figures: table + figure (en)", has_browser)
def _():
    sh(S / "extract_figures.py", "book-en.pdf", "--pages", "41-43", "--printed", "--out", "figs-en")
    f = json.loads((W / "figs-en" / "figures.json").read_text(encoding="utf-8"))
    t = [x for x in f if x.get("table")]
    assert t and t[0]["table"][0][0] == "Phase", f
    assert any(x["kind"] == "figure" and x.get("path") for x in f), f


@test("fa_normalize: orthography cases")
def _():
    import fa_normalize as N
    Z = "‌"
    cases = [("كتاب ها مي شود", f"کتاب{Z}ها می{Z}شود"), ("خانه ی دوست", "خانهٔ دوست"), (f"خانه{Z}ی دوست", "خانهٔ دوست"),
             ("عرص ٔه فعالیت", "عرصهٔ فعالیت"), ("سال 1395 , فصل 2 ?", "سال ۱۳۹۵، فصل ۲؟"), ('او گفت "سلام" .', "او گفت «سلام»."),
             ("نسبت 2.5 درصد", "نسبت ۲٫۵ درصد"), ("بزرگ تر", f"بزرگ{Z}تر"), ("میز و میوه", "میز و میوه"),
             ("Daft, R. L. (2020). Theory", "Daft, R. L. (2020). Theory"), ("( سازمان )", "(سازمان)"),
             ("مدیریت،سازمان", "مدیریت، سازمان")]
    bad = [(a, N.normalize(a), b) for a, b in cases if N.normalize(a) != b]
    assert not bad, bad
    assert N.normalize("خانهٔ دوست", ezafe="ye") == f"خانه{Z}ی دوست"
    return f"{len(cases)} cases"


@test("styles: all 80 themes pass contrast")
def _():
    import styles as ST
    bad = []
    for s in ST.DATA["styles"]:
        t = ST.build_theme(s["bg"], s["ink"], s["accent"], s.get("surface"), s.get("accent2"), s["name"], 20)
        if min(t["checks"].values()) < 4.5:
            bad.append((s["id"], t["checks"]))
    assert not bad, bad
    return "80/80"


@test("styles: suggestions + previews", has_browser)
def _():
    out = json.loads(sh(S / "styles.py", "suggest", "--venue", "class", "--field", "management", "--logo", "logo.png",
                        stdout_only=True))       # JSON on stdout; a library warning on stderr must not break it
    ids = [x["id"] for x in out["suggestions"]]
    assert len(ids) == 4 and out["brand_color"], out
    (W / "card.json").write_text(json.dumps({"lang": "fa", "title": "آزمون", "facts": [["ارائه‌دهنده", "سارا"]], "logo": "logo.png"}, ensure_ascii=False))
    sh(S / "preview_styles.py", "card.json", "--styles", *map(str, ids[:2]), "--out", "previews")
    assert (W / "previews" / "options.png").exists()


@test("check.py spec: catches and fixes seeded errors")
def _():
    bad = {"lang": "fa", "slides": [{"layout": "points", "title": "سازمان ها و مديريت", "items": ["مي شود , بله ?"], "notes": "x"}]}
    (W / "bad.json").write_text(json.dumps(bad, ensure_ascii=False))
    out = sh(S / "check.py", "spec", "bad.json", "--fix", ok=(0, 1))
    assert "Arabic yeh" in out and "without a source line" in out, out
    fixed = json.loads((W / "bad.json").read_text(encoding="utf-8"))
    assert fixed["slides"][0]["title"] == "سازمان‌ها و مدیریت", fixed
    assert fixed["slides"][0]["items"][0] == "می‌شود، بله؟", fixed


@test("html deck fa: build + browser QA 0 errors", has_browser)
def _():
    sh(S / "check.py", "spec", "slides-fa.json")
    sh(S / "build_html.py", "slides-fa.json", "deck-fa")
    out = sh(S / "check.py", "deck", "deck-fa/index.html")
    assert "0 error(s)" in out or "no issues" in out, out
    html = (W / "deck-fa" / "index.html").read_text(encoding="utf-8")
    assert 'dir="rtl"' in html and 'role="img"' in html and "data-duration" in html


@test("html deck en: build + browser QA 0 errors", has_browser)
def _():
    sh(S / "styles.py", "theme", "--style", "63", "--out-json", "theme.json")
    sh(S / "build_html.py", "slides-en.json", "deck-en")
    sh(S / "styles.py", "theme", "--style", "14", "--accent-from-logo", "logo.png", "--out-json", "theme.json")
    out = sh(S / "check.py", "deck", "deck-en/index.html")
    assert "0 error(s)" in out or "no issues" in out, out


@test("impress.js build", has_browser)
def _():
    sh(S / "build_html.py", "slides-fa.json", "deck-imp", "--engine", "impress")
    h = (W / "deck-imp" / "impress.html").read_text(encoding="utf-8")
    assert 'id="impress"' in h and (W / "deck-imp" / "lib" / "impress.js").exists()


@test("diagrams: every kind renders to PNG", has_browser)
def _():
    from render_diagram import render_png
    specs = [{"kind": "cycle", "items": [{"title": "a"}, {"title": "b"}, {"title": "c"}]},
             {"kind": "matrix", "cells": [{"title": "1"}, {"title": "2"}, {"title": "3"}, {"title": "4"}]},
             {"kind": "hierarchy", "root": {"title": "r", "children": [{"title": "a"}, {"title": "b"}]}},
             {"kind": "timeline", "items": [{"date": "1", "title": "a"}, {"date": "2", "title": "b"}]},
             {"kind": "pyramid", "levels": [{"title": "a"}, {"title": "b"}, {"title": "c"}]},
             {"kind": "venn", "sets": [{"title": "a"}, {"title": "b"}], "overlap": "x"},
             {"kind": "bars", "items": [{"label": "a", "value": 3}, {"label": "b", "value": 5}]},
             {"kind": "line", "labels": ["1", "2", "3"], "series": [{"name": "s", "values": [1, 3, 2]}]},
             {"kind": "process", "items": [{"title": "a"}, {"title": "b"}]},
             {"kind": "scatter", "points": [{"x": 1, "y": 2}, {"x": 3, "y": 5}, {"x": 4, "y": 4}], "trend": True},
             {"kind": "pie", "items": [{"label": "a", "value": 70}, {"label": "b", "value": 30}]},
             {"kind": "gantt", "periods": ["۱", "۲", "۳", "۴"], "unit": "ماه",
              "tasks": [{"title": "مرور", "start": 0, "end": 1}, {"title": "داده", "start": 1, "end": 3, "highlight": True}]},
             {"kind": "grouped_bars", "groups": ["دقت", "F1"], "unit": "%", "highlight": 1,
              "series": [{"name": "پایه", "values": [70, 66]}, {"name": "پیشنهادی", "values": [88, 84.5]}]}]
    for i, sp in enumerate(specs):
        p = render_png(sp, W / f"dg-{i}.png", "fa", None, 1, 800, 400)
        assert p.exists() and p.stat().st_size > 2000, sp["kind"]
    return f"{len(specs)} kinds"


@test("pptx: build fa deck", has_browser)
def _():
    out = sh(S / "build_pptx.py", "slides-fa.json", "deck-fa.pptx")
    assert "9 slides, RTL" in out, out
    from pptx import Presentation
    prs = Presentation(W / "deck-fa.pptx")
    assert len(prs.slides) == 9 and prs.slides[0].has_notes_slide
    xml = zipfile.ZipFile(W / "deck-fa.pptx").read("ppt/slides/slide6.xml").decode("utf-8")
    assert 'descr="timeline' in xml, "diagram alt text missing"


@test("pptx: faculty template (4:3, band, logo)", has_browser)
def _():
    info = json.loads(sh(S / "template.py", "inspect", "faculty.pptx"))
    assert info["size_px"] == [1600, 1200] and info["safe_area"]["top"] >= 70, info["safe_area"]
    sp = json.loads((W / "slides-fa.json").read_text(encoding="utf-8"))
    sp.pop("theme"); sp["template"] = "faculty.pptx"
    (W / "slides-tpl.json").write_text(json.dumps(sp, ensure_ascii=False))
    sh(S / "build_pptx.py", "slides-tpl.json", "deck-tpl.pptx")
    from pptx import Presentation
    prs = Presentation(W / "deck-tpl.pptx")
    assert prs.slide_width / prs.slide_height < 1.4 and len(prs.slides) == 9


@test("docx: build fa + embed fonts + alt text", has_browser)
def _():
    sh(S / "build_docx.py", "doc-fa.json", "doc-fa.docx")
    sh(S / "fonts.py", "embed-docx", "doc-fa.docx", "--pair", "1")
    z = zipfile.ZipFile(W / "doc-fa.docx")
    assert sum(1 for n in z.namelist() if n.endswith(".odttf")) == 4
    xml = z.read("word/document.xml").decode("utf-8")
    assert 'descr="' in xml and "<w:bidi/>" in xml
    out = sh(S / "check.py", "docx", "doc-fa.docx", ok=(0, 1))
    assert "0 error(s)" in out or "no issues" in out, out


@test("office: docx + pptx → PDF, accessibility outline", has_office)
def _():
    if not (W / "doc-fa.docx").exists():
        sh(S / "build_docx.py", "doc-fa.json", "doc-fa.docx")
    if not (W / "deck-fa.pptx").exists():
        sh(S / "build_pptx.py", "slides-fa.json", "deck-fa.pptx")
    sh(S / "to_pdf.py", "doc-fa.docx", "doc-fa.pdf")
    sh(S / "accessible.py", "doc-fa.pdf", "--spec", "doc-fa.json", ok=(0, 1))
    toc = fitz().open(W / "doc-fa.pdf").get_toc()
    assert [t[1] for t in toc][:2] == ["کلیات", "پیدایش رشته"] and toc[0][2] >= 3, toc
    out = sh(S / "check.py", "pdf", "doc-fa.pdf", ok=(0, 1))
    assert "0 error(s)" in out, out
    sh(S / "to_pdf.py", "deck-fa.pptx", "deck-fa-pptx.pdf")
    assert len(fitz().open(W / "deck-fa-pptx.pdf")) == 9


@test("slides PDF: tagged, language, outline", has_browser)
def _():
    sh(S / "export_slides.py", "deck-fa/index.html", "deck-fa.pdf", "--spec", "slides-fa.json")
    r = json.loads(sh(S / "accessible.py", "deck-fa.pdf", "--report"))
    assert r["tagged"] and r["lang"] == "fa-IR" and r["outline_entries"] == 9, r


@test("handouts: notes, 3up, 6up", has_browser)
def _():
    pages = {}
    for lay in ("notes", "3up", "6up"):
        sh(S / "handout.py", "deck-fa.pdf", "slides-fa.json", f"h-{lay}.pdf", "--layout", lay)
        pages[lay] = len(fitz().open(W / f"h-{lay}.pdf"))
    assert pages == {"notes": 9, "3up": 3, "6up": 2}, pages
    txt = fitz().open(W / "h-notes.pdf")[3].get_text()
    assert "رکن" in txt or "سه" in txt, "notes text missing"
    return str(pages)


@test("rehearsal pack", has_browser)
def _():
    out = sh(S / "rehearsal.py", "slides-fa.json", "rehearsal.docx")
    assert "10:00 planned" in out and "1 prepared" in out, out


@test("cite: APA / IEEE / Chicago / Persian (offline)")
def _():
    import cite as C
    fa = C.normalize_manual({"type": "book", "authors": ["رضاییان، علی"], "year": "1395", "title": "مبانی سازمان و مدیریت",
                             "publisher": "سمت", "city": "تهران"})
    assert C.apa(fa) == "رضاییان، علی (۱۳۹۵). مبانی سازمان و مدیریت. تهران: سمت.", C.apa(fa)
    art = {"type": "article", "authors": [{"family": "Greiner", "given": "Larry E."}], "year": "1972",
           "title": "Evolution and revolution as organizations grow", "container": "Harvard Business Review",
           "volume": "50", "issue": "4", "pages": "37-46"}
    assert C.apa(art) == "Greiner, L. E. (1972). Evolution and revolution as organizations grow. *Harvard Business Review*, *50*(4), 37–46.", C.apa(art)
    assert C.ieee(art, 1).startswith('[1] L. E. Greiner, "Evolution and revolution as organizations grow," *Harvard'), C.ieee(art, 1)
    assert C.chicago(art).startswith('Greiner, Larry E. 1972. "Evolution'), C.chicago(art)


@test("cite: live DOI lookup", lambda: not QUICK)
def _():
    out = sh(S / "cite.py", "doi", "10.1037/0003-066X.59.1.29")
    assert "Ray, O. (2004)" in out and "*American Psychologist*" in out, out


@test("state.py: lifecycle and resume")
def _():
    d = W / "proj"; d.mkdir(exist_ok=True)
    sh(S / "state.py", "init", "--dir", d)
    sh(S / "state.py", "set", "card.language", "fa", "--dir", d)
    sh(S / "state.py", "approve", "source", "--note", "pages 11-16", "--dir", d)
    out = sh(S / "state.py", "show", "--dir", d)
    assert "← now" in out and "intake" in out.split("← now")[0].splitlines()[-1], out


@test("fonts: catalog pair download + css", lambda: not QUICK)
def _():
    sh(S / "fonts.py", "css", "--pair", "2", "--dest", "fonts2", "--out", "fonts2.css")
    css = (W / "fonts2.css").read_text()
    assert "Manrope" in css and "Estedad" in css and any((W / "fonts2").glob("*.woff2"))



@test("pptx fit: normal decks pass, overflow fails, check.py pptx agrees", has_browser)
def _():
    sh(S / "build_pptx.py", "slides-fa.json", "fit-ok.pptx")
    out = sh(S / "check.py", "pptx", "fit-ok.pptx")
    assert "0 error(s)" in out, out
    sp = json.loads((W / "slides-fa.json").read_text(encoding="utf-8"))
    sp["slides"][3]["items"] = ["متن بسیار طولانی برای آزمودن سرریز " * 60] * 2
    (W / "long.json").write_text(json.dumps(sp, ensure_ascii=False), encoding="utf-8")
    out = sh(S / "build_pptx.py", "long.json", "fit-long.pptx", ok=(1,))
    assert "slide 4" in out and "Split the slide" in out, out
    out = sh(S / "check.py", "pptx", "fit-long.pptx", ok=(1,))
    assert "slide 4" in out and ("runs off the slide" in out or "runs into" in out), out


@test("check.py source: real quote passes, invented quote and wrong page fail", has_browser)
def _():
    sh(S / "extract_source.py", "book-fa.pdf", "--pages", "12-13", "--printed", "--out", "ex-src.txt")
    sp = {"lang": "fa", "slides": [
        {"layout": "quote", "text": "سازمان نظامی از فعالیت‌های هماهنگ‌شدهٔ آگاهانهٔ دو یا چند نفر است", "cite": "ص ۱۲"},
        {"layout": "quote", "text": "سازمان بدون رهبر کاریزماتیک هرگز به موفقیت نمی‌رسد", "cite": "ص ۱۲"},
        {"layout": "stats", "title": "آمار", "items": [{"value": "۸۷٪", "label": "x"}], "cite": "ص ۴۰"}]}
    (W / "fid.json").write_text(json.dumps(sp, ensure_ascii=False), encoding="utf-8")
    out = sh(S / "check.py", "source", "fid.json", "--source", "ex-src.txt", ok=(1,))
    assert "slide 2: quotation not found" in out and "slide 1: quotation" not in out, out
    assert "slide 3: cites page 40" in out and "number ۸۷٪" in out, out
    sp = {"lang": "fa", "slides": [
        {"layout": "quote", "text": "An organization is a system of coordinated activities", "cite": "ص ۱۲"},
        {"layout": "points", "title": "x", "items": ["a"], "cite": "ص ۱۲", "notes": "۸۵٪ مطالعات"},
        {"layout": "diagram", "title": "y", "diagram": {"kind": "bars", "items": [{"label": "a", "value": 42}]}, "cite": "ص ۱۳"}]}
    (W / "fid2.json").write_text(json.dumps(sp, ensure_ascii=False), encoding="utf-8")
    out = sh(S / "check.py", "source", "fid2.json", "--source", "ex-src.txt", ok=(0, 1))
    assert "another language" in out and "number ۸۵٪" in out and "number 42" in out, out


@test("check.py source: altered quotes fail, ellipsis passes, omissions warn")
def _():
    (W / "alt-src.txt").write_text("=== page 12 ===\nOrganizations are social entities that are goal-directed, are designed "
                                   "as deliberately structured activity systems, and are linked to the external environment. "
                                   "An organization exists when people interact with one another to perform essential "
                                   "functions that help attain goals. Managers deliberately structure resources.\n", encoding="utf-8")
    q = lambda t: {"layout": "quote", "title": "t", "text": t, "cite": "p. 12", "notes": "n"}
    sp = {"lang": "en", "slides": [
        q("Organizations are not social entities that are goal-directed and linked to the external environment."),
        q("An organization exists when managers interact with one another to perform functions that help attain goals."),
        q("An organization exists when people interact with one another to perform essential functions that help attain goals."),
        q("Organizations are social entities that are goal-directed … linked to the external environment."),
        q("Organizations are social entities that are goal-directed and are linked to the external environment."),
        {"layout": "points", "title": "t", "items": ["x"], "cite": "خاص 40 مورد، pp. 12-30", "notes": "n"}]}
    (W / "alt.json").write_text(json.dumps(sp, ensure_ascii=False), encoding="utf-8")
    out = sh(S / "check.py", "source", "alt.json", "--source", "alt-src.txt", ok=(1,))
    assert "slide 1: quotation not found" in out and "not" in out.split("slide 1:")[1].split("\n")[0], out
    assert "slide 2: quotation not found" in out and "managers" in out, out
    assert "slide 3:" not in out and "slide 4:" not in out, out
    assert "slide 5: quotation differs" in out and "partly outside" in out and "page 40" not in out, out
    sh(S / "check.py", "source", "alt.json", "--source", "missing.txt", ok=(1,))


@test("check.py spec --fix: code, TeX and file paths stay byte for byte")
def _():
    code = "def f(x):\n    # ضرب در 2\n    return x * 2"
    sp = {"lang": "fa", "slides": [
        {"layout": "code", "title": "کد", "code": code, "caption": "کد 1", "notes": "ن"},
        {"layout": "image", "title": "چشم تر و کتاب ها", "image": "source/figures/نمودار-1.png",
         "visual": {"svg": "art/طرح-2.svg", "alt": "a"}, "cite": "ص ۱۲", "notes": "ن"},
        {"layout": "equation", "title": "معادله", "tex": "\\text{سود} = 2x + 1", "cite": "ص ۲", "notes": "ن"}]}
    (W / "verb.json").write_text(json.dumps(sp, ensure_ascii=False), encoding="utf-8")
    sh(S / "check.py", "spec", "verb.json", "--fix", ok=(0, 1))
    got = json.loads((W / "verb.json").read_text(encoding="utf-8"))["slides"]
    assert got[0]["code"] == code and got[0]["caption"] == "کد ۱", got[0]
    assert got[1]["image"] == "source/figures/نمودار-1.png" and got[1]["visual"]["svg"] == "art/طرح-2.svg", got[1]
    assert got[1]["title"] == "چشم تر و کتاب\u200cها", got[1]["title"]
    assert got[2]["tex"] == "\\text{سود} = 2x + 1", got[2]


@test("extract_source: Word pages, pageless text, form feeds")
def _():
    import docx
    from docx.enum.text import WD_BREAK
    d = docx.Document()
    for pg in range(1, 5):
        d.add_paragraph(f"Page {pg} words about organizations.")
        d.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
    d.save(W / "paged.docx")
    sh(S / "extract_source.py", "paged.docx", "--pages", "2-3", "--out", "paged.txt")
    t = (W / "paged.txt").read_text(encoding="utf-8")
    assert "=== page 2 ===" in t and "Page 3 words" in t and "Page 1" not in t and "Page 4" not in t, t
    d = docx.Document()
    d.add_paragraph("No pages here at all, only one long section of text about structure.")
    d.save(W / "flat.docx")
    out = sh(S / "extract_source.py", "flat.docx", "--pages", "11-21", "--out", "flat.txt")
    assert "no page information" in out and "=== page 0" in (W / "flat.txt").read_text(encoding="utf-8"), out
    (W / "flat.json").write_text(json.dumps({"lang": "en", "slides": [{"layout": "quote", "title": "t", "cite": "p. 14",
                                 "text": "only one long section of text about structure", "notes": "n"}]}), encoding="utf-8")
    out = sh(S / "check.py", "source", "flat.json", "--source", "flat.txt")
    assert "no page numbers" in out and "outside" not in out, out
    (W / "ff.txt").write_text("one\fthe second page\fthird", encoding="utf-8")
    out = sh(S / "extract_source.py", "ff.txt", "--pages", "2")
    assert "=== page 2 ===\nthe second page" in out and "third" not in out, out


@test("fonts: Hebrew deck gets a Hebrew face; uncovered glyphs fail; PDF embeds real fonts", lambda: has_browser() and not QUICK)
def _():
    sh(S / "styles.py", "theme", "--style", "14", "--out-json", "theme-he.json")
    sp = {"lang": "he", "theme": "theme-he.json", "slides": [
        {"layout": "cover", "title": "מבנה ארגוני", "subtitle": "מצגת", "notes": "פתיחה"},
        {"layout": "points", "title": "שלושה רכיבים של ארגון", "items": ["אנשים ויחסים", "מטרות", "תיאום"],
         "cite": "עמ' 12", "notes": "הסבר"}]}
    (W / "he.json").write_text(json.dumps(sp, ensure_ascii=False), encoding="utf-8")
    sh(S / "build_html.py", "he.json", "he-deck")
    assert "Noto Sans Hebrew" in (W / "he-deck" / "fonts.css").read_text(encoding="utf-8")
    sh(S / "check.py", "deck", "he-deck/index.html")
    sh(S / "export_slides.py", "he-deck/index.html", "he.pdf")
    out = sh(S / "check.py", "pdf", "he.pdf", ok=(0, 1))
    assert "outside the skill's catalog" not in out and "NotoSansHebrew" in out, out
    sp["font_pair"], sp["fonts"] = 1, {"latin": "Inter", "arabic": "Vazirmatn"}   # forced: no correction
    (W / "he2.json").write_text(json.dumps(sp, ensure_ascii=False), encoding="utf-8")
    sh(S / "build_html.py", "he2.json", "he-deck2")
    out = sh(S / "check.py", "deck", "he-deck2/index.html", ok=(1,))
    assert "no glyph" in out, out


@test("state.py: reopen, no slides, declined document, aliases")
def _():
    st = lambda *a, ok=(0,): sh(S / "state.py", *a, "--dir", "st2", ok=ok)
    (W / "st2").mkdir(exist_ok=True)
    st("init", "--force")
    for k in ("source", "intake", "outline"):
        st("approve", k)
    st("approve", "document", "--skip", "--note", "slides only")
    assert "now: style" in st("approve", "slides?")
    st("approve", "style")
    assert "reopened outline, document, slides_decision, style" in st("reopen", "outline")
    st("approve", "outline"); st("approve", "document")
    assert "now: handoff" in st("approve", "slides_decision", "--no")


@test("equations, code, scatter, pie: HTML QA, PowerPoint fit, Word", has_browser)
def _():
    import mathrender as M
    assert M.check(r"\frac{a}{b}") is None and M.check(r"\begin{matrix}a\end{matrix}")
    sp = {"lang": "fa", "theme": "theme.json", "slides": [
        {"layout": "equation", "title": "مدل", "tex": [r"\frac{dN}{dt} = rN\left(1 - \frac{N}{K}\right)"],
         "where": [["N", "جمعیت"], ["K", "ظرفیت"]], "cite": "ص ۱۲", "notes": "n"},
        {"layout": "code", "title": "کد", "code": "def f(x):\n    return 2 * x", "caption": "کد ۱", "notes": "n"},
        {"layout": "diagram", "title": "پراکنش", "diagram": {"kind": "scatter", "points": [{"x": 1, "y": 2}, {"x": 2, "y": 3.5},
         {"x": 3, "y": 3.9}], "trend": True, "x_label": "x", "y_label": "y"}, "cite": "ص ۱۲", "notes": "n"},
        {"layout": "diagram", "title": "سهم", "diagram": {"kind": "pie", "items": [{"label": "الف", "value": 60},
         {"label": "ب", "value": 40}], "unit": "%"}, "cite": "ص ۱۲", "notes": "n"}]}
    (W / "stem.json").write_text(json.dumps(sp, ensure_ascii=False), encoding="utf-8")
    sh(S / "build_html.py", "stem.json", "deck-stem")
    out = sh(S / "check.py", "deck", "deck-stem/index.html")
    assert "0 error(s)" in out or "no issues" in out, out
    html = (W / "deck-stem" / "index.html").read_text(encoding="utf-8")
    assert 'class="math"' in html and 'class="code' in html and "dg-scatter" in html and "dg-pie" in html
    sh(S / "build_pptx.py", "stem.json", "stem.pptx")
    assert "0 error(s)" in sh(S / "check.py", "pptx", "stem.pptx")
    doc = {"lang": "fa", "cover": {"title": "t"}, "blocks": [
        {"type": "equation", "tex": r"E = mc^2", "number": "1", "where": [["E", "انرژی"]]},
        {"type": "code", "code": "print(1)"}]}
    (W / "doc-stem.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    sh(S / "build_docx.py", "doc-stem.json", "doc-stem.docx")
    xml = zipfile.ZipFile(W / "doc-stem.docx").read("word/document.xml").decode("utf-8")
    assert 'descr="E = mc^2"' in xml and "IBM Plex Mono" in xml
    assert "IBM Plex Mono" in (W / "deck-stem" / "fonts.css").read_text(encoding="utf-8")   # code face bundled


@test("reveal + group talk: HTML steps, PowerPoint clicks, rehearsal shares", has_browser)
def _():
    sp = json.loads((W / "slides-fa.json").read_text(encoding="utf-8"))
    sp["slides"][0]["presenter"] = "سارا"; sp["slides"][3]["reveal"] = True
    sp["slides"][7]["presenter"] = "علی"; sp["slides"][7]["reveal"] = True
    (W / "rev.json").write_text(json.dumps(sp, ensure_ascii=False), encoding="utf-8")
    sh(S / "build_html.py", "rev.json", "deck-rev")
    html = (W / "deck-rev" / "index.html").read_text(encoding="utf-8")
    assert html.count('class="a rv"') == 5 and 'data-presenter="علی"' in html
    out = sh(S / "check.py", "deck", "deck-rev/index.html")
    assert "0 error(s)" in out or "no issues" in out, out
    sh(S / "build_pptx.py", "rev.json", "rev.pptx")
    from pptx import Presentation
    prs = Presentation(W / "rev.pptx")
    t = prs.slides[3]._element.find("{http://schemas.openxmlformats.org/presentationml/2006/main}timing")
    assert t is not None and len(t.findall(".//{http://schemas.openxmlformats.org/presentationml/2006/main}spTgt")) == 7
    assert prs.slides[7].notes_slide.notes_text_frame.text.startswith("[علی]")
    sh(S / "rehearsal.py", "rev.json", "rev-reh.docx")
    import docx
    d = docx.Document(W / "rev-reh.docx")
    assert [c.text for c in d.tables[1].rows[0].cells] == ["ارائه‌دهنده", "دقیقه"]
    assert "rebalance" in sh(S / "check.py", "spec", "rev.json", ok=(0, 1))


@test("cite: BibTeX import (accents, conference, --keys)")
def _():
    (W / "lib.bib").write_text("""@inproceedings{lee2020, author = {Lee, Sam and M{\\"u}ller, Anna},
  title = {Growth {Models}}, booktitle = {Proc. Ecology}, year = {2020}, pages = {1--10}}
@book{m1979, author = "Henry Mintzberg", title = {The Structuring of Organizations}, publisher = {Prentice-Hall}, year = 1979}
""", encoding="utf-8")
    out = sh(S / "cite.py", "bib", "lib.bib", "--keys", "lee2020")
    assert out.startswith("Lee, S., & Müller, A. (2020). Growth Models. In *Proc. Ecology* (pp. 1–10)."), out
    assert "Mintzberg, H. (1979). *The Structuring of Organizations*. Prentice-Hall." in sh(S / "cite.py", "bib", "lib.bib")
    assert "Lee S, Müller A. Growth Models. In: Proc. Ecology. 2020. p. 1–10." in sh(S / "cite.py", "bib", "lib.bib", "--style", "vancouver")


@test("clean errors: missing theme, empty deck, pages out of range, timing", has_browser)
def _():
    sp = {"lang": "en", "theme": "nope.json", "slides": [{"layout": "cover", "title": "t"}]}
    (W / "nt.json").write_text(json.dumps(sp))
    for tool in ("build_html.py", "build_pptx.py"):
        out = sh(S / tool, "nt.json", "x-out" + (".pptx" if "pptx" in tool else ""), ok=(1,))
        assert "theme file not found" in out and "Traceback" not in out, out
    (W / "empty.json").write_text('{"lang": "en", "slides": []}')
    assert "no slides" in sh(S / "build_html.py", "empty.json", "x-empty", ok=(1,))
    assert "1 error(s)" in sh(S / "check.py", "spec", "empty.json", ok=(1,))
    out = sh(S / "extract_source.py", "book-fa.pdf", "--pages", "900-950", ok=(1,))
    assert "outside this file" in out and "Traceback" not in out, out
    tm = {"lang": "en", "duration_min": 10, "slides": [{"layout": "cover", "title": "t", "min": 2},
                                                        {"layout": "points", "title": "p", "items": ["a"], "min": 2, "cite": "p. 1"}]}
    (W / "tm.json").write_text(json.dumps(tm))
    assert "add up to 4, the talk is 10" in sh(S / "check.py", "spec", "tm.json", ok=(0, 1))



@test("document: HTML → Chrome PDF with numbered contents, tagged, no Office", has_browser)
def _():
    out = sh(S / "build_doc_html.py", "doc-fa.json", "doc-html", "--pdf", "doc-html.pdf")
    assert "doc-html.pdf" in out, out
    sh(S / "accessible.py", "doc-html.pdf", "--spec", "doc-fa.json")
    d = fitz().open(W / "doc-html.pdf")
    toc_text = d[1].get_text()
    assert any(c in toc_text for c in "۲۳۴"), toc_text[:200]          # page numbers filled in on the contents page
    r = json.loads(sh(S / "accessible.py", "doc-html.pdf", "--report"))
    assert r["tagged"] and r["lang"] == "fa-IR" and r["outline_entries"] >= 3, r
    assert "0 error(s)" in sh(S / "check.py", "pdf", "doc-html.pdf", ok=(0, 1))


@test("illustrations: check rules, themed PNG, inlined in HTML, placed in PowerPoint and Word", has_browser)
def _():
    (W / "art").mkdir(exist_ok=True)
    (W / "art" / "ok.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 480 520"><rect class="soft" '
                                      'width="480" height="520" rx="24"/><circle class="accent" cx="240" cy="260" r="80"/>'
                                      '<path class="line" d="M40 460 H440"/></svg>')
    (W / "art" / "bad.svg").write_text('<svg viewBox="0 0 10 10"><script>alert(1)</script><rect fill="#ff0000"/></svg>')
    assert "✓ ok.svg" in sh(S / "illustration.py", "check", "art/ok.svg")
    out = sh(S / "illustration.py", "check", "art/bad.svg", ok=(1,))
    assert "script is not allowed" in out and "literal colours" in out, out
    sh(S / "illustration.py", "png", "art/ok.svg", "ok.png", "--theme", "theme.json")
    from PIL import Image
    assert Image.open(W / "ok.png").mode == "RGBA"
    sp = json.loads((W / "slides-fa.json").read_text(encoding="utf-8"))
    sp["slides"][0]["visual"] = {"svg": "art/ok.svg", "alt": "x"}
    sp["slides"][3]["visual"] = "art/ok.svg"
    sp["slides"][2]["visual"] = "art/ok.svg"
    (W / "vis.json").write_text(json.dumps(sp, ensure_ascii=False), encoding="utf-8")
    sh(S / "build_html.py", "vis.json", "deck-vis")
    html = (W / "deck-vis" / "index.html").read_text(encoding="utf-8")
    assert html.count('class="accent"') == 3 and "with-visual" in html and "divider-split" in html
    out = sh(S / "check.py", "deck", "deck-vis/index.html")
    assert "0 error(s)" in out or "no issues" in out, out
    sh(S / "build_pptx.py", "vis.json", "vis.pptx")
    from pptx import Presentation
    prs = Presentation(W / "vis.pptx")
    assert sum(1 for sh_ in prs.slides[3].shapes if sh_.shape_type == 13) == 1
    assert "0 error(s)" in sh(S / "check.py", "pptx", "vis.pptx")
    doc = {"lang": "fa", "theme": "theme.json", "cover": {"title": "t"},
           "blocks": [{"type": "visual", "visual": {"svg": "art/ok.svg", "alt": "x"}, "caption": "شکل ۱"}]}
    (W / "doc-vis.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    sh(S / "build_docx.py", "doc-vis.json", "doc-vis.docx")
    sh(S / "build_doc_html.py", "doc-vis.json", "doc-vis", "--pdf", "doc-vis.pdf")


@test("photos: search openly licensed images, contact sheet, credits", lambda: not QUICK)
def _():
    out = sh(S / "find_images.py", "search", "lecture hall", "--n", "6", "--out", "imgs")
    cands = json.loads((W / "imgs" / "candidates.json").read_text(encoding="utf-8"))["candidates"]
    assert cands and all(not any(x in c["license"].upper() for x in ("NC", "ND")) for c in cands), out
    assert (W / "imgs" / "candidates.html").exists()
    import find_images as FI
    c = {"creator": "A. Person", "license": "CC BY 4.0", "source": "Wikimedia Commons"}
    assert FI.credit_line(c) == "Photo: A. Person, CC BY 4.0, via Wikimedia Commons"
    assert FI.credit_line(c, "fa") == "عکس: A. Person، CC BY 4.0، Wikimedia Commons"


# ---------------------------------------------------------------- review fixes (Gemini/Antigravity run)
@test("styles: dark styles put ink (not grey) on the divider panel")
def _():
    import styles as ST
    for sid in (24, 30, 31):
        s = next((x for x in ST.DATA["styles"] if x["id"] == sid), None)
        if not s or not s.get("dark"):
            continue
        t = ST.build_theme(s["bg"], s["ink"], s["accent"], s.get("surface"), s.get("accent2"), s["name"])
        assert t["onPanel"] == t["ink"] or ST.contrast(t["onPanel"], t["panel"]) >= ST.contrast(t["ink"], t["panel"]) - 0.5, (sid, t)
        assert ST.contrast(t["onPanel"], t["panel"]) >= 7, (sid, t["checks"])
    t = ST.build_theme("#0A192F", "#E6F1FF", "#64FFDA")
    assert t["onPanel"] == "#E6F1FF", t["onPanel"]
    light = ST.build_theme("#FFFFFF", "#19324D", "#0AADDD")
    assert light["onPanel"] == "#FFFFFF", light["onPanel"]


@test("documents print a dark style on light paper (HTML PDF and Word)", has_browser)
def _():
    import styles as ST
    sh(S / "styles.py", "theme", "--style", "24", "--out-json", "theme-dark.json")
    dark = json.loads((W / "theme-dark.json").read_text(encoding="utf-8"))
    p = ST.print_theme(dark)
    assert p["paper"] == "#FFFFFF" and not p["dark"] and ST.contrast(p["ink"], p["paper"]) >= 7, p
    assert ST.print_theme({"dark": False, "paper": "#FFF"}) == {"dark": False, "paper": "#FFF"}
    doc = json.loads((W / "doc-fa.json").read_text(encoding="utf-8"))
    doc["theme"] = "theme-dark.json"
    (W / "doc-dark.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    sh(S / "build_doc_html.py", "doc-dark.json", "doc-dark")
    assert "--paper: #FFFFFF" in (W / "doc-dark" / "index.html").read_text(encoding="utf-8")
    sh(S / "build_docx.py", "doc-dark.json", "doc-dark.docx")
    xml = zipfile.ZipFile(W / "doc-dark.docx").read("word/document.xml").decode("utf-8")
    assert dark["ink"].lstrip("#").upper() not in xml.upper(), "Word document uses the dark style's light ink"


@test("check.py source: image paths and photo credits are not numbers")
def _():
    (W / "src-num.txt").write_text("=== page 3 ===\nBanks lost 42% of liquidity in the 2008 crisis.\n", encoding="utf-8")
    sp = {"lang": "en", "slides": [
        {"layout": "points", "title": "Liquidity fell 42%", "items": ["2008"], "cite": "p. 3", "notes": "x",
         "visual": {"image": "source/images2/04-bank.jpg", "credit": "Photo: X, CC BY 3.0, via Wikimedia Commons", "alt": "a"}},
        {"layout": "points", "title": "y", "items": ["z"], "cite": "p. 3", "notes": "x", "visual": "source/images2/11-run.jpg"}]}
    (W / "num.json").write_text(json.dumps(sp), encoding="utf-8")
    out = sh(S / "check.py", "source", "num.json", "--source", "src-num.txt")
    assert "0 warning(s)" in out and "checked 0 quotation(s) and 2 number(s)" in out, out


@test("check.py spec: word count leaves out kicker, cite, photo and presenter")
def _():
    long = " ".join(["word"] * 30)
    sp = {"lang": "en", "slides": [{"layout": "points", "title": "Short title", "kicker": long, "cite": long,
                                    "items": ["one two three"], "notes": "x", "presenter": "A",
                                    "visual": {"image": "a.jpg", "credit": long, "alt": long}}]}
    (W / "wc.json").write_text(json.dumps(sp), encoding="utf-8")
    out = sh(S / "check.py", "spec", "wc.json")
    assert "words on the slide" not in out, out
    sp["slides"][0]["items"] = [long, long, long]
    (W / "wc.json").write_text(json.dumps(sp), encoding="utf-8")
    assert "words on the slide" in sh(S / "check.py", "spec", "wc.json")


@test("check.py spec: in-text citations ↔ references")
def _():
    refs = ["Smith, J. (2020). A book. Press.", "رفیعی، ع. و عمادی، د. (۱۴۰۴). مقاله. کنفرانس.",
            "Lee, K. (2019). Never cited. Journal."]
    sp = {"lang": "fa", "slides": [
        {"layout": "points", "title": "x", "items": ["طبق (Smith, 2020؛ ص ۳) و رفیعی و عمادی (۱۴۰۴)"], "cite": "ص ۳", "notes": "n"},
        {"layout": "references", "title": "منابع", "items": refs}]}
    (W / "cit.json").write_text(json.dumps(sp, ensure_ascii=False), encoding="utf-8")
    out = sh(S / "check.py", "spec", "cit.json")
    assert "has no entry" not in out and "entry 3 is never cited" in out and "entry 1 " not in out, out
    sp["slides"][0]["items"].append("و (Brown & Lee, 2021) و Garcia et al. (2018) و [7]")
    (W / "cit.json").write_text(json.dumps(sp, ensure_ascii=False), encoding="utf-8")
    out = sh(S / "check.py", "spec", "cit.json")
    assert "«Brown & Lee (2021)»" in out, out
    assert "Garcia (2018)" in out and "[7] is cited" in out, out


@test("bidi: Latin parentheticals in RTL keep both parentheses outside the <bdi>")
def _():
    import build_html as BH
    import build_doc_html as BD
    deck = BH.HtmlDeck({"lang": "fa", "slides": []}, W, W, "carousel")
    doc = BD.Doc.__new__(BD.Doc)
    doc.spec, doc.lang, doc.primary, doc.rtl = {"lang": "fa"}, "fa", "fa", True
    import diagrams as D
    doc.ctx = D.Ctx("fa")
    for t in (deck.t, doc.t):
        out = t("هشدار زودهنگام (EWS) و مدلسازی (Risk Modeling)")
        assert "(<bdi>EWS</bdi>)" in out and "(<bdi>Risk Modeling</bdi>)" in out and "EWS)</bdi>" not in out, out
        out = t("به گفتهٔ Chen et al. (2023) و Smith (2020a) داده")
        assert out.count("(") == out.count(")") and not any(b.count("(") != b.count(")") for b in
                                                            __import__("re").findall(r"<bdi>(.*?)</bdi>", out)), out
        out = t("نوع a) و b)")
        assert "a)</bdi>" not in out, out
    out = deck.t("فصلنامه، ۱۴(۴)، ۵۵–۷۲.")
    assert "۵۵⁠–⁠۷۲⁠." in out, out


@test("html deck: long references continue on another slide; QA catches a body over the title", has_browser)
def _():
    sp = json.loads((W / "slides-fa.json").read_text(encoding="utf-8"))
    refs = [f"نویسنده{i}، علیرضا و همکار، دنیس ({1395 + i}). نقش سیستم‌های اطلاعات مدیریت در پیش‌بینی بحران نقدینگی "
            f"در شرکت‌های پذیرفته‌شده در بورس. فصلنامه مدیریت مالی و ریسک، {i + 10}(۴)، ۵۵–۷۲." for i in range(6)]
    refs += [f"Author{i}, A., & Other, B. ({2015 + i}). Information systems for early warning in financial crises: "
             f"a review. *Journal of Risk Management*, {i + 3}(2), 101–125." for i in range(5)]
    sp["slides"][-1]["items"] = refs
    sp["slides"][-1]["title"] = "منابع منتخب پژوهش"
    (W / "refs.json").write_text(json.dumps(sp, ensure_ascii=False), encoding="utf-8")
    out = sh(S / "build_html.py", "refs.json", "deck-refs")
    assert "continuation slide" in out, out
    html = (W / "deck-refs" / "index.html").read_text(encoding="utf-8")
    assert "منابع منتخب پژوهش (ادامه)" in html
    out = sh(S / "check.py", "deck", "deck-refs/index.html")
    assert "0 error(s)" in out or "no issues" in out, out
    sp["slides"][-1]["paginate"] = False                # the old behaviour: all 11 on one slide
    (W / "refs1.json").write_text(json.dumps(sp, ensure_ascii=False), encoding="utf-8")
    sh(S / "build_html.py", "refs1.json", "deck-refs1")
    out = sh(S / "check.py", "deck", "deck-refs1/index.html", ok=(1,))
    assert "header-overlap" in out or "body-overflow" in out, out


@test("pptx: a two-line photo credit grows its pill and checks clean", has_browser)
def _():
    from PIL import Image
    Image.new("RGB", (1200, 800), (90, 110, 130)).save(W / "photo.jpg")
    sp = json.loads((W / "slides-fa.json").read_text(encoding="utf-8"))
    sp["slides"][2]["visual"] = {"image": "photo.jpg", "alt": "x",
                                 "credit": "Photo: The National Archives (UK), CC BY 3.0, via Wikimedia Commons"}
    (W / "credit.json").write_text(json.dumps(sp, ensure_ascii=False), encoding="utf-8")
    sh(S / "build_pptx.py", "credit.json", "credit.pptx")
    out = sh(S / "check.py", "pptx", "credit.pptx")
    assert "0 error(s)" in out and "spills" not in out, out
    from pptx import Presentation
    shapes = list(Presentation(W / "credit.pptx").slides[2].shapes)
    k = next(i for i, x in enumerate(shapes) if x.has_text_frame and x.text_frame.text.startswith("Photo:"))
    pill, txt = shapes[k - 1], shapes[k]
    assert pill.top <= txt.top and pill.top + pill.height >= txt.top + txt.height, (pill.top, pill.height, txt.top, txt.height)


@test("pptx: bold title runs and long references build and check clean", has_browser)
def _():
    sp = json.loads((W / "slides-fa.json").read_text(encoding="utf-8"))
    sp["slides"][3]["title"] = "پژوهش‌های جهانی بر **یادگیری ماشین**، شبیه‌سازی و حاکمیت داده در بحران‌های مالی تاکید دارند"
    sp["slides"][3]["kicker"] = "پیشینه"
    refs = [f"نویسنده{i}، الف. ({1390 + i}). عنوان یک مقالهٔ طولانی دربارهٔ نقش سیستم‌های اطلاعاتی در مدیریت بحران. "
            f"فصلنامهٔ مدیریت، {i}(۲)، ۱–۲۰." for i in range(7)]
    refs += [f"Author{i}, A., & Other, B. ({2010 + i}). A long article title about information systems in financial "
             f"crisis management. *Journal of Management*, {i}(2), 1–20." for i in range(7)]
    sp["slides"][-1]["items"] = refs
    (W / "pag.json").write_text(json.dumps(sp, ensure_ascii=False), encoding="utf-8")
    out = sh(S / "build_pptx.py", "pag.json", "pag.pptx")
    assert "continuation slide" in out, out
    out = sh(S / "check.py", "pptx", "pag.pptx")
    assert "0 error(s)" in out, out
    from pptx import Presentation
    prs = Presentation(W / "pag.pptx")
    titles = [" ".join(s.shapes[0].text_frame.text.split()) for s in prs.slides if s.shapes and s.shapes[0].has_text_frame]
    assert any("(ادامه)" in t for t in titles), titles
    return f"{len(prs.slides)} slides"


@test("backup slides: HUD numbering, timing, outline, PowerPoint, rehearsal", has_browser)
def _():
    sp = json.loads((W / "slides-fa.json").read_text(encoding="utf-8"))
    for k in range(2):
        sp["slides"].append({"layout": "points", "backup": True, "title": f"پیوست {k + 1}", "items": ["الف", "ب"],
                             "cite": "ص ۱۲", "notes": "برای پرسش", "min": 5})
    (W / "bk.json").write_text(json.dumps(sp, ensure_ascii=False), encoding="utf-8")
    out = sh(S / "check.py", "spec", "bk.json")
    assert "2 backup slide(s)" in out and "add up to 11.5" not in out, out
    sh(S / "build_html.py", "bk.json", "deck-bk")
    html = (W / "deck-bk" / "index.html").read_text(encoding="utf-8")
    assert html.count('class="slide backup') == 2 and 'data-label-backup-short="پ"' in html
    out = sh(S / "check.py", "deck", "deck-bk/index.html")
    assert "0 error(s)" in out or "no issues" in out, out
    sh(S / "export_slides.py", "deck-bk/index.html", "bk.pdf", "--spec", "bk.json")
    toc = fitz().open(W / "bk.pdf").get_toc()
    assert [1, "پیوست", 10] in toc, toc
    sh(S / "build_pptx.py", "bk.json", "bk.pptx")
    from pptx import Presentation
    slides = list(Presentation(W / "bk.pptx").slides)
    texts = lambda s: [x.text_frame.text for x in s.shapes if x.has_text_frame]
    assert "پ۱" in texts(slides[9]) and "پ۲" in texts(slides[10]) and "۰۹ / ۰۹" in texts(slides[8]), texts(slides[8])
    out = sh(S / "rehearsal.py", "bk.json", "bk-reh.docx")
    assert "9 slides + 2 backup" in out and "10:00 planned" in out, out


@test("html deck: --single-file opens alone (fonts, images, presenter)", has_browser)
def _():
    sh(S / "build_html.py", "slides-fa.json", "deck-one", "--single-file", "one.html")
    iso = W / "isolated"; iso.mkdir(exist_ok=True)
    shutil.copy2(W / "one.html", iso / "one.html")
    html = (iso / "one.html").read_text(encoding="utf-8")
    assert "data:font/woff2;base64," in html and 'src="media/' not in html and 'href="style.css"' not in html
    assert '<script src=' not in html and "presenter" in html
    out = sh(S / "check.py", "deck", iso / "one.html")
    assert ("0 error(s)" in out or "no issues" in out) and "glyph coverage not checked" not in out, out


@test("cover: logo once; opaque logo on a dark style gets a plate", has_browser)
def _():
    sp = json.loads((W / "slides-fa.json").read_text(encoding="utf-8"))
    sp["slides"] = [dict(sp["slides"][0], institute="دانشگاه نمونه")]
    sp["slides"][0].pop("art", None); sp["slides"][0].pop("visual", None)
    (W / "cov.json").write_text(json.dumps(sp, ensure_ascii=False), encoding="utf-8")
    sh(S / "build_html.py", "cov.json", "deck-cov")
    html = (W / "deck-cov" / "index.html").read_text(encoding="utf-8")
    sec = html.split('<section class="slide bare"')[1].split("</section>")[0]
    assert sec.count("media/logo.png") == 1, sec.count("media/logo.png")
    from PIL import Image
    Image.new("RGB", (300, 200), "white").save(W / "logo-white.jpg")
    sh(S / "styles.py", "theme", "--style", "24", "--out-json", "theme-dark.json")
    sp.update(theme="theme-dark.json", logo="logo-white.jpg")
    (W / "cov2.json").write_text(json.dumps(sp, ensure_ascii=False), encoding="utf-8")
    out = sh(S / "build_html.py", "cov2.json", "deck-cov2")
    assert "light plate" in out and 'class="logo-badge"' in (W / "deck-cov2" / "index.html").read_text(encoding="utf-8")
    sh(S / "build_pptx.py", "cov2.json", "cov2.pptx")


@test("preview_styles: marker term, top line, logo once", has_browser)
def _():
    card = {"lang": "fa", "title": "نقش **MIS** در مدیریت بحران‌های مالی", "top_line": "به نام خدا", "kicker": "ارائه",
            "facts": [["ارائه‌دهنده", "الف"]], "institute": "دانشگاه", "logo": "logo.png"}
    (W / "card.json").write_text(json.dumps(card, ensure_ascii=False), encoding="utf-8")
    sh(S / "preview_styles.py", "card.json", "--styles", "14", "--out", "prev")
    h = (W / "prev" / "style-14.html").read_text(encoding="utf-8")
    assert 'class="mark"' in h and "به نام خدا" in h and "**" not in h and h.count('src="logo.png"') == 1, h[-600:]


@test("state.py: committee facts and several sources")
def _():
    d = W / "proj2"; d.mkdir(exist_ok=True)
    sh(S / "state.py", "init", "--dir", d)
    for k, v in (("card.language", "fa"), ("card.venue", "defense"), ("card.presenters", "سارا احمدی"),
                 ("card.supervisors", '["دکتر الف", "دکتر ب"]'), ("card.advisors", "دکتر ج"), ("card.reviewers", "دکتر د")):
        sh(S / "state.py", "set", k, v, "--dir", d)
    facts = json.loads(sh(S / "state.py", "facts", "--dir", d))
    assert ["استادان راهنما", "دکتر الف، دکتر ب"] in facts and ["استاد مشاور", "دکتر ج"] in facts, facts
    assert "professor" not in sh(S / "state.py", "show", "--dir", d).split("card fields still needed:")[-1].split("\n")[0]
    (d / "a.txt").write_text("=== page 5 ===\nسازمان نظامی از فعالیت‌های هماهنگ است.\n", encoding="utf-8")
    (d / "b.txt").write_text("=== page 40 ===\nModern organizations learn from crises quickly.\n", encoding="utf-8")
    sh(S / "state.py", "add-source", "a", "--extract", "a.txt", "--key", "Karimi", "--dir", d)
    sh(S / "state.py", "add-source", "b", "--extract", "b.txt", "--key", "Smith", "--dir", d)
    sp = {"lang": "fa", "slides": [
        {"layout": "quote", "text": "سازمان نظامی از فعالیت‌های هماهنگ است", "cite": "Karimi, ص ۵"},
        {"layout": "quote", "text": "Modern organizations learn from crises quickly", "cite": "Smith, p. 40"},
        {"layout": "points", "title": "x", "items": ["y"], "cite": "Karimi, p. 40", "notes": "n"}]}
    (d / "ms.json").write_text(json.dumps(sp, ensure_ascii=False), encoding="utf-8")
    out = sh(S / "check.py", "source", d / "ms.json", ok=(1,))
    assert "a.txt, b.txt" in out and "slide 3: cites page 40, which is outside the extracted pages of a.txt" in out, out
    assert "slide 1: quotation not found" not in out and "slide 2: cites" not in out, out


@test("extract_source: --dump-images saves scanned pages to read")
def _():
    f = fitz()
    from PIL import Image
    Image.new("RGB", (620, 877), "white").save(W / "scan.png")
    doc = f.open(); p = doc.new_page(); p.insert_image(p.rect, filename=str(W / "scan.png"))
    p2 = doc.new_page(); p2.insert_text((72, 72), "A text layer with enough characters to count as a text page. " * 3)
    doc.save(W / "scan.pdf")
    out = sh(S / "extract_source.py", "scan.pdf", "--pages", "1-2", "--ocr-lang", "zzz", "--dump-images", "scans",
             "--out", "scan.txt")
    assert (W / "scans" / "page-001.png").exists() and ("To add it" in out or "not installed" in out), out
    assert "[scanned page without text" in (W / "scan.txt").read_text(encoding="utf-8")
    sp = {"lang": "en", "slides": [{"layout": "points", "title": "t", "items": ["x"], "cite": "p. 2", "notes": "n"}]}
    (W / "scan.json").write_text(json.dumps(sp), encoding="utf-8")
    assert "not transcribed yet" in sh(S / "check.py", "source", "scan.json", "--source", "scan.txt")


@test("run_stage: document and slides stages end to end", has_browser)
def _():
    out = sh(S / "run_stage.py", "doc", "doc-fa.json", "--out", "stage-doc", "--skip-source", "--no-fix",
             "--pages-dir", "stage-pages")
    assert "document stage: 7 step(s) passed" in out and (W / "stage-doc.docx").exists(), out
    out = sh(S / "run_stage.py", "slides", "slides-fa.json", "--platform", "pptx", "--out", "stage-slides",
             "--skip-source", "--no-fix", "--deck-dir", "stage-deck", "--pages-dir", "stage-sp")
    assert "slides stage: 8 step(s) passed" in out and (W / "stage-slides.pptx").exists(), out
    bad = json.loads((W / "slides-fa.json").read_text(encoding="utf-8"))
    bad["slides"][3]["items"] = ["متن بسیار طولانی " * 200]
    (W / "stage-bad.json").write_text(json.dumps(bad, ensure_ascii=False), encoding="utf-8")
    out = sh(S / "run_stage.py", "slides", "stage-bad.json", "--platform", "pptx", "--skip-source", "--no-fix",
             "--deck-dir", "stage-bad", "--out", "stage-bad", ok=(1,))
    assert "stopped at" in out and "export_slides" not in out, out


@test("closing panel: dark transparent logo on a light style gets a plate", has_browser)
def _():
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (240, 240), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse((20, 20, 220, 220), fill=(20, 30, 60, 255))
    im.save(W / "logo-ink.png")
    sh(S / "styles.py", "theme", "--style", "47", "--out-json", "theme-47.json")
    sp = {"lang": "en", "theme": "theme-47.json", "logo": "logo-ink.png", "notes": False, "slides": [
        {"layout": "keys", "title": "Key points", "items": ["One", "Two"], "closing": "Thanks", "thanks": "Questions?"}]}
    (W / "keys47.json").write_text(json.dumps(sp), encoding="utf-8")
    sh(S / "build_html.py", "keys47.json", "deck-keys47")
    html = (W / "deck-keys47" / "index.html").read_text(encoding="utf-8")
    thanks = html.split('class="thanks"')[1].split("</div>")[0]
    assert 'class="logo-badge"' in thanks, thanks
    sh(S / "build_pptx.py", "keys47.json", "keys47.pptx")
    from pptx import Presentation
    sl = Presentation(W / "keys47.pptx").slides[0]
    white = [sh_ for sh_ in sl.shapes if sh_.shape_type == 1 and sh_.fill.type == 1
             and str(sh_.fill.fore_color.rgb) == "FFFFFF"]
    assert white, "no light plate behind the logo on the closing panel"
    import styles as ST
    assert not ST.logo_needs_plate(W / "logo-ink.png", {"dark": False}), "plate on light paper"


@test("check.py source: inline page citations and citation years are not facts; out of range still caught")
def _():
    d = W / "inline-cite"; d.mkdir(exist_ok=True)
    pages = "".join(f"=== page {i} ===\nPage {i} text about marketing and data use in firms.\n" for i in range(1, 14))
    (d / "extract.txt").write_text(pages, encoding="utf-8")
    sp = {"lang": "fa", "blocks": [
        {"type": "p", "text": "Firms use data well (Smith, 2023, pp. 11–12)."},
        {"type": "p", "text": "شرکت‌ها از داده استفاده می‌کنند (اسمیت، ۲۰۲۳، صص ۱۱–۱۲)."},
        {"type": "p", "text": "Lists too (pp. 5, 12 and 13)."}]}
    (d / "doc.json").write_text(json.dumps(sp, ensure_ascii=False), encoding="utf-8")
    sp["blocks"].append({"type": "p", "text": "As Lee et al. (2021) and (Kim, 2019a; Park, 2020) show."})
    (d / "doc.json").write_text(json.dumps(sp, ensure_ascii=False), encoding="utf-8")
    out = sh(S / "check.py", "source", d / "doc.json", "--source", d / "extract.txt", ok=(0, 1))
    assert "is not in the source" not in out, out
    sp["blocks"].append({"type": "p", "text": "Sales doubled between 2019, 2020 and 2021."})
    (d / "doc3.json").write_text(json.dumps(sp, ensure_ascii=False), encoding="utf-8")
    out = sh(S / "check.py", "source", d / "doc3.json", "--source", d / "extract.txt", ok=(0, 1))
    assert "number 2020 is not in the source" in out, out      # years that are facts are still checked
    sp["blocks"].append({"type": "p", "text": "Far away (pp. 99–100)."})
    (d / "doc2.json").write_text(json.dumps(sp, ensure_ascii=False), encoding="utf-8")
    out = sh(S / "check.py", "source", d / "doc2.json", "--source", d / "extract.txt", ok=(1,))
    assert "cites page 99, 100" in out and "outside the extracted pages" in out, out


@test("bilingual doc: English paragraph is LTR, ^N is a superscript (HTML + Word)")
def _():
    sp = {"lang": "fa", "title": "آزمون", "blocks": [
        {"type": "p", "text": "Marketing is the **confluence**^1 of data and design (p. 12)."},
        {"type": "p", "text": "بازاریابی **هم‌گرایی**^۱ داده و طراحی است."},
        {"type": "bullets", "items": ["An English item^2", "یک مورد فارسی"]}]}
    (W / "bi.json").write_text(json.dumps(sp, ensure_ascii=False), encoding="utf-8")
    sh(S / "build_doc_html.py", "bi.json", "bi-html")
    h = (W / "bi-html" / "index.html").read_text(encoding="utf-8")
    assert '<p dir="ltr"' in h and "<b>confluence</b><sup>1</sup>" in h and "^1" not in h, h[-1500:]
    assert "<li dir=ltr>" in h and "(p. 12)" in h, "English digits or list direction changed"
    sh(S / "build_docx.py", "bi.json", "bi.docx")
    x = zipfile.ZipFile(W / "bi.docx").read("word/document.xml").decode("utf-8")
    eng = x.split("confluence")[0].rsplit("<w:p>", 1)[-1] if "<w:p>" in x else x.split("confluence")[0].rsplit("<w:p ", 1)[-1]
    assert '<w:bidi w:val="0"/>' in eng and "<w:bidi/>" not in eng, eng[:600]
    assert 'w:vertAlign w:val="superscript"' in x and "^1" not in x and "^۱" not in x, "superscript missing in Word"
    out = sh(S / "check.py", "spec", "bi.json", "--fix", ok=(0, 1))
    assert "^1" in (W / "bi.json").read_text(encoding="utf-8") and "**^" not in out


@test("pagination: chapters on new pages, keep_with_next groups text with its figure (HTML + Word)")
def _():
    from PIL import Image
    Image.new("RGB", (400, 200), "#88a").save(W / "kp.png")
    sp = {"lang": "fa", "chapters_on_new_page": True, "blocks": [
        {"type": "h1", "text": "یک"}, {"type": "p", "text": "متن اول."},
        {"type": "h1", "text": "دو"}, {"type": "p", "text": "معرفی تصویر.", "keep_with_next": True},
        {"type": "bullets", "items": ["مورد"], "keep_with_next": True},
        {"type": "image", "path": "kp.png", "caption": "شکل ۱. آزمون"}, {"type": "p", "text": "پس از تصویر."}]}
    (W / "kp.json").write_text(json.dumps(sp, ensure_ascii=False), encoding="utf-8")
    sh(S / "build_doc_html.py", "kp.json", "kp-html")
    h = (W / "kp-html" / "index.html").read_text(encoding="utf-8")
    assert h.count("new-page") == 1 and h.index("new-page") < h.index(">دو<"), "only the second h1 starts a new page"
    grp = h.split("معرفی تصویر")[0].rsplit('<div class="keep">', 1)
    assert len(grp) == 2, "lead-in paragraph not wrapped in a keep group"
    tail = h.split("معرفی تصویر", 1)[1].split("پس از تصویر")[0]
    assert "<li>" in tail and 'figure class="img"' in tail, "list and figure not in the same group"
    sh(S / "build_docx.py", "kp.json", "kp.docx")
    x = zipfile.ZipFile(W / "kp.docx").read("word/document.xml").decode("utf-8")
    assert x.count("<w:pageBreakBefore/>") == 1, "Word: exactly the second h1 starts a new page"
    lead = x.split("معرفی تصویر")[0].rsplit("<w:p>", 1)[-1] if "<w:p>" in x.split("معرفی تصویر")[0] else x.split("معرفی تصویر")[0].rsplit("<w:p ", 1)[-1]
    assert "<w:keepNext/>" in lead, "Word: lead-in paragraph lacks keep-with-next"
    after = x.split("پس از تصویر")[0].rsplit("<w:p", 1)[-1]
    assert "<w:keepNext/>" not in after, "Word: the paragraph after the group must not be kept"


@test("check.py: \"notes\": false silences missing-notes warnings (spec + pptx)")
def _():
    d = W / "nonotes"; d.mkdir(exist_ok=True)
    sp = {"lang": "en", "slides": [{"layout": "points", "title": "A", "items": ["x"], "cite": "p. 1"},
                                   {"layout": "points", "title": "B", "items": ["y"], "cite": "p. 2"}]}
    (d / "slides.json").write_text(json.dumps(sp), encoding="utf-8")
    assert "no speaker notes" in sh(S / "check.py", "spec", d / "slides.json", ok=(0, 1))
    (d / "presentation.json").write_text(json.dumps({"card": {"extras": {"speaker_notes": False}}}), encoding="utf-8")
    assert "no speaker notes" not in sh(S / "check.py", "spec", d / "slides.json", ok=(0, 1))
    sh(S / "build_pptx.py", d / "slides.json", d / "nn.pptx")
    assert "no speaker notes" not in sh(S / "check.py", "pptx", d / "nn.pptx", ok=(0, 1))
    (d / "presentation.json").unlink()
    sp["notes"] = False
    (d / "slides.json").write_text(json.dumps(sp), encoding="utf-8")
    assert "no speaker notes" not in sh(S / "check.py", "spec", d / "slides.json", ok=(0, 1))


@test("every script answers --help with exit 0")
def _():
    bad = []
    for f in sorted(S.glob("*.py")):
        r = subprocess.run([sys.executable, str(f), "--help"], capture_output=True, text=True, cwd=W, timeout=60)
        if r.returncode != 0:
            bad.append(f"{f.name}={r.returncode}")
    assert not bad, ", ".join(bad)


@test("state.py file: extract/source roles fill the source block")
def _():
    d = W / "proj-file"; d.mkdir(exist_ok=True)
    sh(S / "state.py", "init", "--dir", d)
    sh(S / "state.py", "file", "extract", "source/extract.txt", "--dir", d)
    sh(S / "state.py", "file", "source", "source/book.pdf", "--dir", d)
    st = json.loads((d / "presentation.json").read_text(encoding="utf-8"))
    assert st["source"]["extract"] == "source/extract.txt" and st["source"]["path"] == "source/book.pdf", st["source"]


@test("install.sh --zip ships only runtime files")
def _():
    line = next(l for l in (ROOT / "install.sh").read_text().splitlines() if '-x "' in l)
    names = []
    for f in ROOT.rglob("*"):
        rel = "academic-presentation/" + f.relative_to(ROOT).as_posix()
        if f.is_file() and not any(fnmatch.fnmatch(rel, pat) for pat in re.findall(r'"([^"]+)"', line)):
            names.append(rel)
    assert any(n.endswith("/SKILL.md") for n in names) and any("/scripts/" in n for n in names), names[:5]
    bad = [n for n in names if "/.git/" in n or "/.github/" in n or "/evals/" in n or n.endswith("/README.md") or "/brand/" in n]
    assert not bad, bad[:5]


@test("run_scenarios: judged grade (stub judge CLI, criteria from scenarios.md)")
def _():
    import importlib.util
    spec = importlib.util.spec_from_file_location("run_scenarios", ROOT / "evals" / "run_scenarios.py")
    R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)
    sc = R.scenarios()
    assert sorted(sc) == list(range(1, 12)) and all(c for _, _, c in sc.values()), {n: len(c) for n, (_, _, c) in sc.items()}
    crit = sc[11][2]
    p = R.judge_prompt(sc[11][1], crit, "REPORT")
    assert all(c in p for c in crit) and "REPORT" in p and "{" in p
    # a stub `claude` that answers in the CLI's --output-format json wrapper: first criterion fails
    stub = W / "stubbin"; stub.mkdir(exist_ok=True)
    verdicts = {"criteria": [{"n": i, "verdict": "fail" if i == 1 else "pass", "evidence": f"e{i}"}
                             for i in range(1, len(crit) + 1)]}
    (stub / "claude").write_text("#!/bin/sh\ncat <<'J'\n" + json.dumps({"type": "result", "result": "",
                                 "structured_output": verdicts}) + "\nJ\n")
    (stub / "claude").chmod(0o755)
    rep = W / "rep11.md"
    rep.write_text("پیام: " + "استاد راهنما دکتر الف، داور دکتر ج، اسلایدهای backup پس از جمع‌بندی. " * 5, encoding="utf-8")
    env = dict(os.environ, PATH=f"{stub}{os.pathsep}{os.environ['PATH']}")
    r = subprocess.run([sys.executable, str(ROOT / "evals" / "run_scenarios.py"), "--grade", str(rep), "--scenario", "11"],
                       capture_output=True, text=True, env=env, cwd=W)
    assert r.returncode == 1 and "✗ [judge]" in r.stdout and r.stdout.count("✓ [judge]") == len(crit) - 1, r.stdout + r.stderr
    verdicts["criteria"][0]["verdict"] = "pass"
    (stub / "claude").write_text("#!/bin/sh\ncat <<'J'\n" + json.dumps(verdicts) + "\nJ\n")
    r = subprocess.run([sys.executable, str(ROOT / "evals" / "run_scenarios.py"), "--grade", str(rep), "--scenario", "11"],
                       capture_output=True, text=True, env=env, cwd=W)
    assert r.returncode == 0, r.stdout + r.stderr
    r = subprocess.run([sys.executable, str(ROOT / "evals" / "run_scenarios.py"), "--grade", str(rep), "--scenario", "11",
                        "--no-judge"], capture_output=True, text=True, env=env, cwd=W)
    assert r.returncode == 0 and "[judge]" not in r.stdout, r.stdout
    # --repeat: a stub agent + judge; criterion 1 passes in 2 of 3 runs → meets the default 2/3 rate
    (stub / "claude").write_text("""#!/usr/bin/env python3
import sys, json, pathlib
if "--json-schema" in sys.argv:
    c = pathlib.Path(sys.argv[0]).with_name("count"); k = int(c.read_text()) + 1 if c.exists() else 1; c.write_text(str(k))
    v = [{"n": i, "verdict": "fail" if (i == 1 and k == 1) else "pass", "evidence": "e"} for i in range(1, 4)]
    print(json.dumps({"structured_output": {"criteria": v}}))
else:
    print("پیام: " + "استاد راهنما دکتر الف، داور دکتر ج، اسلایدهای backup پس از جمع‌بندی. " * 5)
""")
    r = subprocess.run([sys.executable, str(ROOT / "evals" / "run_scenarios.py"), "--only", "11", "--repeat", "3",
                        "--jobs", "1", "--out", str(W / "rep-reports")], capture_output=True, text=True, env=env, cwd=W)
    assert r.returncode == 0 and "×3" in r.stdout and "1 of 1 scenario(s) passed" in r.stdout, r.stdout + r.stderr


@test("skill text: every § and references/ pointer resolves; SKILL.md body under 12,000 chars")
def _():
    import re as _re
    skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    body = skill.split("---", 2)[2]
    assert len(body) < 12000, f"SKILL.md body is {len(body)} chars"
    heads = set(_re.findall(r"^### (\d+)\.", skill, _re.M))
    bad = []
    for f in [ROOT / "SKILL.md", *(ROOT / "references").glob("*.md"), *(ROOT / "scripts").glob("*.py")]:
        t = f.read_text(encoding="utf-8")
        for n in _re.findall(r"SKILL\.md §(\d+)", t):
            if n not in heads:
                bad.append(f"{f.name}: SKILL.md §{n}")
        for ref, sec in _re.findall(r"references/([a-z-]+\.(?:md|json))(?: §([A-Z][A-Za-z]+))?", t):
            target = ROOT / "references" / ref
            if not target.exists():
                bad.append(f"{f.name}: references/{ref}")
            elif sec and not _re.search(rf"^#+ {sec}\b", target.read_text(encoding="utf-8"), _re.M):
                bad.append(f"{f.name}: references/{ref} §{sec}")
    assert not bad, bad
    cmds = (ROOT / "references" / "commands.md").read_text(encoding="utf-8")
    helpers = {"markup.py", "textfit.py", "fonts.py", "diagrams.py", "styles.py"}      # libraries, or listed by use
    unlisted = [f.name for f in (ROOT / "scripts").glob("*.py") if f.name not in cmds and f.name not in helpers]
    assert not unlisted, f"scripts missing from references/commands.md: {unlisted}"


@test("slides match documents: ^N superscripts and English items in an RTL deck (HTML + PowerPoint)", has_browser)
def _():
    import re as _re
    sp = {"lang": "fa", "notes": False, "slides": [
        {"layout": "points", "title": "واژگان", "cite": "ص ۲",
         "items": ["Marketing is the **confluence**^1 of data.", "بازاریابی **هم‌گرایی**^۱ داده است."]}]}
    (W / "sup-slides.json").write_text(json.dumps(sp, ensure_ascii=False), encoding="utf-8")
    sh(S / "build_html.py", "sup-slides.json", "deck-sup")
    h = (W / "deck-sup" / "index.html").read_text(encoding="utf-8")
    assert not _re.search(r"\^[0-9۰-۹]", h) and h.count("<sup>") == 2, "superscripts in the HTML deck"
    assert '<bdi dir="ltr">Marketing is the <b>confluence</b><sup>1</sup> of data.</bdi>' in h, "English item not LTR"
    out = sh(S / "check.py", "deck", W / "deck-sup" / "index.html")
    assert "0 error(s)" in out or "no issues" in out, out
    sh(S / "build_pptx.py", "sup-slides.json", "sup.pptx")
    from pptx import Presentation
    runs = [r for sl in Presentation(W / "sup.pptx").slides for shp in sl.shapes if shp.has_text_frame
            for p in shp.text_frame.paragraphs for r in p.runs]
    assert not any(_re.search(r"\^[0-9۰-۹]", r.text) for r in runs), "literal ^ in PowerPoint"
    assert sum(r._r.get_or_add_rPr().get("baseline") == "30000" for r in runs) == 2, "superscript runs in PowerPoint"


@test("check.py: citation pages and years vs facts (table of cases)")
def _():
    import check as C
    import re as _re
    cases = [  # text → numbers still checked as facts ; cited pages
        ("رشد ۱٬۲۰۰ واحدی", ["۱٬۲۰۰"], []), ("1,200 firms", ["1,200"], []), ("12.5%", ["12.5%"], []),
        ("(Smith 2023)", [], []), ("(Smith, 2023: 45)", [], [(45, 45)]), ("(Smith 2023: 45–47)", [], [(45, 47)]),
        ("(Smith & Lee 2020a)", [], []), ("Lee et al. (2021)", [], []), ("(Lee et al., 2021)", [], []),
        ("(اسمیت، ۱۴۰۲، ص. ۴۵)", [], [(45, 45)]), ("صفحهٔ ۱۲", [], [(12, 12)]), ("صفحه‌ی ۱۲", [], [(12, 12)]),
        ("صفحات ۱۱ تا ۱۳", [], [(11, 13)]), ("pages 11 to 12", [], [(11, 12)]), ("pp. 5, 12 and 13", [], [(5, 5), (12, 12), (13, 13)]),
        ("grew in 2019, 2020 and 2021", ["2019", "2020", "2021"], []), ("(sales in 2023)", ["2023"], []),
        ("(In 2023, sales rose)", ["2023"], []), ("revenue was 2023 units (Smith)", ["2023"], []), ("45 percent", ["45"], []),
    ]
    bad = []
    for t, facts, pages in cases:
        got = [n.strip() for n in C.NUM_RE.findall(C.strip_citations(t))
               if len(_re.sub(r"\D", "", C.ascii_digits(n))) >= 2 or "%" in n]
        if sorted(got) != sorted(facts) or C.citation_pages(t) != pages:
            bad.append(f"{t!r}: facts {got}, pages {C.citation_pages(t)}")
    assert not bad, bad
    d = W / "thousands"; d.mkdir(exist_ok=True)
    (d / "extract.txt").write_text("=== page 1 ===\nفروش به ۱٬۲۰۰ واحد رسید.\n", encoding="utf-8")
    for txt, warn in (("فروش ۱٬۲۰۰ واحد بود (ص ۱).", False), ("فروش ۲۰۰ واحد بود (ص ۱).", True)):
        (d / "d.json").write_text(json.dumps({"lang": "fa", "blocks": [{"type": "p", "text": txt}]}, ensure_ascii=False), encoding="utf-8")
        out = sh(S / "check.py", "source", d / "d.json", "--source", d / "extract.txt", ok=(0, 1))
        assert ("is not in the source" in out) == warn, f"{txt}: {out}"


def realrun(name, files):
    """a real-run sample in its own folder (evals/fixtures/realrun-*: synthetic text, the structure of a real project)"""
    d = W / f"rr-{name}"; d.mkdir(exist_ok=True)
    for f in files:
        shutil.copy2(FIX / f, d / f.replace(f"realrun-{name}-", "") if f.endswith("presentation.json") else d / f)
    return d


def stage_clean(out):
    """run_stage output: every step passed, no warning anywhere"""
    assert "passed in" in out and "stopped at" not in out, out[-1500:]
    assert "warning(s)" not in out, "\n".join(l for l in out.splitlines() if "warning" in l or l.startswith("    !"))


@test("real-run sample: bilingual ESP document (fa + English, ^N, inline citations) builds clean", has_browser)
def _():
    import re as _re
    d = realrun("esp", ["realrun-esp-doc.json", "realrun-esp-extract.txt"])
    sh(S / "styles.py", "theme", "--style", "14", "--out-json", d / "theme.json")
    r = subprocess.run([sys.executable, str(S / "run_stage.py"), "doc", "realrun-esp-doc.json", "--out", "esp",
                        "--source", "realrun-esp-extract.txt"], capture_output=True, text=True, cwd=d)
    stage_clean(r.stdout + r.stderr)
    h = (d / "doc" / "index.html").read_text(encoding="utf-8")
    assert h.count('<p dir="ltr"') == 4 and h.count("<sup>") >= 6 and not _re.search(r"\^[0-9۰-۹]", h), "HTML bilingual/sup"
    x = zipfile.ZipFile(d / "esp.docx").read("word/document.xml").decode("utf-8")
    assert x.count('<w:bidi w:val="0"/>') >= 5 and x.count('w:val="superscript"') >= 6 and not _re.search(r"\^[0-9۰-۹]", x)


@test("real-run sample: light style, dark transparent logo, notes declined: deck + pptx clean", has_browser)
def _():
    from PIL import Image, ImageDraw
    d = realrun("closing", ["realrun-closing-slides.json", "realrun-closing-extract.txt", "realrun-closing-presentation.json"])
    im = Image.new("RGBA", (240, 240), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse((20, 20, 220, 220), fill=(20, 30, 60, 255))
    im.save(d / "logo-ink.png")
    sh(S / "styles.py", "theme", "--style", "47", "--out-json", d / "theme-47.json")
    spec = json.loads((d / "realrun-closing-slides.json").read_text(encoding="utf-8"))
    spec.pop("notes")                         # notes declined through presentation.json alone, as in the real run
    (d / "realrun-closing-slides.json").write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    r = subprocess.run([sys.executable, str(S / "run_stage.py"), "slides", "realrun-closing-slides.json", "--platform",
                        "pptx", "--out", "closing", "--source", "realrun-closing-extract.txt"],
                       capture_output=True, text=True, cwd=d)
    stage_clean(r.stdout + r.stderr)
    h = (d / "slides" / "index.html").read_text(encoding="utf-8")
    assert "logo-badge" in h.split('class="thanks"')[1].split("</div>")[0], "closing logo without its plate"


@test("state.py: derived card fields (direction, slides, logo) and card-json for the previews")
def _():
    d = W / "proj-card"; d.mkdir(exist_ok=True)
    sh(S / "state.py", "init", "--dir", d)
    for k, v in (("card.language", "fa"), ("card.duration_min", "15"), ("card.title", "نقش **داده**"),
                 ("card.presenters", "سارا"), ("card.professor", "دکتر الف"), ("card.institute", "none"),
                 ("card.extras", '{"cover_line": "به نام خدا", "speaker_notes": false}')):
        sh(S / "state.py", "set", k, v, "--dir", d)
    card = json.loads((d / "presentation.json").read_text(encoding="utf-8"))["card"]
    assert card["direction"] == "rtl" and card["slide_count"] == "about 10" and card["logo"] == "none", card
    need = sh(S / "state.py", "show", "--dir", d).split("card fields still needed:")[-1].split("\n")[0]
    assert not any(f in need for f in ("direction", "slide_count", "logo", "institute")), need
    sh(S / "state.py", "card-json", "--dir", d)
    cj = json.loads((d / "card.json").read_text(encoding="utf-8"))
    assert cj["lang"] == "fa" and cj["top_line"] == "به نام خدا" and ["استاد درس", "دکتر الف"] in cj["facts"], cj
    assert "institute" not in cj and "logo" not in cj, cj


# ---------------------------------------------------------------- report
width = max(len(r[0]) for r in results) if results else 10
fails = 0
for name, status, secs, note in results:
    mark = {"pass": "✓", "skip": "–", "FAIL": "✗"}[status]
    fails += status == "FAIL"
    print(f"{mark} {name:<{width}}  {secs:5.1f}s  {note}")
print(f"\n{sum(r[1] == 'pass' for r in results)} passed, {fails} failed, {sum(r[1] == 'skip' for r in results)} skipped")
if "--keep" in sys.argv or fails:
    print(f"work folder: {W}")
else:
    shutil.rmtree(W, ignore_errors=True)
sys.exit(1 if fails else 0)
