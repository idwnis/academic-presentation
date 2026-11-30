#!/usr/bin/env python3
"""Extract the agreed range of a source into clean UTF-8 text, page by page.

Usage:
  python3 extract_source.py SOURCE --pages 11-21 [--printed] [--out out.txt] [--ocr-lang fas]

SOURCE: .pdf, .docx, .pptx, .txt, .md, .html, or an http(s) URL (saved into --save-dir first)
--pages     range like "11-21" or "3,5,9-12". Omit for everything. PDF pages, DOCX pages (as Word last
            laid them out, or explicit page breaks), PPTX slides, TXT pages split by form feeds or
            "=== page N ===" markers. A file without pages is extracted whole as "page 0", and the
            report says so: its page citations can't be checked.
--printed   the range uses the numbers printed on the book pages, not PDF page indexes.
            The script finds the offset by matching printed page numbers in the text, and warns
            where the printed numbering jumps (inserted plates, unnumbered pages).
--ocr-lang  tesseract language for scanned pages (fas, ara, eng, fas+eng …). Default: guessed from
            the PDF's text pages; when the whole PDF is scanned, pass it.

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


def page_offsets(t, idx):
    """the offsets (printed − PDF index) that the numbers in this page's header/footer lines allow"""
    num = re.compile(r"[0-9۰-۹٠-٩]{1,4}")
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
    return seen


def find_offset(texts):
    """Guess printed-page offset (printed = PDF index + offset).

    Looks at numbers in the first and last 3 lines of every page, including numbers inside
    footer text («صفحهٔ ۲۷»), and also their digit-reversed form, because RTL PDFs often store
    footers in visual order. The offset most pages agree on wins."""
    votes = {}
    for idx, t in enumerate(texts, start=1):
        for off in page_offsets(t, idx):
            votes[off] = votes.get(off, 0) + 1
    if not votes:
        return None
    off, n = max(votes.items(), key=lambda kv: kv[1])
    return off if n >= max(3, len(texts) // 4) else None


def tesseract_langs():
    if not shutil.which("tesseract"):
        return set()
    r = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True)
    return {l.strip() for l in (r.stdout + r.stderr).splitlines()[1:] if l.strip() and " " not in l.strip()}


def ocr_language(texts, given):
    """(lang, problem): the tesseract language for scanned pages, or why OCR can't run"""
    have = tesseract_langs()
    if not have:
        return None, "tesseract is not installed"
    if not given:
        sample = "".join(t for t in texts if len(t.strip()) >= 80)
        if not sample:
            return None, "the whole PDF is scanned, so its language can't be guessed: pass --ocr-lang fas|ara|eng"
        arabic = len(re.findall(r"[\u0600-\u06FF]", sample)) > len(re.findall(r"[A-Za-z]", sample))
        given = ("fas" if re.search(r"[پچژگ]", sample) else "ara") if arabic else "eng"
    missing = [l for l in given.split("+") if l not in have]
    if missing:
        return None, (f"tesseract has no '{'+'.join(missing)}' language data (OCR with the wrong language "
                      f"returns garbage).\n{install_hint(missing)}")
    return given, None


def tessdata_dir():
    """where this tesseract looks for .traineddata (first line of --list-langs names it)"""
    if not shutil.which("tesseract"):
        return None
    r = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True)
    m = re.search(r'"([^"]+)"', (r.stdout + r.stderr).splitlines()[0] if (r.stdout + r.stderr) else "")
    return m.group(1).rstrip("/\\") if m else None



def install_hint(langs):
    """the exact commands that add tesseract language data on this machine"""
    langs = [l for l in langs if l]
    lines = ["  To add it:"]
    if sys.platform == "darwin":
        lines.append("    brew install tesseract-lang            # every language, including fas and ara")
    elif shutil.which("apt"):
        lines.append("    sudo apt install " + " ".join(f"tesseract-ocr-{l}" for l in langs))
    elif shutil.which("dnf"):
        lines.append("    sudo dnf install " + " ".join(f"tesseract-langpack-{l}" for l in langs))
    d = tessdata_dir()
    for l in langs:
        url = f"https://github.com/tesseract-ocr/tessdata_best/raw/main/{l}.traineddata"
        lines.append(f'    curl -L -o "{d or "<tessdata folder>"}/{l}.traineddata" {url}')
    lines.append("  (ask the user before installing anything). Meanwhile --dump-images <dir> saves the scanned pages as "
                 "images for a multimodal agent to read, or use a dedicated OCR skill such as per-ocr.")
    return "\n".join(lines)


def dump_page(pdf, index, dest, label):
    """one scanned page as a 200 DPI PNG, for an agent that can read images to transcribe"""
    try:
        import pymupdf as fitz  # PyMuPDF ≥ 1.24
    except ImportError:
        import fitz
    dest.mkdir(parents=True, exist_ok=True)
    png = dest / f"page-{label:03d}.png" if isinstance(label, int) else dest / f"page-{label}.png"
    fitz.open(pdf)[index - 1].get_pixmap(dpi=200).save(png)
    return png


def ocr_page(pdf, index, lang):
    if not lang or not shutil.which("tesseract"):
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
    if getattr(args, "offset", None) is not None:          # where does the printed numbering disagree?
        jumps = [p for p in pages if (o := page_offsets(all_texts[p - 1], p)) and args.offset not in o]
        if jumps:
            print(f"! printed page numbers don't follow the offset on PDF pages {', '.join(map(str, jumps[:12]))} "
                  "(inserted plates or a numbering jump?): check those pages' labels against the book", file=sys.stderr)
    out, scanned, ocred = [], [], []
    lang, problem = None, None
    for p in pages:
        t = all_texts[p - 1]
        if len(t.strip()) < 80 and doc[p - 1].get_images():
            scanned.append(p)
            if lang is None and problem is None:
                lang, problem = ocr_language(all_texts, args.ocr_lang)
                if problem:
                    print(f"! no OCR: {problem}", file=sys.stderr)
                else:
                    args.ocr_lang = lang
            o = ocr_page(path, p, lang)
            if o:
                t = o
                ocred.append(p)
            if getattr(args, "dump_images", None):
                off = getattr(args, "offset", None)
                png = dump_page(path, p, Path(args.dump_images), p + off if off is not None else p)
                args.dumped.append((p, png))
                if not o:          # no text layer and no OCR: say so in the extract, where check.py source reads
                    t = (f"[scanned page without text: transcribe it from {png} word for word, and ask the user to "
                         "spot-check names, numbers and quotations]")
        out.append((p, normalize(t)))
    return out, scanned, ocred


def paged(pages, args, kind):
    """apply --pages to a list of (n, text) from a file that has pages; report what happened"""
    if args.printed:
        print(f"! --printed applies to PDFs only; {kind} pages are counted from 1", file=sys.stderr)
    if not args.pages:
        return pages
    want = set(parse_range(args.pages, len(pages)))
    return [(n, t) for n, t in pages if n in want]


def unpaged(text, args, kind):
    """a file without page information: the whole text as page 0, never silently cut or numbered"""
    if args.pages:
        print(f"! this {kind} has no page information, so --pages {args.pages} can't be applied: the whole text "
              "was extracted. Cut it to the agreed part yourself, and cite sections instead of pages", file=sys.stderr)
    return [(0, normalize(text))]


def from_docx(path, args):
    """text in reading order (tables included), split into pages where Word last laid them out
    (w:lastRenderedPageBreak) or at explicit page breaks"""
    import docx
    from docx.oxml.ns import qn
    d = docx.Document(path)
    pages, cur = [], []

    def new_page():
        if "".join(cur).strip():
            pages.append("".join(cur))
            cur.clear()
    breaks = 0
    for para in d.element.body.iter(qn("w:p")):
        for el in para.iter():
            if el.tag == qn("w:t"):
                cur.append(el.text or "")
            elif el.tag == qn("w:tab"):
                cur.append("\t")
            elif el.tag == qn("w:br"):
                if el.get(qn("w:type")) == "page":
                    breaks += 1
                    new_page()
                else:
                    cur.append("\n")
            elif el.tag == qn("w:lastRenderedPageBreak"):
                breaks += 1
                new_page()
        cur.append("\n")
    new_page()
    if not breaks:
        return unpaged("".join(pages), args, "Word file"), [], []
    print(f"Word file: {len(pages)} page(s) as Word last laid them out; check one page against the user's copy",
          file=sys.stderr)
    return paged([(i, normalize(t)) for i, t in enumerate(pages, 1)], args, "Word"), [], []


def from_pptx(path, args):
    from pptx import Presentation
    prs = Presentation(path)
    out = []
    for i, s in enumerate(prs.slides, start=1):
        parts = [sh.text_frame.text for sh in s.shapes if sh.has_text_frame]
        out.append((i, normalize("\n".join(parts))))
    return paged(out, args, "slide"), [], []


def from_text(text, args, kind="text file"):
    marked = re.findall(r"^=== page ([0-9]+)[^\n]*===\n(.*?)(?=^=== page |\Z)", text, re.S | re.M)
    if marked:
        return paged([(int(n), normalize(t)) for n, t in marked], args, kind), [], []
    if "\f" in text:
        return paged([(i, normalize(t)) for i, t in enumerate(text.split("\f"), 1)], args, kind), [], []
    return unpaged(text, args, kind), [], []


def html_text(raw):
    from html.parser import HTMLParser

    class P(HTMLParser):
        BLOCK = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article", "blockquote"}

        def __init__(self):
            super().__init__()
            self.out, self.skip = [], 0

        def handle_starttag(self, tag, attrs):
            if tag in ("script", "style", "nav", "footer", "header", "noscript"):
                self.skip += 1
            elif tag in self.BLOCK:
                self.out.append("\n")

        def handle_endtag(self, tag):
            if tag in ("script", "style", "nav", "footer", "header", "noscript"):
                self.skip = max(0, self.skip - 1)
            elif tag in self.BLOCK:
                self.out.append("\n")

        def handle_data(self, data):
            if not self.skip:
                self.out.append(data)
    p = P()
    p.feed(raw)
    return re.sub(r"\n\s*\n+", "\n\n", "".join(p.out)).strip()


def fetch(url, save_dir):
    """save a URL into save_dir and return the local path (PDFs as .pdf, pages as .html)"""
    import urllib.parse
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": "academic-presentation-skill/1.0 (source extraction)"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data, ctype = r.read(), r.headers.get("Content-Type", "")
    name = Path(urllib.parse.urlparse(url).path).name or "source"
    ext = ".pdf" if ("pdf" in ctype or data[:5] == b"%PDF-") else ".html" if "html" in ctype else Path(name).suffix or ".txt"
    dest = Path(save_dir) / (Path(name).stem + ext)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    print(f"saved {url} → {dest} ({len(data) // 1024} KB)", file=sys.stderr)
    return dest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source")
    ap.add_argument("--pages")
    ap.add_argument("--printed", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--ocr-lang", default=None)
    ap.add_argument("--dump-images", metavar="DIR", default=None,
                    help="save each scanned page of the range as a 200 DPI PNG in DIR (for a multimodal agent to "
                         "read when tesseract lacks the language, or to proofread the OCR)")
    ap.add_argument("--save-dir", default=None, help="where a URL source is saved (default: next to --out, or ./source)")
    args = ap.parse_args()
    args.dumped = []

    if re.match(r"https?://", args.source):
        save = args.save_dir or (Path(args.out).parent if args.out else Path("source"))
        src = fetch(args.source, save)
    else:
        src = Path(args.source)
        if not src.exists():
            raise SystemExit(f"no such file: {src}")
    ext = src.suffix.lower()
    if ext == ".pdf":
        pages, scanned, ocred = from_pdf(src, args)
    elif ext == ".docx":
        pages, scanned, ocred = from_docx(src, args)
    elif ext == ".pptx":
        pages, scanned, ocred = from_pptx(src, args)
    elif ext in (".html", ".htm"):
        pages, scanned, ocred = from_text(html_text(src.read_text(encoding="utf-8", errors="replace")), args, "web page")
    elif ext == ".doc":
        raise SystemExit("old .doc format: save it as .docx (Word, Pages or LibreOffice) and extract that")
    else:
        pages, scanned, ocred = from_text(src.read_text(encoding="utf-8", errors="replace"), args)

    off = getattr(args, "offset", None)
    label = ((lambda p: f"page {p + off} (pdf {p})") if off is not None else
             (lambda p: "page 0 (no page numbers in this file)" if p == 0 else f"page {p}"))
    body = "".join(f"=== {label(p)} ===\n{t.strip()}\n\n" for p, t in pages)
    if args.out:
        Path(args.out).write_text(body, encoding="utf-8")
    else:
        sys.stdout.write(body)

    chars = [len(t) for _, t in pages]
    if not pages:
        raise SystemExit("no pages in the requested range")
    print(f"pages read: {len(pages)} ({pages[0][0]}–{pages[-1][0]})", file=sys.stderr)
    print(f"characters: total {sum(chars)}, min/page {min(chars) if chars else 0}", file=sys.stderr)
    if scanned:
        print(f"scanned pages (no text layer): {scanned}", file=sys.stderr)
        if ocred:
            print(f"OCR ran on: {ocred} (tesseract, -l {args.ocr_lang}). Proofread names, numbers and terms.", file=sys.stderr)
        missing = sorted(set(scanned) - set(ocred))
        if missing and not args.dumped:
            print(f"! no text for {missing}: install tesseract with the language pack, rerun with --dump-images "
                  "source/scans to read the pages as images, or use a dedicated OCR skill (e.g. per-ocr for Persian) "
                  "if one is available.", file=sys.stderr)
        if args.dumped:
            print(f"page images for {len(args.dumped)} scanned page(s) in {args.dump_images}/ "
                  f"({', '.join(p.name for _, p in args.dumped[:6])}{' …' if len(args.dumped) > 6 else ''}).", file=sys.stderr)
            if missing:
                print(f"! pages {missing} have no text: read each image, write its text word for word into the extract "
                      "under its === page === line (replacing the placeholder), and tell the user these pages need a "
                      "spot-check of names, numbers and quotations", file=sys.stderr)



if __name__ == "__main__":
    main()
