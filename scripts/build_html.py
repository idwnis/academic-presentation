#!/usr/bin/env python3
"""Build the HTML deck from slides.json, the same spec build_pptx.py reads.

  python3 build_html.py slides.json out_dir [--engine carousel|impress]

One spec, every platform: the HTML deck, impress.js and PowerPoint stay identical in content.
out_dir receives index.html (or impress.html), deck.js, style.css, theme.css, fonts.css,
fonts/, the logo and any images or rendered diagrams.

Spec (see build_pptx.py for the shared layouts):
  {"lang": "fa", "theme": "theme.json", "font_pair": 1, "logo": "source/logo.png", "duration_min": 15,
   "labels": {"slide": "اسلاید", "prev": "قبلی", "next": "بعدی", "nav": "پیمایش اسلایدها",
              "hint": "← → یا کشیدن · F تمام‌صفحه · N یادداشت · P نمای ارائه‌دهنده"},
   "slides": [ {"layout": "...", ..., "notes": "...", "nav": "short HUD label", "min": 1.5} ]}
  ("min" per slide and "duration_min" feed the presenter view's ahead/behind pace.)

Extra layout for HTML and PowerPoint alike:
  {"layout": "diagram", "kicker": "", "title": "", "diagram": {"kind": "cycle", ...}, "cite": "", "side": ["point", …]}

Text: **term** in a title becomes the marker-stroke key term; **bold** elsewhere is bold.
Latin runs inside RTL text are isolated with <bdi>, ASCII digits in Arabic-script text become native.
"""
import argparse
import html
import json
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import diagrams as D
import markup as M  # noqa: E402
import fonts as F     # noqa: E402
import styles as S    # noqa: E402

DECK = HERE.parent / "assets" / "html-deck"
RTL = D.RTL
ARABIC = re.compile(r"[؀-ۿ]")
RTL_SCRIPT = re.compile(r"[\u0590-\u05FF\uFB1D-\uFB4F\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")  # Hebrew + Arabic script: direction
DEFAULT_LABELS = {
    "fa": {"slide": "اسلاید", "prev": "قبلی", "next": "بعدی", "nav": "پیمایش اسلایدها",
           "hint": "← → یا کشیدن · F تمام‌صفحه · N یادداشت · P نمای ارائه‌دهنده", "presenter": "ارائه‌دهنده", "notes": "یادداشت",
           "backup": "پیوست", "backup_short": "پ"},
    "ar": {"slide": "شريحة", "prev": "السابق", "next": "التالي", "nav": "التنقل بين الشرائح",
           "hint": "← → أو السحب · F ملء الشاشة · N الملاحظات · P عرض المقدم", "backup": "ملحق", "backup_short": "م"},
    "he": {"slide": "שקופית", "prev": "הקודם", "next": "הבא", "nav": "ניווט בשקופיות",
           "hint": "← → או החלקה · F מסך מלא · N הערות · P תצוגת מציג", "backup": "נספח", "backup_short": "נ"},
    "en": {"slide": "Slide", "prev": "Previous", "next": "Next", "nav": "Slide navigation",
           "hint": "← → or swipe · F fullscreen · N notes · P presenter view", "backup": "Backup", "backup_short": "B"},
}


def title_cls(title):
    """long cover titles step down a size so the facts and institute line stay on the slide"""
    n = len(re.sub(r"\*\*", "", str(title or "")))
    return " xlong" if n > 60 else " long" if n > 34 else ""


class HtmlDeck:

    def __init__(self, spec, base, out, engine):
        self.spec, self.base, self.out, self.engine = spec, base, out, engine
        self.lang = spec.get("lang", "en")
        self.primary = self.lang.split("-")[0]
        self.rtl = self.primary in RTL
        self.ctx = D.Ctx(self.lang)
        self.labels = {**DEFAULT_LABELS.get(self.primary, DEFAULT_LABELS["en"]), **spec.get("labels", {})}
        self.logo = None

    # ---------- text ----------
    def t(self, s, mark=False):
        """escape + inline markup + digits + bidi isolation"""
        s = str(s or "")
        ltr = self.rtl and M.latin_only(s)        # an English line in an RTL deck: left-to-right order, digits as written
        if ARABIC.search(s):
            s = self.ctx.n(s) if self.primary in D.NATIVE else s
        if self.rtl and RTL_SCRIPT.search(s):   # isolate Latin runs inside RTL text (before escaping, so entities stay whole)
            s = "".join(f"<bdi>{html.escape(p)}</bdi>" if latin else html.escape(p) for p, latin in D.bidi_runs(s))
        else:
            s = html.escape(s)
        s = D.keep_ranges(s)            # «۵۵–۷۲.» never breaks at the dash or before the period
        used = [False]

        def bold(m):
            if mark and not used[0]:
                used[0] = True
                return f'<span class="mark">{m.group(1)}</span>'
            return f"<b>{m.group(1)}</b>"
        s = re.sub(r"\*\*(.+?)\*\*", bold, s)
        s = M.sup_html(s)                                                               # **term**^1, x^{2}
        s = re.sub(r"(?<![*\w])\*([^*\s][^*]*?)\*(?![*\w])", r"<i>\1</i>", s)       # *title* in references
        return f'<bdi dir="ltr">{s}</bdi>' if ltr and s else s

    def logo_img(self, attrs="", on_panel=False):
        """the institute logo; on a dark surface a logo with a white background, or a transparent logo with dark
        artwork, sits on a light plate (on_panel: the logo sits on the dark closing panel)"""
        if self.logo_plate_panel if on_panel else self.logo_plate:
            return f'<span class="logo-badge" {attrs}><img src="{self.logo}" alt=""></span>'
        return f'<img src="{self.logo}" alt="" {attrs}>'.replace(' >', '>')

    def num(self, n):

        return self.ctx.n(n)

    # ---------- assets ----------
    def asset(self, rel):
        """copy an image next to the deck, return its relative name"""
        if not rel:
            return None
        src = (self.base / rel).resolve()
        if not src.exists():
            print(f"! missing file {rel}", file=sys.stderr)
            return None
        dst = self.out / "media" / src.name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        return f"media/{src.name}"

    def setup(self):
        self.out.mkdir(parents=True, exist_ok=True)
        for f in ("deck.js", "style.css"):
            shutil.copy2(DECK / f, self.out / f)
        if self.engine == "impress":
            (self.out / "lib").mkdir(exist_ok=True)
            shutil.copy2(DECK / "lib" / "impress.js", self.out / "lib" / "impress.js")
        th = self.spec.get("theme")
        if isinstance(th, str):
            if not (self.base / th).exists():
                raise SystemExit(f"theme file not found: {self.base / th}. Make it with styles.py theme --style N "
                                 f"--out-json {th}, or remove \"theme\" from the spec")
            th = json.loads((self.base / th).read_text(encoding="utf-8"))
        self.theme = th or {}
        if th:
            (self.out / "theme.css").write_text(S.theme_css(th), encoding="utf-8")
        else:
            shutil.copy2(DECK / "theme.css", self.out / "theme.css")
        pair = F.resolve_pair(self.spec)
        F.cmd_css(argparse.Namespace(quiet=True, pair=pair, dest=str(self.out / "fonts"), out=str(self.out / "fonts.css"),
                                     mono=F.spec_has_code(self.spec)))
        self.logo = self.asset(self.spec.get("logo"))
        self.logo_plate = bool(self.logo) and S.logo_needs_plate(self.base / self.spec["logo"], self.theme)
        self.logo_plate_panel = bool(self.logo) and S.logo_needs_plate(self.base / self.spec["logo"], self.theme,
                                                                       on_dark=S.panel_is_dark(self.theme))
        if self.logo_plate:
            print("· the logo would not read on this dark style (white box or dark artwork): set on a light plate "
                  "(a transparent PNG or SVG logo with light artwork avoids the plate)")

    # ---------- pieces ----------
    def head(self, s, i0=0):
        h = ""
        if s.get("kicker"):
            h += f'<span class="kicker a" style="--i:{i0}">{self.t(s["kicker"])}</span>'
        if s.get("title"):
            h += f'<h2 class="a" style="--i:{i0 + 1}">{self.t(s["title"], mark=True)}</h2>'
        if s.get("subtitle"):
            h += f'<p class="sub a" style="--i:{i0 + 2}">{self.t(s["subtitle"])}</p>'
        return h

    def cite(self, s, i=6):
        return f'<p class="cite a" style="--i:{i}">{self.t(s["cite"])}</p>' if s.get("cite") else ""

    def notes(self, s):
        return f'<aside class="notes">{self.t(s["notes"])}</aside>' if s.get("notes") else ""

    def section(self, s, body, cls="", title=None):
        nav = s.get("nav") or title or re.sub(r"\*\*", "", str(s.get("title") or s.get("kicker") or ""))
        nav = nav if len(nav) <= 40 else nav[:38] + "…"
        c = f"slide {cls}".strip()
        if s.get("backup"):              # after the closing: numbered B1, B2…, outside the talk's count and timing
            c += " backup"
        mins = f' data-min="{s["min"]}"' if s.get("min") and not s.get("backup") else ""   # the presenter pace

        if s.get("reveal"):          # list items (and compare cards) appear one per "next"
            c += " reveal"
            body = re.sub(r'<li class="a"', '<li class="a rv"', body)
            body = re.sub(r'<div class="card( dark)? a"', lambda m: f'<div class="card{m.group(1) or ""} a rv"', body)
        who = self.presenter_of(s)
        who = f' data-presenter="{html.escape(who)}"' if who else ""
        return f'<section class="{c}" data-title="{html.escape(nav)}"{mins}{who}>{body}{self.notes(s)}</section>'

    def page(self, s, inner, cls=""):
        """header, then the content in a body that fills the slide and centres vertically, then the source line.
        With "visual" the body splits: content on the start side, the illustration or photo toward the end."""
        vis = self.visual(s.get("visual"))
        if vis:
            inner = f'<div class="with-visual"><div class="wv-content">{inner}</div>{vis}</div>'
        few = ""
        if s.get("layout") == "points" and len(s.get("items", [])) <= 3:
            few = " few"
        return self.section(s, self.head(s) + f'<div class="body{few}">{inner}</div>' + self.cite(s), cls)

    def visual(self, v, cls="visual a"):
        """an SVG illustration (inlined so it takes the theme colours) or a photo with its credit"""
        if not v:
            return ""
        if isinstance(v, str):
            v = {"svg": v} if v.lower().endswith(".svg") else {"image": v}
        alt = html.escape(v.get("alt", ""))
        if v.get("svg"):
            import illustration as I
            svg = I.inline(self.base / v["svg"], alt)
            return f'<figure class="{cls} illus" style="--i:2">{svg}</figure>'
        src = self.asset(v["image"])
        credit = f'<figcaption class="credit">{self.t(v["credit"])}</figcaption>' if v.get("credit") else ""
        fit = " contain" if v.get("fit") == "contain" else ""
        return f'<figure class="{cls} photo{fit}" style="--i:2"><img src="{src}" alt="{alt}">{credit}</figure>'

    def presenter_of(self, s):
        """group talks: "presenter" on a slide carries forward until the next slide names someone else"""
        if s.get("presenter"):
            self._who = s["presenter"]
        return getattr(self, "_who", "")

    # ---------- layouts ----------
    def cover(self, s):
        facts = "".join(f"<div><dt>{self.t(k)}</dt><dd>{self.t(v)}</dd></div>" for k, v in s.get("facts", []))
        art = s.get("art") or s.get("visual")
        logo_in_panel = bool(self.logo) and not art        # the panel shows the logo large: don't repeat it small
        inst = ""
        if s.get("institute"):
            img = self.logo_img() if self.logo and not logo_in_panel else ""
            inst = (f'<div class="inst a" style="--i:4">{img}<div><strong>{self.t(s["institute"])}</strong>'
                    f'<span>{self.t(s.get("faculty", ""))}</span></div></div>')
        if art and isinstance(art, (dict, str)) and (isinstance(art, str) or art.get("svg") or art.get("image")):
            v = self.visual(art, cls="cover-visual")          # an illustration or a photo fills the cover panel
            art_html = v
            art_cls = "cover-art " + ("illus-panel" if "illus" in v else "photo-panel")
        elif art and isinstance(art, dict):
            art_html = D.render(art, self.lang, 560, 760)
            art_cls = "cover-art plain"
        elif self.logo:
            art_html = self.logo_img('style="width:56%;height:auto"')
            art_cls = "cover-art light"
        else:
            art_html, art_cls = "", "cover-art"
        top = f'<span class="kicker a" style="--i:0">{self.t(s.get("top_line"))}</span>' if s.get("top_line") else ""
        body = (f'<div class="cover"><div class="cover-text">{top}'
                f'<span class="kicker a" style="--i:0">{self.t(s.get("kicker", ""))}</span>'
                f'<h1 class="a{title_cls(s.get("title", ""))}" style="--i:1">{self.t(s.get("title", ""), mark=True)}</h1>'
                f'<p class="lead a" style="--i:2">{self.t(s.get("subtitle", ""))}</p>'
                f'<dl class="facts a" style="--i:3">{facts}</dl>{inst}</div>'
                f'<div class="{art_cls} a" style="--i:1">{art_html}</div></div>')
        return self.section(s, body, "bare", s.get("nav") or self.labels.get("cover", "·"))

    def agenda(self, s):
        items = "".join(f"<li><b>{self.t(a[0] if isinstance(a, list) else a)}</b>"
                        f"<span>{self.t(a[1] if isinstance(a, list) and len(a) > 1 else '')}</span></li>"
                        for a in s["items"])
        return self.page(s, f'<ol class="toc a" style="--i:2">{items}</ol>')

    def divider(self, s):
        n = str(int(s.get("number", 1))) if self.primary in D.NATIVE else f"{int(s.get('number', 1)):02d}"
        body = (f'<span class="big num a" style="--i:0">{self.num(n)}</span>'
                f'<h2 class="a" style="--i:1">{self.t(s.get("title", ""))}</h2>'
                f'<p class="sub a" style="--i:2">{self.t(s.get("subtitle", ""))}</p>')
        vis = self.visual(s.get("visual"), cls="divider-visual a")
        if vis:
            body = f'<div class="divider-split"><div>{body}</div>{vis}</div>'
        return self.section(s, body, "divider")

    def points(self, s):
        lis = ""
        for i, it in enumerate(s["items"]):
            t, d = (it.get("text"), it.get("detail")) if isinstance(it, dict) else (it, None)
            small = f"<small>{self.t(d)}</small>" if d else ""
            lis += f'<li class="a" style="--i:{min(i + 2, 6)}">{self.t(t)}{small}</li>'
        return self.page(s, f'<ul class="points">{lis}</ul>')

    def steps(self, s):
        lis = "".join(f'<li class="a" style="--i:{min(i + 2, 6)}"><h3>{self.t(it.get("title"))}</h3><p>{self.t(it.get("text"))}</p></li>'
                      for i, it in enumerate(s["items"]))
        return self.page(s, f'<ol class="steps">{lis}</ol>')

    def compare(self, s):
        cards = ""
        for k, side in enumerate(("left", "right")):
            d = s[side]
            lis = "".join(f"<li>{self.t(x)}</li>" for x in d.get("items", []))
            cards += f'<div class="card{" dark" if k else ""} a" style="--i:{k + 2}"><h3>{self.t(d.get("title"))}</h3><ul>{lis}</ul></div>'
        return self.page(s, f'<div class="versus">{cards}</div>')

    def stats(self, s):
        n = len(s["items"])
        cards = ""
        for i, it in enumerate(s["items"]):
            v = str(it["value"])
            count = f' data-count="{v}"' if v.isdigit() else ""
            cards += (f'<div class="stat a" style="--i:{min(i + 2, 6)}"><span class="n{" key" if it.get("key") else ""}"{count}>'
                      f'{self.num(v)}</span><p>{self.t(it.get("label"))}</p></div>')
        return self.page(s, f'<div class="grid cols-{min(n, 4)}">{cards}</div>')

    def table(self, s):
        th = "".join(f"<th>{self.t(h)}</th>" for h in s.get("header", []))
        rows = "".join("<tr>" + "".join(f"<td>{self.t(c)}</td>" for c in r) + "</tr>" for r in s["rows"])
        return self.page(s, f'<table class="tbl a" style="--i:2"><thead><tr>{th}</tr></thead><tbody>{rows}</tbody></table>')

    def quote(self, s):
        q = ("«{}»" if self.primary == "fa" else "“{}”").format(s["text"])
        body = (f'<figure class="quote"><blockquote class="a" style="--i:0">{self.t(q)}</blockquote>'
                f'<figcaption class="a" style="--i:1">{self.t(s.get("cite", ""))}</figcaption></figure>')
        return self.section(s, body, title=s.get("nav") or s.get("cite", ""))

    def image(self, s):
        src = self.asset(s["path"])
        cap = f"<figcaption>{self.t(s['caption'])}</figcaption>" if s.get("caption") else ""
        return self.page(s, f'<figure class="figure a" style="--i:2"><img src="{src}" alt="{html.escape(s.get("alt", s.get("caption", "")))}">{cap}</figure>')

    def diagram(self, s):
        side = s.get("side")
        w = 900 if side else 1456
        h = 560 if not s.get("subtitle") else 500
        dg = D.render(s["diagram"], self.lang, w, h)
        from build_docx import diagram_alt
        label = html.escape(s.get("alt") or diagram_alt(s["diagram"]))
        if side:
            lis = "".join(f'<li class="a" style="--i:{min(i + 3, 6)}">{self.t(x)}</li>' for i, x in enumerate(side))
            # text on the start side, the visual toward the end (left in RTL, right in LTR)
            body = f'<div class="diagram-split"><ul class="points">{lis}</ul><div class="diagram a" style="--i:2" role="img" aria-label="{label}">{dg}</div></div>'
        else:
            body = f'<div class="diagram a" style="--i:2" role="img" aria-label="{label}">{dg}</div>'
        return self.page(s, body)

    def equation(self, s):
        """{"layout": "equation", "title", "tex": "…" or [lines], "where": [["N", "population size"]], "cite"}"""
        import mathrender as M
        ink = self.theme.get("ink", "#19324D")
        lines = s["tex"] if isinstance(s["tex"], list) else [s["tex"]]
        for tex in lines + [w[0] for w in s.get("where", [])]:
            err = M.check(tex)
            if err:
                raise SystemExit(f"equation cannot be typeset: {tex!r}: {err}")
        eqs = "".join(M.svg(t, ink, 64) for t in lines)
        where = ""
        if s.get("where"):
            rows = "".join(f'<dt dir="ltr">{M.svg(sym, ink, 36)}</dt><dd>{self.t(m)}</dd>' for sym, m in s["where"])
            where = f'<dl class="where a" style="--i:3">{rows}</dl>'
        body = f'<div class="equation a" style="--i:2" dir="ltr">{eqs}</div>{where}'
        return self.page(s, body)

    def code(self, s):
        """{"layout": "code", "title", "code": "…", "caption"}: monospace, always left to right"""
        cap = f'<p class="code-cap a" style="--i:3">{self.t(s["caption"])}</p>' if s.get("caption") else ""
        body = f'<pre class="code a" style="--i:2" dir="ltr"><code>{html.escape(str(s["code"]).rstrip())}</code></pre>{cap}'
        return self.page(s, body)

    def keys(self, s):
        lis = "".join(f'<li class="a" style="--i:{min(i + 2, 6)}"><span>{self.t(x)}</span></li>' for i, x in enumerate(s["items"]))
        logo = self.logo_img(on_panel=True) if self.logo else ""
        panel = (f'<div class="panel a" style="--i:2"><h2>{self.t(s.get("closing", ""))}</h2>'
                 f'<div class="thanks">{logo}<span>{self.t(s.get("thanks", ""))}</span></div></div>')
        body = f'<div class="closing"><div>{self.head(s)}<ol class="keys">{lis}</ol></div>{panel}</div>'
        return self.section(s, body)

    def questions(self, s):
        lis = "".join(f'<li class="a" style="--i:{min(i + 2, 6)}">{self.t(q)}</li>' for i, q in enumerate(s["items"]))
        return self.page(s, f'<ol class="qs">{lis}</ol>')

    def glossary(self, s):
        rows = "".join(f"<div><b>{self.t(a)}</b><span>{html.escape(str(b))}</span></div>" for a, b in s["items"])
        return self.page(s, f'<div class="gloss a" style="--i:2">{rows}</div>')

    def references(self, s):
        lis = "".join(f'<li dir="auto">{self.t(r)}</li>' for r in s["items"])
        return self.page(s, f'<ol class="refs a" style="--i:2">{lis}</ol>')

    # ---------- pagination ----------
    CONT = {"fa": "(ادامه)", "ur": "(جاری)", "ps": "(ادامه)", "ar": "(تابع)", "he": "(המשך)"}

    def fit(self):
        """the text measurer for the deck's body font pair (the same one build_pptx uses)"""
        if not hasattr(self, "_fit"):
            from textfit import Fit
            cat = json.loads((DECK.parent.parent / "references" / "fonts.json").read_text(encoding="utf-8"))
            pair = next((p for p in cat["pairs"] if p["id"] == int(F.resolve_pair(self.spec))), cat["pairs"][0])
            f = self.spec.get("fonts", {})
            self._fit = Fit((f.get("latin", pair["en"]), f.get("arabic", pair.get("fa_body", pair["fa"]))))
        return self._fit

    def lines_px(self, text, size, width, lh):
        return len(self.fit().lines(self.ctx.n(text) if self.primary in D.NATIVE else text, size, width)) * size * lh

    def body_room(self, s):
        """px left for the body (its 24px padding taken off) under the header and above the source line"""
        lh = 1.8 if self.rtl and self.primary != "he" else 1.6
        room = 900 - 64 - 72 - 48
        if s.get("kicker"):
            room -= 20 * 1.5
        if s.get("title"):
            room -= self.lines_px(re.sub(r"\*\*", "", str(s["title"])), 60, 1380, 1.4 if self.rtl else 1.2) + 8
        if s.get("subtitle"):
            room -= self.lines_px(s["subtitle"], 28, 1120, lh) + 12
        if s.get("cite"):
            room -= 18 * lh + 16
        return room * 0.96                 # measured a little high on purpose: a spare line beats a spill

    def continued(self, s, k, items):
        c = {**s, "items": items}
        if k > 1:
            c["title"] = f"{s.get('title', '')} {self.CONT.get(self.primary, '(cont.)')}".strip()
            c["notes"] = self.CONT.get(self.primary, "(cont.)")
            c.pop("reveal", None)
        return c

    def paginate(self, slides):
        """long references and glossaries continue on further slides with the title marked (cont.), the way
        build_pptx does: a slide has no scrolling, and an over-full body would run into the title"""
        out = []
        for s in slides:
            lay = s.get("layout")
            if s.get("paginate") is False or lay not in ("references", "glossary") or not s.get("items"):
                out.append(s)
                continue
            room = self.body_room(s)
            if lay == "references":
                def h(c):
                    return sum(self.lines_px(str(r), 22, 1456 - 32, 1.55) for r in c) + 16 * (len(c) - 1)
            else:
                lh = 1.8 if self.rtl and self.primary != "he" else 1.6

                def h(c):
                    half = c[:(len(c) + 1) // 2], c[(len(c) + 1) // 2:]
                    col = lambda cc: sum(max(self.lines_px(str(a), 28, 340, lh), self.lines_px(str(b), 22, 300, lh)) + 41 for a, b in cc)
                    return 32 + max(col(half[0]), col(half[1]) if half[1] else 0)
            parts, cur = [], []
            for it in s["items"]:
                if cur and h(cur + [it]) > room:
                    parts.append(cur)
                    cur = []
                cur.append(it)
            parts.append(cur)
            if len(parts) > 1:              # same number of slides, items shared evenly (not 9 + a lonely 1)
                items, n = s["items"], len(parts)
                size = -(-len(items) // n)
                even = [items[i:i + size] for i in range(0, len(items), size)]
                if len(even) == n and all(h(c) <= room for c in even):
                    parts = even
            out += [self.continued(s, k, p) for k, p in enumerate(parts, 1)]
        return out

    # ---------- page ----------
    def build(self):
        self.setup()
        sections = []
        if not self.spec.get("slides"):
            raise SystemExit("the spec has no slides")
        slides = self.paginate(self.spec["slides"])
        if len(slides) > len(self.spec["slides"]):
            print(f"· {len(slides) - len(self.spec['slides'])} continuation slide(s) added for long references or glossaries")
        for s in slides:
            fn = getattr(self, s["layout"], None)
            if not fn:
                raise SystemExit(f"unknown layout {s['layout']}")
            sections.append(fn(s))
        title = next((re.sub(r"\*\*", "", s.get("title", "")) for s in self.spec["slides"] if s["layout"] == "cover"), "")
        d = "rtl" if self.rtl else "ltr"
        L = self.labels
        if self.engine == "impress":
            shell = (DECK / "impress.html").read_text(encoding="utf-8")
            shell = re.sub(r'<html lang="[^"]*" dir="[^"]*">', f'<html lang="{self.lang}" dir="{d}">', shell)
            shell = shell.replace("{{TITLE}}", html.escape(title)).replace("<!-- SLIDES HERE -->", "\n".join(sections))
            out = self.out / "impress.html"
        else:
            shell = (DECK / "index.html").read_text(encoding="utf-8")
            shell = re.sub(r"<!doctype html>\n<!--.*?-->\n", "<!doctype html>\n", shell, flags=re.S)
            shell = re.sub(r'<html lang="[^"]*" dir="[^"]*" data-label-slide="[^"]*">',
                           f'<html lang="{self.lang}" dir="{d}" data-label-slide="{html.escape(L["slide"])}"'
                           f' data-label-backup="{html.escape(L.get("backup", "Backup"))}"'
                           f' data-label-backup-short="{html.escape(L.get("backup_short", "B"))}"'

                           + (f' data-duration="{self.spec["duration_min"]}"' if self.spec.get("duration_min") else "") + ">", shell)
            shell = shell.replace("<title>{{TITLE}}</title>", f"<title>{html.escape(title)}</title>")
            shell = re.sub(r'(<div class="deck" id="deck">).*?(</div>\n</main>)',
                           lambda m: m.group(1) + "\n" + "\n".join(sections) + "\n" + m.group(2), shell, flags=re.S)
            shell = re.sub(r'<div class="hint" id="hint">.*?</div>', f'<div class="hint" id="hint">{html.escape(L["hint"])}</div>', shell)
            shell = shell.replace('aria-label="{{Slide navigation}}"', f'aria-label="{html.escape(L["nav"])}"')
            shell = shell.replace('aria-label="{{Previous}}"', f'aria-label="{html.escape(L["prev"])}"')
            shell = shell.replace('aria-label="{{Next}}"', f'aria-label="{html.escape(L["next"])}"')
            out = self.out / "index.html"
        if "{{" in shell:
            print("! template placeholders left in the page", file=sys.stderr)
        out.write_text(shell, encoding="utf-8")
        print(f"wrote {out} — {len(sections)} slides, {d.upper()}, engine {self.engine}")


MIME = {".woff2": "font/woff2", ".woff": "font/woff", ".ttf": "font/ttf", ".otf": "font/otf", ".png": "image/png",
        ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp", ".svg": "image/svg+xml"}


def data_uri(path):
    import base64
    mime = MIME.get(path.suffix.lower(), "application/octet-stream")
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode('ascii')}"


def bundle(page, dest):
    """one self-contained .html: stylesheets, fonts (base64 woff2), deck.js and every local image inlined, so the
    file can be sent on its own (Telegram, LMS, email) and still opens with its fonts, presenter view included"""
    page = Path(page).resolve()
    base = page.parent
    text = page.read_text(encoding="utf-8")
    missing = []

    def local(ref, rel_to):
        if re.match(r"^(?:[a-z]+:|#|//)", ref):          # data:, http:, #fragment: leave as they are
            return None
        f = (rel_to / ref.split("#")[0].split("?")[0]).resolve()
        if not f.exists():
            missing.append(ref)
            return None
        return f

    def css_urls(css, rel_to):
        def sub(m):
            f = local(m.group(2), rel_to)
            return f'url("{data_uri(f)}")' if f else m.group(0)
        return re.sub(r"""url\((["']?)([^"')]+)\1\)""", sub, css)

    def link(m):
        f = local(m.group(1), base)
        if not f:
            return m.group(0)
        css = css_urls(f.read_text(encoding="utf-8"), f.parent)
        return f"<style>/* {f.name} */\n{css}\n</style>"
    text = re.sub(r'<link rel="stylesheet" href="([^"]+)">', link, text)

    def script(m):
        f = local(m.group(1), base)
        if not f:
            return m.group(0)
        js = f.read_text(encoding="utf-8").replace("</script", "<\\/script")
        return f"<script>/* {f.name} */\n{js}\n</script>"
    text = re.sub(r'<script src="([^"]+)"></script>', script, text)

    def img(m):
        f = local(m.group(2), base)
        return f'{m.group(1)}"{data_uri(f)}"' if f else m.group(0)
    text = re.sub(r'(<img\b[^>]*?\bsrc=)"([^"]+)"', img, text)
    text = re.sub(r'(<image\b[^>]*?\bhref=)"([^"]+)"', img, text)
    text = re.sub(r'style="([^"]*url\([^"]*)"', lambda m: 'style="' + css_urls(m.group(1).replace("&quot;", '"'), base)
                  .replace('"', "&quot;") + '"', text)
    dest = Path(dest).resolve()
    dest.write_text(text, encoding="utf-8")
    mb = dest.stat().st_size / 1e6
    print(f"wrote {dest} — one self-contained file, {mb:.1f} MB (fonts, images and scripts inlined)")
    if missing:
        print(f"! not found, left as links: {', '.join(sorted(set(missing)))}", file=sys.stderr)
    if mb > 25:
        print("! over 25 MB: large photos make the file slow to send; resize them (≤ 2400 px wide) and rebuild", file=sys.stderr)
    return dest


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("out")
    ap.add_argument("--engine", choices=["carousel", "impress"], default="carousel")
    ap.add_argument("--single-file", nargs="?", const="", metavar="FILE",
                    help="also write one self-contained .html (default: <out>/deck-standalone.html)")
    a = ap.parse_args()
    sp = Path(a.spec).resolve()
    deck = HtmlDeck(json.loads(sp.read_text(encoding="utf-8")), sp.parent, Path(a.out).resolve(), a.engine)
    deck.build()
    if a.single_file is not None:
        page = deck.out / ("impress.html" if a.engine == "impress" else "index.html")
        bundle(page, a.single_file or deck.out / ("impress-standalone.html" if a.engine == "impress" else "deck-standalone.html"))

