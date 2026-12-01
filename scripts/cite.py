#!/usr/bin/env python3
"""References from identifiers, in the agreed style (APA 7 default, IEEE, Chicago author-date, Vancouver).

  python3 cite.py doi 10.1177/0018726718812602 [--style apa|ieee|chicago|vancouver]
  python3 cite.py isbn 9780134729329 [--style apa]
  python3 cite.py manual '{"type": "book", "authors": ["رضاییان، علی"], "year": "1395",
                          "title": "مبانی سازمان و مدیریت", "publisher": "سمت", "city": "تهران"}'
  python3 cite.py batch refs.txt [--style apa] [--json]      # one DOI / ISBN / manual JSON per line
  python3 cite.py bib library.bib [--style apa] [--keys k1,k2]   # a BibTeX export (Zotero, Mendeley, JabRef,
                                                             # Google Scholar); --keys picks the cited entries

Prints the formatted reference (with *italic* markup the builders understand) and, with --json,
the metadata. Persian or Arabic metadata is formatted with Persian APA conventions: «،» between
author parts, native digits, «ترجمهٔ …» for translators, «ص» for pages; no italics.
Lookups: Crossref (DOI) and Open Library, then Google Books (ISBN). Only the identifier is sent.
Never invent a missing field: the output shows [?] where metadata is missing, so ask the user.
"""
import json
import re
import sys
from pathlib import Path
import urllib.parse
import urllib.request

UA = {"User-Agent": "academic-presentation-skill/1.0 (citation helper)"}
ARABIC = re.compile(r"[؀-ۿ]")
FA_DIGITS = "۰۱۲۳۴۵۶۷۸۹"


def get(url):
    import urllib.error
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            what = urllib.parse.unquote(url.split("/works/")[-1] if "/works/" in url else url.rsplit("/", 1)[-1])
            raise SystemExit(f"not found: {what} is not in {url.split('/')[2]}. Check the DOI/ISBN "
                             "against the book's title page, or use: cite.py manual '{…}'")
        raise SystemExit(f"{url.split('/')[2]} answered HTTP {e.code}; try again later or use cite.py manual")
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise SystemExit(f"no network access to {url.split('/')[2]} ({getattr(e, 'reason', e)}); "
                         "use cite.py manual '{…}' with the details from the title page")


# ---------- lookups ----------
def from_doi(doi):
    doi = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:)", "", doi.strip(), flags=re.I)
    m = get("https://api.crossref.org/works/" + urllib.parse.quote(doi))["message"]
    date = (m.get("issued") or m.get("published-print") or m.get("published-online") or {}).get("date-parts", [[None]])[0]
    kind = {"journal-article": "article", "book": "book", "monograph": "book", "book-chapter": "chapter",
            "proceedings-article": "conference"}.get(m.get("type"), "article")
    return {"type": kind,
            "authors": [{"family": a.get("family", ""), "given": a.get("given", "")} if "family" in a else {"name": a.get("name", "")}
                        for a in m.get("author", [])],
            "year": str(date[0]) if date and date[0] else None,
            "title": ((m.get("title") or [None])[0] or "").rstrip(" .") or None,
            "container": (m.get("container-title") or [None])[0],
            "volume": m.get("volume"), "issue": m.get("issue"), "pages": m.get("page"),
            "publisher": m.get("publisher"), "doi": m.get("DOI")}


def from_isbn(isbn):
    isbn = re.sub(r"[^0-9Xx]", "", isbn)
    try:
        d = get(f"https://openlibrary.org/api/books?bibkeys=ISBN:{isbn}&format=json&jscmd=data").get(f"ISBN:{isbn}")
    except Exception:
        d = None
    if d:
        year = re.search(r"\d{4}", d.get("publish_date", "") or "")
        return {"type": "book", "authors": [split_name(a["name"]) for a in d.get("authors", [])],
                "year": year.group(0) if year else None, "title": d.get("title"),
                "subtitle": d.get("subtitle"), "publisher": (d.get("publishers") or [{}])[0].get("name"),
                "city": (d.get("publish_places") or [{}])[0].get("name"), "isbn": isbn}
    g = get(f"https://www.googleapis.com/books/v1/volumes?q=isbn:{isbn}")
    if not g.get("items"):
        raise SystemExit(f"no record for ISBN {isbn}; ask the user for the book's details and use `manual`")
    v = g["items"][0]["volumeInfo"]
    return {"type": "book", "authors": [split_name(n) for n in v.get("authors", [])],
            "year": (v.get("publishedDate") or "")[:4] or None, "title": v.get("title"),
            "subtitle": v.get("subtitle"), "publisher": v.get("publisher"), "isbn": isbn}


def split_name(n):
    n = n.strip()
    if "،" in n or "," in n:                       # "Family, Given" / «نام خانوادگی، نام»
        fam, giv = re.split(r"[،,]\s*", n, maxsplit=1)
        return {"family": fam, "given": giv}
    parts = n.split()
    return {"family": parts[-1], "given": " ".join(parts[:-1])} if len(parts) > 1 else {"name": n}


def normalize_manual(d):
    d = dict(d)
    d["authors"] = [a if isinstance(a, dict) else split_name(a) for a in d.get("authors", [])]
    if d.get("translator") and isinstance(d["translator"], str):
        d["translators"] = [d["translator"]]
    return d


# ---------- formatting ----------
def initials(given):
    return " ".join(p[0] + "." for p in re.split(r"[\s\-]+", given) if p) if given else ""


def fa_num(s):
    return re.sub(r"\d", lambda m: FA_DIGITS[int(m.group())], str(s))


def q(v):
    return v if v else "[?]"


def end(s, mark="."):
    """append punctuation unless the text already ends with some (titles like "…Body." or "L.")"""
    s = (s or "").rstrip()
    return s if s.endswith((".", "?", "!", "؟")) else s + mark


def apa_authors(auth):
    names = [a["name"] if "name" in a else f"{a['family']}, {initials(a.get('given', ''))}".strip(", ") for a in auth]
    if not names:
        return ""
    if len(names) == 1:
        return names[0]
    if len(names) <= 20:
        return ", ".join(names[:-1]) + ", & " + names[-1]
    return ", ".join(names[:19]) + ", … " + names[-1]


def apa(d):
    if is_persian(d):
        return apa_fa(d)
    au = apa_authors(d.get("authors", []))
    year = f"({q(d.get('year'))})."
    title = d.get("title") or "[?]"
    if d.get("subtitle"):
        title += ": " + d["subtitle"]
    doi = f" https://doi.org/{d['doi']}" if d.get("doi") else ""
    if d["type"] == "article":
        vol = f", *{d['volume']}*" if d.get("volume") else ""
        iss = f"({d['issue']})" if d.get("issue") else ""
        pages = f", {d['pages'].replace('-', '–')}" if d.get("pages") else ""
        return f"{au} {year} {end(title)} *{q(d.get('container'))}*{vol}{iss}{pages}.{doi}".strip()
    if d["type"] == "chapter":
        return f"{au} {year} {end(title)} In *{q(d.get('container'))}*{' (pp. ' + d['pages'].replace('-', '–') + ')' if d.get('pages') else ''}. {q(d.get('publisher'))}.{doi}".strip()
    if d["type"] == "conference":       # APA 7: paper in published proceedings
        pages = f" (pp. {d['pages'].replace('-', '–')})" if d.get("pages") else ""
        pub = f" {end(d['publisher'])}" if d.get("publisher") else ""
        return f"{au} {year} {end(title)} In *{q(d.get('container'))}*{pages}.{pub}{doi}".strip()
    if d["type"] == "thesis":
        return f"{au} {year} *{title}* [Thesis]. {q(d.get('publisher'))}.{doi}".strip()
    ed = f" ({d['edition']} ed.)" if d.get("edition") else ""
    return f"{au} {year} *{title}*{ed}. {q(d.get('publisher'))}.{doi}".strip()


def is_persian(d):
    return bool(ARABIC.search(" ".join(str(v) for v in [d.get("title"), d.get("publisher")] if v)))


def apa_fa(d):
    names = []
    for a in d.get("authors", []):
        names.append(a["name"] if "name" in a else f"{a['family']}، {a.get('given', '')}".strip("، "))
    au = " و ".join(names) if len(names) <= 2 else "، ".join(names[:-1]) + " و " + names[-1]
    year = f"({fa_num(q(d.get('year')))})."
    title = q(d.get("title"))
    tr = f" (ترجمهٔ {' و '.join(d['translators'])})" if d.get("translators") else ""
    if d["type"] == "article":
        vol = f"، {fa_num(d['volume'])}" if d.get("volume") else ""
        iss = f"({fa_num(d['issue'])})" if d.get("issue") else ""
        pages = f"، {fa_num(d['pages'])}" if d.get("pages") else ""
        return f"{au} {year} {title}. {q(d.get('container'))}{vol}{iss}{pages}."
    place = f"{d['city']}: " if d.get("city") else ""
    ed = f" (ویرایش {fa_num(d['edition'])})" if d.get("edition") else ""
    return f"{au} {year} {title}{tr}{ed}. {place}{q(d.get('publisher'))}."


def ieee(d, n=None):
    def nm(a):
        return a["name"] if "name" in a else f"{initials(a.get('given', ''))} {a['family']}".strip()
    au = [nm(a) for a in d.get("authors", [])]
    au = au[0] if len(au) == 1 else (", ".join(au[:-1]) + ", and " + au[-1] if len(au) > 2 else " and ".join(au))
    lead = f"[{n}] " if n else ""
    if d["type"] == "article":
        parts = [f"*{q(d.get('container'))}*"]
        if d.get("volume"): parts.append(f"vol. {d['volume']}")
        if d.get("issue"): parts.append(f"no. {d['issue']}")
        if d.get("pages"): parts.append(f"pp. {d['pages'].replace('-', '–')}")
        parts.append(q(d.get("year")))
        s = f'{au}, "{q(d.get("title"))}," ' + ", ".join(parts)      # IEEE: the comma sits inside the quotes
        return lead + s + (f", doi: {d['doi']}." if d.get("doi") else ".")
    if d["type"] in ("conference", "chapter"):
        pp = f", pp. {d['pages'].replace('-', '–')}" if d.get("pages") else ""
        s = f'{au}, "{q(d.get("title"))}," in *{q(d.get("container"))}*, {q(d.get("year"))}{pp}'
        return lead + s + (f", doi: {d['doi']}." if d.get("doi") else ".")
    place = f"{d['city']}: " if d.get("city") else ""
    return f"{lead}{au}, *{q(d.get('title'))}*. {place}{q(d.get('publisher'))}, {q(d.get('year'))}."


def chicago(d):
    def first(a):
        return a["name"] if "name" in a else f"{a['family']}, {a.get('given', '')}".strip(", ")
    def rest(a):
        return a["name"] if "name" in a else f"{a.get('given', '')} {a['family']}".strip()
    auth = d.get("authors", [])
    au = first(auth[0]) if auth else ""
    if len(auth) > 1:
        au += ", " + ", ".join(rest(a) for a in auth[1:-1]) + (", and " if len(auth) > 2 else " and ") + rest(auth[-1])
        au = au.replace(", , ", ", ")
    doi = f" https://doi.org/{d['doi']}." if d.get("doi") else ""
    if d["type"] == "article":
        vi = f" {d['volume']}" if d.get("volume") else ""
        vi += f" ({d['issue']})" if d.get("issue") else ""
        pg = f": {d['pages'].replace('-', '–')}" if d.get("pages") else ""
        return f'{end(au)} {q(d.get("year"))}. "{end(q(d.get("title")))}" *{q(d.get("container"))}*{vi}{pg}.{doi}'
    if d["type"] in ("conference", "chapter"):
        pg = f", {d['pages'].replace('-', '–')}" if d.get("pages") else ""
        pub = f" {end(d['publisher'])}" if d.get("publisher") else ""
        return f'{end(au)} {q(d.get("year"))}. "{end(q(d.get("title")))}" In *{q(d.get("container"))}*{pg}.{pub}{doi}'
    place = f"{d['city']}: " if d.get("city") else ""
    return f"{end(au)} {q(d.get('year'))}. *{q(d.get('title'))}*. {place}{q(d.get('publisher'))}.{doi}"


def vancouver(d, n=None):
    """ICMJE/NLM style used in medicine: Family Initials, up to 6 authors then et al."""
    def nm(a):
        return a["name"] if "name" in a else f"{a['family']} {re.sub(r'[^A-Z]', '', initials(a.get('given', '')))}".strip()
    auth = [nm(a) for a in d.get("authors", [])]
    au = ", ".join(auth[:6]) + (", et al" if len(auth) > 6 else "")
    lead = f"{n}. " if n else ""
    t = end(q(d.get("title")))
    if d["type"] == "article":
        vol = f";{d['volume']}" if d.get("volume") else ""
        iss = f"({d['issue']})" if d.get("issue") else ""
        pg = f":{d['pages']}" if d.get("pages") else ""
        return f"{lead}{end(au)} {t} {q(d.get('container'))}. {q(d.get('year'))}{vol}{iss}{pg}." + (f" doi:{d['doi']}" if d.get("doi") else "")
    if d["type"] in ("conference", "chapter"):
        pg = f" p. {d['pages']}." if d.get("pages") else ""
        return f"{lead}{end(au)} {t} In: {end(q(d.get('container')))} {q(d.get('year'))}.{pg}"
    place = f"{d['city']}: " if d.get("city") else ""
    return f"{lead}{end(au)} {t} {place}{q(d.get('publisher'))}; {q(d.get('year'))}."


STYLES = {"apa": apa, "ieee": ieee, "chicago": chicago, "vancouver": vancouver}


# ---------- BibTeX ----------
BIB_TYPES = {"article": "article", "book": "book", "inbook": "chapter", "incollection": "chapter",
             "inproceedings": "conference", "conference": "conference", "phdthesis": "thesis",
             "mastersthesis": "thesis", "techreport": "report", "misc": "article", "online": "article"}
LATEX = [(r"\\&", "&"), (r"\\%", "%"), (r"\\_", "_"), (r"\\'\{?([aeiouAEIOU])\}?", lambda m: m.group(1) + "\u0301"),
         (r'\\"\{?([aeiouAEIOU])\}?', lambda m: m.group(1) + "\u0308"), (r"\\`\{?([aeiouAEIOU])\}?", lambda m: m.group(1) + "\u0300"),
         (r"\\c\{?c\}?", "ç"), (r"\\ss\b", "ß"), (r"--", "–"), (r"~", " ")]


def _bib_value(src, i):
    """read a {…} or "…" or bare value starting at src[i]; returns (value, next index)"""
    while src[i].isspace():
        i += 1
    if src[i] == "{":
        depth, j = 0, i
        while j < len(src):
            depth += {"{": 1, "}": -1}.get(src[j], 0)
            if depth == 0:
                return src[i + 1:j], j + 1
            j += 1
        raise SystemExit("unbalanced braces in the .bib file")
    if src[i] == '"':
        j = src.index('"', i + 1)
        return src[i + 1:j], j + 1
    m = re.match(r"[^,}\s]+", src[i:])
    return m.group(0), i + m.end()


def _clean(v):
    import unicodedata
    for a, b in LATEX:
        v = re.sub(a, b, v)
    v = re.sub(r"\\[a-zA-Z]+\s*", "", v).replace("{", "").replace("}", "")
    return unicodedata.normalize("NFC", re.sub(r"\s+", " ", v)).strip()


def parse_bib(text):
    """entries of a .bib file as cite.py metadata dicts (with "key")"""
    out = []
    for m in re.finditer(r"@(\w+)\s*\{\s*([^,\s]+)\s*,", text):
        kind = m.group(1).lower()
        if kind in ("comment", "string", "preamble"):
            continue
        fields, i = {}, m.end()
        while i < len(text):
            fm = re.match(r"\s*([A-Za-z\-_]+)\s*=\s*", text[i:])
            if not fm:
                break
            v, i = _bib_value(text, i + fm.end())
            fields[fm.group(1).lower()] = _clean(v)
            nxt = re.match(r"\s*,?", text[i:])
            i += nxt.end()
            if text[i:i + 1] == "}":
                break
        authors = [split_name(a) for a in re.split(r"\s+and\s+", fields.get("author", fields.get("editor", ""))) if a.strip()]
        year = fields.get("year") or (fields.get("date", "")[:4] or None)
        out.append({"key": m.group(2), "type": BIB_TYPES.get(kind, "article"), "authors": authors, "year": year,
                    "title": fields.get("title"),
                    "container": fields.get("journal") or fields.get("journaltitle") or fields.get("booktitle"),
                    "volume": fields.get("volume"), "issue": fields.get("number") or fields.get("issue"),
                    "pages": fields.get("pages"), "publisher": fields.get("publisher") or fields.get("school")
                    or fields.get("institution"), "city": fields.get("address") or fields.get("location"),
                    "edition": fields.get("edition"), "doi": fields.get("doi"), "url": fields.get("url")})
    return out


def resolve(token):
    token = token.strip()
    if token.startswith("{"):
        return normalize_manual(json.loads(token))
    if re.match(r"^(https?://(dx\.)?doi\.org/|doi:)?10\.\d{4,9}/", token, re.I):
        return from_doi(token)
    if re.fullmatch(r"[0-9Xx\- ]{10,17}", token):
        return from_isbn(token)
    raise SystemExit(f"not a DOI, ISBN or JSON: {token[:40]}")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    style = "apa"
    if "--style" in sys.argv:
        style = sys.argv[sys.argv.index("--style") + 1]
        args = [a for a in args if a != style]
    if "--keys" in sys.argv:
        args = [a for a in args if a != sys.argv[sys.argv.index("--keys") + 1]]
    if len(args) < 2 or args[0] not in ("doi", "isbn", "manual", "batch", "bib"):
        print(__doc__); sys.exit(2)
    fmt = STYLES[style]
    if args[0] == "bib":
        if not Path(args[1]).exists():
            raise SystemExit(f"no such file: {args[1]}")
        metas = parse_bib(Path(args[1]).read_text(encoding="utf-8", errors="replace"))
        if "--keys" in sys.argv:
            want = sys.argv[sys.argv.index("--keys") + 1].split(",")
            missing = [k for k in want if k not in {m["key"] for m in metas}]
            if missing:
                print(f"! not in the .bib file: {', '.join(missing)}", file=sys.stderr)
            metas = [m for m in metas if m["key"] in want]
        if not metas:
            raise SystemExit("no entries found")
    elif args[0] == "batch":
        items = [l for l in open(args[1], encoding="utf-8").read().splitlines() if l.strip() and not l.startswith("#")]
        metas = [resolve(l) for l in items]
    else:
        metas = [normalize_manual(json.loads(args[1])) if args[0] == "manual" else resolve(args[1])]
    out = []
    for i, m in enumerate(metas, 1):
        out.append(fmt(m, i) if style in ("ieee", "vancouver") else fmt(m))
    if style not in ("ieee", "vancouver"):
        out.sort(key=lambda s: s.lower())          # APA and Chicago lists are alphabetical
    for line in out:
        print(line)
    if "--json" in sys.argv:
        print(json.dumps(metas, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    if any(a in ("-h", "--help") for a in sys.argv[1:]):
        print((__doc__ or "").strip())
        sys.exit(0)
    main()
