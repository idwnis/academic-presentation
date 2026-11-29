#!/usr/bin/env python3
"""QA before the user sees anything. Exit code 1 when an error is found.

  python3 check.py deck slides/index.html     # measured in Chrome: overflow, clipped text, small text,
                                              # contrast, missing alt, words per slide, source lines,
                                              # layout repetition, + text hygiene
  python3 check.py spec slides.json [--fix]   # before building: text hygiene, density, sources, repetition
  python3 check.py spec doc.json [--fix]      # same for the document spec
  python3 check.py pdf file.pdf               # fallback fonts, empty pages, text at the page edge
  python3 check.py docx file.docx             # text hygiene on the built document

Text hygiene (Persian/Arabic-script content): Arabic ي/ك in Persian, Latin digits beside
Arabic-script words, missing ZWNJ (می / ها), Latin , ? ; between Persian words, doubled spaces.
--fix rewrites the spec with the safe fixes and prints what changed.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

AR = "؀-ۿ"
FALLBACK_FONTS = ("Arial", "Times", "Helvetica", "Tahoma", "Calibri", "Cambria", "DejaVu", "Liberation", "Courier")
CONTENT_LAYOUTS = {"points", "stats", "stat", "table", "tbl", "image", "figure", "diagram", "steps", "compare", "versus"}
MAX_WORDS = 70


class Report:
    def __init__(self):
        self.items = []

    def add(self, sev, where, msg):
        self.items.append((sev, where, msg))

    def show(self):
        if not self.items:
            print("✓ no issues")
            return 0
        order = {"error": 0, "warn": 1, "info": 2}
        for sev, where, msg in sorted(self.items, key=lambda x: (order[x[0]], str(x[1]))):
            mark = {"error": "✗", "warn": "!", "info": "·"}[sev]
            print(f"{mark} {where}: {msg}")
        errors = sum(1 for i in self.items if i[0] == "error")
        warns = sum(1 for i in self.items if i[0] == "warn")
        print(f"\n{errors} error(s), {warns} warning(s)")
        return 1 if errors else 0


# ---------- text hygiene ----------
RULES = [
    # (regex, severity, message, replacement or None)
    (re.compile(r"[يى]"), "error", "Arabic yeh (ي/ى) in Persian text → ی", "ی"),
    (re.compile(r"ك"), "error", "Arabic kaf (ك) in Persian text → ک", "ک"),
    (re.compile(rf"(?<![{AR}‌])(ن?می) (?=[{AR}])"), "warn", "missing ZWNJ after «می»/«نمی» (می‌شود)", r"\1‌"),
    (re.compile(rf"(?<=[{AR}]) (ها|های|هایی|ترین|تر)(?=[\s،؛.؟!»)]|$)"), "warn", "missing ZWNJ before «ها/تر/ترین» (سازمان‌ها)", r"‌\1"),
    (re.compile(rf"(?<=[{AR}]),(?=\s*[{AR}])"), "warn", "Latin comma between Persian words → ،", "،"),
    (re.compile(rf"(?<=[{AR}])\s*\?"), "warn", "Latin question mark after Persian → ؟", "؟"),
    (re.compile(rf"(?<=[{AR}]);"), "warn", "Latin semicolon after Persian → ؛", "؛"),
    (re.compile(r"  +"), "info", "double space", " "),
]


def persian(s):
    return bool(re.search(r"[پچژگ]", s)) or bool(re.search(r"[یک]", s))


def hygiene(text, where, rep, fix=False, lang=None):
    if not re.search(f"[{AR}]", text):
        return text
    is_fa = (lang or "").startswith(("fa", "ur", "ps")) or persian(text)
    for rx, sev, msg, sub in RULES:
        if rx.pattern in ("[يى]", "ك") and not is_fa:
            continue
        if rx.search(text):
            rep.add(sev, where, f"{msg}: «{rx.search(text).group(0).strip() or '…'}» in «{text[:50]}»")
            if fix and sub is not None:
                text = rx.sub(sub, text)
    if re.search(rf"[{AR}]\s?[0-9]|[0-9]\s?[{AR}]", text):
        rep.add("info", where, f"Latin digits beside Arabic-script text (builders convert them; fine in specs): «{text[:40]}»")
    return text


def walk_strings(obj, path, fn):
    """apply fn(text, path) to every string in a JSON tree, returning the new tree"""
    if isinstance(obj, str):
        return fn(obj, path)
    if isinstance(obj, list):
        return [walk_strings(v, f"{path}[{i}]", fn) for i, v in enumerate(obj)]
    if isinstance(obj, dict):
        return {k: (v if k in ("layout", "type", "kind", "path", "logo", "theme", "lang") else walk_strings(v, f"{path}.{k}", fn))
                for k, v in obj.items()}
    return obj


def words(obj):
    out = []
    walk_strings(obj, "", lambda t, p: out.append(t) or t)
    return sum(len(t.split()) for t in out)


# ---------- spec ----------
def check_spec(path, fix):
    rep = Report()
    spec = json.loads(Path(path).read_text(encoding="utf-8"))
    changed = []

    lang = spec.get("lang")

    import fa_normalize as FN
    persian_spec = (lang or "").startswith(("fa", "ur", "ps"))

    def fn(t, where):
        new = hygiene(t, where, rep, fix, lang)
        if fix and persian_spec:
            new = FN.normalize(new, spec.get("ezafe", "hamza"))   # the full normalizer: digits, ZWNJ, ezafe, spacing
        if new != t:
            changed.append(where)
        return new
    if "slides" in spec:
        spec["slides"] = walk_strings(spec["slides"], "slides", fn)
        layouts = []
        for i, s in enumerate(spec["slides"], 1):
            lay = s.get("layout")
            layouts.append(lay)
            body = {k: v for k, v in s.items() if k not in ("notes", "layout", "nav")}
            n = words(body)
            if n > MAX_WORDS and lay not in ("references", "glossary", "cover"):
                rep.add("warn", f"slide {i}", f"{n} words on the slide (aim ≤ {MAX_WORDS}); move detail to notes")
            if lay in CONTENT_LAYOUTS and not s.get("cite"):
                rep.add("warn", f"slide {i}", f"{lay} slide without a source line (\"cite\")")
            if lay not in ("cover", "divider") and not s.get("notes"):
                rep.add("info", f"slide {i}", "no speaker notes")
            if lay == "points" and len(s.get("items", [])) > 5:
                rep.add("warn", f"slide {i}", f"{len(s['items'])} bullet points (aim ≤ 5)")
        run = 1
        for i in range(1, len(layouts)):
            run = run + 1 if layouts[i] == layouts[i - 1] else 1
            if run == 3:
                rep.add("warn", f"slides {i - 1}–{i + 1}", f"three '{layouts[i]}' slides in a row; vary the composition")
        content = [l for l in layouts if l not in ("cover", "agenda", "divider", "keys", "questions", "glossary", "references")]
        if content and content.count("points") / len(content) > 0.6:
            rep.add("warn", "deck", "more than 60% of content slides are bullet lists; use diagrams, stats, tables or quotes")
    if persian_spec:
        all_text = []
        walk_strings(spec, "", lambda t, p: all_text.append(t) or t)
        styles = FN.ezafe_styles(" ".join(all_text))
        if len(styles) > 1:
            rep.add("warn", "text", "two ezafe styles mixed («خانهٔ» and «خانه‌ی»); --fix unifies them (set \"ezafe\": \"ye\" in the spec to prefer «ه‌ی»)")
    if "blocks" in spec:
        spec["blocks"] = walk_strings(spec["blocks"], "blocks", fn)
        if "cover" in spec:
            spec["cover"] = walk_strings(spec["cover"], "cover", fn)
        if not any(b.get("type") == "references" for b in spec["blocks"]):
            rep.add("error", "document", "no references block")
    if fix and changed:
        Path(path).write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"fixed {len(changed)} string(s) in {path}")
    return rep.show()


# ---------- deck (measured in Chrome) ----------
def check_deck(index):
    from export_slides import browser
    rep = Report()
    exe = browser()
    if not exe:
        print("no Chrome/Chromium/Edge: falling back to text checks only", file=sys.stderr)
    html_path = Path(index).resolve()
    if exe:
        r = subprocess.run([exe, "--headless=new", "--disable-gpu", "--window-size=1600,900", "--virtual-time-budget=8000",
                            "--run-all-compositor-stages-before-draw", "--dump-dom", html_path.as_uri() + "?print&qa"],
                           capture_output=True, text=True, timeout=180)
        m = re.search(r'<script type="application/json" id="qa-result">(.*?)</script>', r.stdout, re.S)
        if not m:
            rep.add("error", "deck", "QA hook produced no result (is deck.js the skill's version?)")
            return rep.show()
        import html as H
        data = json.loads(H.unescape(m.group(1)))
        layouts = []
        for s in data:
            where = f"slide {s['slide']} «{s['title'][:24]}»"
            for it in s["issues"]:
                detail = {k: v for k, v in it.items() if k not in ("type", "sev")}
                rep.add(it["sev"], where, f"{it['type']} {json.dumps(detail, ensure_ascii=False)}")
            if s["words"] > MAX_WORDS and s["layout"] not in ("refs", "gloss", "cover"):
                rep.add("warn", where, f"{s['words']} words (aim ≤ {MAX_WORDS})")
            if s["layout"] in CONTENT_LAYOUTS and not s["cite"]:
                rep.add("warn", where, f"{s['layout']} slide without a source line")
            layouts.append(s["layout"])
        run = 1
        for i in range(1, len(layouts)):
            run = run + 1 if layouts[i] == layouts[i - 1] else 1
            if run == 3:
                rep.add("warn", f"slides {i - 1}–{i + 1}", f"three '{layouts[i]}' slides in a row")
    # text hygiene straight from the HTML
    text = html_path.read_text(encoding="utf-8")
    lm = re.search(r'<html lang="([^"]+)"', text)
    lang = lm.group(1) if lm else None
    text = re.sub(r"<script.*?</script>|<style.*?</style>|<svg.*?</svg>", " ", text, flags=re.S)
    for i, sec in enumerate(re.findall(r"<section.*?</section>", text, re.S), 1):
        plain = re.sub(r"<[^>]+>", " ", sec)
        plain = re.sub(r"[ \t]+", " ", plain)
        for line in [l.strip() for l in plain.splitlines() if l.strip()]:
            hygiene(line, f"slide {i}", rep, lang=lang)
    return rep.show()


# ---------- pdf ----------
def check_pdf(path):
    try:
        import pymupdf as fitz  # PyMuPDF ≥ 1.24
    except ImportError:
        import fitz
    rep = Report()
    doc = fitz.open(path)
    fonts, visible = set(), set()
    for i, page in enumerate(doc, 1):
        for f in page.get_fonts():
            fonts.add(f[3].split("+")[-1])
        for b in page.get_text("dict")["blocks"]:
            for ln in b.get("lines", []):
                for sp in ln["spans"]:
                    if sp["text"].strip():      # a font that only sets spaces (bullet tabs) is harmless
                        visible.add(sp["font"].split("+")[-1])
        txt = page.get_text().strip()
        if not txt and not page.get_images():
            rep.add("error", f"page {i}", "empty page")
        h, w = page.rect.height, page.rect.width
        for b in page.get_text("blocks"):
            if b[4].strip() and (b[3] > h * 0.985 or b[2] > w * 0.99 or b[0] < w * 0.01):
                rep.add("warn", f"page {i}", f"text touches the page edge: «{b[4].strip()[:40]}»")
                break
    bad = sorted(f for f in visible if f.startswith(FALLBACK_FONTS) and "Symbol" not in f)
    if bad:
        rep.add("warn", "fonts", f"fallback fonts in the PDF: {', '.join(bad)} (missing font or unembedded run)")
    cat = doc.pdf_catalog()
    if "true" not in (doc.xref_get_key(cat, "MarkInfo")[1] or ""):
        rep.add("warn", "accessibility", "PDF is not tagged (no reading order / alt text); see accessible.py for a tagged export")
    if not doc.get_toc():
        rep.add("warn", "accessibility", "no outline (bookmarks): run accessible.py <pdf> --spec <spec>")
    if doc.xref_get_key(cat, "Lang")[0] == "null":
        rep.add("warn", "accessibility", "no document language: run accessible.py <pdf> --spec <spec>")
    if not (doc.metadata or {}).get("title"):
        rep.add("info", "accessibility", "no document title in the metadata")
    rep.add("info", "fonts", ", ".join(sorted(fonts)) or "none")
    rep.add("info", "pages", str(len(doc)))
    return rep.show()


# ---------- docx ----------
def check_docx(path):
    import docx
    rep = Report()
    d = docx.Document(path)
    for i, p in enumerate(d.paragraphs, 1):
        if p.text.strip():
            hygiene(p.text, f"paragraph {i}", rep)
    for ti, t in enumerate(d.tables, 1):
        for r in t.rows:
            for c in r.cells:
                if c.text.strip():
                    hygiene(c.text, f"table {ti}", rep)
    return rep.show()


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] in ("-h", "--help") or sys.argv[1] not in ("deck", "spec", "pdf", "docx"):
        print(__doc__)
        sys.exit(0 if len(sys.argv) > 1 and sys.argv[1] in ("-h", "--help") else 2)
    kind, target = sys.argv[1], sys.argv[2]
    fix = "--fix" in sys.argv
    code = {"deck": lambda: check_deck(target), "spec": lambda: check_spec(target, fix),
            "pdf": lambda: check_pdf(target), "docx": lambda: check_docx(target)}[kind]()
    sys.exit(code)
