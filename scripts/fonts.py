#!/usr/bin/env python3
"""Fonts: pick a pairing, download it, make web + Office files, write CSS, embed in .docx.

  python3 fonts.py list
  python3 fonts.py pick --style 63                     # pairing suggested for a style id
  python3 fonts.py fetch --pair 1 --dest slides/fonts  # → woff2 for the deck, static TTF for Office
  python3 fonts.py css --pair 1 --dest slides/fonts --out slides/fonts.css
  python3 fonts.py embed-docx doc.docx --pair 1        # embed Regular+Bold of both families in the .docx
  python3 fonts.py install --pair 1                    # copy static TTFs to the user font folder
                                                       # (ask the user first; Word/PowerPoint need it)

Defaults (no network needed): Inter + Vazirmatn ship in ../assets/fonts.
Downloads are cached in ~/.cache/academic-presentation/fonts. Catalog: ../references/fonts.json.
Every family in the catalog is SIL OFL 1.1, so embedding and redistribution are allowed.
"""
import argparse
import json
import os
import platform
import re
import shutil
import sys
import urllib.parse
import urllib.request
import uuid
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOG = json.loads((ROOT / "references" / "fonts.json").read_text(encoding="utf-8"))
BUNDLED = ROOT / "assets" / "fonts"
CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "academic-presentation" / "fonts"
GOOGLE_RAW = f"https://raw.githubusercontent.com/google/fonts/{CATALOG.get('google_commit', 'main')}/ofl/"
LATIN_RANGE = "U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD"


def slug(name):
    return re.sub(r"[^A-Za-z0-9]+", "", name)


SCRIPT_OF_LANG = {"he": "hebrew", "yi": "hebrew"}
RTL_ARABIC = {"fa", "ar", "ur", "ps", "ckb", "ug", "sd", "ku"}


def spec_has_code(spec):
    """does a slides.json / doc.json hold a code slide or block?"""
    units = (spec or {}).get("slides") or (spec or {}).get("blocks") or []
    return any((u.get("layout") or u.get("type")) == "code" for u in units if isinstance(u, dict))


def resolve_pair(spec):
    """the font pair for a spec: its "font_pair", else the language's default (Hebrew → 11, others → 1).
    Warns when the pair's second family can't set the presentation language's script."""
    lang = str((spec or {}).get("lang") or "en").split("-")[0]
    pid = (spec or {}).get("font_pair") or CATALOG.get("lang_pairs", {}).get(lang, 1)
    need = SCRIPT_OF_LANG.get(lang, "arabic" if lang in RTL_ARABIC else None)
    if need and not (spec or {}).get("fonts"):
        p = pair(pid)
        have = CATALOG["families"][p.get("fa_body", p["fa"])]["script"]
        if have != need:
            better = CATALOG.get("lang_pairs", {}).get(lang, 1)
            print(f"! font pair {pid} has no {need} font for lang \"{lang}\": the text would fall back to a system "
                  f"font. Using pair {better}", file=sys.stderr)
            pid = better
    return int(pid)


def pair(pid):
    p = next((x for x in CATALOG["pairs"] if x["id"] == int(pid)), None)
    if not p:
        raise SystemExit(f"no pair {pid}; run: fonts.py list")
    return p


def families_of(p):
    """(latin, arabic_body, arabic_display)"""
    fa_body = p.get("fa_body", p["fa"])
    fa_display = p["fa"]
    return p["en"], fa_body, fa_display


# ---------- download ----------
def sha256(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download(url, dest, expect=None):
    """download into the cache through a .part file, then check the checksum (when the catalog has one) and
    that the file is a font; a broken or changed file is deleted, never cached"""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and (expect is None or sha256(dest) == expect):
        return dest
    part = dest.with_name(dest.name + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "academic-presentation-skill"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r, open(part, "wb") as f:
            shutil.copyfileobj(r, f)
        if expect and sha256(part) != expect:
            raise RuntimeError(f"checksum mismatch for {url}: the file changed upstream or arrived broken")
        from fontTools.ttLib import TTFont
        TTFont(part).close()                       # raises if it isn't a font (an HTML error page, a cut-off file)
    except BaseException:
        part.unlink(missing_ok=True)
        raise
    part.replace(dest)
    return dest


def source_files(family):
    """Return {'variable': path} or {'400': path, '700': path, ...} in the cache (downloading if needed)."""
    info = CATALOG["families"].get(family)
    if not info:
        raise SystemExit(f"unknown family {family}")
    bundled = BUNDLED / slug(family)
    if bundled.exists():
        files = {p.stem.split("-")[-1]: p for p in bundled.glob("*.ttf")}
        if "variable" in files or "400" in files:
            return files
    out = CACHE / slug(family)
    try:
        if "google" in info:
            path = info["google"]
            fname = path.split("/")[-1]
            local = download(GOOGLE_RAW + urllib.parse.quote(path), out / fname, info.get("sha256"))
            return {"variable" if "[" in fname else "400": local}
        sums = info.get("sha256") or {}
        return {w: download(u, out / u.split("/")[-1], sums.get(w)) for w, u in info["raw"].items()}
    except Exception as e:  # network or 404
        fb = info.get("fallback")
        if fb:
            print(f"! {family} download failed ({e}); using {fb}", file=sys.stderr)
            return source_files(fb)
        raise


# ---------- conversion ----------
def static_instance(var_path, weight, family, dest, web=False):
    """Pin every axis (wght=weight, others at default) and rename for Office's RIBBI model."""
    from fontTools.ttLib import TTFont
    from fontTools.varLib import instancer
    f = TTFont(var_path)
    if "fvar" in f:
        loc = {a.axisTag: a.defaultValue for a in f["fvar"].axes}
        wmin = min(a.minValue for a in f["fvar"].axes if a.axisTag == "wght") if "wght" in loc else weight
        wmax = max(a.maxValue for a in f["fvar"].axes if a.axisTag == "wght") if "wght" in loc else weight
        if "wght" in loc:
            loc["wght"] = max(wmin, min(wmax, weight))
        f = instancer.instantiateVariableFont(f, loc)
    style = "Bold" if weight >= 700 else "Regular"
    if web:                                          # one face per weight: name it by weight, keep its weight class
        style = {300: "Light", 400: "Regular", 500: "Medium", 600: "SemiBold", 700: "Bold"}.get(weight, f"W{weight}")
    name = f["name"]
    for nid in (1, 2, 3, 4, 6, 16, 17, 21, 22, 25):
        name.removeNames(nameID=nid)  # every platform, so no stale instance names survive
    name.setName(f"{family} {style}; academic-presentation", 3, 3, 1, 0x409)
    name.setName(family, 1, 3, 1, 0x409); name.setName(family, 1, 1, 0, 0)
    name.setName(style, 2, 3, 1, 0x409); name.setName(style, 2, 1, 0, 0)
    full = f"{family} {style}" if style != "Regular" else family
    name.setName(full, 4, 3, 1, 0x409); name.setName(full, 4, 1, 0, 0)
    ps = f"{slug(family)}-{style}"
    name.setName(ps, 6, 3, 1, 0x409); name.setName(ps, 6, 1, 0, 0)
    os2 = f["OS/2"]
    os2.usWeightClass = weight if web else (700 if style == "Bold" else 400)
    os2.fsSelection = (os2.fsSelection & ~0b1100001) | (0b100000 if style == "Bold" else 0b1000000)
    f["head"].macStyle = 1 if style == "Bold" else 0
    dest.parent.mkdir(parents=True, exist_ok=True)
    f.save(dest)
    return dest


def to_woff2(src, dest):
    from fontTools.ttLib import TTFont
    f = TTFont(src)
    f.flavor = "woff2"
    dest.parent.mkdir(parents=True, exist_ok=True)
    f.save(dest)
    return dest


def office_files(family):
    """Static Regular + Bold TTF for Word/PowerPoint (cached)."""
    src = source_files(family)
    out = CACHE / slug(family) / "office"
    res = {}
    for w, style in ((400, "Regular"), (700, "Bold")):
        dest = out / f"{slug(family)}-{style}.ttf"
        if not dest.exists():
            if "variable" in src:
                static_instance(src["variable"], w, family, dest)
            else:
                pick = src.get(str(w)) or src.get("400")
                static_instance(pick, w, family, dest)
        res[style] = dest
    return res


WEB_WEIGHTS = (300, 400, 500, 600, 700)


def web_files(family, dest_dir):
    """woff2 for the HTML deck and document, one static file per weight. Static, not variable: Chrome's PDF
    printer turns variable fonts into Type3 glyph drawings (no real font in the PDF), and static instances
    embed as fonts. Instances are cached. Returns [(weight, filename)]."""
    src = source_files(family)
    dest_dir.mkdir(parents=True, exist_ok=True)
    cache = CACHE / slug(family) / "web"
    out = []
    if "variable" in src:
        for w in WEB_WEIGHTS:
            name = f"{slug(family)}-{w}.woff2"
            cached = cache / name
            if not cached.exists():
                ttf = cache / f"{slug(family)}-{w}.ttf"
                static_instance(src["variable"], w, family, ttf, web=True)
                to_woff2(ttf, cached)
                ttf.unlink(missing_ok=True)
            if not (dest_dir / name).exists():
                shutil.copy2(cached, dest_dir / name)
            out.append((str(w), name))
    else:
        for w, p in sorted(src.items()):
            name = f"{slug(family)}-{w}.woff2"
            if not (dest_dir / name).exists():
                to_woff2(p, dest_dir / name)
            out.append((w, name))
    return out


# ---------- commands ----------
def cmd_list(a):
    for p in CATALOG["pairs"]:
        print(f'{p["id"]:>2}  {p["en"]:<18} + {p["fa"]:<15} {p["feel"]:<44} {p["best_for"]}')


def cmd_pick(a):
    pid = CATALOG["style_hints"].get(str(a.style), 1)
    print(json.dumps(pair(pid), ensure_ascii=False))


def cmd_fetch(a):
    p = pair(a.pair)
    dest = Path(a.dest)
    report = {"pair": p, "web": {}, "office": {}}
    for fam in dict.fromkeys(families_of(p)):
        report["web"][fam] = web_files(fam, dest)
        report["office"][fam] = {k: str(v) for k, v in office_files(fam).items()}
    print(json.dumps(report, ensure_ascii=False, indent=2))


def cmd_css(a):
    p = pair(a.pair)
    dest = Path(a.dest)
    latin, fa_body, fa_display = families_of(p)
    lines = [f"/* fonts.css — pair {p['id']}: {p['en']} + {p['fa']} ({p['feel']}) */"]
    for fam in dict.fromkeys((latin, fa_body, fa_display)):
        info = CATALOG["families"][fam]
        for weight, fname in web_files(fam, dest):
            rel = os.path.relpath(dest / fname, Path(a.out).parent if a.out else Path.cwd())
            ur = f"\n  unicode-range: {LATIN_RANGE};" if info["script"] == "latin" else ""
            lines.append(f'@font-face {{\n  font-family: "{fam}";\n  src: url("{rel}") format("woff2");\n'
                         f'  font-weight: {weight};\n  font-display: swap;{ur}\n}}')
    mono = CATALOG.get("mono")
    mono_stack = f'ui-monospace, "SF Mono", Menlo, "{fa_body}", monospace'
    if mono and getattr(a, "mono", False):           # only decks/documents with code carry the code face
        for weight, fname in web_files(mono, dest):
            rel = os.path.relpath(dest / fname, Path(a.out).parent if a.out else Path.cwd())
            lines.append(f'@font-face {{\n  font-family: "{mono}";\n  src: url("{rel}") format("woff2");\n'
                         f'  font-weight: {weight};\n  font-display: swap;\n}}')
        mono_stack = f'"{mono}", "{fa_body}", {mono_stack}'
    serif = " serif" if CATALOG["families"][latin].get("serif") else " sans-serif"
    # Latin face first with a Latin-only unicode-range: English words get the Latin face,
    # Persian/Arabic letters and digits fall through to the Arabic-script face.
    lines.append(":root {\n"
                 f'  --font-body: "{latin}", "{fa_body}", system-ui,{serif};\n'
                 f'  --font-display: "{latin}", "{fa_display}", system-ui,{serif};\n'
                 f'  --font-mono: {mono_stack};\n'
                 "}")
    css = "\n".join(lines) + "\n"
    if a.out:
        Path(a.out).write_text(css, encoding="utf-8")
        if not getattr(a, "quiet", False):
            print(f"wrote {a.out}")
    else:
        print(css)


def obfuscate(data, guid):
    key = bytes.fromhex(guid.strip("{}").replace("-", ""))[::-1]
    head = bytes(b ^ key[i % 16] for i, b in enumerate(data[:32]))
    return head + data[32:]


def cmd_embed_docx(a):
    """Embed Regular+Bold of each family into the .docx (Word's obfuscated-font format)."""
    p = pair(a.pair) if a.pair else None
    fams = list(dict.fromkeys(families_of(p))) if p else list(a.family or [])
    src = Path(a.docx)
    tmp = src.with_suffix(".embedding.docx")
    with zipfile.ZipFile(src) as zin:
        items = {n: zin.read(n) for n in zin.namelist()}
    mono = CATALOG.get("mono")
    if mono and mono not in fams and f'w:ascii="{mono}"'.encode() in items.get("word/document.xml", b""):
        fams.append(mono)                            # code blocks: their face travels with the file too
    ft = items["word/fontTable.xml"].decode("utf-8")
    rels_name = "word/_rels/fontTable.xml.rels"
    rels = items.get(rels_name, b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                     b'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"></Relationships>').decode("utf-8")
    n = len(re.findall(r"word/fonts/font\d+\.odttf", " ".join(items)))
    for fam in fams:
        files = office_files(fam)
        embeds = ""
        for style, tag in (("Regular", "embedRegular"), ("Bold", "embedBold")):
            n += 1
            guid = "{" + str(uuid.uuid4()).upper() + "}"
            rid = f"rIdF{n}"
            items[f"word/fonts/font{n}.odttf"] = obfuscate(files[style].read_bytes(), guid)
            rels = rels.replace("</Relationships>",
                                f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/font" '
                                f'Target="fonts/font{n}.odttf"/></Relationships>')
            embeds += f'<w:{tag} r:id="{rid}" w:fontKey="{guid}"/>'
        font_el = (f'<w:font w:name="{fam}"><w:charset w:val="00"/><w:family w:val="swiss"/>'
                   f'<w:pitch w:val="variable"/>{embeds}</w:font>')
        ft = re.sub(rf'<w:font w:name="{re.escape(fam)}">.*?</w:font>', "", ft, flags=re.S)
        ft = ft.replace("</w:fonts>", font_el + "</w:fonts>")
    if 'xmlns:r=' not in ft[:600]:
        ft = ft.replace("<w:fonts ", '<w:fonts xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" ', 1)
    items["word/fontTable.xml"] = ft.encode("utf-8")
    items[rels_name] = rels.encode("utf-8")
    ct = items["[Content_Types].xml"].decode("utf-8")
    if 'Extension="odttf"' not in ct:
        ct = ct.replace("<Default ", '<Default Extension="odttf" ContentType="application/vnd.openxmlformats-officedocument.obfuscatedFont"/><Default ', 1)
    items["[Content_Types].xml"] = ct.encode("utf-8")
    st = items["word/settings.xml"].decode("utf-8")
    if "embedTrueTypeFonts" not in st:
        # schema order: … zoom, removePersonalInformation, removeDateAndTime, doNotDisplayPageBoundaries,
        # displayBackgroundShape, print* …, embedTrueTypeFonts — so insert after the last of those present
        anchor = None
        for tag in ("w:printFormsData", "w:printFractionalCharacterWidth", "w:printPostScriptOverText",
                    "w:displayBackgroundShape", "w:doNotDisplayPageBoundaries", "w:removeDateAndTime",
                    "w:removePersonalInformation", "w:zoom", "w:view", "w:writeProtection"):
            m = re.search(rf"<{tag}\b[^>]*/>|<{tag}\b.*?</{tag}>", st, flags=re.S)
            if m:
                anchor = m.end(); break
        if anchor is None:
            anchor = re.search(r"<w:settings[^>]*>", st).end()
        st = st[:anchor] + "<w:embedTrueTypeFonts/>" + st[anchor:]
    items["word/settings.xml"] = st.encode("utf-8")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for name, data in items.items():
            zout.writestr(name, data)
    tmp.replace(src)
    print(f"embedded {', '.join(fams)} into {src}")


def cmd_install(a):
    p = pair(a.pair)
    system = platform.system()
    if system == "Darwin":
        target = Path.home() / "Library" / "Fonts"
    elif system == "Windows":
        target = Path(os.environ["LOCALAPPDATA"]) / "Microsoft" / "Windows" / "Fonts"
    else:
        target = Path.home() / ".local" / "share" / "fonts"
    target.mkdir(parents=True, exist_ok=True)
    for fam in dict.fromkeys(families_of(p) + ((CATALOG["mono"],) if CATALOG.get("mono") else ())):
        for f in office_files(fam).values():
            shutil.copy2(f, target / f.name)
            print(f"installed {f.name} → {target}")
    if system == "Windows":
        print("Windows: per-user fonts may also need registering; if Office does not list them, double-click each TTF → Install.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    s = sub.add_parser("pick"); s.add_argument("--style", type=int, required=True)
    s = sub.add_parser("fetch"); s.add_argument("--pair", default=1); s.add_argument("--dest", required=True)
    s = sub.add_parser("css"); s.add_argument("--pair", default=1); s.add_argument("--dest", required=True); s.add_argument("--out")
    s.add_argument("--mono", action="store_true", help="also bundle the code face (decks with code slides)")
    s = sub.add_parser("embed-docx"); s.add_argument("docx"); s.add_argument("--pair"); s.add_argument("--family", nargs="*")
    s = sub.add_parser("install"); s.add_argument("--pair", default=1)
    a = ap.parse_args()
    {"list": cmd_list, "pick": cmd_pick, "fetch": cmd_fetch, "css": cmd_css,
     "embed-docx": cmd_embed_docx, "install": cmd_install}[a.cmd](a)
