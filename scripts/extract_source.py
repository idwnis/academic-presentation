#!/usr/bin/env python3
"""Extract the agreed range of a source into clean UTF-8 text, page by page.

Usage:
  python3 extract_source.py SOURCE --pages 11-21 [--printed] [--out out.txt] [--ocr-lang fas]

SOURCE: .pdf, .docx, .pptx, .txt or .md
--pages     range like "11-21" or "3,5,9-12". Omit for everything.
--printed   the range uses the numbers printed on the book pages, not PDF page indexes.
            The script finds the offset by matching printed page numbers in the text.
--ocr-lang  tesseract language for scanned pages (fas, ara, eng, fas+eng …).

Prints a short report to stderr: pages read, characters per page, which pages look
scanned, and whether OCR ran. The text goes to --out (default: stdout) with
"=== page N ===" markers (printed numbers when --printed found the offset) so citations
point at the page numbers the reader sees.
"""
import argparse
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

PERSIAN_DIGITS = "۰۱۲۳۴۵۶۷۸۹"
ARABIC_DIGITS = "٠١٢٣٤٥٦٧٨٩"


def parse_range(spec, maximum):
    if not spec:
        return list(range(1, maximum + 1))
    pages = []
    for part in spec.split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-", 1)
            pages.extend(range(int(a), int(b) + 1))
        elif part:
            pages.append(int(part))
    bad = [p for p in pages if not 1 <= p <= maximum]
    if bad and len(bad) == len(pages):
        raise SystemExit(f"pages {spec} are outside this file, which has {maximum} PDF pages. With --printed, the "
                         "numbers are the book's own; check the offset this script reports, or use PDF page numbers")
    if bad:
        print(f"! skipped pages outside the file (1–{maximum}): {', '.join(map(str, bad[:10]))}", file=sys.stderr)
    return [p for p in pages if 1 <= p <= maximum]


def normalize(text):
    """Fix the usual damage in extracted Arabic-script text.

    - Arabic presentation forms (U+FB50–U+FDFF, U+FE70–U+FEFF) come out of some PDFs
      instead of ordinary letters; NFKC maps them back.
    - Arabic yeh/kaf become Persian ی/ک when the text is Persian (most letters are Persian).
    """
    def fix_forms(m):
        return unicodedata.normalize("NFKC", m.group(0))
    text = re.sub(r"[ﭐ-﷿ﹰ-﻿]+", fix_forms, text)
    if re.search(r"[پچژگ]", text):  # Persian-only letters present → Persian text
        text = text.replace("ي", "ی").replace("ك", "ک").replace("ى", "ی")
    # broken ezafe from some PDF fonts: "عرص ٔه" / "وسیل ٔه" → "عرصهٔ" / "وسیلهٔ"
    text = re.sub(r"(?<=[\u0600-\u06FF]) ?\u0654\s?ه", "هٔ", text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    return text


def to_int(s):
    table = {ord(c): str(i) for i, c in enumerate(PERSIAN_DIGITS)}
    table.update({ord(c): str(i) for i, c in enumerate(ARABIC_DIGITS)})
    return int(s.translate(table))


def find_offset(texts):
    """Guess printed-page offset (printed = PDF index + offset).

    Looks at numbers in the first and last 3 lines of every page, including numbers inside
    footer text («صفحهٔ ۲۷»), and also their digit-reversed form, because RTL PDFs often store
    footers in visual order. The offset most pages agree on wins."""
    votes = {}
    num = re.compile(r"[0-9۰-۹٠-٩]{1,4}")
    for idx, t in enumerate(texts, start=1):
        lines = [l for l in t.splitlines() if l.strip()]
        seen = set()
        for l in lines[:3] + lines[-3:]:
            if len(l) > 40:          # body text, not a header/footer
                continue
            for m in num.findall(l):
                for cand in {m, m[::-1]}:
                    off = to_int(cand) - idx
                    if -50 <= off <= 50:
                        seen.add(off)
        for off in seen:
            votes[off] = votes.get(off, 0) + 1
    if not votes:
        return None
    off, n = max(votes.items(), key=lambda kv: kv[1])
    return off if n >= max(3, len(texts) // 4) else None


def ocr_page(pdf, index, lang):
    if not shutil.which("tesseract"):
        return None
    try:
        import pymupdf as fitz  # PyMuPDF ≥ 1.24
    except ImportError:
        import fitz
    with tempfile.TemporaryDirectory() as td:
        doc = fitz.open(pdf)
        pix = doc[index - 1].get_pixmap(dpi=300)
        png = Path(td) / "p.png"
        pix.save(png)
        r = subprocess.run(["tesseract", str(png), "-", "-l", lang, "--psm", "6"],
                           capture_output=True, text=True)
        return r.stdout if r.returncode == 0 else None


def from_pdf(path, args):
    try:
        import pymupdf as fitz  # PyMuPDF ≥ 1.24
    except ImportError:
        import fitz
    doc = fitz.open(path)
    all_texts = [p.get_text("text") for p in doc]
    wanted = args.pages
    if args.printed and wanted:
        off = find_offset(all_texts)
        if off is None:
            print("! could not detect printed page numbers; using PDF indexes. "
                  "Ask the user which PDF page shows printed page 1 of the range.", file=sys.stderr)
        else:
            print(f"printed page = PDF page + {off}", file=sys.stderr)
            args.offset = off
            shifted = []
            for part in wanted.split(","):
                if "-" in part:
                    a, b = part.split("-", 1)
                    shifted.append(f"{int(a) - off}-{int(b) - off}")
                else:
                    shifted.append(str(int(part) - off))
            wanted = ",".join(shifted)
    pages = parse_range(wanted, len(doc))
    out, scanned, ocred = [], [], []
    for p in pages:
        t = all_texts[p - 1]
        if len(t.strip()) < 80 and doc[p - 1].get_images():
            scanned.append(p)
            o = ocr_page(path, p, args.ocr_lang)
            if o:
                t = o
                ocred.append(p)
        out.append((p, normalize(t)))
    return out, scanned, ocred


def from_docx(path):
    import docx
    d = docx.Document(path)
    text = "\n".join(p.text for p in d.paragraphs)
    for t in d.tables:
        for row in t.rows:
            text += "\n" + " | ".join(c.text for c in row.cells)
    return [(1, normalize(text))], [], []


def from_pptx(path):
    from pptx import Presentation
    prs = Presentation(path)
    out = []
    for i, s in enumerate(prs.slides, start=1):
        parts = [sh.text_frame.text for sh in s.shapes if sh.has_text_frame]
        out.append((i, normalize("\n".join(parts))))
    return out, [], []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source")
    ap.add_argument("--pages")
    ap.add_argument("--printed", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--ocr-lang", default="eng")
    args = ap.parse_args()
    src = Path(args.source)
    ext = src.suffix.lower()
    if ext == ".pdf":
        pages, scanned, ocred = from_pdf(src, args)
    elif ext == ".docx":
        pages, scanned, ocred = from_docx(src)
    elif ext == ".pptx":
        pages, scanned, ocred = from_pptx(src)
    else:
        pages, scanned, ocred = [(1, normalize(src.read_text(encoding="utf-8")))], [], []

    off = getattr(args, "offset", None)
    label = (lambda p: f"page {p + off} (pdf {p})") if off is not None else (lambda p: f"page {p}")
    body = "".join(f"=== {label(p)} ===\n{t.strip()}\n\n" for p, t in pages)
    if args.out:
        Path(args.out).write_text(body, encoding="utf-8")
    else:
        sys.stdout.write(body)

    chars = [len(t) for _, t in pages]
    print(f"pages read: {len(pages)} ({pages[0][0]}–{pages[-1][0]})" if pages else "pages read: 0", file=sys.stderr)
    print(f"characters: total {sum(chars)}, min/page {min(chars) if chars else 0}", file=sys.stderr)
    if scanned:
        print(f"scanned pages (no text layer): {scanned}", file=sys.stderr)
        if ocred:
            print(f"OCR ran on: {ocred} (tesseract, -l {args.ocr_lang}). Proofread names, numbers and terms.", file=sys.stderr)
        missing = sorted(set(scanned) - set(ocred))
        if missing:
            print(f"! no text for {missing}: install tesseract with the language pack, "
                  "or use a dedicated OCR skill (e.g. per-ocr for Persian) if one is available.", file=sys.stderr)


if __name__ == "__main__":
    main()
