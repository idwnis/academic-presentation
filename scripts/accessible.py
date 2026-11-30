#!/usr/bin/env python3
"""Make a finished PDF easier to navigate and read aloud: outline (bookmarks), language, title,
author, reading direction; and report whether it is tagged.

  python3 accessible.py slides.pdf --spec slides.json          # one bookmark per slide (its title)
  python3 accessible.py document.pdf --spec doc.json           # bookmarks for h1/h2, matched to their pages
  python3 accessible.py file.pdf --report                      # only report what is present

What it sets: /Outlines, /Lang (fa-IR, en-US …), Title/Author/Subject, /ViewerPreferences
DisplayDocTitle and, for RTL languages, Direction R2L (spreads and page order read right to left).

What it cannot add after export: the tag structure (reading order, alt text for screen readers).
  HTML deck  → export_slides.py already prints a tagged PDF (Chrome --export-tagged-pdf), and the
               deck's <img alt> become alt text.
  Word       → images carry alt text (build_docx.py sets it); export a tagged PDF with LibreOffice
               (to_pdf.py asks for it) or Word: File → Save as → PDF → "Best for electronic
               distribution and accessibility".
  PowerPoint → pictures carry alt text (build_pptx.py); export from PowerPoint the same way.
"""
import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

try:
    import pymupdf as fitz  # PyMuPDF ≥ 1.24
except ImportError:
    import fitz

RTL = {"fa", "ar", "he", "ur", "ps", "ckb", "ug", "yi", "dv", "sd"}
LANG_TAG = {"fa": "fa-IR", "ar": "ar", "he": "he-IL", "ur": "ur-PK", "en": "en-US"}
ZW = "‌"


def plain(s):
    return re.sub(r"\*\*?", "", str(s or "")).strip()


def words(s):
    """comparable word set: RTL PDFs often extract words in visual order, so compare as sets"""
    # Word/PowerPoint PDFs store Arabic script as presentation forms (ﭘﯿﺪاﯾﺶ); decompose them and drop
    # marks (hamza above, harakat) so «مطالعهٔ» from the spec meets «ﻣﻄﺎﻟﻌﮥ» from the page
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = s.replace("\u06d5", "ه").replace(ZW, "").replace("ـ", "")
    s = re.sub(r"[يى]", "ی", s).replace("ك", "ک")
    s = re.sub(r"[^\w؀-ۿ]+", " ", s)
    return {w for w in s.split() if len(w) > 1}


BACKUP = {"fa": "پیوست", "ur": "ضمیمہ", "ps": "ضمیمه", "ar": "ملحق", "he": "נספח"}


def outline_slides(spec, n_pages):
    """one bookmark per slide; backup slides ("backup": true) gather under one Backup / پیوست bookmark"""
    toc, in_backup = [], False
    label = BACKUP.get(str(spec.get("lang", "en")).split("-")[0], "Backup")
    for i, s in enumerate(spec["slides"][:n_pages], 1):
        title = plain(s.get("title") or s.get("nav") or s.get("kicker") or s.get("text", "")[:60]) or f"{i}"
        if s.get("backup"):
            if not in_backup:
                toc.append([1, label, i])
                in_backup = True
            toc.append([2, title, i])
            continue
        level = 1 if s["layout"] in ("cover", "divider") else 2
        if not toc and level == 2:
            level = 1
        toc.append([level, title, i])
    return toc



def outline_doc(spec, doc):
    pages = [words(p.get_text()) for p in doc]
    toc, start = [], 0
    if spec.get("toc"):          # the contents page lists every heading: start matching after it
        tw = words(spec["toc"].get("title", "Contents"))
        for k, pw in enumerate(pages):
            if tw and tw <= pw:
                start = k + 1
                break
    for b in spec.get("blocks", []):
        if b.get("type") not in ("h1", "h2"):
            continue
        want = words(plain(b["text"]))
        if not want:
            continue
        for k in range(start, len(pages)):
            if len(want & pages[k]) >= max(1, int(len(want) * 0.8)):
                toc.append([1 if b["type"] == "h1" else 2, plain(b["text"]), k + 1])
                start = k
                break
    if toc and toc[0][0] == 2:
        toc[0][0] = 1
    return toc


def report(doc):
    cat = doc.pdf_catalog()
    tagged = "true" in (doc.xref_get_key(cat, "MarkInfo")[1] or "")
    lang = doc.xref_get_key(cat, "Lang")[1]
    out = {"pages": len(doc), "tagged": tagged, "lang": None if lang == "null" else lang.strip("()"),
           "outline_entries": len(doc.get_toc()), "title": doc.metadata.get("title") or None,
           "author": doc.metadata.get("author") or None}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("--spec")
    ap.add_argument("--title"); ap.add_argument("--author"); ap.add_argument("--lang")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args()
    doc = fitz.open(a.pdf)
    if a.report:
        print(json.dumps(report(doc), ensure_ascii=False, indent=1)); return
    spec = json.loads(Path(a.spec).read_text(encoding="utf-8")) if a.spec else {}
    lang = a.lang or spec.get("lang", "en")
    prim = lang.split("-")[0]
    if "slides" in spec:
        toc = outline_slides(spec, len(doc))
        cover = next((s for s in spec["slides"] if s["layout"] == "cover"), {})
    elif "blocks" in spec:
        toc = outline_doc(spec, doc)
        cover = spec.get("cover", {})
    else:
        toc, cover = doc.get_toc(), {}
    title = a.title or plain(cover.get("title")) or doc.metadata.get("title") or Path(a.pdf).stem
    facts = cover.get("facts", [])
    author = a.author or (plain(facts[0][1]) if facts else doc.metadata.get("author", ""))
    if toc:
        doc.set_toc(toc)
    meta = dict(doc.metadata)
    meta.update({"title": title, "author": author, "subject": plain(cover.get("subtitle", "")) or meta.get("subject", "")})
    doc.set_metadata(meta)
    cat = doc.pdf_catalog()
    doc.xref_set_key(cat, "Lang", fitz.get_pdf_str(LANG_TAG.get(prim, lang)))
    prefs = "<</DisplayDocTitle true" + ("/Direction/R2L" if prim in RTL else "") + ">>"
    doc.xref_set_key(cat, "ViewerPreferences", prefs)
    if toc:
        doc.xref_set_key(cat, "PageMode", "/UseOutlines")
    out = a.out or a.pdf
    if out == a.pdf:
        doc.saveIncr() if doc.can_save_incrementally() else doc.save(out + ".tmp", garbage=1)
        if not doc.can_save_incrementally():
            Path(out + ".tmp").replace(out)
    else:
        doc.save(out, garbage=1)
    r = report(fitz.open(out))
    print(json.dumps(r, ensure_ascii=False))
    if not r["tagged"]:
        print("! not tagged: screen readers get no reading order or alt text. See this script's header for a tagged export.",
              file=sys.stderr)


if __name__ == "__main__":
    main()
