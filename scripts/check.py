#!/usr/bin/env python3
"""QA before the user sees anything. Exit code 1 when an error is found.

  python3 check.py deck slides/index.html     # measured in Chrome: overflow, clipped text, small text,
                                              # contrast, missing alt, words per slide, source lines,
                                              # layout repetition, + text hygiene
  python3 check.py spec slides.json [--fix]   # before building: text hygiene, density, sources, repetition
  python3 check.py spec doc.json [--fix]      # same for the document spec
  python3 check.py pdf file.pdf               # fallback fonts, empty pages, text at the page edge
  python3 check.py docx file.docx             # text hygiene on the built document
  python3 check.py source slides.json [--source extract.txt]
                                              # every quotation, number and cited page is checked against the
                                              # extracted source text (also doc.json). Quotes not found → error
  python3 check.py pptx deck.pptx [--spec s.json]  # text measured with the real fonts: boxes that overflow into
                                              # the next shape or off the slide, tables taller than the slide,
                                              # tiny text, missing notes (works on any .pptx, not only ours)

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
from fa_normalize import WET_NOUNS, verbatim  # noqa: E402

AR = "؀-ۿ"
ARABIC_RE = re.compile(r"[؀-ۿ]")
CONTENT_LAYOUTS = {"points", "stats", "stat", "table", "tbl", "image", "figure", "diagram", "steps", "compare", "versus",
                   "equation"}
MAX_WORDS = 70
# spec fields that are not read off the slide (or are counted separately by check.py deck): kept out of the
# word count so check.py spec and check.py deck agree
NOT_ON_SLIDE = {"notes", "layout", "nav", "kicker", "cite", "visual", "presenter", "min", "reveal", "backup", "alt", "art",
                "top_line"}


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
    (re.compile(rf"(?<=[{AR}]) (ها|های|هایی|ترین)(?=[\s،؛.؟!»)]|$)"), "warn", "missing ZWNJ before «ها/ترین» (سازمان‌ها)", r"‌\1"),
    # «تر» is also "wet" (چشم تر): skip the nouns it usually follows in that sense
    (re.compile(rf"([{AR}]+) تر(?=[\s،؛.؟!»)]|$)"), "warn", "missing ZWNJ before «تر» (بزرگ‌تر)",
     lambda m: m.group(0) if m.group(1) in WET_NOUNS else m.group(1) + "‌تر"),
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
        hits = [m for m in rx.finditer(text) if not (callable(sub) and sub(m) == m.group(0))]
        if hits:
            rep.add(sev, where, f"{msg}: «{hits[0].group(0).strip() or '…'}» in «{text[:50]}»")
            if fix and sub is not None:
                text = rx.sub(sub, text)
    if re.search(rf"[{AR}]\s?[0-9]|[0-9]\s?[{AR}]", text):
        rep.add("info", where, f"Latin digits beside Arabic-script text (builders convert them; fine in specs): «{text[:40]}»")
    return text


def walk_strings(obj, path, fn):
    """apply fn(text, path) to every string in a JSON tree, returning the new tree"""
    if isinstance(obj, str):
        return obj if verbatim(None, obj) else fn(obj, path)
    if isinstance(obj, list):
        return [walk_strings(v, f"{path}[{i}]", fn) for i, v in enumerate(obj)]
    if isinstance(obj, dict):
        return {k: (v if verbatim(k, v if isinstance(v, str) else None) else walk_strings(v, f"{path}.{k}", fn))
                for k, v in obj.items()}
    return obj


def words(obj):
    out = []
    walk_strings(obj, "", lambda t, p: out.append(t) or t)
    return sum(len(t.split()) for t in out)


# ---------- spec ----------
def notes_declined(path, spec=None):
    """the user opted out of speaker notes: slides.json "notes": false, or presentation.json
    card.extras.speaker_notes false in the same folder or one above (a .pptx sits beside or under the specs)"""
    if isinstance(spec, dict) and spec.get("notes") is False:
        return True
    here = Path(path).resolve().parent
    for d in (here, here.parent):
        sj = d / "slides.json"
        if spec is None and sj.exists():
            try:
                if json.loads(sj.read_text(encoding="utf-8")).get("notes") is False:
                    return True
            except Exception:
                pass
        pj = d / "presentation.json"
        if pj.exists():
            try:
                card = json.loads(pj.read_text(encoding="utf-8")).get("card") or {}
                return (card.get("extras") or {}).get("speaker_notes") is False
            except Exception:
                return False
    return False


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
        no_notes = notes_declined(path, spec)
        for i, s in enumerate(spec["slides"], 1):
            lay = s.get("layout")
            layouts.append(lay)
            body = {k: v for k, v in s.items() if k not in NOT_ON_SLIDE}
            n = words(body)
            if n > MAX_WORDS and lay not in ("references", "glossary", "cover"):
                rep.add("warn", f"slide {i}", f"{n} words on the slide (aim ≤ {MAX_WORDS}); move detail to notes")
            if lay in CONTENT_LAYOUTS and not s.get("cite"):
                rep.add("warn", f"slide {i}", f"{lay} slide without a source line (\"cite\")")
            if lay not in ("cover", "divider") and not s.get("notes") and not no_notes:
                rep.add("warn", f"slide {i}", "no speaker notes (the presenter view, notes handout and rehearsal script use them)")
            if lay == "points" and len(s.get("items", [])) > 5:
                rep.add("warn", f"slide {i}", f"{len(s['items'])} bullet points (aim ≤ 5)")
        if not spec["slides"]:
            rep.add("error", "deck", "no slides")
        main = [s for s in spec["slides"] if not s.get("backup")]
        backup = [i for i, s in enumerate(spec["slides"], 1) if s.get("backup")]
        if backup:
            rep.add("info", "backup", f"{len(backup)} backup slide(s), outside the talk's count and timing")
            if any(not s.get("backup") for s in spec["slides"][backup[0]:]):
                rep.add("warn", "backup", f"slide {backup[0]} is a backup slide but talk slides follow it: put backup "
                                          "slides after the closing slide")
        mins = [s.get("min") for s in main]          # backup slides are for questions: not in the talk's minutes
        total = spec.get("duration_min")

        if total and any(m is not None for m in mins):
            got = sum(m or 0 for m in mins)
            # standards: plan 85–100% of the slot; the rest is questions and transitions
            if got > total * 1.02 + 0.25 or got < total * 0.8:
                rep.add("warn", "timing", f"slide minutes add up to {got:g}, the talk is {total:g} minutes "
                                          f"(plan {total * 0.85:g}–{total:g}, leaving the rest for questions)")
        elif total is None and any(m is not None for m in mins):
            rep.add("info", "timing", "slides have \"min\" but the spec has no \"duration_min\" to check them against")
        elif total and all(m is None for m in mins):
            rep.add("warn", "timing", "no slide has \"min\": the rehearsal pack and presenter pace can't be timed")
        named = [s.get("presenter") for s in spec["slides"]]
        if any(named):                                  # group talk: everyone's part, and a fair share of the time
            if not named[0]:
                rep.add("warn", "presenters", "slide 1 has no \"presenter\": name who opens the talk")
            cur, share = "", {}
            for s, n in zip(spec["slides"], named):
                cur = n or cur
                share[cur] = share.get(cur, 0) + (s.get("min") or 1)
            if len(share) > 1:
                mean = sum(share.values()) / len(share)
                for w, m in share.items():
                    if m < mean * 0.5:
                        rep.add("warn", "presenters", f"{w} speaks for about {m:g} of {sum(share.values()):g} "
                                                      f"minutes; rebalance the sections if the grade is shared")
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
    check_citations(spec, rep)
    if fix and changed:
        Path(path).write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")

        print(f"fixed {len(changed)} string(s) in {path}")
    return rep.show()


# ---------- citations ↔ references ----------
YEAR = r"(?:1[3-4]\d\d|19\d\d|20\d\d)"
LATIN_NAME = r"[A-Z][A-Za-z'’]*[a-z](?:-[A-Z]?[A-Za-z'’]*[a-z])*"      # Smith, O'Brien, McDonald, Al-Qahtani; not MIS
FA_NAME = r"(?:(?![،؛؟٪٫٬٠-٩۰-۹])[؀-ۿ‌]){2,}"      # Arabic-script letters, not its comma, digits or signs
NARRATIVE = re.compile(rf"(?<![\w؀-ۿ])({LATIN_NAME}|{FA_NAME})((?:\s+(?:et al\.?|and|&|و|و همکاران|همکاران)"
                       rf"(?:\s+(?:{LATIN_NAME}|{FA_NAME}))?)*)\s*\(\s*({YEAR})[a-z]?\s*\)")
NOT_NAMES = {"سال", "ماه", "دهه", "دههٔ", "دهه‌ی", "قرن", "تا", "از", "در", "به", "که", "این", "آن", "نیز", "پایان", "ابتدای",
             "اوایل", "اواخر", "مصوب", "ویرایش", "چاپ", "تاریخ", "بحران", "بحران‌های", "سالِ", "In", "From", "Since", "The",
             "By", "Until", "Before", "After", "During", "Edition", "Year", "Crisis"}


def citations_in(text):
    """in-text citations as (surname, year) and [n] numbers: (Smith, 2020), (Smith & Lee, 2021; p. 3),
    Smith et al. (2020), (رفیعی و عمادی، ۱۴۰۴), رفیعی و عمادی (۱۴۰۴), [3], [1, 4–6]"""
    t = ascii_digits(re.sub(r"\*\*?", "", text))
    out, nums = [], set()
    for m in re.finditer(r"\(([^()]*?\b" + YEAR + r"[a-z]?\b[^()]*)\)", t):
        for part in re.split(r"[;؛]", m.group(1)):
            y = re.search(rf"\b({YEAR})[a-z]?\b", part)
            n = re.match(rf"\s*(?:e\.g\.,?\s*|see\s+|cf\.\s*|ر\.ک\.?\s*)?({LATIN_NAME}|{FA_NAME})", part)
            if y and n and n.group(1) not in NOT_NAMES and n.group(1).strip("‌") and not n.group(1).isupper():
                # every author before the year, so a warning names «Wixom & Todd (2019)», not just «Wixom»
                chunk = re.sub(r"\s*(?:et al\.?|و همکاران|همکاران)\s*", " ", part[n.start(1):y.start()])
                more = [a for a in (x.strip(" ,،") for x in re.split(r"\s*(?:&|\band\b|,|،|(?<=\s)و(?=\s))\s*", chunk))
                        if re.fullmatch(rf"(?:{LATIN_NAME}|{FA_NAME})", a) and a not in NOT_NAMES]
                names = (n.group(1),) + tuple(a for a in more if a != n.group(1))
                out.append((names, y.group(1)))
    for m in NARRATIVE.finditer(t):
        # «… تأکید کرد و کریمی و ناصری (۱۳۹۸)»: the chain may start at a verb; every name in it is a candidate
        names = [n for n in re.split(r"\s+(?:et al\.?|and|&|و همکاران|همکاران|و)(?=\s|$)\s*|\s+", m.group(1) + m.group(2))
                 if n and n not in NOT_NAMES and n not in ("et", "al.", "al")]
        latin = [k for k, n in enumerate(names) if re.match(LATIN_NAME, n)]
        if latin:                                 # «… کردند و Jansen & Meerman (2022)»: the Latin names are the authors
            names = names[latin[0]:]
        if names:
            out.append((tuple(names), m.group(3)))

    for m in re.finditer(r"\[(\d+(?:\s*[-–,،]\s*\d+)*)\]", t):
        for a, b in re.findall(r"(\d+)(?:\s*[-–]\s*(\d+))?", m.group(1)):
            nums |= set(range(int(a), int(b or a) + 1))
    return out, nums


def check_citations(spec, rep):
    """every in-text citation should have its entry in the references, and every reference should be cited
    somewhere (sources often omit some; agents leave unused ones)"""
    units = spec.get("slides") or spec.get("blocks") or []
    refs = [str(r) for u in units if (u.get("layout") or u.get("type")) == "references" for r in u.get("items", [])]
    if not refs:
        return
    ref_toks = [(set(tokens(r)), set(re.findall(r"\b\d{4}\b", ascii_digits(r)))) for r in refs]
    used, cites, nums = set(), [], set()
    where_kind = "slide" if "slides" in spec else "block"
    top = {k: v for k, v in spec.items() if k not in ("slides", "blocks", "rehearsal", "theme", "labels")}
    for i, u in [(0, top)] + list(enumerate(units, 1)):          # the cover and source line count as text too
        if (u.get("layout") or u.get("type")) in ("references", "glossary"):
            continue
        texts = []                                # speaker notes included: a reference used only there is used
        walk_strings({k: v for k, v in u.items() if k not in ("layout", "type", "nav", "min", "visual", "art")},
                     "", lambda t, p: texts.append(t) or t)
        c, n = citations_in(" ".join(texts))
        cites += [(i, a, y) for a, y in c]
        nums |= n
    missing = {}
    for i, names, year in cites:
        hit = [k for k, (rt, years) in enumerate(ref_toks)
               if year in years and any(set(tokens(nm)) and set(tokens(nm)) <= rt for nm in names)]
        if hit:
            used.update(hit)
        else:
            missing.setdefault((names[0], year), (" & ".join(names), i))
    for (first, year), (name, i) in missing.items():
        where = f"{where_kind} {i}" if i else "cover"
        latin_same_year = [r for r, (_, years) in zip(refs, ref_toks) if year in years and not re.search(FA_NAME, r)]
        if re.fullmatch(FA_NAME, first) and latin_same_year:
            # «رحیمی (۲۰۲۳)» in a translation, citing «Rahimi, A. (2023)»: script differs, can't be matched by letters
            rep.add("info", where, f"in-text citation «{name} ({year})» is in Persian/Arabic script; the {year} "
                                   f"reference is in Latin script («{latin_same_year[0][:40]}»): check they are the same source")
            continue
        rep.add("warn", where, f"in-text citation «{name} ({year})» has no entry in "
                               "the references: add it (cite.py), or drop the citation")

    for n in sorted(nums):
        if n > len(refs):
            rep.add("warn", "citations", f"[{n}] is cited, but the references list has {len(refs)} entries")
        else:
            used.add(n - 1)
    if cites or nums:
        for k, r in enumerate(refs):
            if k not in used:
                rep.add("info", "references", f"entry {k + 1} is never cited in the text: «{r[:60]}»")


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
            run = run + 1 if layouts[i] == layouts[i - 1] and layouts[i] not in ("refs", "gloss") else 1   # a long reference list runs on
            if run == 3:
                rep.add("warn", f"slides {i - 1}–{i + 1}", f"three '{layouts[i]}' slides in a row")
    # text hygiene straight from the HTML
    text = html_path.read_text(encoding="utf-8")
    check_glyphs(html_path, re.sub(r"<script.*?</script>|<style.*?</style>", " ", text, flags=re.S), rep)
    lm = re.search(r'<html lang="([^"]+)"', text)
    lang = lm.group(1) if lm else None
    text = re.sub(r"<script.*?</script>|<style.*?</style>|<svg.*?</svg>", " ", text, flags=re.S)
    for i, sec in enumerate(re.findall(r"<section.*?</section>", text, re.S), 1):
        plain = re.sub(r"<[^>]+>", " ", sec)
        plain = re.sub(r"[ \t]+", " ", plain)
        for line in [l.strip() for l in plain.splitlines() if l.strip()]:
            hygiene(line, f"slide {i}", rep, lang=lang)
    return rep.show()


def check_glyphs(html_path, text, rep):
    """every character on the slides must exist in a font the deck ships (fonts.css); anything else is drawn
    by a system fallback font, which no measurement in the browser can see"""
    css = html_path.parent / "fonts.css"
    full = html_path.read_text(encoding="utf-8")
    inline = re.findall(r'url\("?data:font/[a-z0-9]+;base64,([A-Za-z0-9+/=]+)"?\)', full)   # a --single-file deck
    if not css.exists() and not inline:
        rep.add("warn", "fonts", "no fonts.css next to the deck: glyph coverage not checked")
        return
    try:
        from fontTools.ttLib import TTFont
    except ImportError:
        return
    import base64
    import io
    cmaps = []
    for b64 in inline:
        try:
            cmaps.append(set(TTFont(io.BytesIO(base64.b64decode(b64))).getBestCmap() or {}))
        except Exception as e:
            rep.add("error", "fonts", f"can't read an inlined font: {e}")
    for url in re.findall(r'url\("?([^")]+)"?\)', css.read_text(encoding="utf-8")) if css.exists() and not inline else []:
        f = (css.parent / url).resolve()
        if f.exists():
            try:
                cmaps.append(set(TTFont(f).getBestCmap() or {}))
            except Exception as e:  # a broken font file is itself a finding
                rep.add("error", "fonts", f"can't read {f.name}: {e}")

    if not cmaps:
        rep.add("warn", "fonts", "fonts.css names no readable font files: glyph coverage not checked")
        return
    covered = set().union(*cmaps)
    ignore = set(range(0x00, 0x21)) | {0xA0, 0x200B, 0x200C, 0x200D, 0x200E, 0x200F, 0x2060, 0x2066, 0x2067, 0x2068, 0x2069,
                                       0x202A, 0x202B, 0x202C, 0x202D, 0x202E, 0xFEFF, 0xFE0F}
    missing = {}
    for i, sec in enumerate(re.findall(r"<section.*?</section>", text, re.S), 1):
        import html as H
        plain = H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<pre.*?</pre>", " ", sec, flags=re.S)))
        for ch in plain:
            if ord(ch) not in ignore and ord(ch) not in covered:
                missing.setdefault(ch, i)
    if missing:
        sample = " ".join(f"«{c}» U+{ord(c):04X} (slide {n})" for c, n in list(missing.items())[:8])
        rep.add("error", "fonts", f"{len(missing)} character(s) have no glyph in the deck's fonts, so a system font "
                                  f"draws them: {sample}. Use a font pair for this script (fonts.py list), or remove them")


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
    fcat = json.loads((HERE.parent / "references" / "fonts.json").read_text(encoding="utf-8"))
    known = {re.sub(r"[^a-z0-9]", "", f.lower()) for f in fcat["families"]}
    bad = sorted(f for f in visible if not any(re.sub(r"[^a-z0-9]", "", f.lower()).startswith(k) for k in known)
                 and "Symbol" not in f)
    if bad:
        rep.add("warn", "fonts", f"fonts outside the skill's catalog in the PDF: {', '.join(bad)} (a system fallback "
                                 "for missing glyphs, an unembedded run, or a template font: check those pages)")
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


# ---------- source fidelity ----------
QUOTE_RE = re.compile(r"«([^»]{8,})»|“([^”]{8,})”|\"([^\"]{8,})\"")
_PAGE_WORD = r"(?:صفحات|صفحه(?:ٔ|‌ی|ی)?|صص|ص|pp?\.|pages?)"       # صفحهٔ / صفحه‌ی: the normalizer's own spelling
_D = r"[0-9۰-۹٠-٩]+"
_PG_N = _D + r"(?:\s*(?:[-–—]|\bto\b|تا)\s*" + _D + r")?"                           # 11–12, 11 to 12, ۱۱ تا ۱۲
PAGE_RE = re.compile(r"(?<![\w؀-ۿ])" + _PAGE_WORD + r"\.?\s*(" + _D + r")(?:\s*(?:[-–—]|\bto\b|تا)\s*(" + _D + r"))?", re.I)
# a whole page citation, lists included: "pp. 5, 7", "صص ۳، ۵ و ۷", "pp. 11–12 and 14"
PAGE_LIST_RE = re.compile(r"(?<![\w؀-ۿ])" + _PAGE_WORD + r"\.?\s*" + _PG_N
                          + r"(?:\s*(?:[,،]|\band\b|&|(?<=\s)و(?=\s))\s*" + _PG_N + r")*", re.I)
_YEAR = r"(?:1[89][0-9]{2}|20[0-9]{2}|1[34][0-9]{2}|[۱١][۸۹٨٩][۰-۹٠-٩]{2}|[۲٢][۰٠][۰-۹٠-٩]{2}|[۱١][۳۴٣٤][۰-۹٠-٩]{2})[a-z]?"
# the year of an author-year citation is not a fact from the source, inside parentheses:
#   "(Smith, 2023, pp. 11–12)", "(Lee et al., 2021)", "(اسمیت، ۲۰۲۳)" — a year after a word and a comma
#   "(Smith 2023)", "(Smith & Lee 2020a)"                     — Harvard: a year after a capitalized name
#   "Smith (2023)", "Lee et al. (2021)"                        — a year alone in parentheses after a word
# "in 2019, 2020 and 2021" and "(sales in 2023)" stay checked (a number or a lower-case word before the year)
CITE_YEAR_RE = re.compile(r"([^\W\d_]\.?[,،]\s*)" + _YEAR + r"(?=[^()]*\))"
                          r"|(\([^()]*?(?:\b(?!(?:In|On|By|Since|From|Until|Before|After|During|Of|At|To|For|And|The|Year|Years)\b)"
                          r"[A-Z][\w'’-]+|\bal)\.?\s)" + _YEAR + r"(?=[^()]*\))"
                          r"|([^\W\d_]\.?\s\()" + _YEAR + r"(?=\))")
# the page after the year's colon: "(Smith, 2023: 45)", "(Smith 2023: 45–47)"
COLON_PAGES_RE = re.compile(r"(?<=" + r"[0-9۰-۹٠-٩a-z]" + r")\s*:\s*(" + _PG_N + r")(?=[^()]*\))")


def strip_cite_years(t):
    def keep(m):
        return next(g for g in m.groups() if g is not None) + " "
    t = CITE_YEAR_RE.sub(keep, t)
    return t


def citation_pages(t):
    """[(first, last)] page ranges cited in t: "pp. 11–12", lists, "صفحهٔ ۱۲", "(Smith, 2023: 45)" """
    out = []
    chunks = [m.group(0) for m in PAGE_LIST_RE.finditer(t)]
    chunks += [m.group(1) for m in COLON_PAGES_RE.finditer(t) if re.search(_YEAR + r"\s*:", t[max(0, m.start() - 8):m.end()])]
    for c in chunks:
        for r in re.finditer(_PG_N, c):
            ns = [int(ascii_digits(x)) for x in re.findall(_D, r.group(0))]
            if ns and len(ns) <= 2 and ns[-1] >= ns[0] and ns[-1] - ns[0] < 1000:
                out.append((ns[0], ns[-1]))
    return out


def strip_citations(t):
    """the text without its citations' page numbers and years, so they aren't checked as facts"""
    t = PAGE_LIST_RE.sub(" ", t)
    t = re.sub(r"(" + _YEAR + r")\s*:\s*" + _PG_N + r"(?=[^()]*\))", r"\1 ", t)
    return strip_cite_years(t)


NUM_RE = re.compile(r"[0-9۰-۹٠-٩]+(?:[.,٫٬/][0-9۰-۹٠-٩]+)*\s*[%٪]?")    # ٬ = Arabic thousands separator
SKIP_KEYS = {"cite", "number", "min", "nav", "layout", "path", "alt", "kind", "highlight", "key", "theme",
             "logo", "template", "lang", "font_pair", "duration_min", "presenter", "reveal", "tex", "code", "where",
             "visual", "image", "credit", "svg", "art", "backup"}

SKIP_LAYOUTS = {"cover", "agenda", "references", "divider", "questions"}


def ascii_digits(t):
    return t.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩٫", "01234567890123456789."))


def tokens(t):
    """comparable words: letters unified, half-spaces and punctuation dropped (PDF extraction scrambles them)"""
    import unicodedata
    t = unicodedata.normalize("NFKC", ascii_digits(re.sub(r"\*\*?", "", str(t))))
    t = t.replace("ي", "ی").replace("ى", "ی").replace("ك", "ک").replace("ۀ", "ه").replace("\u0654", "")
    t = t.replace("\u200c", "").replace("ـ", "").lower()
    return re.findall(r"[\w]+", t)


SOURCE_KEYS = {}          # extract path → the citation keys (author surnames, short titles) of that source


def load_source(spec_path, given):
    """the extracted source text(s): --source a.txt,b.txt, else every source presentation.json records
    (state.py add-source …, the single "source" block, files.extract), else source/extract.txt"""
    base = Path(spec_path).resolve().parent
    spec = json.loads(Path(spec_path).read_text(encoding="utf-8"))
    if given:                                        # one path, or several approved sources: --source a.txt,b.txt
        paths = [Path(g.strip()) for g in given.split(",") if g.strip()]
        missing = [str(g) for g in paths if not g.exists()]
        if missing:
            raise SystemExit(f"source text not found: {', '.join(missing)} (nothing was checked)")
        return spec, paths
    if spec.get("source_text"):
        st = [base / t for t in (spec["source_text"] if isinstance(spec["source_text"], list) else [spec["source_text"]])]
        if all(p.exists() for p in st):
            return spec, st
    for d in (base, base.parent):
        pj = d / "presentation.json"
        if not pj.exists():
            continue
        st = json.loads(pj.read_text(encoding="utf-8"))
        multi = st.get("sources") or {}
        if multi:
            paths, missing = [], []
            for sid, s in multi.items():
                if not s.get("extract"):
                    continue
                f = d / s["extract"]
                (paths if f.exists() else missing).append(f)
                SOURCE_KEYS[str(f)] = [str(k) for k in (s.get("keys") or [])] + [sid]
            if missing:
                raise SystemExit(f"presentation.json lists source extracts that are missing: "
                                 f"{', '.join(str(m) for m in missing)} (nothing was checked)")
            if paths:
                return spec, paths
        for rel in (st.get("source", {}).get("extract"), *(st.get("files", {}).get(r) for r in ("extract", "source_text", "text"))):
            if rel and (d / rel).exists():
                return spec, [d / rel]
    for d in (base, base.parent):
        for c in (d / "source" / "extract.txt", d / "extract.txt"):
            if c.exists():
                return spec, [c]
    return spec, None


def cite_sources(cite, src):
    """which of several sources a source line names (by the keys recorded with state.py add-source); all of
    them when it names none"""
    if len(src) < 2:
        return list(src)
    ct = set(tokens(cite))
    named = [f for f in src if any(set(tokens(k)) and set(tokens(k)) <= ct for k in SOURCE_KEYS.get(str(f), []))]
    return named or list(src)



def check_source(spec_path, given=None):
    """the skill's core promise: nothing on a slide or in the document that the approved pages don't say"""
    from difflib import SequenceMatcher
    rep = Report()
    spec, src = load_source(spec_path, given)
    if not src:
        rep.add("error", "source", "no extracted source text found: pass --source <extract.txt> or record it with "
                                   "state.py file extract <path>. Without it nothing can be verified")
        return rep.show()
    pages, bodies, pages_of = {}, [], {}
    for f in src:
        raw = f.read_text(encoding="utf-8")
        found = False
        pages_of[f] = set()
        for m in re.finditer(r"=== page ([0-9]+)[^\n]*===\n(.*?)(?=\n=== page |\Z)", raw, re.S):
            found = True
            key = int(m.group(1)) if len(src) == 1 else (f.name, int(m.group(1)))
            pages[key] = tokens(m.group(2))
            pages_of[f].add(int(m.group(1)))
            bodies.append(m.group(2))
        if not found:
            pages[f.name if len(src) > 1 else 0] = tokens(raw)
            bodies.append(raw)
    blank = [str(k if not isinstance(k, tuple) else f"{k[0]} p.{k[1]}") for k, b in zip(pages, bodies)
             if "[scanned page without text:" in b]
    if blank:
        rep.add("warn", "source", f"scanned page(s) {', '.join(blank)} not transcribed yet (extract_source.py "
                                  "--dump-images): nothing on them can be verified")
    # numbers from the text only: not the page labels, and not running page numbers (a line that is just a number)
    body_text = "\n".join(l for b in bodies for l in b.splitlines()
                          if not re.fullmatch(r"\s*[0-9۰-۹٠-٩]+\s*(صفحهٔ|صفحه|page|p\.)?\s*", l, re.I)
                          and not re.fullmatch(r"\s*(صفحهٔ|صفحه|page|p\.)\s*[0-9۰-۹٠-٩]+\s*", l, re.I))
    numbers_in_source = {ascii_digits(n).rstrip("%٪").strip() for n in NUM_RE.findall(body_text)}
    numbers_in_source |= {re.sub("[,٬]", "", n) for n in numbers_in_source}
    src_arabic = sum(len(ARABIC_RE.findall(b)) for b in bodies) > sum(len(re.findall(r"[A-Za-z]", b)) for b in bodies)

    joined = {pg: "".join(toks) for pg, toks in pages.items()}

    def find(quote_tokens):
        """best fraction of the quote's words found in order inside one page, that page, and the
        quote's words that are not in the matched stretch of the source at all (inserted or changed words)"""
        best, where, extra = 0.0, None, []
        for pg, toks in pages.items():
            if not toks:
                continue
            sm = SequenceMatcher(None, quote_tokens, toks, autojunk=False)
            blocks = [b for b in sm.get_matching_blocks() if b.size]
            got = sum(b.size for b in blocks) / max(1, len(quote_tokens))
            if got > best:
                matched = {b.a + k for b in blocks for k in range(b.size)}
                lo = blocks[0].b if blocks else 0
                hi = blocks[-1].b + blocks[-1].size if blocks else 0
                window = set(toks[lo:hi])
                best, where = got, pg
                extra = [quote_tokens[i] for i in range(len(quote_tokens)) if i not in matched and quote_tokens[i] not in window]
        return best, where, extra

    def verbatim_on(segments):
        """every segment of the quote (split at an ellipsis) appears word for word on one page"""
        for pg, j in joined.items():
            if all("".join(tokens(seg)) in j for seg in segments if tokens(seg)):
                return pg
        return None

    units = spec.get("slides") or spec.get("blocks") or []
    checked_q = checked_n = 0
    noted_pageless = False
    for i, u in enumerate(units, 1):
        lay = u.get("layout") or u.get("type")
        where = f"{'slide' if 'slides' in spec else 'block'} {i}"
        if lay in SKIP_LAYOUTS or lay in ("toc", "pagebreak", "references", "glossary", "cover"):
            continue
        quotes, texts = [], []

        def collect(obj, key=None):
            if isinstance(obj, dict):
                for k, v in obj.items():
                    if k not in SKIP_KEYS:
                        collect(v, k)
            elif isinstance(obj, list):
                for v in obj:
                    collect(v, key)
            elif isinstance(obj, str):
                texts.append(obj)
                quotes.extend(next(g for g in m.groups() if g) for m in QUOTE_RE.finditer(obj))
            elif isinstance(obj, (int, float)) and not isinstance(obj, bool) and key in ("value", "values", "x", "y"):
                texts.append(str(obj))           # chart data: every value should come from the source
        collect(u)
        # page citations: the cite/source/caption fields, and citations written inline in the text
        # ("… (Smith, 2023, pp. 11–12)" in a document paragraph)
        cite = " ".join(str(u.get(k, "")) for k in ("cite", "source", "caption"))
        if not cite.strip():
            cite = " ".join(texts)
        cited = set()
        for a, b in citation_pages(cite + " " + " ".join(texts)):
            cited |= set(range(a, b + 1))
        named = cite_sources(cite, src)            # with several sources: the one(s) this source line names
        known = set().union(*(pages_of[f] for f in named)) - {0}
        src_label = f" of {', '.join(f.name for f in named)}" if len(src) > 1 else ""
        if cited and known and not cited & known:
            rep.add("error", where, f"cites page {', '.join(map(str, sorted(cited)))}, which is outside the extracted "
                                    f"pages{src_label} {min(known)}–{max(known)}")
        elif cited and not known and not noted_pageless:
            noted_pageless = True
            rep.add("info", "source", "the source text has no page numbers (a Word, text or web source), so page "
                                      "citations can't be checked against it")
        elif cited and known and cited - known:
            rep.add("warn", where, f"cites pages {min(cited)}–{max(cited)}, partly outside the extracted pages{src_label} "
                                   f"{min(known)}–{max(known)}")
        if lay == "quote" and u.get("text"):
            quotes.append(u["text"])
        for q in quotes:
            qt = tokens(q)
            if len(qt) < 3:
                continue
            checked_q += 1
            if bool(ARABIC_RE.search(q)) != src_arabic:
                rep.add("warn", where, f"quotation in another language than the source: «{q[:50]}». A translated quote "
                                       "can't be checked word for word: mark it as a translation and give the original in the notes")
                continue
            pg = verbatim_on(re.split(r"…|\.\.\.|\[\s*…?\s*\]", q))
            if pg is None:
                score, pg, extra = find(qt)
                if score < 0.8 or extra:
                    why = (f"these words are not in the source passage: {', '.join(dict.fromkeys(extra))}" if extra and score >= 0.8
                           else f"{score:.0%} of its words match")
                    rep.add("error", where, f"quotation not found in the source ({why}): «{q[:60]}». "
                                            "Quote only what the extracted pages say, word for word")
                    continue
                rep.add("warn", where, f"quotation differs from the source (words left out or reordered): «{q[:60]}». "
                                       "Copy it exactly, and mark each omission with …")
            pno = pg[1] if isinstance(pg, tuple) else pg
            if cited and pg is not None and pno not in cited and len(pages) > 1:
                at = f"page {pno} of {pg[0]}" if isinstance(pg, tuple) else f"page {pno}"
                rep.add("warn", where, f"quotation is on {at}, but the slide cites {', '.join(map(str, sorted(cited)))}")

        for t in texts:
            # page numbers and author-year years in citations are not facts
            for n in NUM_RE.findall(strip_citations(t)):
                v = ascii_digits(n).rstrip("%٪").strip().rstrip(".")
                digits = re.sub(r"\D", "", v)
                if len(digits) < 2 and "." not in v and "%" not in n and "٪" not in n:
                    continue          # 1–9 are counts and step numbers
                checked_n += 1
                if v not in numbers_in_source and re.sub("[,٬]", "", v) not in numbers_in_source:
                    rep.add("warn", where, f"number {n.strip()} is not in the source text: check it, or say where it "
                                           f"comes from (a calculation, another cited source)")
    rep.add("info", "source", f"{', '.join(f.name for f in src)}: {len(pages)} page(s); checked {checked_q} quotation(s) "
                              f"and {checked_n} number(s)")
    return rep.show()


# ---------- pptx ----------
def check_pptx(path, spec_path=None):
    """PowerPoint has no layout engine we can call, so measure every text box with the real fonts (textfit.py)
    and compare it with the room it has before the next shape or the slide edge."""
    from pptx import Presentation
    from pptx.oxml.ns import qn
    from textfit import Fit
    rep = Report()
    prs = Presentation(path)
    spec = None
    if spec_path:            # the spec it was built from: its "notes": false, and presentation.json beside it
        spec = json.loads(Path(spec_path).read_text(encoding="utf-8"))
    no_notes = notes_declined(spec_path, spec) if spec_path else notes_declined(path)
    SW, SH = prs.slide_width / 12700, prs.slide_height / 12700          # points
    fits = {}

    def fit_for(latin, arabic):
        return fits.setdefault((latin, arabic), Fit((latin, arabic), office=True))

    def para_info(tf):
        paras, size, line, after, latin, arabic, bold = [], None, None, 0, "Inter", "Vazirmatn", False
        for p in tf.paragraphs:
            if not p.text.strip():
                continue
            # bold runs inside a regular paragraph are measured as bold words, not the whole paragraph as bold
            # (textfit reads **…**, the same way build_pptx.py measures the spec text)
            runs = [r for r in p.runs if r.text]
            all_bold = bool(runs) and all(r.font.bold for r in runs if r.text.strip())
            paras.append(p.text if all_bold or not any(r.font.bold for r in runs)
                         else "".join(f"**{r.text}**" if r.font.bold and r.text.strip() else r.text for r in runs))
            bold = bold or all_bold
            for r in p.runs:
                if r.font.size:
                    size = max(size or 0, r.font.size.pt)
                rpr = r._r.find(qn("a:rPr"))
                if rpr is not None:
                    for tag, var in (("a:latin", "latin"), ("a:cs", "arabic")):
                        el = rpr.find(qn(tag))
                        if el is not None and el.get("typeface") and not el.get("typeface").startswith("+"):
                            if var == "latin":
                                latin = el.get("typeface")
                            else:
                                arabic = el.get("typeface")

            if isinstance(p.line_spacing, float):
                line = max(line or 0, p.line_spacing)
            if p.space_after is not None:
                after = max(after, p.space_after.pt)
        return paras, size, line, after, latin, arabic, bold

    for n, slide in enumerate(prs.slides, 1):
        where = f"slide {n}"
        boxes = []
        for sh in slide.shapes:
            if sh.width is None or sh.top is None:
                continue
            x, y, w, h = sh.left / 12700, sh.top / 12700, sh.width / 12700, sh.height / 12700
            if x < -1 or y < -1 or x + w > SW + 1 or y + h > SH + 1:
                rep.add("error", where, f"«{getattr(sh, 'name', 'shape')}» lies partly off the slide")
            if sh.has_table if hasattr(sh, "has_table") else False:
                tbl = sh.table
                cols = [c.width / 12700 for c in tbl.columns]
                total = 0
                for row in tbl.rows:
                    hmax = 0
                    for j, cell in enumerate(row.cells):
                        paras, size, line, after, la, ar, bold = para_info(cell.text_frame)
                        if paras:
                            mw = (cell.margin_left or 91440) / 12700 + (cell.margin_right or 91440) / 12700
                            hmax = max(hmax, fit_for(la, ar).height(paras, size or 18, cols[j] - mw, line or 1.0, after, bold)
                                       + ((cell.margin_top or 45720) + (cell.margin_bottom or 45720)) / 12700)
                    total += max(hmax, row.height / 12700)
                if y + total > SH - 8:
                    rep.add("error", where, f"table grows to about {y + total:.0f}pt, past the slide bottom ({SH:.0f}pt): split it")
                boxes.append((x, y, w, max(h, total), None))
                continue
            if not sh.has_text_frame or not sh.text_frame.text.strip():
                boxes.append((x, y, w, h, None))
                continue
            tf = sh.text_frame
            paras, size, line, after, la, ar, bold = para_info(tf)
            estimated = size is None
            size = size or 18
            ml = (tf.margin_left if tf.margin_left is not None else 91440) / 12700
            mr = (tf.margin_right if tf.margin_right is not None else 91440) / 12700
            mt = (tf.margin_top if tf.margin_top is not None else 45720) / 12700
            need = fit_for(la, ar).height(paras, size, max(10, w - ml - mr), line or 1.0, after, bold) + mt
            if size < 10.5 and not estimated:
                rep.add("warn", where, f"{size:g}pt text is too small to read when projected: «{paras[0][:30]}»")
            boxes.append((x, y, w, h, (need, paras[0].replace("**", "")[:40], estimated)))

        for i, (x, y, w, h, t) in enumerate(boxes):
            if not t:
                continue
            need, label, estimated = t
            bottom = y + need
            if bottom > SH - 4:
                rep.add("error", where, f"text runs off the slide: «{label}» needs {need:.0f}pt from {y:.0f}pt")
                continue
            below = [oy for j, (ox, oy, ow, oh, ot) in enumerate(boxes)
                     if j != i and oy >= y + min(h, need) * 0.5 and ox < x + w and ox + ow > x]
            if below and bottom > min(below) + 2:
                rep.add("error", where, f"text runs into the shape below: «{label}» ends at {bottom:.0f}pt, "
                                        f"the next shape starts at {min(below):.0f}pt"
                                        + (" (size inherited from the layout: estimated at 18pt)" if estimated else ""))
            elif need > h * 1.1 and not estimated:
                rep.add("info", where, f"text spills below its box (nothing underneath): «{label}»")
        if not (slide.has_notes_slide and slide.notes_slide.notes_text_frame.text.strip()) and n > 1 and not no_notes:
            rep.add("warn", where, "no speaker notes")
    rep.add("info", "slides", str(len(prs.slides)))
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
    if len(sys.argv) < 3 or sys.argv[1] in ("-h", "--help") or sys.argv[1] not in ("deck", "spec", "pdf", "docx", "pptx", "source"):
        print(__doc__)
        sys.exit(0 if len(sys.argv) > 1 and sys.argv[1] in ("-h", "--help") else 2)
    kind, target = sys.argv[1], sys.argv[2]
    fix = "--fix" in sys.argv
    code = {"deck": lambda: check_deck(target), "spec": lambda: check_spec(target, fix),
            "pdf": lambda: check_pdf(target), "docx": lambda: check_docx(target),
            "pptx": lambda: check_pptx(target, sys.argv[sys.argv.index("--spec") + 1] if "--spec" in sys.argv[:-1] else None),
            "source": lambda: check_source(target, sys.argv[sys.argv.index("--source") + 1]
                                           if "--source" in sys.argv[:-1] else None)}[kind]()
    sys.exit(code)
