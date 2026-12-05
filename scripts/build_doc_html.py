#!/usr/bin/env python3
"""The document as HTML, printed to PDF by Chrome: no Word, no Office, no permission prompts.

  python3 build_doc_html.py doc.json out_dir [--pdf "<name>.pdf"]

Reads the same doc.json as build_docx.py (cover, toc, header, number_headings, blocks) and writes
out_dir/index.html with the deck's theme and fonts (A4, RTL or LTR). With --pdf it prints a tagged PDF in
two passes: the first finds the page of every heading, the second fills the contents page. Then run
accessible.py <pdf> --spec doc.json for clean bookmarks, language and reading direction.

Blocks: h1 h2 h3 p bullets numbers table note quote image diagram equation code keys qa glossary
references visual pagebreak. "visual": {"svg": "art/x.svg"} or {"image": "…", "credit": "…"}.
"chapters_on_new_page": true starts every h1 after the first on a new page; "keep_with_next": true on any
block keeps it on one page with the next block (chains of them stay together).
"""
import argparse
import html
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import diagrams as D  # noqa: E402
import markup as M  # noqa: E402
import fonts as F  # noqa: E402
import styles as S  # noqa: E402

ASSETS = HERE.parent / "assets"
ARABIC = re.compile(r"[؀-ۿ]")
RTL_SCRIPT = re.compile(r"[\u0590-\u05FF\uFB1D-\uFB4F\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")  # Hebrew + Arabic script: direction
def ltr_text(rtl, s):
    """an RTL document's paragraph written wholly in a Latin-script language (an English passage with its
    translation below): set left to right, digits as written"""
    return bool(rtl and M.latin_only(s))


DEFAULT_THEME = {"paper": "#FFFFFF", "raised": "#F1F4F7", "ink": "#19324D", "ink2": "#3E5468", "ink3": "#5C6B79",
                 "accent": "#2A9D8F", "accentInk": "#1F7A6F", "panel": "#19324D", "onPanel": "#FFFFFF",
                 "onPanel2": "#B9C4CF", "line": "#E3E7EB", "lineStrong": "#CCD3DA"}
TOC_TITLE = {"fa": "فهرست", "ar": "المحتويات", "en": "Contents"}


class Doc:
    def __init__(self, spec, base, out):
        self.spec, self.base, self.out = spec, base, out
        self.lang = spec.get("lang", "en")
        self.primary = self.lang.split("-")[0]
        self.rtl = self.primary in D.RTL
        self.ctx = D.Ctx(self.lang)
        th = spec.get("theme")
        if isinstance(th, str):
            if not (base / th).exists():
                raise SystemExit(f"theme file not found: {base / th}. Make it with styles.py theme --style N "
                                 f"--out-json {th}, or remove \"theme\" from the spec")
            th = json.loads((base / th).read_text(encoding="utf-8"))
        self.theme = {**DEFAULT_THEME, **(S.print_theme(th) or {})}      # dark styles print on light paper
        self.headings = []          # (level, id, text) for the contents page and the page-number pass

    # ---------- text ----------
    def t(self, s):
        s = str(s if s is not None else "")
        if ARABIC.search(s) and self.primary in D.NATIVE and self.spec.get("digits", "native") == "native":
            s = self.ctx.n(s)
        if self.rtl and RTL_SCRIPT.search(s):
            s = "".join(f"<bdi>{html.escape(p)}</bdi>" if latin else html.escape(p) for p, latin in D.bidi_runs(s))
        else:
            s = html.escape(s)
        s = D.keep_ranges(s)            # «۵۵–۷۲.» never breaks at the dash or before the period
        s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
        s = M.sup_html(s)                                       # **term**^1, x^{2} (markup.py)
        return re.sub(r"(?<![*\w])\*([^*\s][^*]*?)\*(?![*\w])", r"<i>\1</i>", s)

    def asset(self, rel):
        src = (self.base / rel).resolve()
        if not src.exists():
            print(f"! missing file {rel}", file=sys.stderr)
            return ""
        dst = self.out / "media" / src.name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        return f"media/{src.name}"

    # ---------- pieces ----------
    def cover(self):
        c = self.spec.get("cover")
        if not c:
            return ""
        top = f'<div class="top">{self.t(c["top_line"])}</div>' if c.get("top_line") else ""
        logo = f'<img src="{self.asset(c["logo"])}" alt="{html.escape(c.get("institute", "logo"))}">' if c.get("logo") else ""
        inst = ""
        if logo or c.get("institute"):
            inst = (f'<div class="inst">{logo}<strong>{self.t(c.get("institute", ""))}</strong>'
                    f'<span>{self.t(c.get("faculty", ""))}</span></div>')
        facts = "".join(f"<dt>{self.t(k)}</dt><dd>{self.t(v)}</dd>" for k, v in c.get("facts", []))
        return (f'<section class="cover">{top}{inst}<div class="main">'
                f'<div class="kicker">{self.t(c.get("kicker", ""))}</div>'
                f'<h1 class="title" data-skip="1">{self.t(c.get("title", ""))}</h1>'
                f'<div class="subtitle">{self.t(c.get("subtitle", ""))}</div><div class="rule"></div>'
                f'<div class="source">{self.t(c.get("source_line", ""))}</div></div>'
                f'<dl>{facts}</dl><div class="date">{self.t(c.get("date", ""))}</div></section>')

    def toc(self, pages):
        if not self.spec.get("toc"):
            return ""
        depth = self.spec["toc"].get("depth", 2)
        rows = ""
        for i, (level, hid, text) in enumerate(self.headings):
            if level > depth:
                continue
            pg = self.ctx.n(pages[i]) if pages and i < len(pages) and pages[i] else ""
            rows += (f'<li class="l{level}"><a href="#{hid}">{text}</a><span class="dots"></span>'
                     f'<span class="pg">{pg}</span></li>')
        title = self.spec["toc"].get("title") or TOC_TITLE.get(self.primary, "Contents")
        return f'<section class="toc"><h2 data-skip="1">{self.t(title)}</h2><ol>{rows}</ol></section>'

    def visual(self, v):
        if isinstance(v, str):
            v = {"svg": v} if v.lower().endswith(".svg") else {"image": v}
        cap = f"<figcaption>{self.t(v['caption'])}</figcaption>" if v.get("caption") else ""
        if v.get("svg"):
            import illustration as I
            return f'<figure class="illus">{I.inline(self.base / v["svg"], v.get("alt", ""))}{cap}</figure>'
        credit = f'<div class="credit">{self.t(v["credit"])}</div>' if v.get("credit") else ""
        return (f'<figure class="photo"><img src="{self.asset(v["image"])}" alt="{html.escape(v.get("alt", ""))}">'
                f'{credit}{cap}</figure>')

    def blocks(self):
        out, n1, n2, first_h1 = [], 0, 0, True
        number = self.spec.get("number_headings")
        spans = []
        for b in self.spec.get("blocks", []):
            spans.append((len(out), b))
            t = b["type"]
            if t in ("h1", "h2", "h3"):
                level = int(t[1])
                prefix = ""
                if level == 1:
                    n1, n2 = n1 + 1, 0
                    prefix = f"{self.ctx.n(n1)}." if number else ""
                elif level == 2:
                    n2 += 1
                    prefix = f"{self.ctx.n(n1)}-{self.ctx.n(n2)}." if number else ""
                hid = f"h{len(self.headings) + 1}"
                label = (f'<span class="hn">{prefix}</span>' if prefix else "") + self.t(b["text"])
                if level <= 2:
                    self.headings.append((level, hid, label))
                cls = (' class="new-page"' if level == 1 and not first_h1
                       and b.get("new_page", self.spec.get("chapters_on_new_page", False)) else "")
                if level == 1:
                    first_h1 = False
                out.append(f'<h{level} id="{hid}"{cls}>{label}</h{level}>')
            elif t == "p":
                d = ' dir="ltr"' if ltr_text(self.rtl, b["text"]) else ""
                out.append(f'<p{d}{"" if b.get("justify", True) else " class=left"}>{self.t(b["text"])}</p>')
            elif t in ("bullets", "numbers"):
                tag, cls = ("ul", "b") if t == "bullets" else ("ol", "n")
                out.append(f'<{tag} class="{cls}">' + "".join(
                    f'<li{" dir=ltr" if ltr_text(self.rtl, i) else ""}>{self.t(i)}</li>' for i in b["items"]) + f"</{tag}>")
            elif t == "table":
                head = "".join(f"<th>{self.t(h)}</th>" for h in b.get("header", []))
                rows = "".join("<tr>" + "".join(f"<td>{self.t(c)}</td>" for c in r) + "</tr>" for r in b["rows"])
                cap = f"<figcaption>{self.t(b['caption'])}</figcaption>" if b.get("caption") else ""
                out.append(f'<figure><table class="t"><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>{cap}</figure>')
            elif t == "note":
                lab = f'<span class="label">{self.t(b["label"])}</span>' if b.get("label") else ""
                out.append(f'<div class="note">{lab}{self.t(b["text"])}</div>')
            elif t == "quote":
                q = ("«{}»" if self.primary == "fa" else "“{}”").format(b["text"])
                cite = f"<cite>{self.t(b['cite'])}</cite>" if b.get("cite") else ""
                out.append(f"<blockquote>{self.t(q)}{cite}</blockquote>")
            elif t == "image":
                cap = f"<figcaption>{self.t(b['caption'])}</figcaption>" if b.get("caption") else ""
                out.append(f'<figure class="img"><img src="{self.asset(b["path"])}" alt="{html.escape(b.get("alt") or b.get("caption", ""))}">{cap}</figure>')
            elif t == "diagram":
                from build_docx import diagram_alt
                dg = D.render(b["diagram"], self.lang, 1000, b.get("height", 420))
                cap = f"<figcaption>{self.t(b['caption'])}</figcaption>" if b.get("caption") else ""
                label = html.escape(b.get("alt") or diagram_alt(b["diagram"]))
                out.append(f'<figure class="dgm"><div class="dgwrap" role="img" aria-label="{label}">{dg}</div>{cap}</figure>')
            elif t == "equation":
                import mathrender as M
                lines = b["tex"] if isinstance(b["tex"], list) else [b["tex"]]
                for tex in lines + [w[0] for w in b.get("where", [])]:
                    err = M.check(tex)
                    if err:
                        raise SystemExit(f"equation cannot be typeset: {tex!r}: {err}")
                eqs = "".join(M.svg(x, self.theme["ink"], 26) for x in lines)
                num = f'<span class="eqn">({self.ctx.n(b["number"])})</span>' if b.get("number") else ""
                out.append(f'<figure class="eq"><div class="eqs">{eqs}</div>{num}</figure>')
                if b.get("where"):
                    rows = "".join(f"<dt>{M.svg(s, self.theme['ink'], 18)}</dt><dd>{self.t(m)}</dd>" for s, m in b["where"])
                    out.append(f'<dl class="where">{rows}</dl>')
            elif t == "code":
                cap = f"<figcaption>{self.t(b['caption'])}</figcaption>" if b.get("caption") else ""
                out.append(f'<figure><pre class="code">{html.escape(str(b["code"]).rstrip())}</pre>{cap}</figure>')
            elif t == "keys":
                out.append('<ol class="keys">' + "".join(f"<li><span>{self.t(i)}</span></li>" for i in b["items"]) + "</ol>")
            elif t == "qa":
                out.append('<dl class="qa">' + "".join(f"<dt>{self.t(i['q'])}</dt><dd>{self.t(i.get('a', ''))}</dd>"
                                                       for i in b["items"]) + "</dl>")
            elif t == "glossary":
                out.append('<table class="gloss">' + "".join(f"<tr><td>{self.t(a)}</td><td>{html.escape(str(o))}</td></tr>"
                                                         for a, o in b["items"]) + "</table>")
            elif t == "references":
                out.append('<ol class="refs">' + "".join(f'<li dir="auto">{self.t(r)}</li>' for r in b["items"]) + "</ol>")
            elif t == "visual":
                out.append(self.visual(b.get("visual") or b))
            elif t == "pagebreak":
                out.append('<div class="pb"></div>')
            else:
                raise SystemExit(f"unknown block type: {t}")
        # one chunk per block; "keep_with_next": true keeps a block on one page with the next (text + its figure)
        starts = [st for st, _ in spans] + [len(out)]
        chunks = ["".join(out[starts[k]:starts[k + 1]]) for k in range(len(spans))]
        flags = [bool(bb.get("keep_with_next")) for _, bb in spans]
        for k in range(len(chunks) - 2, -1, -1):
            if flags[k]:
                chunks[k] = '<div class="keep">' + chunks[k] + chunks[k + 1] + "</div>"
                del chunks[k + 1]; del flags[k + 1]
        out = [c for c in chunks if c]
        # a heading never ends a page: keep it with the block that follows (Chrome ignores break-after: avoid)
        kept, i = [], 0
        while i < len(out):
            if re.match(r"<h[123]\b", out[i]) and i + 1 < len(out) and not re.match(r"<h1\b", out[i + 1]):
                j = i + 1
                if re.match(r"<h[23]\b", out[j]) and j + 1 < len(out):
                    j += 1
                cls = ' class="keep new-page"' if 'class="new-page"' in out[i] else ' class="keep"'
                kept.append(f"<div{cls}>" + "".join(out[i:j + 1]).replace(' class="new-page"', "") + "</div>")
                i = j + 1
            else:
                kept.append(out[i])
                i += 1
        return "\n".join(kept)

    def page_css(self):
        header = str(self.spec.get("header", "")).replace("\\", "").replace('"', "'")
        style = {"fa": "persian", "ur": "persian", "ps": "persian", "ar": "arabic-indic"}.get(self.primary, "decimal")
        return (f'@page {{ size: A4; margin: 22mm 20mm 24mm; '
                f'@top-center {{ content: "{header}"; font: 400 8.5pt var(--font-body); color: {self.theme["ink3"]}; }} '
                f'@bottom-center {{ content: counter(page, {style}); font: 400 9.5pt var(--font-body); color: {self.theme["ink3"]}; }} }} '
                f'@page :first {{ @top-center {{ content: none; }} @bottom-center {{ content: none; }} }}')

    def write(self, pages=None):
        self.out.mkdir(parents=True, exist_ok=True)
        self.headings = []
        body = self.blocks()                       # first: collects the headings for the contents page
        F.cmd_css(argparse.Namespace(quiet=True, pair=F.resolve_pair(self.spec), dest=str(self.out / "fonts"),
                                     out=str(self.out / "fonts.css"), mono=F.spec_has_code(self.spec)))
        kit = (ASSETS / "html-deck" / "style.css").read_text(encoding="utf-8")
        kit = kit[kit.index("/* ---------- diagram kit"):]           # diagrams, equations, illustrations
        (self.out / "doc.css").write_text((ASSETS / "doc" / "doc.css").read_text(encoding="utf-8"), encoding="utf-8")
        title = re.sub(r"\*\*", "", str(self.spec.get("cover", {}).get("title", "")))
        page = (f'<!doctype html><html lang="{self.lang}" dir="{"rtl" if self.rtl else "ltr"}"><head><meta charset="utf-8">'
                f"<title>{html.escape(title)}</title>"
                f'<link rel="stylesheet" href="fonts.css"><style>{S.theme_css(self.theme)}</style>'
                f"<style>{kit}</style><link rel=\"stylesheet\" href=\"doc.css\"><style>{self.page_css()}</style></head>"
                f"<body>{self.cover()}{self.toc(pages)}<main>{body}</main></body></html>")
        (self.out / "index.html").write_text(page, encoding="utf-8")
        return self.out / "index.html"


def chrome_pdf(index, pdf):
    from export_slides import browser
    exe = browser()
    if not exe:
        raise SystemExit("no Chrome/Chromium/Edge: open index.html in a browser and use Print → Save as PDF")
    pdf.unlink(missing_ok=True)
    subprocess.run([exe, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--export-tagged-pdf",
                    "--generate-pdf-document-outline", "--virtual-time-budget=8000", f"--print-to-pdf={pdf}",
                    index.as_uri()], capture_output=True, timeout=180)
    if not pdf.exists():
        raise SystemExit("PDF export failed")


def heading_pages(pdf, n):
    """pages of the document's h1/h2 headings, in order, from Chrome's outline (cover/contents titles skipped)"""
    try:
        import pymupdf as fitz
    except ImportError:
        import fitz
    toc = fitz.open(pdf).get_toc()
    return [p for _, _, p in toc][-n:] if n else []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec"); ap.add_argument("out"); ap.add_argument("--pdf")
    a = ap.parse_args()
    sp = Path(a.spec).resolve()
    doc = Doc(json.loads(sp.read_text(encoding="utf-8")), sp.parent, Path(a.out).resolve())
    index = doc.write()
    if not a.pdf:
        print(f"wrote {index}")
        return
    pdf = Path(a.pdf).resolve()
    chrome_pdf(index, pdf)
    if doc.spec.get("toc"):
        n = len(doc.headings)
        pages = heading_pages(pdf, n)
        if len(pages) == n:
            doc.write(pages)
            chrome_pdf(index, pdf)
        else:
            print(f"! contents page left without numbers ({len(pages)} of {n} headings found)", file=sys.stderr)
    print(f"wrote {index} and {pdf} ({'RTL' if doc.rtl else 'LTR'}); next: accessible.py {pdf.name} --spec {sp.name}")


if __name__ == "__main__":
    main()
