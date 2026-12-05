#!/usr/bin/env python3
"""Build the presentation document (.docx) from a JSON spec, in either text direction.

  python3 build_docx.py spec.json out.docx

Spec (all keys optional except blocks):
{
  "lang": "fa",                       # BCP-47; sets direction: fa/ar/he/ur/ps/ckb/ug/yi/dv/sd → RTL
  "theme": "theme.json",              # from styles.py theme --out-json (colors); omitted → neutral navy
  "font_pair": 1,                     # id from references/fonts.json (default 1 = Inter + Vazirmatn)
  "fonts": {"latin": "Inter", "arabic": "Vazirmatn"},   # or set families directly
  "template": "source/template.docx",  # optional: the faculty's Word template (its styles, page setup,
                                       # header/footer stay; we add direction and the Arabic-script font)
  # After building, embed the fonts so the file opens right anywhere:
  #   python3 fonts.py embed-docx out.docx --pair 1
  "digits": "native",                 # "native" (۰۱۲ for fa, ٠١٢ for ar) or "latin"
  "page": {"size": "A4", "border": false, "margins_cm": 2},
  "header": "short running title",    # shown from page 2
  "number_headings": false,           # true → 1. / 1-1. prefixes
  "chapters_on_new_page": false,      # true → every h1 after the first starts a new page ("new_page" on one h1)
  "toc": {"title": "Contents", "depth": 2},
  "cover": {"top_line": "In the name of God", "logo": "logo.png", "institute": "", "faculty": "",
            "kicker": "Class presentation", "title": "", "subtitle": "", "source_line": "",
            "facts": [["Presenter", "Name"], ["Instructor", "Dr. Name"]], "date": ""},
  "blocks": [
    {"type": "h1|h2|h3", "text": "…"},
    {"type": "p", "text": "Text with **bold**"},
    {"type": "bullets", "items": ["…"]},       {"type": "numbers", "items": ["…"]},
    {"type": "table", "header": ["…"], "rows": [["…"]], "caption": "…", "widths": [3, 7]},
    {"type": "note", "label": "Presenter's note", "text": "…"},
    {"type": "quote", "text": "…", "cite": "…"},
    {"type": "image", "path": "fig.png", "width_cm": 12, "caption": "…"},
    {"type": "diagram", "diagram": {"kind": "matrix", …}, "caption": "…"},   # same kit as the slides
    {"type": "keys", "items": ["…"]},          # numbered key messages
    {"type": "qa", "items": [{"q": "…", "a": "…"}]},
    {"type": "glossary", "items": [["term", "original term"]]},
    {"type": "references", "items": ["…"]},
    {"type": "pagebreak"}
  ]
  Any block may carry "keep_with_next": true: it stays on one page with the block after it (the text
  that introduces a figure, kept with the figure). A picture always stays with its caption.
}
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fonts as F  # noqa: E402
import markup as M  # noqa: E402

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

RTL_LANGS = {"fa", "ar", "he", "ur", "ps", "ckb", "ug", "yi", "dv", "sd", "ku-arab"}
BIDI_TAG = {"fa": "fa-IR", "ar": "ar-SA", "he": "he-IL", "ur": "ur-PK", "ps": "ps-AF"}
NATIVE_DIGITS = {"fa": "۰۱۲۳۴۵۶۷۸۹", "ur": "۰۱۲۳۴۵۶۷۸۹", "ps": "۰۱۲۳۴۵۶۷۸۹", "ar": "٠١٢٣٤٥٦٧٨٩"}
ARABIC_SCRIPT = re.compile(r"[؀-ۿ]")
RTL_SCRIPT = re.compile(r"[\u0590-\u05FF\uFB1D-\uFB4F\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")  # Hebrew + Arabic script: direction

DEFAULT_THEME = {"room": "#132A40", "paper": "#FFFFFF", "raised": "#F1F4F7", "ink": "#19324D", "ink2": "#3E5468",
                 "ink3": "#5C6B79", "accent": "#2A9D8F", "accentInk": "#1F7A6F", "panel": "#19324D",
                 "onPanel": "#FFFFFF", "onPanel2": "#B9C4CF", "line": "#E3E7EB", "lineStrong": "#CCD3DA", "radius": 20}


def resolve_fonts(spec):
    """(latin, arabic) for body and for headings, from font_pair or explicit fonts."""
    cat = json.loads((Path(__file__).resolve().parent.parent / "references" / "fonts.json").read_text(encoding="utf-8"))
    pair = next((p for p in cat["pairs"] if p["id"] == int(F.resolve_pair(spec))), cat["pairs"][0])
    f = spec.get("fonts", {})
    latin = f.get("latin", f.get("body", pair["en"]))
    arabic = f.get("arabic", f.get("body", pair.get("fa_body", pair["fa"])))
    h_arabic = f.get("heading_arabic", pair["fa"] if "fonts" not in spec else arabic)
    return (latin, arabic), (f.get("heading_latin", latin), h_arabic)


def set_rfonts(rf, fonts):
    latin, arabic = fonts
    for k in ("w:ascii", "w:hAnsi", "w:eastAsia"):
        rf.set(qn(k), latin)
    rf.set(qn("w:cs"), arabic)


def diagram_alt(d):
    """a readable description of a diagram spec, for alt text"""
    kind = d.get("kind", "diagram")
    names = [i.get("title") or i.get("label") or "" for i in d.get("items", []) + d.get("cells", []) + d.get("levels", []) + d.get("sets", []) + d.get("points", [])]
    if d.get("root"):
        names = [d["root"].get("title", "")] + [c.get("title", "") for c in d["root"].get("children", [])]
    return f"{kind}: " + ", ".join(n for n in names if n)[:220]


def hexc(h):
    return h.lstrip("#").upper()


class Builder:
    def __init__(self, spec, base_dir):
        self.spec = spec
        self.base = base_dir
        self.lang = spec.get("lang", "en")
        self.primary = self.lang.split("-")[0]
        self.rtl = self.primary in RTL_LANGS
        t = spec.get("theme")
        if isinstance(t, str):
            if not (base_dir / t).exists():
                raise SystemExit(f"theme file not found: {base_dir / t}. Make it with styles.py theme --style N "
                                 f"--out-json {t}, or remove \"theme\" from the spec")
            t = json.loads((base_dir / t).read_text(encoding="utf-8"))
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import styles as S
        self.t = {**DEFAULT_THEME, **(S.print_theme(t) or {})}      # dark styles print on light paper
        self.font, self.hfont = resolve_fonts(spec)
        self.digits = NATIVE_DIGITS.get(self.primary) if spec.get("digits", "native") == "native" else None
        self.tpl = spec.get("template")
        if self.tpl:
            self.doc = Document(str(base_dir / self.tpl))
            body = self.doc.element.body
            for el in list(body):                    # empty the body, keep the final sectPr (page setup, header refs)
                if el.tag != qn("w:sectPr"):
                    body.remove(el)
            if not spec.get("theme"):
                sys.path.insert(0, str(Path(__file__).resolve().parent))
                import template as TPL
                try:
                    self.t = {**DEFAULT_THEME, **TPL.template_theme(str(base_dir / self.tpl))}
                except SystemExit:
                    pass
        else:
            self.doc = Document()
        self.heading_counter = [0, 0, 0]

    # ---------- text helpers ----------
    def localize(self, s):
        s = str(s)
        # native digits in Arabic-script text, and in number-only text (times, counts) of an RTL document
        if self.digits and (ARABIC_SCRIPT.search(s) or (self.rtl and not re.search(r"[A-Za-z]", s))):
            s = re.sub(r"\d", lambda m: self.digits[int(m.group())], s)
            if self.primary in ("fa", "ur", "ps"):
                s = re.sub(r"(?<=[۰-۹])\.(?=[۰-۹])", "٫", s)        # Persian decimal separator
        return s

    def num(self, n):
        s = str(n)
        return re.sub(r"\d", lambda m: self.digits[int(m.group())], s) if self.digits else s

    def set_bidi(self, p):
        if self.rtl:
            pPr = p._p.get_or_add_pPr()
            if pPr.find(qn("w:bidi")) is None:
                pPr.insert(0, OxmlElement("w:bidi"))

    def run_fonts(self, run, font, size=None, color=None, bold=None):
        rPr = run._r.get_or_add_rPr()
        rf = rPr.find(qn("w:rFonts"))
        if rf is None:
            rf = OxmlElement("w:rFonts")
            rPr.insert(0, rf)
        if self.tpl:
            rf.set(qn("w:cs"), font[1])               # Latin text keeps the template's font
        else:
            set_rfonts(rf, font)
        if self.rtl:
            rPr.append(OxmlElement("w:rtl"))
        if size:
            run.font.size = Pt(size)
            szcs = OxmlElement("w:szCs"); szcs.set(qn("w:val"), str(int(size * 2))); rPr.append(szcs)
        if color:
            run.font.color.rgb = RGBColor.from_string(hexc(color))
        if bold:
            run.bold = True
            rPr.append(OxmlElement("w:bCs"))

    def alt(self, run, text):
        """alt text on the picture just added to this run (Word's descr), exported to tagged PDFs"""
        for dp in run._r.iter(qn("wp:docPr")):
            dp.set("descr", str(text or "")[:250])
            dp.set("title", str(text or "")[:80])

    def ltr_run(self, run):
        rPr = run._r.get_or_add_rPr()
        for el in rPr.findall(qn("w:rtl")):
            rPr.remove(el)
        off = OxmlElement("w:rtl"); off.set(qn("w:val"), "0"); rPr.append(off)

    def full_width(self, tbl, fractions):
        usable = 21 - 2 * self.spec.get("page", {}).get("margins_cm", 2.2)
        total = sum(fractions)
        for row in tbl.rows:
            for j, f in enumerate(fractions):
                row.cells[j].width = Cm(usable * f / total)

    def is_ltr(self, text):
        """an RTL document's paragraph written wholly in a Latin-script language: left to right, digits as written"""
        text = str(text or "")
        return bool(self.rtl and M.latin_only(text))

    def set_ltr(self, p):
        """explicitly left to right (the RTL document's styles carry bidi)"""
        pPr = p._p.get_or_add_pPr()
        for el in pPr.findall(qn("w:bidi")):
            pPr.remove(el)
        off = OxmlElement("w:bidi"); off.set(qn("w:val"), "0"); pPr.insert(0, off)

    def para(self, text="", style=None, size=None, color=None, bold=False, align=None,
             before=None, after=None, font=None, line=None, auto_dir=False):
        p = self.doc.add_paragraph(style=style)
        ltr = auto_dir and self.is_ltr(text)
        if ltr:
            self.set_ltr(p)
        else:
            self.set_bidi(p)
        if align == "center":
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif align == "justify":
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        pf = p.paragraph_format
        if before is not None: pf.space_before = Pt(before)
        if after is not None: pf.space_after = Pt(after)
        if line: pf.line_spacing = line
        before = len(p.runs)
        self.add_runs(p, text, size=size, color=color, bold=bold, font=font, localize=not ltr)
        if ltr:
            for r in p.runs[before:]:
                self.ltr_run(r)
        return p

    def add_runs(self, p, text, size=None, color=None, bold=False, font=None, localize=True):
        """**bold**, *italic* (titles in references), and superscripts: **term**^1 or x^{2}"""
        for part, b, it, sup in M.runs(self.localize(text) if localize else str(text)):       # markup.py
            r = p.add_run(part)
            self.run_fonts(r, font or self.font, size, color or (self.t["ink"] if b else None), bold or b)
            if it:
                r.italic = True
            if sup:
                r.font.superscript = True

    # ---------- document setup ----------
    def setup_template(self):
        """keep the template's look; add only what direction and script need"""
        d = self.doc
        sec = d.sections[-1]
        if self.rtl and sec._sectPr.find(qn("w:bidi")) is None:
            sec._sectPr.append(OxmlElement("w:bidi"))
        rpr_default = d.styles.element.find(qn("w:docDefaults")).find(qn("w:rPrDefault")).find(qn("w:rPr"))
        rf = rpr_default.find(qn("w:rFonts"))
        if rf is None:
            rf = OxmlElement("w:rFonts"); rpr_default.insert(0, rf)
        for k in list(rf.attrib):
            if k.endswith("cstheme"):
                del rf.attrib[k]
        rf.set(qn("w:cs"), self.font[1])               # the template's Latin font stays; Arabic script gets ours
        if self.rtl:
            lang = rpr_default.find(qn("w:lang"))
            if lang is None:
                lang = OxmlElement("w:lang"); rpr_default.append(lang)
            lang.set(qn("w:bidi"), BIDI_TAG.get(self.primary, self.lang))
            if rpr_default.find(qn("w:rtl")) is None:
                rpr_default.append(OxmlElement("w:rtl"))
            for name in ("Normal", "Title", "Heading 1", "Heading 2", "Heading 3", "List Bullet"):
                try:
                    st = d.styles[name]
                except KeyError:
                    continue
                pPr = st.element.get_or_add_pPr()
                if pPr.find(qn("w:bidi")) is None:
                    pPr.insert(0, OxmlElement("w:bidi"))
                r = st.element.get_or_add_rPr()
                srf = r.find(qn("w:rFonts"))
                if srf is not None:
                    for k in list(srf.attrib):
                        if k.endswith("cstheme"):
                            del srf.attrib[k]
                    srf.set(qn("w:cs"), self.hfont[1] if name != "Normal" else self.font[1])

    def setup(self):
        if self.tpl:
            return self.setup_template()
        d = self.doc
        page = self.spec.get("page", {})
        sec = d.sections[0]
        if page.get("size", "A4") == "A4":
            sec.page_width, sec.page_height = Cm(21), Cm(29.7)
        m = Cm(page.get("margins_cm", 2.2))
        sec.left_margin = sec.right_margin = m
        sec.top_margin, sec.bottom_margin = Cm(2.2), Cm(2)
        sec.different_first_page_header_footer = True
        if self.rtl:
            sec._sectPr.append(OxmlElement("w:bidi"))

        # docDefaults: one font for every script, direction, language
        styles = d.styles.element
        rpr_default = styles.find(qn("w:docDefaults")).find(qn("w:rPrDefault")).find(qn("w:rPr"))
        for el in list(rpr_default):
            if el.tag in (qn("w:rFonts"), qn("w:lang")):
                rpr_default.remove(el)
        rf = OxmlElement("w:rFonts")
        set_rfonts(rf, self.font)
        rpr_default.insert(0, rf)
        lang = OxmlElement("w:lang")
        lang.set(qn("w:val"), "en-US")
        if self.rtl:
            lang.set(qn("w:bidi"), BIDI_TAG.get(self.primary, self.lang))
            rpr_default.append(OxmlElement("w:rtl"))
        else:
            lang.set(qn("w:val"), self.lang if "-" in self.lang else {"en": "en-US"}.get(self.lang, self.lang))
        rpr_default.append(lang)

        normal = d.styles["Normal"]
        normal.font.size = Pt(11.5)
        normal.font.color.rgb = RGBColor.from_string(hexc(self.t["ink"]))
        normal.paragraph_format.space_after = Pt(6)
        normal.paragraph_format.line_spacing = 1.5 if self.rtl else 1.3
        self._style_cs_size(normal, 11.5)

        sizes = {"Heading 1": 17, "Heading 2": 13.5, "Heading 3": 12, "Title": 26}
        colors = {"Heading 1": self.t["ink"], "Heading 2": self.t["accentInk"], "Heading 3": self.t["ink"], "Title": self.t["ink"]}
        for name, size in sizes.items():
            st = d.styles[name]
            rPr = st.element.get_or_add_rPr()
            for el in list(rPr):
                if el.tag in (qn("w:rFonts"), qn("w:i"), qn("w:iCs"), qn("w:color"), qn("w:sz"), qn("w:szCs")):
                    rPr.remove(el)
            rf = OxmlElement("w:rFonts")
            set_rfonts(rf, self.hfont)
            rPr.insert(0, rf)
            st.font.size = Pt(size)
            st.font.bold = True
            st.font.color.rgb = RGBColor.from_string(hexc(colors[name]))
            self._style_cs_size(st, size)
            b = OxmlElement("w:bCs"); rPr.append(b)
            pf = st.paragraph_format
            pf.space_before = Pt({"Heading 1": 20, "Heading 2": 14, "Heading 3": 10, "Title": 0}[name])
            pf.space_after = Pt({"Heading 1": 8, "Heading 2": 6, "Heading 3": 4, "Title": 6}[name])
            pf.keep_with_next = True
            if self.rtl:
                st.element.get_or_add_pPr().insert(0, OxmlElement("w:bidi"))
        # Heading 1 gets a hairline rule under it
        pPr = d.styles["Heading 1"].element.get_or_add_pPr()
        bdr = OxmlElement("w:pBdr")
        bottom = OxmlElement("w:bottom")
        for k, v in (("w:val", "single"), ("w:sz", "6"), ("w:space", "4"), ("w:color", hexc(self.t["lineStrong"]))):
            bottom.set(qn(k), v)
        bdr.append(bottom)
        pPr.append(bdr)

        if page.get("border"):
            borders = OxmlElement("w:pgBorders")
            borders.set(qn("w:offsetFrom"), "page")
            for side, val in (("top", "thickThinMediumGap"), ("left", "thickThinMediumGap"),
                              ("bottom", "thinThickMediumGap"), ("right", "thinThickMediumGap")):
                e = OxmlElement(f"w:{side}")
                for k, v in (("w:val", val), ("w:sz", "18"), ("w:space", "24"), ("w:color", hexc(self.t["ink"]))):
                    e.set(qn(k), v)
                borders.append(e)
            sec._sectPr.append(borders)

    def _style_cs_size(self, st, size):
        rPr = st.element.get_or_add_rPr()
        szcs = OxmlElement("w:szCs"); szcs.set(qn("w:val"), str(int(size * 2))); rPr.append(szcs)

    def header_footer(self):
        if self.tpl:
            return                                    # the template's header and footer stay as they are
        sec = self.doc.sections[0]
        title = self.spec.get("header")
        if title:
            hp = sec.header.paragraphs[0]
            self.set_bidi(hp)
            self.add_runs(hp, title, size=9, color=self.t["ink3"])
        fp = sec.footer.paragraphs[0]
        self.set_bidi(fp)
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = fp.add_run()
        self.run_fonts(r, self.font, 9, self.t["ink3"])
        for kind, text in (("begin", None), (None, "PAGE"), ("end", None)):
            if kind:
                fc = OxmlElement("w:fldChar"); fc.set(qn("w:fldCharType"), kind); r._r.append(fc)
            else:
                it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = text; r._r.append(it)

    # ---------- cover ----------
    def cover(self):
        c = self.spec.get("cover")
        if not c:
            return
        if c.get("top_line"):
            self.para(c["top_line"], size=12, color=self.t["ink3"], align="center", after=18)
        logo = c.get("logo")
        if logo and (self.base / logo).exists():
            p = self.doc.add_paragraph(); self.set_bidi(p)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r = p.add_run(); r.add_picture(str(self.base / logo), height=Cm(3.2))
            self.alt(r, c.get("logo_alt") or (f"{c.get('institute')} logo" if c.get("institute") else "logo"))
        if c.get("institute"):
            self.para(c["institute"], size=14, bold=True, align="center", before=6, after=0)
        if c.get("faculty"):
            self.para(c["faculty"], size=11, color=self.t["ink3"], align="center", after=0)
        self.para("", after=60)
        if c.get("kicker"):
            self.para(c["kicker"], size=12, color=self.t["accentInk"], align="center", after=6)
        self.para(c.get("title", ""), style="Title", align="center", after=10, line=1.3)
        if c.get("subtitle"):
            self.para(c["subtitle"], size=14, color=self.t["ink2"], align="center", after=6)
        if c.get("source_line"):
            self.para(c["source_line"], size=10.5, color=self.t["ink3"], align="center", after=40)
        for label, value in c.get("facts", []):
            p = self.para("", align="center", after=2)
            self.add_runs(p, f"{label}: ", size=12, color=self.t["ink3"])
            self.add_runs(p, value, size=12.5, bold=True)
        if c.get("date"):
            self.para(c["date"], size=11, color=self.t["ink3"], align="center", before=18)
        self.page_break()

    def page_break(self):
        p = self.doc.add_paragraph(); self.set_bidi(p)
        p.add_run().add_break(WD_BREAK.PAGE)

    # ---------- toc (static: Word fields need a manual update, so list headings instead) ----------
    def toc(self):
        t = self.spec.get("toc")
        if not t:
            return
        self.para(t.get("title", "Contents"), style="Heading 1")
        depth = t.get("depth", 2)
        counter = [0, 0]
        for b in self.spec["blocks"]:
            if b["type"] == "h1":
                counter = [counter[0] + 1, 0]
                label = (self.num(counter[0]) + ". " if self.spec.get("number_headings") else "") + b["text"]
                self.para(label, size=12, color=self.t["ink"], after=2, bold=False)
            elif b["type"] == "h2" and depth >= 2:
                counter[1] += 1
                label = (f"{self.num(counter[0])}-{self.num(counter[1])}. " if self.spec.get("number_headings") else "") + b["text"]
                p = self.para(label, size=11, color=self.t["ink2"], after=2)
                p.paragraph_format.first_line_indent = None
                ind = Cm(0.9)
                if self.rtl:
                    p.paragraph_format.right_indent = ind  # bidi paragraph: right = start
                else:
                    p.paragraph_format.left_indent = ind
        self.page_break()

    # ---------- blocks ----------
    def heading(self, level, text):
        if self.spec.get("number_headings"):
            hc = self.heading_counter
            hc[level - 1] += 1
            for i in range(level, 3):
                hc[i] = 0
            prefix = "-".join(self.num(n) for n in hc[:level]) + ". "
            text = prefix + text
        self.para(text, style=f"Heading {level}")

    def bullets(self, items, numbered=False):
        for i, it in enumerate(items, 1):
            if numbered:
                ltr = self.is_ltr(it)
                p = self.para("", after=3)
                if ltr:
                    self.set_ltr(p)
                self.add_runs(p, f"{i if ltr else self.num(i)}. ", color=self.t["ink3"], localize=not ltr)
                self.add_runs(p, it, localize=not ltr)
                if ltr:
                    for r in p.runs:
                        self.ltr_run(r)
            else:
                p = self.para(it, style="List Bullet", after=3, auto_dir=True)

    def shade(self, cell, color):
        tcPr = cell._tc.get_or_add_tcPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), hexc(color))
        tcPr.append(shd)

    def cell_margins(self, table, top=80, side=120):
        tblPr = table._tbl.tblPr
        mar = OxmlElement("w:tblCellMar")
        for s, v in (("top", top), ("bottom", top), ("left", side), ("right", side)):
            e = OxmlElement(f"w:{s}"); e.set(qn("w:w"), str(v)); e.set(qn("w:type"), "dxa"); mar.append(e)
        tblPr.append(mar)

    def borders(self, table, color, outer=True):
        tblPr = table._tbl.tblPr
        b = OxmlElement("w:tblBorders")
        for s in ("top", "left", "bottom", "right", "insideH", "insideV"):
            e = OxmlElement(f"w:{s}")
            visible = s in ("insideH",) or (outer and s in ("top", "bottom"))
            e.set(qn("w:val"), "single" if visible else "nil")
            e.set(qn("w:sz"), "4"); e.set(qn("w:space"), "0"); e.set(qn("w:color"), hexc(color))
            b.append(e)
        tblPr.append(b)

    def new_table(self, rows, cols):
        tbl = self.doc.add_table(rows=rows, cols=cols)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        if self.rtl:
            tbl._tbl.tblPr.append(OxmlElement("w:bidiVisual"))
        return tbl

    def write_cell(self, cell, text, size=10.5, bold=False, color=None, align=None):
        p = cell.paragraphs[0]
        self.set_bidi(p)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.35
        if align == "center":
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        self.add_runs(p, text, size=size, bold=bold, color=color)

    def table(self, b):
        header, rows = b.get("header", []), b.get("rows", [])
        cols = len(header or rows[0])
        tbl = self.new_table(len(rows) + (1 if header else 0), cols)
        self.borders(tbl, self.t["lineStrong"])
        self.cell_margins(tbl)
        r0 = 0
        if header:
            for j, h in enumerate(header):
                c = tbl.cell(0, j)
                self.shade(c, self.t["panel"])
                self.write_cell(c, h, size=10.5, bold=True, color=self.t["onPanel"])
            trPr = tbl.rows[0]._tr.get_or_add_trPr()
            trPr.append(OxmlElement("w:tblHeader"))
            r0 = 1
        for i, row in enumerate(rows):
            for j, val in enumerate(row):
                c = tbl.cell(i + r0, j)
                if i % 2 == 1:
                    self.shade(c, self.t["raised"])
                self.write_cell(c, val, bold=(j == 0), color=self.t["ink"] if j == 0 else None)
        self.full_width(tbl, b.get("widths") or [1] * cols)
        if b.get("caption"):
            self.para(b["caption"], size=9.5, color=self.t["ink3"], align="center", before=4, after=10)
        else:
            self.para("", after=4)

    def boxed(self, label, text, fill=None):
        tbl = self.new_table(1, 1)
        self.borders(tbl, self.t["lineStrong"], outer=True)
        self.cell_margins(tbl, top=140, side=200)
        c = tbl.cell(0, 0)
        self.shade(c, fill or self.t["raised"])
        p = c.paragraphs[0]; self.set_bidi(p)
        p.paragraph_format.space_after = Pt(2)
        if label:
            self.add_runs(p, label, size=10, bold=True, color=self.t["accentInk"])
            p = c.add_paragraph(); self.set_bidi(p)
        p.paragraph_format.line_spacing = 1.45
        self.add_runs(p, text, size=10.5)
        self.para("", after=4)

    def quote(self, b):
        self.boxed(None, f"«{b['text']}»" if self.primary == "fa" else f"“{b['text']}”")
        if b.get("cite"):
            self.para(b["cite"], size=9.5, color=self.t["ink3"], after=10)

    def image(self, b):
        path = self.base / b["path"]
        if not path.exists():
            self.para(f"[missing image: {b['path']}]", color="#B00020")
            return
        p = self.doc.add_paragraph(); self.set_bidi(p)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(); r.add_picture(str(path), width=Cm(b.get("width_cm", 12)))
        self.alt(r, b.get("alt") or b.get("caption") or "figure")
        if b.get("caption"):
            self.para(b["caption"], size=9.5, color=self.t["ink3"], align="center", after=10)

    def equation(self, b):
        """{"type": "equation", "tex": "…" or ["line 1", "line 2"], "number": "1", "where": [["N", "population"]]}
        Rendered from TeX (mathrender.py) at text size; always left to right, centred, numbered at the end."""
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import mathrender as M
        lines = b["tex"] if isinstance(b["tex"], list) else [b["tex"]]
        for k, tex in enumerate(lines):
            err = M.check(tex)
            if err:
                raise SystemExit(f"equation cannot be typeset: {tex!r}: {err}")
            png, w_pt, h_pt = M.cached_png(tex, self.base / ".equations", self.t["ink"], 13)
            p = self.doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(6); p.paragraph_format.space_after = Pt(6)
            r = p.add_run(); r.add_picture(str(png), width=Pt(min(w_pt, 440)))
            self.alt(r, tex)
            if b.get("number") and k == len(lines) - 1:
                n = p.add_run(f"   ({self.localize(str(b['number']))})")
                self.run_fonts(n, self.font, 10.5, self.t["ink3"])
        for sym, meaning in b.get("where", []):
            p = self.doc.add_paragraph(); self.set_bidi(p)
            p.paragraph_format.space_after = Pt(2)
            png, w_pt, h_pt = M.cached_png(sym, self.base / ".equations", self.t["ink"], 11)
            r = p.add_run(); r.add_picture(str(png), height=Pt(h_pt))
            self.alt(r, sym)
            self.add_runs(p, f"  {meaning}", size=10.5, color=self.t["ink2"])
        if b.get("cite"):
            self.para(b["cite"], size=9.5, color=self.t["ink3"], after=10)

    def visual(self, v, caption=None):
        """an SVG illustration (rendered with the theme colours) or a found photo with its credit line"""
        if isinstance(v, str):
            v = {"svg": v} if v.lower().endswith(".svg") else {"image": v}
        if v.get("svg"):
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            import illustration as I
            png = I.png(self.base / v["svg"], self.base / ".illustrations" / (Path(v["svg"]).stem + ".png"), self.t, 900)
            width = v.get("width_cm", 9)
        else:
            png, width = self.base / v["image"], v.get("width_cm", 14)
        p = self.doc.add_paragraph(); self.set_bidi(p)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(); r.add_picture(str(png), width=Cm(width))
        self.alt(r, v.get("alt") or caption or "illustration")
        if v.get("credit"):
            self.para(v["credit"], size=8, color=self.t["ink3"], align="center", after=2)
        if caption or v.get("caption"):
            self.para(caption or v["caption"], size=9.5, color=self.t["ink3"], align="center", after=10)

    def code(self, b):
        """{"type": "code", "code": "…", "caption": "…"}: monospace, left to right even in RTL documents"""
        mono = (self.spec.get("mono_font", F.CATALOG.get("mono", "Courier New")),) * 2
        tbl = self.new_table(1, 1)
        self.borders(tbl, self.t["line"], outer=True)
        self.cell_margins(tbl, top=120, side=160)
        cell = tbl.cell(0, 0)
        shd = OxmlElement("w:shd"); shd.set(qn("w:val"), "clear"); shd.set(qn("w:fill"), hexc(self.t["raised"]))
        cell._tc.get_or_add_tcPr().append(shd)
        first = True
        for line in str(b["code"]).rstrip("\n").split("\n"):
            p = cell.paragraphs[0] if first else cell.add_paragraph()
            first = False
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(line.replace("\t", "    ") or " ")
            self.run_fonts(r, mono, 9.5, self.t["ink"])
            self.ltr_run(r)
        self.full_width(tbl, [1])
        if b.get("caption"):
            self.para(b["caption"], size=9.5, color=self.t["ink3"], align="center", after=10)
        else:
            self.para("", after=4)

    def diagram(self, b):
        """same diagram kit as the slides, rendered to PNG at document width"""
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from render_diagram import render_png
        png = self.base / ".diagrams" / f"doc-{abs(hash(json.dumps(b['diagram'], ensure_ascii=False))) % 10**8}.png"
        # 900 css px across 16 cm puts 22px node titles at ~11pt, the body size
        W = 900
        render_png(b["diagram"], png, self.lang, self.t, F.resolve_pair(self.spec), W, b.get("height", 480), crop=True)
        from PIL import Image
        px_w = Image.open(png).width / 2          # rendered at 2×
        width = b.get("width_cm") or min(16.0, 16.0 * px_w / W)
        p = self.doc.add_paragraph(); self.set_bidi(p)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(); r.add_picture(str(png), width=Cm(width))
        self.alt(r, b.get("alt") or b.get("caption") or diagram_alt(b["diagram"]))
        if b.get("caption"):
            self.para(b["caption"], size=9.5, color=self.t["ink3"], align="center", after=10)

    def keys(self, items):
        tbl = self.new_table(len(items), 2)
        self.borders(tbl, self.t["line"], outer=True)
        self.cell_margins(tbl, top=100, side=120)
        for i, it in enumerate(items):
            self.write_cell(tbl.cell(i, 0), self.num(i + 1), size=14, color=self.t["accentInk"], align="center")
            self.write_cell(tbl.cell(i, 1), it, size=11)
        self.full_width(tbl, [1.2, 15.4])
        self.para("", after=4)

    def qa(self, items):
        for i, it in enumerate(items, 1):
            p = self.para("", after=2, before=6)
            self.add_runs(p, f"{self.num(i)}. ", bold=True, color=self.t["accentInk"])
            self.add_runs(p, it["q"], bold=True)
            if it.get("a"):
                self.para(it["a"], color=self.t["ink2"], after=6)

    def glossary(self, items):
        tbl = self.new_table(len(items), 2)
        self.borders(tbl, self.t["line"])
        self.cell_margins(tbl)
        for i, (term, orig) in enumerate(items):
            self.write_cell(tbl.cell(i, 0), term, bold=True)
            c = tbl.cell(i, 1)
            p = c.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(orig)  # original-language term keeps its own direction
            self.run_fonts(r, self.font, 10.5, self.t["ink3"])
            if self.rtl and not RTL_SCRIPT.search(orig):
                self.ltr_run(r)
            if self.rtl:
                self.set_bidi(p)
        self.full_width(tbl, [5, 4])
        self.para("", after=4)

    def references(self, items):
        for it in items:
            p = self.doc.add_paragraph()
            latin = not RTL_SCRIPT.search(it)
            if not latin:
                self.set_bidi(p)
            pf = p.paragraph_format
            pf.space_after = Pt(4)
            pf.left_indent = Cm(0.8) if latin or not self.rtl else None
            pf.first_line_indent = Cm(-0.8)
            if self.rtl and not latin:
                pf.right_indent = Cm(0.8)
            before = len(p.runs)
            self.add_runs(p, it, size=10.5)
            if latin and self.rtl:
                for r in p.runs[before:]:
                    self.ltr_run(r)

    def build(self, out):
        self.setup()
        self.header_footer()
        self.cover()
        self.toc()
        first_h1 = True
        for b in self.spec["blocks"]:
            t = b["type"]
            n_before = len(self.doc.paragraphs)
            if t in ("h1", "h2", "h3"):
                self.heading(int(t[1]), b["text"])
                if t == "h1":
                    if not first_h1 and b.get("new_page", self.spec.get("chapters_on_new_page", False)):
                        self.doc.paragraphs[-1].paragraph_format.page_break_before = True
                    first_h1 = False
            elif t == "p":
                self.para(b["text"], align="justify" if b.get("justify", True) else None, auto_dir=True)
            elif t == "bullets":
                self.bullets(b["items"])
            elif t == "numbers":
                self.bullets(b["items"], numbered=True)
            elif t == "table":
                self.table(b)
            elif t == "note":
                self.boxed(b.get("label"), b["text"])
            elif t == "quote":
                self.quote(b)
            elif t == "image":
                self.image(b)
            elif t == "keys":
                self.keys(b["items"])
            elif t == "qa":
                self.qa(b["items"])
            elif t == "glossary":
                self.glossary(b["items"])
            elif t == "references":
                self.references(b["items"])
            elif t == "diagram":
                self.diagram(b)
            elif t == "visual":
                self.visual(b.get("visual") or b, b.get("caption"))
            elif t == "equation":
                self.equation(b)
            elif t == "code":
                self.code(b)
            elif t == "pagebreak":
                self.page_break()
            else:
                raise SystemExit(f"unknown block type: {t}")
            if b.get("keep_with_next") or t == "image":   # text stays with its figure; a picture with its caption
                new = self.doc.paragraphs[n_before:]
                for para in (new if b.get("keep_with_next") else new[:-1]):
                    para.paragraph_format.keep_with_next = True
        self.doc.core_properties.title = self.spec.get("cover", {}).get("title", "")
        self.doc.core_properties.language = self.lang
        self.doc.save(out)
        print(f"wrote {out}  ({'RTL' if self.rtl else 'LTR'}, lang {self.lang}, fonts {self.font[0]} + {self.font[1]}); "
              f"next: fonts.py embed-docx {out} --family \"{self.font[0]}\" \"{self.font[1]}\"")


if __name__ == "__main__":
    if any(a in ("-h", "--help") for a in sys.argv[1:]):
        print((__doc__ or "").strip())
        sys.exit(0)
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    spec_path = Path(sys.argv[1]).resolve()
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    Builder(spec, spec_path.parent).build(sys.argv[2])
