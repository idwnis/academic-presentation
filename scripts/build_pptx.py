#!/usr/bin/env python3
"""Build a native PowerPoint deck (.pptx) from a JSON spec, RTL or LTR.
The .pptx is also the route to Google Slides (upload → open with Google Slides) and Keynote (open → save).

  python3 build_pptx.py slides.json out.pptx

Spec:
{
  "lang": "fa", "theme": "theme.json", "font_pair": 1,        # or "fonts": {"latin": "Inter", "arabic": "Vazirmatn"}
  "logo": "logo.png",
  "slides": [
    {"layout": "cover", "kicker": "", "title": "", "subtitle": "", "facts": [["Presenter", "…"]],
     "institute": "", "faculty": "", "notes": "speaker notes"},
    {"layout": "agenda", "title": "", "items": [["Section", "one line"]]},
    {"layout": "divider", "number": 1, "title": "", "subtitle": ""},
    {"layout": "points", "kicker": "", "title": "", "items": ["…", {"text": "…", "detail": "…"}], "cite": ""},
    {"layout": "steps", "kicker": "", "title": "", "items": [{"title": "", "text": ""}]},
    {"layout": "compare", "title": "", "left": {"title": "", "items": []}, "right": {"title": "", "items": []}},
    {"layout": "stats", "title": "", "items": [{"value": "42", "label": "", "key": true}], "cite": ""},
    {"layout": "table", "title": "", "header": [], "rows": [[]], "cite": ""},
    {"layout": "quote", "text": "", "cite": ""},
    {"layout": "image", "title": "", "path": "fig.png", "caption": ""},
    {"layout": "keys", "title": "", "items": [], "closing": ""},
    {"layout": "questions", "title": "", "items": []},
    {"layout": "glossary", "title": "", "items": [["term", "original"]]},
    {"layout": "references", "title": "", "items": []},
    {"layout": "diagram", "title": "", "diagram": {"kind": "cycle", "items": []}, "side": ["…"], "cite": ""}
  ]
}
Every slide accepts "notes". Text accepts **bold**.
"""
import json
import re
import sys
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Pt

RTL_LANGS = {"fa", "ar", "he", "ur", "ps", "ckb", "ug", "yi", "dv", "sd"}
NATIVE_DIGITS = {"fa": "۰۱۲۳۴۵۶۷۸۹", "ur": "۰۱۲۳۴۵۶۷۸۹", "ps": "۰۱۲۳۴۵۶۷۸۹", "ar": "٠١٢٣٤٥٦٧٨٩"}
LANG_TAG = {"fa": "fa-IR", "ar": "ar-SA", "he": "he-IL", "ur": "ur-PK", "en": "en-US"}
ARABIC_SCRIPT = re.compile(r"[؀-ۿ]")
W, H = 1600, 900          # design grid in px (width fixed; height follows a template's aspect ratio)
UNIT = 7620               # EMU per design px: 7620 on a 13.333 × 7.5 in slide
TYPE_SCALE = 1.15         # layout sizes below are the HTML-deck scale; projected Office decks read better a step larger
DEFAULT_THEME = {"room": "#132A40", "paper": "#FFFFFF", "raised": "#F1F4F7", "ink": "#19324D", "ink2": "#3E5468",
                 "ink3": "#5C6B79", "accent": "#2A9D8F", "accentInk": "#1F7A6F", "panel": "#19324D",
                 "onPanel": "#FFFFFF", "onPanel2": "#B9C4CF", "line": "#E3E7EB", "lineStrong": "#CCD3DA",
                 "radius": 20}


def px(n):
    return Emu(int(n * UNIT))


def to_px(emu):
    return emu / UNIT


def alt(pic, text):
    """alt text on a picture (cNvPr descr), carried into tagged PDF exports and screen readers"""
    pic._element.nvPicPr.cNvPr.set("descr", str(text or "")[:250])


def rgb(h):
    return RGBColor.from_string(h.lstrip("#").upper())


class Deck:
    def __init__(self, spec, base):
        self.spec, self.base = spec, base
        self.lang = spec.get("lang", "en")
        self.primary = self.lang.split("-")[0]
        self.rtl = self.primary in RTL_LANGS
        t = spec.get("theme")
        if isinstance(t, str):
            t = json.loads((base / t).read_text(encoding="utf-8"))
        self.t = {**DEFAULT_THEME, **(t or {})}
        cat = json.loads((Path(__file__).resolve().parent.parent / "references" / "fonts.json").read_text(encoding="utf-8"))
        pair = next((p for p in cat["pairs"] if p["id"] == int(spec.get("font_pair", 1))), cat["pairs"][0])
        f = spec.get("fonts", {})
        latin = f.get("latin", pair["en"])
        self.font = (latin, f.get("arabic", pair.get("fa_body", pair["fa"])))
        self.hfont = (f.get("heading_latin", latin), f.get("heading_arabic", pair["fa"] if "fonts" not in spec else self.font[1]))
        self.digits = NATIVE_DIGITS.get(self.primary)
        global H, UNIT
        self.tpl = spec.get("template")
        self.top, self.B = 0, H
        if self.tpl:
            # build into the university's own masters: its backgrounds, bands, logos and title styles
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            import template as TPL
            path = str(base / self.tpl)
            self.prs = Presentation(path)
            for sid in list(self.prs.slides._sldIdLst):          # templates sometimes ship sample slides
                self.prs.part.drop_rel(sid.rId)
                self.prs.slides._sldIdLst.remove(sid)
            UNIT = self.prs.slide_width / W
            H = round(self.prs.slide_height / UNIT)
            info = TPL.inspect_pptx(path)
            self.top, self.B = info["safe_area"]["top"], info["safe_area"]["bottom"]
            if not spec.get("theme"):
                self.t = {**DEFAULT_THEME, **TPL.template_theme(path)}
            self.names = spec.get("template_layouts", {})
        else:
            self.prs = Presentation()
            self.prs.slide_width, self.prs.slide_height = px(W), px(H)
        self.B = min(self.B, H)
        self.blank = self.prs.slide_layouts[6] if len(self.prs.slide_layouts) > 6 else self.prs.slide_layouts[-1]
        self.count = 0
        self.total = len(spec["slides"])

    # ---------- helpers ----------
    def X(self, x, w):
        """mirror horizontal positions for RTL decks"""
        return W - x - w if self.rtl else x

    def loc(self, s):
        s = str(s)
        if self.digits and (ARABIC_SCRIPT.search(s) or s.strip().isdigit()):
            s = re.sub(r"\d", lambda m: self.digits[int(m.group())], s)
        return s

    def bg(self, slide, color):
        fill = slide.background.fill
        fill.solid()
        fill.fore_color.rgb = rgb(color)

    def box(self, slide, x, y, w, h, fill, radius=None):
        r = self.t.get("radius", 20) if radius is None else radius
        shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if r else MSO_SHAPE.RECTANGLE,
                                       px(self.X(x, w)), px(y), px(w), px(h))
        if r:
            shape.adjustments[0] = min(0.5, r / min(w, h))
        shape.fill.solid()
        shape.fill.fore_color.rgb = rgb(fill)
        shape.line.fill.background()
        shape.shadow.inherit = False
        return shape

    def rule(self, slide, x, y, w, color=None):
        s = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, px(self.X(x, w)), px(y), px(w), px(1.5))
        s.fill.solid(); s.fill.fore_color.rgb = rgb(color or self.t["lineStrong"]); s.line.fill.background()

    def text(self, slide, x, y, w, h, content, size=20, color=None, bold=False, font=None,
             align=None, anchor="top", line=None, after=0):
        tb = slide.shapes.add_textbox(px(self.X(x, w)), px(y), px(w), px(h))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        tf.vertical_anchor = {"top": MSO_ANCHOR.TOP, "middle": MSO_ANCHOR.MIDDLE, "bottom": MSO_ANCHOR.BOTTOM}[anchor]
        items = content if isinstance(content, list) else [content]
        for i, item in enumerate(items):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            self.fill_para(p, item, size, color, bold, font, align, line, after)
        return tb

    def fill_para(self, p, content, size, color, bold, font, align, line, after):
        if align == "center":
            p.alignment = PP_ALIGN.CENTER
        else:
            p.alignment = PP_ALIGN.RIGHT if self.rtl else PP_ALIGN.LEFT
        pPr = p._p.get_or_add_pPr()
        if self.rtl:
            # a Latin-only line (an English reference, a term) keeps LTR order so its punctuation stays put
            pPr.set("rtl", "1" if ARABIC_SCRIPT.search(str(content)) or not re.search(r"[A-Za-z]", str(content)) else "0")
            if pPr.get("rtl") == "0" and align != "center":
                p.alignment = PP_ALIGN.RIGHT
        if line:
            p.line_spacing = line
        if after:
            p.space_after = Pt(after)
        for part in re.split(r"(\*\*[^*]+\*\*|\*[^*\s][^*]*\*)", self.loc(content)):
            if not part:
                continue
            b = part.startswith("**") and part.endswith("**")
            it = not b and len(part) > 2 and part.startswith("*") and part.endswith("*")
            r = p.add_run()
            r.text = part[2:-2] if b else (part[1:-1] if it else part)
            f = r.font
            f.size = Pt(round(size * TYPE_SCALE, 1))
            f.bold = bold or b
            if it:
                f.italic = True
            f.color.rgb = rgb(color or self.t["ink"])
            rPr = r._r.get_or_add_rPr()
            rPr.set("lang", LANG_TAG.get(self.primary, self.lang))
            if self.rtl:
                rPr.set("altLang", "en-US")
            fonts = font or self.font
            for tag, face in (("a:latin", fonts[0]), ("a:ea", fonts[0]), ("a:cs", fonts[1])):
                el = rPr.find(qn(tag))
                if el is None:
                    el = rPr.makeelement(qn(tag), {})
                    rPr.append(el)
                el.set("typeface", face)

    def layout_for(self, kind):
        """template layout for a slide kind: by name from the spec, else by placeholder types"""
        lays = list(self.prs.slide_layouts)
        want = self.names.get(kind) or (self.names.get("default") if kind == "content" else None)
        if want:
            for l in lays:
                if l.name.lower() == want.lower():
                    return l
        def types(l):
            return {str(ph.placeholder_format.type).split(".")[-1].split(" ")[0] for ph in l.placeholders}
        if kind == "cover":
            for l in lays:
                if "CENTER_TITLE" in types(l):
                    return l
        if kind == "divider":
            for l in lays:
                if "section" in l.name.lower():
                    return l
        for l in lays:
            if l.name.lower() in ("title only", "فقط عنوان"):
                return l
        for l in lays:
            t = types(l) - {"DATE", "FOOTER", "SLIDE_NUMBER"}
            if t == {"TITLE"}:
                return l
        return self.blank

    def new(self, s, background=None, kind="content"):
        self.count += 1
        if self.tpl:
            slide = self.prs.slides.add_slide(self.layout_for(kind))
        else:
            slide = self.prs.slides.add_slide(self.blank)
            self.bg(slide, background or self.t["paper"])
        if s.get("notes"):
            slide.notes_slide.notes_text_frame.text = s["notes"]
        return slide

    def placeholder(self, slide, kinds):
        for ph in slide.placeholders:
            t = str(ph.placeholder_format.type).split(".")[-1].split(" ")[0]
            if t in kinds:
                return ph
        return None

    def fill_placeholder(self, ph, content):
        """text into a template placeholder: keep the template's size, color and Latin font;
        add direction, language and the Arabic-script font"""
        tf = ph.text_frame
        tf.clear()
        p = tf.paragraphs[0]
        if self.rtl:
            p._p.get_or_add_pPr().set("rtl", "1" if ARABIC_SCRIPT.search(str(content)) else "0")
            p.alignment = PP_ALIGN.RIGHT
        for part in re.split(r"(\*\*[^*]+\*\*)", self.loc(content)):
            if not part:
                continue
            b = part.startswith("**") and part.endswith("**")
            r = p.add_run()
            r.text = part[2:-2] if b else part
            if b:
                r.font.bold = True
            rPr = r._r.get_or_add_rPr()
            rPr.set("lang", LANG_TAG.get(self.primary, self.lang))
            cs = rPr.makeelement(qn("a:cs"), {"typeface": self.hfont[1]})
            rPr.append(cs)

    def drop_empty_placeholders(self, slide):
        for ph in list(slide.placeholders):
            if not ph.has_text_frame or not ph.text_frame.text.strip():
                ph._element.getparent().remove(ph._element)

    def pageno(self, slide, color=None):
        if self.tpl:
            self.drop_empty_placeholders(slide)
            if self.B < H - 40:          # the template owns the footer band (logo, number); stay out of it
                return
        n = f"{self.loc(f'{self.count:02d}')} / {self.loc(f'{self.total:02d}')}"
        self.text(slide, W - 72 - 200, self.B - 56, 200, 24, n, size=10, color=color or self.t["ink3"],
                  align=None)

    def header(self, slide, s, y=64):
        y = max(y, self.top + 40)
        ph = self.placeholder(slide, {"TITLE", "CENTER_TITLE"}) if self.tpl else None
        if ph is not None and s.get("title"):
            self.fill_placeholder(ph, s["title"])
            y = max(y, round(to_px(ph.top + ph.height)) + 16)
            if s.get("kicker"):
                self.text(slide, 72, y, 1300, 28, s["kicker"], size=11, color=self.t["ink3"])
                y += 40
            return y
        if s.get("kicker"):
            self.text(slide, 72, y, 1300, 28, s["kicker"], size=11, color=self.t["ink3"])
            y += 36
        if s.get("title"):
            self.text(slide, 72, y, 1400, 110, s["title"], size=32, font=self.hfont, line=1.15)
            y += 120
        return y

    # ---------- layouts ----------
    def cover(self, s):
        if self.tpl:
            return self.cover_tpl(s)
        sl = self.new(s)
        tx_w = 860
        y = 72
        if s.get("kicker"):
            self.text(sl, 72, y, tx_w, 28, s["kicker"], size=12, color=self.t["ink3"]); y += 48
        self.text(sl, 72, y, tx_w, 260, s.get("title", ""), size=44, font=self.hfont, line=1.15, anchor="top"); y += 270
        if s.get("subtitle"):
            self.text(sl, 72, y, tx_w, 90, s["subtitle"], size=20, color=self.t["ink2"]); y += 100
        fy = 560
        self.rule(sl, 72, fy - 16, tx_w, self.t["line"])
        for label, value in s.get("facts", []):
            self.text(sl, 72, fy, 200, 32, label, size=11, color=self.t["ink3"])
            self.text(sl, 290, fy - 2, tx_w - 220, 32, value, size=14)
            fy += 40
        logo = self.spec.get("logo")
        if s.get("institute"):
            ix = 72
            if logo and (self.base / logo).exists():
                pic = sl.shapes.add_picture(str(self.base / logo), px(self.X(72, 64)), px(self.B - 72 - 72), height=px(72))
                ix = 72 + int(pic.width / 7620) + 16
            self.text(sl, ix, self.B - 72 - 70, 700, 34, s["institute"], size=13, bold=True)
            if s.get("faculty"):
                self.text(sl, ix, self.B - 72 - 34, 700, 30, s["faculty"], size=11, color=self.t["ink3"])
        # the cover's one rich moment: a panel carrying the logo large. Logos are usually drawn for
        # light paper, so the panel is the raised tone when there is a logo, the dark panel otherwise.
        has_logo = bool(logo and (self.base / logo).exists())
        self.box(sl, 1000, 64, 528, self.B - 128, self.t["raised"] if has_logo else self.t["panel"])
        if logo and (self.base / logo).exists():
            pic = sl.shapes.add_picture(str(self.base / logo), 0, 0, height=px(300))
            pic.left = px(self.X(1000 + (528 - int(pic.width / 7620)) / 2, int(pic.width / 7620)))
            pic.top = px(64 + (self.B - 128 - 300) / 2)

    def agenda(self, s):
        sl = self.new(s)
        y = self.header(sl, {"kicker": s.get("kicker"), "title": s.get("title")})
        self.rule(sl, 72, y, 1456, self.t["line"])
        for i, it in enumerate(s["items"], 1):
            title, sub = (it if isinstance(it, list) else [it, ""])
            self.text(sl, 72, y + 18, 60, 40, self.loc(f"{i:02d}"), size=14, color=self.t["ink3"])
            self.text(sl, 150, y + 14, 700, 40, title, size=18)
            if sub:
                self.text(sl, 860, y + 18, 668, 40, sub, size=13, color=self.t["ink3"])
            y += 72
            self.rule(sl, 72, y, 1456, self.t["line"])
        self.pageno(sl)

    def cover_tpl(self, s):
        sl = self.new(s, kind="cover")
        t = self.placeholder(sl, {"CENTER_TITLE", "TITLE"})
        y = self.top + 80
        if t is not None:
            self.fill_placeholder(t, s.get("title", ""))
            y = round(to_px(t.top + t.height)) + 16
        sub = self.placeholder(sl, {"SUBTITLE"})
        if sub is not None and (s.get("subtitle") or s.get("kicker")):
            self.fill_placeholder(sub, s.get("subtitle") or s.get("kicker"))
            y = round(to_px(sub.top + sub.height)) + 24
        lines = [f"{k}: {v}" for k, v in s.get("facts", [])]
        if s.get("institute"):
            lines.append(" · ".join(x for x in (s["institute"], s.get("faculty")) if x))
        if lines:
            # details sit at the foot of the safe area, clear of a title or subtitle that wraps
            self.text(sl, 200, max(y, self.B - 48 - 40 * len(lines)), 1200, 40 * len(lines), lines, size=14,
                      color=self.t["ink2"], align="center", after=4)
        self.drop_empty_placeholders(sl)

    def divider(self, s):
        if self.tpl:
            sl = self.new(s, kind="divider")
            t = self.placeholder(sl, {"TITLE", "CENTER_TITLE"})
            if t is not None:
                self.fill_placeholder(t, f"{self.loc(s.get('number', ''))}. {s.get('title', '')}" if s.get("number") else s.get("title", ""))
            body = self.placeholder(sl, {"BODY", "SUBTITLE"})
            if body is not None and s.get("subtitle"):
                self.fill_placeholder(body, s["subtitle"])
            self.drop_empty_placeholders(sl)
            return
        sl = self.new(s, self.t["panel"])
        n = str(s.get("number", 1)) if self.digits else f"{s.get('number', 1):02d}"   # no leading zero in native digits
        self.text(sl, 72, 220, 600, 200, self.loc(n), size=96, color=self.t["onPanel2"])
        self.text(sl, 72, 440, 1400, 120, s.get("title", ""), size=40, color=self.t["onPanel"], font=self.hfont)
        if s.get("subtitle"):
            self.text(sl, 72, 570, 1300, 80, s["subtitle"], size=18, color=self.t["onPanel2"])
        self.pageno(sl, self.t["onPanel2"])

    def points(self, s):
        sl = self.new(s)
        y = self.header(sl, s) + 8
        for it in s["items"]:
            t, d = (it.get("text"), it.get("detail")) if isinstance(it, dict) else (it, None)
            dot = sl.shapes.add_shape(MSO_SHAPE.OVAL, px(self.X(76, 10)), px(y + 16), px(10), px(10))
            dot.fill.solid(); dot.fill.fore_color.rgb = rgb(self.t["ink3"]); dot.line.fill.background()
            self.text(sl, 104, y, 1180, 50, t, size=20)
            y += 52
            if d:
                self.text(sl, 104, y - 6, 1180, 40, d, size=14, color=self.t["ink2"]); y += 40
            y += 14
        if s.get("cite"):
            self.text(sl, 72, self.B - 100, 1100, 28, s["cite"], size=10, color=self.t["ink3"])
        self.pageno(sl)

    def steps(self, s):
        sl = self.new(s)
        y = self.header(sl, s) + 40
        items = s["items"]
        n = len(items)
        gap = 24
        w = (1456 - gap * (n - 1)) / n
        for i, it in enumerate(items):
            x = 72 + i * (w + gap)
            c = sl.shapes.add_shape(MSO_SHAPE.OVAL, px(self.X(x, 48)), px(y), px(48), px(48))
            c.fill.solid(); c.fill.fore_color.rgb = rgb(self.t["panel"]); c.line.fill.background()
            tf = c.text_frame
            self.fill_para(tf.paragraphs[0], self.loc(str(i + 1)), 14, self.t["onPanel"], False, None, "center", None, 0)
            if i < n - 1:
                self.rule(sl, x + 64, y + 24, w - 56)
            self.text(sl, x, y + 72, w, 40, it.get("title", ""), size=17, bold=True)
            self.text(sl, x, y + 116, w, 220, it.get("text", ""), size=13, color=self.t["ink2"], line=1.3)
        self.pageno(sl)

    def compare(self, s):
        sl = self.new(s)
        y = self.header(sl, s) + 16
        for k, side in enumerate(("left", "right")):
            d = s[side]
            x = 72 + k * (716 + 24)
            dark = k == 1
            self.box(sl, x, y, 716, self.B - y - 110, self.t["panel"] if dark else self.t["raised"])
            fg = self.t["onPanel"] if dark else self.t["ink"]
            fg2 = self.t["onPanel2"] if dark else self.t["ink2"]
            self.text(sl, x + 40, y + 36, 636, 44, d.get("title", ""), size=20, bold=True, color=fg)
            self.text(sl, x + 40, y + 100, 636, self.B - y - 260, d.get("items", []), size=15, color=fg2, line=1.3, after=10)
        self.pageno(sl)

    def stats(self, s):
        sl = self.new(s)
        y = self.header(sl, s) + 24
        items = s["items"]
        n = len(items)
        w = (1456 - 24 * (n - 1)) / n
        for i, it in enumerate(items):
            x = 72 + i * (w + 24)
            self.box(sl, x, y, w, 300, self.t["raised"])
            self.text(sl, x + 32, y + 60, w - 64, 110, it["value"], size=54,
                      color=self.t["accentInk"] if it.get("key") else self.t["ink"])
            self.text(sl, x + 32, y + 190, w - 64, 90, it.get("label", ""), size=13, color=self.t["ink2"])
        if s.get("cite"):
            self.text(sl, 72, self.B - 100, 1100, 28, s["cite"], size=10, color=self.t["ink3"])
        self.pageno(sl)

    def table(self, s):
        sl = self.new(s)
        y = self.header(sl, s) + 8
        header, rows = s.get("header", []), s["rows"]
        nr, nc = len(rows) + (1 if header else 0), len(header or rows[0])
        gt = sl.shapes.add_table(nr, nc, px(72), px(y), px(1456), px(min(560, 56 * nr))).table
        tblPr = gt._tbl.tblPr
        tblPr.set("firstRow", "1" if header else "0"); tblPr.set("bandRow", "0")
        if self.rtl:
            tblPr.set("rtl", "1")
        style = tblPr.find(qn("a:tableStyleId"))
        if style is not None:
            style.text = "{5940675A-B579-460E-94D1-54222C63F5DA}"  # "No Style, Table Grid" → we colour cells ourselves
        all_rows = ([header] if header else []) + rows
        for i, row in enumerate(all_rows):
            for j, val in enumerate(row):
                c = gt.cell(i, j)
                c.fill.solid()
                is_h = header and i == 0
                c.fill.fore_color.rgb = rgb(self.t["panel"] if is_h else (self.t["raised"] if i % 2 == 0 else self.t["paper"]))
                c.margin_left = c.margin_right = px(16); c.margin_top = c.margin_bottom = px(8)
                tf = c.text_frame
                self.fill_para(tf.paragraphs[0], val, 12 if not is_h else 12, self.t["onPanel"] if is_h else
                               (self.t["ink"] if j == 0 else self.t["ink2"]), is_h or j == 0, None, None, None, 0)
        if s.get("cite"):
            self.text(sl, 72, self.B - 100, 1100, 28, s["cite"], size=10, color=self.t["ink3"])
        self.pageno(sl)

    def quote(self, s):
        sl = self.new(s)
        self.text(sl, 160, 200, 1280, 380, s["text"], size=30, line=1.35, anchor="middle")
        if s.get("cite"):
            self.text(sl, 160, 620, 1280, 40, s["cite"], size=13, color=self.t["ink3"])
        self.pageno(sl)

    def image(self, s):
        sl = self.new(s)
        y = self.header(sl, s)
        p = self.base / s["path"]
        if p.exists():
            maxh = self.B - y - 140
            pic = sl.shapes.add_picture(str(p), 0, px(y), height=px(maxh))
            alt(pic, s.get("alt") or s.get("caption") or "figure")
            if pic.width > px(1456):
                ratio = px(1456) / pic.width
                pic.width = px(1456); pic.height = int(pic.height * ratio)
            pic.left = int((px(W) - pic.width) / 2)
        if s.get("caption"):
            self.text(sl, 72, self.B - 110, 1456, 30, s["caption"], size=11, color=self.t["ink3"], align="center")
        self.pageno(sl)

    def diagram(self, s):
        """diagram rendered by the same kit as the HTML deck (render_diagram.py), placed as a picture"""
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from render_diagram import render_png
        sl = self.new(s)
        y = self.header(sl, s)
        side = s.get("side")
        w = 900 if side else 1456
        h = self.B - y - 120
        png = Path(self.base) / ".diagrams" / f"slide-{self.count:02d}.png"
        render_png(s["diagram"], png, self.lang, self.t, self.spec.get("font_pair", 1), w, int(h))
        x = 72 + (1456 - w if side else 0)
        pic = sl.shapes.add_picture(str(png), px(self.X(x, w)), px(y), width=px(w))
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from build_docx import diagram_alt
        alt(pic, s.get("alt") or diagram_alt(s["diagram"]))
        if side:
            yy = y + 40
            for it in side:
                dot = sl.shapes.add_shape(MSO_SHAPE.OVAL, px(self.X(76, 10)), px(yy + 14), px(10), px(10))
                dot.fill.solid(); dot.fill.fore_color.rgb = rgb(self.t["ink3"]); dot.line.fill.background()
                self.text(sl, 100, yy, 1456 - w - 80, 80, it, size=16, line=1.3)
                yy += 84
        if s.get("cite"):
            self.text(sl, 72, self.B - 100, 1100, 28, s["cite"], size=10, color=self.t["ink3"])
        self.pageno(sl)

    def keys(self, s):
        sl = self.new(s)
        y = self.header(sl, {"kicker": s.get("kicker"), "title": s.get("title")})
        for i, it in enumerate(s["items"], 1):
            self.rule(sl, 72, y, 820, self.t["line"])
            self.text(sl, 72, y + 18, 50, 40, self.loc(str(i)), size=14, color=self.t["ink3"])
            self.text(sl, 130, y + 14, 760, 80, it, size=15, color=self.t["ink2"], line=1.25)
            y += 96
        top = max(64, self.top + 24)
        self.box(sl, 940, top, 588, self.B - 64 - top, self.t["panel"])
        if s.get("closing"):
            self.text(sl, 990, top + 56, 488, 400, s["closing"], size=28, color=self.t["onPanel"], font=self.hfont, line=1.25)
        logo = self.spec.get("logo")
        if logo and (self.base / logo).exists():
            sl.shapes.add_picture(str(self.base / logo), px(self.X(990, 48)), px(self.B - 64 - 48 - 40), height=px(48))
        self.pageno(sl)

    def questions(self, s):
        sl = self.new(s)
        y = self.header(sl, s) + 8
        for i, q in enumerate(s["items"], 1):
            self.rule(sl, 72, y, 1456, self.t["line"])
            self.text(sl, 72, y + 26, 60, 40, self.loc(str(i)), size=14, color=self.t["ink3"])
            self.text(sl, 150, y + 18, 1370, 90, q, size=22, line=1.25)
            y += 110
        self.rule(sl, 72, y, 1456, self.t["line"])
        self.pageno(sl)

    def glossary(self, s):
        sl = self.new(s)
        y0 = self.header(sl, s) + 8
        items = s["items"]
        half = (len(items) + 1) // 2
        for col, chunk in enumerate((items[:half], items[half:])):
            x, y = 72 + col * 752, y0
            for term, orig in chunk:
                self.rule(sl, x, y, 704, self.t["line"])
                self.text(sl, x, y + 12, 400, 36, term, size=15, bold=True)
                self.text(sl, x + 410, y + 14, 294, 36, orig, size=12, color=self.t["ink3"])
                y += 56
        self.pageno(sl)

    def references(self, s):
        sl = self.new(s)
        y = self.header(sl, s) + 8
        self.text(sl, 72, y, 1456, self.B - y - 100, s["items"], size=13, color=self.t["ink2"], line=1.3, after=10)
        self.pageno(sl)

    def build(self, out):
        for s in self.spec["slides"]:
            fn = getattr(self, s["layout"], None)
            if not fn:
                raise SystemExit(f"unknown layout: {s['layout']}")
            fn(s)
        self.prs.core_properties.title = next((s.get("title", "") for s in self.spec["slides"] if s["layout"] == "cover"), "")
        self.prs.core_properties.language = self.lang
        self.prs.save(out)
        print(f"wrote {out}: {self.count} slides, {'RTL' if self.rtl else 'LTR'}, fonts {self.font[0]} + {self.font[1]} "
              "(PowerPoint needs them installed: fonts.py install --pair N, after asking the user)")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    sp = Path(sys.argv[1]).resolve()
    Deck(json.loads(sp.read_text(encoding="utf-8")), sp.parent).build(sys.argv[2])
