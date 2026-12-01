#!/usr/bin/env python3
"""Persian text normalizer: letters, digits, half-spaces (ZWNJ), punctuation, spacing, one ezafe style.

  python3 fa_normalize.py text "این کتاب ها مي شود"             # prints the normalized text
  python3 fa_normalize.py file notes.txt [--write]
  python3 fa_normalize.py spec slides.json [--write] [--ezafe hamza|ye|keep] [--digits fa|keep]
  python3 fa_normalize.py check slides.json                       # report only, exit 1 if changes are needed

What it fixes (only in Arabic-script text; Latin runs are left alone):
  letters      ي ى → ی · ك → ک · ة stays (Arabic loanwords) · kashida ـ removed
  digits       0–9 and ٠–٩ → ۰–۹ inside Persian text (--digits keep to skip); decimal . → ٫ between digits
  half-space   می / نمی + verb → می‌ / نمی‌ ; ها/های/هایی/تر/ترین/ام/ای/ات/اش… joined with ZWNJ ;
               stray ZWNJ next to spaces or at word edges removed
  ezafe        one style for the whole text: hamza «خانهٔ» (default) or ye «خانه‌ی»; ۀ → هٔ ; broken «ه ٔ» repaired
  punctuation  , ; ? → ، ؛ ؟ next to Persian ; "…" → «…» around Persian ; no space before . ، ؛ ؟ ! : » ) ;
               one space after them ; no space inside « » ( )
  spacing      runs of spaces collapsed; spaces trimmed at line ends
Run it on doc.json / slides.json before building (check.py spec --fix calls it).
"""
import json
import re
import sys
from pathlib import Path

ZW = "‌"
AR = "؀-ۿ"
FA_DIG = "۰۱۲۳۴۵۶۷۸۹"
# values that are code, TeX, file names or identifiers: never rewritten (digits, spaces and letters matter there)
SKIP_KEYS = {"layout", "type", "kind", "path", "logo", "theme", "lang", "template", "font_pair", "nav_id",
             "code", "tex", "svg", "image", "src", "file", "href", "url", "doi", "isbn", "source_text",
             "mono_font", "template_layouts", "ezafe", "digits", "highlight", "engine"}
PATHLIKE = re.compile(r"^[^\s«»]+\.(png|jpe?g|svg|gif|webp|pdf|json|css|js|html?|txt|md|docx|pptx|potx|dotx|bib|ttf|woff2?)$", re.I)


def verbatim(key, value):
    """True for strings that must stay byte-for-byte: code, TeX, paths, identifiers"""
    return key in SKIP_KEYS or (isinstance(value, str) and bool(PATHLIKE.match(value.strip())))

# suffixes joined to the word with a half-space
SUFFIXES = ["هایی", "های", "ها", "ترین", "تر", "ام", "ات", "اش", "ایم", "اید", "اند"]
# words that end in these letters take the suffix with ZWNJ in standard Persian orthography (Farhangestan)
JOIN_AFTER = "ه"
# «تر» is also the adjective "wet": «چشم تر», «لباس تر» must stay apart
WET_NOUNS = ("چشم", "چشمان", "لب", "دست", "لباس", "خاک", "زمین", "هوا", "مو", "موی", "چوب", "گونه", "دامن", "جامه")


def is_persian(s):
    return bool(re.search(r"[پچژگ]|[یک]", s)) or bool(re.search(f"[{AR}]", s))


def fix_letters(s):
    s = s.replace("ي", "ی").replace("ى", "ی").replace("ك", "ک")
    s = s.replace("ـ", "")                                   # kashida
    return s


def fix_digits(s):
    s = re.sub(r"[0-9٠-٩]", lambda m: FA_DIG["0123456789٠١٢٣٤٥٦٧٨٩".index(m.group()) % 10], s)
    return re.sub(r"(?<=[۰-۹])\.(?=[۰-۹])", "٫", s)


def fix_halfspace(s):
    # می / نمی prefix: «می شود» → «می‌شود» (not «میز», «میوه»: needs a following space)
    s = re.sub(rf"(?<![{AR}{ZW}])(ن?می) (?=[{AR}])", r"\1" + ZW, s)
    # plural/comparative/possessive suffixes written apart: «کتاب ها» → «کتاب‌ها»
    for suf in SUFFIXES:
        s = re.sub(rf"([{AR}]+) {suf}(?=[\s،؛.؟!:»)\]]|$)",
                   lambda m: m.group(0) if suf == "تر" and m.group(1) in WET_NOUNS else m.group(1) + ZW + suf, s)
    # «ای» after ه (indefinite / ezafe-like): «خانه ای» → «خانه‌ای»
    s = re.sub(r"(?<=ه) (ای|اي)(?=[\s،؛.؟!:»)]|$)", ZW + "ای", s)
    # stray ZWNJ: doubled, next to spaces, at word edges
    s = re.sub(ZW + "+", ZW, s)
    s = re.sub(rf" {ZW}|{ZW} ", " ", s)
    s = re.sub(rf"(^|[^{AR}]){ZW}|{ZW}(?=[^{AR}]|$)", r"\1", s)
    return s


def fix_ezafe(s, style):
    s = re.sub(rf"(?<=[{AR}]) ?ٔ\s?ه", "هٔ", s)              # broken «عرص ٔه» → «عرصهٔ»
    s = s.replace("ۀ", "هٔ")                                     # single-glyph form → ه + hamza above
    s = re.sub(rf"(?<=[{AR}])ه ی(?=\s)", f"ه{ZW}ی", s)              # «خانه ی دوست» (spaced ye ezafe)
    if style == "hamza":
        s = re.sub(rf"ه{ZW}ی(?=\s)", "هٔ", s)                  # «خانه‌ی کتاب» → «خانهٔ کتاب»
    elif style == "ye":
        s = s.replace("هٔ", f"ه{ZW}ی")
    return s


def fix_punct(s):
    s = re.sub(rf"(?<=[{AR}])\s*,\s*(?=[{AR}«])", "، ", s)
    s = re.sub(rf"(?<=[{AR}])\s*;\s*", "؛ ", s)
    s = re.sub(rf"(?<=[{AR}])\s*\?", "؟", s)
    s = re.sub(rf'"([^"]*[{AR}][^"]*)"', r"«\1»", s)            # straight quotes around Persian
    s = re.sub(r"\s+([.،؛؟!:»)\]])", r"\1", s)                  # no space before closing marks
    s = re.sub(r"([«(\[])\s+", r"\1", s)                        # no space after opening marks
    s = re.sub(rf"([،؛؟!])(?=[{AR}«(])", r"\1 ", s)            # one space after
    s = re.sub(rf"(?<=[{AR}»])\.(?=[{AR}«])", ". ", s)
    return s


def fix_spacing(s):
    s = re.sub(r"[ \t]{2,}", " ", s)
    s = re.sub(r"[ \t]+$", "", s, flags=re.M)
    return s


def normalize(s, ezafe="hamza", digits="fa"):
    if not s or not re.search(f"[{AR}]", s):
        return s
    # keep Latin chunks (URLs, English titles, DOIs) untouched: normalize only Arabic-script stretches
    # (Latin names inside a Persian sentence stay Latin; digits next to them become Persian)
    parts = re.split(r"((?:https?://|doi:|www\.)\S+|[A-Za-z][A-Za-z .,:;'&/\-–]*[A-Za-z.])", s)
    out = []
    for i, p in enumerate(parts):
        if i % 2 == 1 or not p:
            out.append(p)
            continue
        p = fix_letters(p)
        if digits == "fa":
            p = fix_digits(p)
        p = fix_halfspace(p)
        p = fix_ezafe(p, ezafe)
        p = fix_punct(p)
        out.append(p)
    return fix_spacing("".join(out)).strip(" ") if s == s.strip(" ") else fix_spacing("".join(out))


def walk(obj, fn, key=None):
    if isinstance(obj, str):
        return obj if verbatim(key, obj) else fn(obj)
    if isinstance(obj, list):
        return [walk(v, fn, key) for v in obj]
    if isinstance(obj, dict):
        return {k: walk(v, fn, k) for k, v in obj.items()}
    return obj


def ezafe_styles(text):
    """which ezafe forms a text uses (for the consistency check)"""
    found = set()
    if re.search("هٔ|ۀ", text):
        found.add("hamza")
    if re.search(rf"ه{ZW}ی(?=\s)", text):
        found.add("ye")
    return found


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opts = {k: sys.argv[sys.argv.index(k) + 1] for k in ("--ezafe", "--digits") if k in sys.argv}
    args = [a for a in args if a not in opts.values()]
    ez, dg = opts.get("--ezafe", "hamza"), opts.get("--digits", "fa")
    if len(args) < 2:
        print(__doc__); sys.exit(2)
    cmd, target = args[0], args[1]
    if cmd == "text":
        print(normalize(target, ez, dg)); return
    path = Path(target)
    if cmd == "file":
        src = path.read_text(encoding="utf-8")
        out = "\n".join(normalize(l, ez, dg) for l in src.splitlines())
        if "--write" in sys.argv:
            path.write_text(out + "\n", encoding="utf-8"); print(f"normalized {path}")
        else:
            print(out)
        return
    spec = json.loads(path.read_text(encoding="utf-8"))
    changes = []

    def fn(s):
        n = normalize(s, ez, dg)
        if n != s:
            changes.append((s, n))
        return n
    new = walk(spec, fn)
    for a, b in changes[:40]:
        print(f"- {a[:70]}\n+ {b[:70]}")
    if len(changes) > 40:
        print(f"… and {len(changes) - 40} more")
    if cmd == "check":
        print(f"{len(changes)} string(s) need normalizing")
        sys.exit(1 if changes else 0)
    if "--write" in sys.argv and changes:
        path.write_text(json.dumps(new, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"wrote {path}: {len(changes)} string(s) normalized")
    elif not changes:
        print("already normalized")


if __name__ == "__main__":
    if any(a in ("-h", "--help") for a in sys.argv[1:]):
        print((__doc__ or "").strip())
        sys.exit(0)
    main()
