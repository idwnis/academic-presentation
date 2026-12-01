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

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fonts as F  # noqa: E402
from textfit import Fit  # noqa: E402

RTL_LANGS = {"fa", "ar", "he", "ur", "ps", "ckb", "ug", "yi", "dv", "sd"}
NATIVE_DIGITS = {"fa": "۰۱۲۳۴۵۶۷۸۹", "ur": "۰۱۲۳۴۵۶۷۸۹", "ps": "۰۱۲۳۴۵۶۷۸۹", "ar": "٠١٢٣٤٥٦٧٨٩"}
LANG_TAG = {"fa": "fa-IR", "ar": "ar-SA", "he": "he-IL", "ur": "ur-PK", "en": "en-US"}
ARABIC_SCRIPT = re.compile(r"[؀-ۿ]")
RTL_SCRIPT = re.compile(r"[\u0590-\u05FF\uFB1D-\uFB4F\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")  # Hebrew + Arabic script: direction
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
            if not (base / t).exists():
                raise SystemExit(f"theme file not found: {base / t}. Make it with styles.py theme --style N "
                                 f"--out-json {t}, or remove \"theme\" from the spec")
            t = json.loads((base / t).read_text(encoding="utf-8"))
        self.t = {**DEFAULT_THEME, **(t or {})}
        cat = json.loads((Path(__file__).resolve().parent.parent / "references" / "fonts.json").read_text(encoding="utf-8"))
        pair = next((p for p in cat["pairs"] if p["id"] == int(F.resolve_pair(spec))), cat["pairs"][0])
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
        self._fits = {}
        self.fit = self.fit_for(self.font)
        self.issues = []          # (slide, level, message): text that had to shrink, or still does not fit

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

    def pt(self, n):
        """design px → points (UNIT changes with a template's slide size)"""
        return n * UNIT / 12700

    def fit_for(self, font=None):
        """the text measurer for a font pair (titles use the heading pair, which can be wider than the body's)"""
        font = tuple(font or self.font)
        if font not in self._fits:
            self._fits[font] = Fit(font, office=True)
        return self._fits[font]

    def need(self, content, size, w, line=None, after=0, bold=False, font=None):
        """height in design px that this text needs in a box w px wide (**bold** runs measured as bold)"""
        items = content if isinstance(content, list) else [content]
        items = [self.loc(i) for i in items]
        h_pt = self.fit_for(font).height(items, size * TYPE_SCALE, self.pt(w), line or 1.0, after, bold)
        return h_pt / self.pt(1)

    def note(self, level, msg):
        self.issues.append((self.count, level, msg))

    def shrink(self, content, size, w, h, line=None, after=0, bold=False, floor=None, font=None):
        """largest size ≤ size (down to the floor) at which the text fits h; reports what it did. Fits at h
        exactly: check.py pptx measures the same way and allows no slack"""
        floor = floor or (min(size, max(14, round(size * 0.8))) if size >= 16 else size)
        s = size
        while s > floor and self.need(content, s, w, line, after, bold, font) > h:
            s -= 1
        snippet = re.sub(r"\s+", " ", str(content if not isinstance(content, list) else content[0]).replace("**", ""))[:40]
        if self.need(content, s, w, line, after, bold, font) > h:
            self.note("error", f"text does not fit even at {s}px: «{snippet}…» needs "
                               f"{self.need(content, s, w, line, after, bold, font):.0f}px, has {h:.0f}px. Shorten it or split the slide")
        elif s < size:
            self.note("info", f"shrunk {size}px → {s}px to fit: «{snippet}…»")
        return s

    def text(self, slide, x, y, w, h, content, size=20, color=None, bold=False, font=None,
             align=None, anchor="top", line=None, after=0, fit=True):
        if fit and content:
            size = self.shrink(content, size, w, h, line, after, bold, font=font)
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
            pPr.set("rtl", "1" if RTL_SCRIPT.search(str(content)) or not re.search(r"[A-Za-z]", str(content)) else "0")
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

    def visual(self, slide, v, x, y, w, h, panel=False):
        """an SVG illustration (rendered with the theme's colours) or a photo, fitted into the box; photos are
        cropped to fill it and get their credit line"""
        if not v:
            return False
        if isinstance(v, str):
            v = {"svg": v} if v.lower().endswith(".svg") else {"image": v}
        if v.get("svg"):
            import illustration as I
            theme = dict(self.t)
            if panel:          # on the dark divider panel the drawing takes the panel's light tones
                theme.update(ink=self.t["onPanel"], ink2=self.t["onPanel"], ink3=self.t["onPanel2"],
                             paper=self.t["panel"], raised=self.t.get("panelRaised", self.t["panel"]))
            png = I.png(self.base / v["svg"], self.base / ".illustrations" / f"{Path(v['svg']).stem}-{'p' if panel else 'n'}.png", theme, 900)
            from PIL import Image
            with Image.open(png) as im:
                iw, ih = im.size
            k = min(w / iw, h / ih)
            pw, ph = iw * k, ih * k
            pic = slide.shapes.add_picture(str(png), px(self.X(x + (w - pw) / 2, pw)), px(y + (h - ph) / 2), px(pw), px(ph))
            alt(pic, v.get("alt") or "illustration")
            return True
        path = self.base / v["image"]
        if not path.exists():
            self.note("error", f"photo not found: {v['image']}")
            return False
        from PIL import Image
        with Image.open(path) as im:
            iw, ih = im.size
        pic = slide.shapes.add_picture(str(path), px(self.X(x, w)), px(y), px(w), px(h))
        r_img, r_box = iw / ih, w / h                 # crop to fill the box (object-fit: cover)
        if r_img > r_box:
            c = (1 - r_box / r_img) / 2
            pic.crop_left = pic.crop_right = c
        else:
            c = (1 - r_img / r_box) / 2
            pic.crop_top = pic.crop_bottom = c
        alt(pic, v.get("alt") or "photo")
        if v.get("credit"):
            # a long credit wraps: measure it and grow the dark pill upward (from 8pt down when 10pt needs 3+ lines)
            cr = v["credit"]
            pw = min(w - 24, 9 * len(cr) + 20)
            tw = min(w - 44, 9 * len(cr))
            size = 10
            while size > 8 and len(self.fit.lines(self.loc(cr), size * TYPE_SCALE, self.pt(tw))) > 2:
                size -= 1
            th = self.need(cr, size, tw, line=1.15)
            ph = max(32, round(th + 10))
            self.box(slide, x + w - 12 - pw, y + h - 12 - ph, pw, ph, "#333333", radius=6)
            self.text(slide, x + w - 12 - pw + 10, y + h - 12 - ph + (ph - th) / 2, tw, th, cr,
                      size=size, color="#FFFFFF", line=1.15, fit=False)
        return True

    def logo_pic(self, slide, x, y, height, center_w=None, on_dark=None):
        """the institute logo at design (x, y), `height` tall (centred in center_w when given). On a dark style a
        logo with an opaque light background gets a light plate behind it (styles.logo_needs_plate)"""
        import styles as S
        path = self.base / self.spec["logo"]
        plate = S.logo_needs_plate(path, self.t, on_dark=on_dark)
        pad = max(6, round(height * 0.12)) if plate else 0
        if plate:
            box = self.box(slide, 0, 0, 10, 10, "#FFFFFF", radius=max(4, self.t.get("radius", 20) // 2))
        pic = slide.shapes.add_picture(str(path), 0, 0, height=px(height))
        w = to_px(pic.width)
        if center_w is not None:
            x = x + (center_w - w) / 2
        pic.left, pic.top = px(self.X(x, w)), px(y)
        if plate:
            box.left, box.top = px(self.X(x - pad, w + 2 * pad)), px(y - pad)
            box.width, box.height = px(w + 2 * pad), px(height + 2 * pad)
        return w

    def mark(self, slide):
        """start of one reveal step: shapes added after this belong to it (see reveal())"""
        self._steps.append(len(slide.shapes))

    def mark_end(self, slide):
        self._end = len(slide.shapes)

    def reveal(self, slide, s):
        """slides.json "reveal": true → each list item appears on click (PowerPoint, Keynote; Google Slides keeps
        PowerPoint entrance animations as 'appear')"""
        if not s.get("reveal") or not self._steps:
            return
        shapes = list(slide.shapes)
        bounds = self._steps + [getattr(self, "_end", None) or len(shapes)]
        groups = [[sh.shape_id for sh in shapes[a:b]] for a, b in zip(bounds[:-1], bounds[1:])]
        groups = [g for g in groups if g]
        from lxml import etree
        P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"
        ids = iter(range(3, 10000))
        pars = []
        for g in groups:
            effects = []
            for k, spid in enumerate(g):
                a, b = next(ids), next(ids)
                effects.append(
                    f'<p:par><p:cTn id="{a}" presetID="1" presetClass="entr" presetSubtype="0" fill="hold" '
                    f'nodeType="{"clickEffect" if k == 0 else "withEffect"}"><p:stCondLst><p:cond delay="0"/></p:stCondLst>'
                    f'<p:childTnLst><p:set><p:cBhvr><p:cTn id="{b}" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/>'
                    f'</p:stCondLst></p:cTn><p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl><p:attrNameLst><p:attrName>'
                    f'style.visibility</p:attrName></p:attrNameLst></p:cBhvr><p:to><p:strVal val="visible"/></p:to>'
                    f'</p:set></p:childTnLst></p:cTn></p:par>')
            o, i2 = next(ids), next(ids)
            pars.append(f'<p:par><p:cTn id="{o}" fill="hold"><p:stCondLst><p:cond delay="indefinite"/></p:stCondLst>'
                        f'<p:childTnLst><p:par><p:cTn id="{i2}" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst>'
                        f'<p:childTnLst>{"".join(effects)}</p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par>')
        xml = (f'<p:timing xmlns:p="{P_NS}"><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot">'
               f'<p:childTnLst><p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq">'
               f'<p:childTnLst>{"".join(pars)}</p:childTnLst></p:cTn><p:prevCondLst><p:cond evt="onPrev" delay="0">'
               f'<p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst><p:nextCondLst><p:cond evt="onNext" delay="0">'
               f'<p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst></p:seq></p:childTnLst></p:cTn></p:par>'
               f'</p:tnLst></p:timing>')
        sld = slide._element
        ext = sld.find(qn("p:extLst"))
        node = etree.fromstring(xml)
        if ext is not None:
            ext.addprevious(node)
        else:
            sld.append(node)

    BACKUP = {"fa": "پ", "ur": "پ", "ps": "پ", "ar": "ملحق ", "he": "נ"}

    def new(self, s, background=None, kind="content"):
        self.count += 1
        if s.get("backup"):            # backup slides (after the closing) number B1, B2…, outside the main count
            self.backup_no = getattr(self, "backup_no", 0) + 1
        else:
            self.main_no = getattr(self, "main_no", 0) + 1
        self._backup = bool(s.get("backup"))
        self._steps, self._end = [], None
        if self.tpl:
            slide = self.prs.slides.add_slide(self.layout_for(kind))
        else:
            slide = self.prs.slides.add_slide(self.blank)
            self.bg(slide, background or self.t["paper"])
        who = s.get("presenter")
        prev = getattr(self, "_who", None)
        if who:
            self._who = who
        lead = f"[{self._who}] " if who and who != prev else ""         # group talks: the handoff shows in the notes
        if s.get("notes") or lead:
            slide.notes_slide.notes_text_frame.text = lead + s.get("notes", "")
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
            p._p.get_or_add_pPr().set("rtl", "1" if RTL_SCRIPT.search(str(content)) else "0")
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
        if getattr(self, "_backup", False):
            n = self.BACKUP.get(self.primary, "B") + self.loc(str(self.backup_no))
            n = n if not self.digits else re.sub(r"\d", lambda m: self.digits[int(m.group())], n)
        else:
            n = f"{self.loc(f'{self.main_no:02d}')} / {self.loc(f'{self.total:02d}')}"

        self.text(slide, W - 72 - 200, self.B - 56, 200, 24, n, size=10, color=color or self.t["ink3"],
                  align=None)

    def header(self, slide, s, y=64, width=1400):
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
            self.text(slide, 72, y, min(1300, width), 28, s["kicker"], size=11, color=self.t["ink3"])
            y += 36
        if s.get("title"):
            # two lines at 32px is the design; a long title may take a third line (pushing the content down)
            # before it starts to shrink, rather than running into the content below
            th = 110
            if self.need(s["title"], 32, width, 1.15, font=self.hfont) > th:
                th = min(165, self.need(s["title"], 32, width, 1.15, font=self.hfont) + 4)
            self.text(slide, 72, y, width, th, s["title"], size=32, font=self.hfont, line=1.15)
            y += th + 10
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
        vis = s.get("visual") or (s.get("art") if isinstance(s.get("art"), (str,)) or (isinstance(s.get("art"), dict) and (s["art"].get("svg") or s["art"].get("image"))) else None)
        if s.get("institute"):
            ix = 72
            if logo and (self.base / logo).exists() and vis:
                # the logo appears small beside the institute only when the panel carries a picture instead of it
                ix = 72 + self.logo_pic(sl, 72, self.B - 72 - 72, 72) + 16
            self.text(sl, ix, self.B - 72 - 70, 700, 34, s["institute"], size=13, bold=True)
            if s.get("faculty"):
                self.text(sl, ix, self.B - 72 - 34, 700, 30, s["faculty"], size=11, color=self.t["ink3"])
        # the cover's one rich moment: a panel carrying the logo large. Logos are usually drawn for
        # light paper, so the panel is the raised tone when there is a logo, the dark panel otherwise.
        has_logo = bool(logo and (self.base / logo).exists())
        if vis:

            is_photo = not (isinstance(vis, dict) and vis.get("svg")) and not str(vis).lower().endswith(".svg")
            if not is_photo:
                self.box(sl, 1000, 64, 528, self.B - 128, self.t["raised"])
            self.visual(sl, vis, 1000 + (0 if is_photo else 40), 64 + (0 if is_photo else 40),
                        528 - (0 if is_photo else 80), self.B - 128 - (0 if is_photo else 80))
            return
        self.box(sl, 1000, 64, 528, self.B - 128, self.t["raised"] if has_logo else self.t["panel"])
        if logo and (self.base / logo).exists():
            self.logo_pic(sl, 1000, 64 + (self.B - 128 - 300) / 2, 300, center_w=528)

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
        if y > self.B - 40:
            self.note("error", f"{len(s['items'])} agenda rows run {y - self.B + 40:.0f}px past the slide; use ≤ 7 rows")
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
            # details sit at the foot of the safe area, clear of a title or subtitle that wraps; place them by their
            # measured height (a 4:3 template makes the same text taller relative to the grid)
            hh = self.need(lines, 14, 1200, after=4)
            dtop = self.B - 48 - hh
            if sub is not None and s.get("subtitle") and to_px(sub.top + sub.height) > dtop - 16:
                # templates draw the subtitle box far taller than one line: end it above the details
                l, t, w = sub.left, sub.top, sub.width
                sub.left, sub.top, sub.width = l, t, w
                sub.height = max(px(60), px(dtop - 16) - t)
                y = round(to_px(sub.top + sub.height)) + 16
            size = self.shrink(lines, 14, 1200, self.B - 48 - y, after=4)
            hh = self.need(lines, size, 1200, after=4)
            self.text(sl, 200, max(y, self.B - 48 - hh), 1200, hh + 4, lines, size=size,
                      color=self.t["ink2"], align="center", after=4, fit=False)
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
        tw = 820 if s.get("visual") else 1400
        # a long section title (narrow beside a picture) takes the lines it needs; the number moves up to make room
        th = max(120, min(260, self.need(s.get("title", ""), 40, tw, font=self.hfont) + 6))
        ty = 440 - (th - 120) / 2
        self.text(sl, 72, ty - 220, 600, 200, self.loc(n), size=96, color=self.t["onPanel2"])
        self.text(sl, 72, ty, tw, th, s.get("title", ""), size=40, color=self.t["onPanel"], font=self.hfont)
        if s.get("subtitle"):
            self.text(sl, 72, ty + th + 10, tw, 80, s["subtitle"], size=18, color=self.t["onPanel2"])

        self.visual(sl, s.get("visual"), 968, 130, 560, 640, panel=True)
        self.pageno(sl, self.t["onPanel2"])

    def flow(self, entries, top, bottom, gap):
        """stack entries [(content, size, width, line)] from top; every size shrinks together (to 80%) until the
        stack fits above bottom. Returns the y of each entry, its height and the size factor used."""
        for k in [1.0, 0.95, 0.9, 0.85, 0.8]:
            hs = [self.need(c, max(12, round(sz * k)), w, ln) for c, sz, w, ln in entries]
            if top + sum(hs) + gap * max(0, len(hs) - 1) <= bottom:
                break
        total = top + sum(hs) + gap * max(0, len(hs) - 1)
        if total > bottom:
            self.note("error", f"{len(entries)} blocks need {total - top:.0f}px, the slide has {bottom - top:.0f}px. "
                               "Split the slide or move detail to the notes")
        elif k < 1:
            self.note("info", f"text set {round(k * 100)}% smaller to fit the slide")
        ys, y = [], top
        for h in hs:
            ys.append(y)
            y += h + gap
        return ys, hs, k

    def points(self, s):
        sl = self.new(s)
        y = self.header(sl, s) + 8
        bottom = self.B - (110 if s.get("cite") else 70)
        tw = 780 if s.get("visual") else 1180
        if s.get("visual"):
            self.visual(sl, s["visual"], 968, y, 560, bottom - y)
        entries, kinds = [], []
        for it in s["items"]:
            t, d = (it.get("text"), it.get("detail")) if isinstance(it, dict) else (it, None)
            entries.append((t, 20, tw, None)); kinds.append("item")
            if d:
                entries.append((d, 14, tw, None)); kinds.append("detail")
        ys, hs, k = self.flow(entries, y, bottom, 14)
        if ys:                                    # centre the list in the space under the title, as the HTML deck does
            spare = bottom - (ys[-1] + hs[-1])
            if spare > 0:
                ys = [yy + spare / 2 for yy in ys]
        for (c, sz, w, ln), kind, yy, hh in zip(entries, kinds, ys, hs):
            size = max(12, round(sz * k))
            if kind == "item":
                self.mark(sl)
                dot = sl.shapes.add_shape(MSO_SHAPE.OVAL, px(self.X(76, 10)), px(yy + size * 0.55), px(10), px(10))
                dot.fill.solid(); dot.fill.fore_color.rgb = rgb(self.t["ink3"]); dot.line.fill.background()
                self.text(sl, 104, yy, w, hh + 4, c, size=size, fit=False)
            else:
                self.text(sl, 104, yy - 8, w, hh + 4, c, size=size, color=self.t["ink2"], fit=False)
        self.mark_end(sl)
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
            self.mark(sl)
            c = sl.shapes.add_shape(MSO_SHAPE.OVAL, px(self.X(x, 48)), px(y), px(48), px(48))
            c.fill.solid(); c.fill.fore_color.rgb = rgb(self.t["panel"]); c.line.fill.background()
            tf = c.text_frame
            self.fill_para(tf.paragraphs[0], self.loc(str(i + 1)), 14, self.t["onPanel"], False, None, "center", None, 0)
            if i < n - 1:
                self.rule(sl, x + 64, y + 24, w - 56)
            self.text(sl, x, y + 72, w, 40, it.get("title", ""), size=17, bold=True)
            self.text(sl, x, y + 116, w, 220, it.get("text", ""), size=13, color=self.t["ink2"], line=1.3)
        self.mark_end(sl)
        self.pageno(sl)

    def compare(self, s):
        sl = self.new(s)
        y = self.header(sl, s) + 16
        for k, side in enumerate(("left", "right")):
            d = s[side]
            self.mark(sl)
            x = 72 + k * (716 + 24)
            dark = k == 1
            self.box(sl, x, y, 716, self.B - y - 110, self.t["panel"] if dark else self.t["raised"])
            fg = self.t["onPanel"] if dark else self.t["ink"]
            fg2 = self.t["onPanel2"] if dark else self.t["ink2"]
            self.text(sl, x + 40, y + 36, 636, 44, d.get("title", ""), size=20, bold=True, color=fg)
            self.text(sl, x + 40, y + 100, 636, self.B - y - 260, d.get("items", []), size=15, color=fg2, line=1.3, after=10)
        self.mark_end(sl)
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
        # PowerPoint grows rows to fit their text, so a long table silently runs off the slide: measure it
        colw = 1456 / nc - 32
        need = sum(max(self.need(str(v), 12, colw, bold=(header and i == 0) or j == 0) for j, v in enumerate(r)) + 16
                   for i, r in enumerate(all_rows))
        room = self.B - (110 if s.get("cite") else 70) - y
        if need > room:
            self.note("error", f"table needs about {need:.0f}px, the slide has {room:.0f}px: split the rows over two slides")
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
        render_png(s["diagram"], png, self.lang, self.t, F.resolve_pair(self.spec), w, int(h))
        x = 72 + (1456 - w if side else 0)
        pic = sl.shapes.add_picture(str(png), px(self.X(x, w)), px(y), width=px(w))
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from build_docx import diagram_alt
        alt(pic, s.get("alt") or diagram_alt(s["diagram"]))
        if side:
            sw = 1456 - w - 80
            ys, hs, k = self.flow([(it, 16, sw, 1.3) for it in side], y + 40, self.B - 110, 24)
            for it, yy, hh in zip(side, ys, hs):
                self.mark(sl)
                dot = sl.shapes.add_shape(MSO_SHAPE.OVAL, px(self.X(76, 10)), px(yy + 14), px(10), px(10))
                dot.fill.solid(); dot.fill.fore_color.rgb = rgb(self.t["ink3"]); dot.line.fill.background()
                self.text(sl, 100, yy, sw, hh + 4, it, size=max(12, round(16 * k)), line=1.3, fit=False)
            self.mark_end(sl)
        if s.get("cite"):
            self.text(sl, 72, self.B - 100, 1100, 28, s["cite"], size=10, color=self.t["ink3"])
        self.pageno(sl)

    def equation(self, s):
        """TeX rendered to transparent PNG (mathrender.py), centred, left to right; symbol legend below"""
        import mathrender as M
        sl = self.new(s)
        y = self.header(sl, s) + 24
        lines = s["tex"] if isinstance(s["tex"], list) else [s["tex"]]
        where = s.get("where", [])
        bottom = self.B - (110 if s.get("cite") else 70)
        pngs = []
        for tex in lines:
            err = M.check(tex)
            if err:
                raise SystemExit(f"equation cannot be typeset: {tex!r}: {err}")
            pngs.append(M.cached_png(tex, self.base / ".equations", self.t["ink"], 40))
        eq_h = sum(h for _, _, h in pngs) / self.pt(1) + 24 * (len(pngs) - 1)
        room = bottom - y - (len(where) * 52 + (32 if where else 0))
        k = min(1.0, room / eq_h if eq_h else 1, min((1456 / (w / self.pt(1)) for _, w, _ in pngs), default=1))
        if k < 0.6:
            self.note("error", f"equation block needs {eq_h:.0f}px, has {room:.0f}px: split it over two slides")
        for png, w_pt, h_pt in pngs:
            w, h = w_pt / self.pt(1) * k, h_pt / self.pt(1) * k
            pic = sl.shapes.add_picture(str(png), px((W - w) / 2), px(y), px(w), px(h))
            alt(pic, png.stem)
            y += h + 24
        y += 8
        for sym, meaning in where:
            spng, sw, sh = M.cached_png(sym, self.base / ".equations", self.t["ink"], 24)
            w, h = sw / self.pt(1), sh / self.pt(1)
            x_sym = 560 - w if not self.rtl else W - 560
            sl.shapes.add_picture(str(spng), px(x_sym), px(y + (40 - h) / 2), px(w), px(h))
            self.text(sl, 592, y + 4, 860, 40, meaning, size=17, color=self.t["ink2"])
            y += 52
        if s.get("cite"):
            self.text(sl, 72, self.B - 100, 1100, 28, s["cite"], size=10, color=self.t["ink3"])
        self.pageno(sl)

    def code(self, s):
        """monospace block on a raised panel, left to right in every deck"""
        sl = self.new(s)
        y = self.header(sl, s) + 16
        bottom = self.B - (110 if s.get("caption") or s.get("cite") else 70)
        mono = (self.spec.get("mono_font", F.CATALOG.get("mono", "Courier New")),) * 2
        code = str(s["code"]).rstrip().replace("\t", "    ").split("\n")
        self.box(sl, 72, y, 1456, bottom - y, self.t["raised"])
        size = 16
        while size > 11 and self.need(code, size, 1376, 1.25) > bottom - y - 64:
            size -= 1
        if self.need(code, size, 1376, 1.25) > bottom - y - 64:
            self.note("error", f"code needs more room than the slide has at {size}px: show fewer lines")
        tb = sl.shapes.add_textbox(px(112), px(y + 32), px(1376), px(bottom - y - 64))
        tf = tb.text_frame; tf.word_wrap = True
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        for i, line in enumerate(code):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.alignment = PP_ALIGN.LEFT
            p.line_spacing = 1.25
            p._p.get_or_add_pPr().set("rtl", "0")
            r = p.add_run(); r.text = line or " "
            r.font.size = Pt(round(size * TYPE_SCALE, 1)); r.font.color.rgb = rgb(self.t["ink"])
            rPr = r._r.get_or_add_rPr()
            for tag in ("a:latin", "a:cs"):
                el = rPr.makeelement(qn(tag), {"typeface": mono[0]}); rPr.append(el)
        if s.get("caption"):
            self.text(sl, 72, self.B - 100, 1456, 28, s["caption"], size=11, color=self.t["ink3"])
        elif s.get("cite"):
            self.text(sl, 72, self.B - 100, 1100, 28, s["cite"], size=10, color=self.t["ink3"])
        self.pageno(sl)

    def keys(self, s):
        sl = self.new(s)
        y = self.header(sl, {"kicker": s.get("kicker"), "title": s.get("title")}, width=820)
        ys, hs, k = self.flow([(it, 15, 760, 1.25) for it in s["items"]], y + 14, self.B - 70, 30)
        for i, (it, yy, hh) in enumerate(zip(s["items"], ys, hs), 1):
            self.mark(sl)
            self.rule(sl, 72, yy - 14, 820, self.t["line"])
            self.text(sl, 72, yy + 4, 50, 40, self.loc(str(i)), size=14, color=self.t["ink3"], fit=False)
            self.text(sl, 130, yy, 760, hh + 4, it, size=max(12, round(15 * k)), color=self.t["ink2"], line=1.25, fit=False)
        self.mark_end(sl)
        top = max(64, self.top + 24)
        self.box(sl, 940, top, 588, self.B - 64 - top, self.t["panel"])
        if s.get("closing"):
            self.text(sl, 990, top + 56, 488, 400, s["closing"], size=28, color=self.t["onPanel"], font=self.hfont, line=1.25)
        logo = self.spec.get("logo")
        if logo and (self.base / logo).exists():
            import styles as S
            self.logo_pic(sl, 990, self.B - 64 - 48 - 40, 48, on_dark=S.panel_is_dark(self.t))

        self.pageno(sl)

    def questions(self, s):
        sl = self.new(s)
        y = self.header(sl, s) + 8
        entries = [(q, 22, 1370, 1.25) for q in s["items"]]
        ys, hs, k = self.flow(entries, y + 18, self.B - 70, 36)
        for i, (q, yy, hh) in enumerate(zip(s["items"], ys, hs), 1):
            self.mark(sl)
            self.rule(sl, 72, yy - 18, 1456, self.t["line"])
            self.text(sl, 72, yy + 8, 60, 40, self.loc(str(i)), size=14, color=self.t["ink3"], fit=False)
            self.text(sl, 150, yy, 1370, hh + 4, q, size=max(12, round(22 * k)), line=1.25, fit=False)
        self.mark_end(sl)
        if ys:
            self.rule(sl, 72, ys[-1] + hs[-1] + 18, 1456, self.t["line"])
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
                if y > self.B - 40:
                    self.note("error", f"glossary column runs past the slide at «{term}»; use ≤ {2 * int((self.B - 40 - y0) / 56)} terms")
        self.pageno(sl)

    def references(self, s):
        sl = self.new(s)
        y = self.header(sl, s) + 8
        self.text(sl, 72, y, 1456, self.B - y - 100, s["items"], size=13, color=self.t["ink2"], line=1.3, after=10)
        self.pageno(sl)

    # ---------- pagination ----------
    CONT = {"fa": "(ادامه)", "ur": "(جاری)", "ps": "(ادامه)", "ar": "(تابع)", "he": "(המשך)"}

    def header_bottom(self, s, width=1400):
        """the y where content starts under this slide's header (what header() returns), without drawing"""
        y = max(64, self.top + 40)
        if self.tpl:
            return y + 140
        if s.get("kicker"):
            y += 36
        if s.get("title"):
            th = 110
            if self.need(s["title"], 32, width, 1.15, font=self.hfont) > th:
                th = min(165, self.need(s["title"], 32, width, 1.15, font=self.hfont) + 4)
            y += th + 10
        return y

    def continued(self, s, k, **extra):
        """continuation slide k (1-based) of a slide that was split: same title + (cont.), no repeated notes"""
        mark = self.CONT.get(self.primary, "(cont.)")
        c = {**s, **extra}
        if k > 1:
            c["title"] = f"{s.get('title', '')} {mark}".strip()
            c["notes"] = mark
            c.pop("reveal", None)
        return c

    def chunks(self, items, fits):
        """split items greedily: each chunk is the longest run for which fits(chunk) is true (at least one item)"""
        out, cur = [], []
        for it in items:
            if cur and not fits(cur + [it]):
                out.append(cur)
                cur = []
            cur.append(it)
        if cur:
            out.append(cur)
        return out

    def paginate(self, slides):
        """long references, glossaries and tables continue on further slides (PowerPoint has no scrolling and
        no auto-fit we can rely on), with the title marked (cont.) and a table's header row repeated"""
        out = []
        for s in slides:
            lay = s.get("layout")
            if s.get("paginate") is False or lay not in ("references", "glossary", "table"):
                out.append(s)
                continue
            if lay == "references":
                y = self.header_bottom(s) + 8
                room = self.B - y - 100
                parts = self.chunks(s["items"], lambda c: self.need(c, 13, 1456, 1.3, 10) <= room)
                out += [self.continued(s, k, items=p) for k, p in enumerate(parts, 1)]
            elif lay == "glossary":
                y0 = self.header_bottom(s) + 8
                per = max(1, 2 * int((self.B - 40 - y0) / 56))
                items = s["items"]
                parts = [items[i:i + per] for i in range(0, len(items), per)]
                out += [self.continued(s, k, items=p) for k, p in enumerate(parts, 1)]
            else:
                header, rows = s.get("header", []), s.get("rows", [])
                if not rows:
                    out.append(s)
                    continue
                nc = len(header or rows[0])
                colw = 1456 / nc - 32
                y = self.header_bottom(s) + 8
                room = self.B - (110 if s.get("cite") else 70) - y

                def row_h(r, bold_all=False):
                    return max(self.need(str(v), 12, colw, bold=bold_all or j == 0) for j, v in enumerate(r)) + 16
                head_h = row_h(header, True) if header else 0
                parts = self.chunks(rows, lambda c: head_h + sum(row_h(r) for r in c) <= room)
                out += [self.continued(s, k, rows=p) for k, p in enumerate(parts, 1)]
        return out

    def build(self, out):
        if not self.spec.get("slides"):
            raise SystemExit("the spec has no slides")
        slides = self.paginate(self.spec["slides"])
        if len(slides) > len(self.spec["slides"]):
            print(f"· {len(slides) - len(self.spec['slides'])} continuation slide(s) added for long references, "
                  "glossaries or tables")
        self.total = sum(1 for s in slides if not s.get("backup"))
        for s in slides:

            fn = getattr(self, s["layout"], None)
            if not fn:
                raise SystemExit(f"unknown layout: {s['layout']}")
            fn(s)
            self.reveal(self.prs.slides[-1], s)
        self.prs.core_properties.title = next((s.get("title", "") for s in self.spec["slides"] if s["layout"] == "cover"), "")
        self.prs.core_properties.language = self.lang
        self.prs.save(out)
        print(f"wrote {out}: {self.count} slides, {'RTL' if self.rtl else 'LTR'}, fonts {self.font[0]} + {self.font[1]} "
              "(PowerPoint needs them installed: fonts.py install --pair N, after asking the user)")
        errors = 0
        for n, level, msg in self.issues:
            mark = {"error": "✗", "info": "·"}[level]
            errors += level == "error"
            print(f"{mark} slide {n}: {msg}", file=sys.stderr if level == "error" else sys.stdout)
        if errors:
            print(f"{errors} slide(s) overflow. Fix the spec and rebuild; check.py pptx {out} re-measures.", file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    if any(a in ("-h", "--help") for a in sys.argv[1:]):
        print((__doc__ or "").strip())
        sys.exit(0)
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    sp = Path(sys.argv[1]).resolve()
    Deck(json.loads(sp.read_text(encoding="utf-8")), sp.parent).build(sys.argv[2])
