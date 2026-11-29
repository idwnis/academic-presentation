#!/usr/bin/env python3
"""Render the cover slide in several styles so the user can choose by looking.

  python3 preview_styles.py card.json --styles 56 14 63 7 --out previews/

card.json (from the intake card):
  {"lang": "fa", "title": "…", "subtitle": "…", "kicker": "…",
   "facts": [["ارائه‌دهنده", "…"], ["استاد درس", "…"]],
   "institute": "…", "faculty": "…", "logo": "source/logo.png", "labels": ["گزینهٔ", "فونت"]}

Writes previews/style-<id>.html, previews/style-<id>.png (1600×900) and previews/options.png
(all options in a grid, numbered). Font pair per style comes from fonts.json style_hints.
Needs Chrome/Chromium/Edge for the screenshots; without one, open the .html files instead.
"""
import argparse
import html
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fonts as F          # noqa: E402
import styles as S         # noqa: E402
from export_slides import browser  # noqa: E402

DECK = HERE.parent / "assets" / "html-deck"
RTL = {"fa", "ar", "he", "ur", "ps", "ckb", "ug", "yi", "dv", "sd"}


def theme_css(style_id, logo):
    s = next(x for x in S.DATA["styles"] if x["id"] == style_id)
    t = S.build_theme(s["bg"], s["ink"], s["accent"], s.get("surface"), s.get("accent2"), s["name"],
                      4 if any(k in s["name"] for k in S.SHARP) else 20)
    return s, t


def page(card, s, t, pair, fonts_css, logo_rel):
    lang = card.get("lang", "en")
    d = "rtl" if lang.split("-")[0] in RTL else "ltr"
    e = lambda x: html.escape(str(x))  # noqa: E731
    facts = "".join(f"<div><dt>{e(k)}</dt><dd>{e(v)}</dd></div>" for k, v in card.get("facts", []))
    inst = ""
    if card.get("institute"):
        img = f'<img src="{logo_rel}" alt="">' if logo_rel else ""
        inst = f'<div class="inst">{img}<div><strong>{e(card["institute"])}</strong><span>{e(card.get("faculty", ""))}</span></div></div>'
    art = f'<img src="{logo_rel}" alt="" style="max-width:60%;max-height:60%">' if logo_rel else ""
    art_bg = "var(--raised)" if logo_rel else "var(--panel)"
    return f"""<!doctype html><html lang="{lang}" dir="{d}"><head><meta charset="utf-8">
<style>{fonts_css}</style>
<link rel="stylesheet" href="_deck/style.css">
<style>
:root {{ --room:{t['room']}; --paper:{t['paper']}; --raised:{t['raised']}; --ink:{t['ink']}; --ink-2:{t['ink2']};
  --ink-3:{t['ink3']}; --line:{S.rgba(t['ink'], .1)}; --line-strong:{S.rgba(t['ink'], .18)}; --accent:{t['accent']};
  --accent-ink:{t['accentInk']}; --panel:{t['panel']}; --on-panel:{t['onPanel']}; --on-panel-2:{t['onPanel2']};
  --radius:{(t['radius'] or 0) + 4 if t['radius'] else 0}px; --radius-card:{t['radius']}px; }}
body {{ overflow:hidden; background:var(--paper); }}
.slide {{ position:relative; width:1600px; height:900px; border-radius:0; transition:none; }}
.a {{ opacity:1; transform:none; }}
.mark {{ background-size:100% .14em; }}
.cover-art {{ background:{art_bg}; }}
</style></head><body>
<section class="slide"><div class="cover"><div class="cover-text">
<span class="kicker">{e(card.get('kicker', ''))}</span>
<h1>{e(card.get('title', ''))}</h1>
<p class="lead" style="color:var(--ink-2)">{e(card.get('subtitle', ''))}</p>
<dl class="facts">{facts}</dl>{inst}
</div><div class="cover-art">{art}</div></div></section>
</body></html>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("card")
    ap.add_argument("--styles", type=int, nargs="+", required=True)
    ap.add_argument("--out", default="previews")
    a = ap.parse_args()
    card_path = Path(a.card).resolve()
    card = json.loads(card_path.read_text(encoding="utf-8"))
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    shutil.copytree(DECK, out / "_deck", dirs_exist_ok=True)
    logo_rel = None
    if card.get("logo"):
        src = (card_path.parent / card["logo"]).resolve()
        if src.exists():
            shutil.copy2(src, out / src.name)
            logo_rel = src.name
    exe = browser()
    shots = []
    for sid in a.styles:
        s, t = theme_css(sid, logo_rel)
        pid = F.CATALOG["style_hints"].get(str(sid), 1)
        fdir = out / "_fonts"
        css_path = out / f"_fonts-{pid}.css"
        F.cmd_css(argparse.Namespace(quiet=True, pair=pid, dest=str(fdir), out=str(css_path)))
        fonts_css = css_path.read_text(encoding="utf-8")
        hp = out / f"style-{sid}.html"
        hp.write_text(page(card, s, t, F.pair(pid), fonts_css, logo_rel), encoding="utf-8")
        if exe:
            png = out / f"style-{sid}.png"
            subprocess.run([exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--window-size=1600,900",
                            "--virtual-time-budget=5000", f"--screenshot={png}", hp.as_uri()],
                           capture_output=True, timeout=120)
            if png.exists():
                shots.append((sid, s["name"], F.pair(pid), png))
    if shots:
        from PIL import Image, ImageDraw
        tw, th, pad, lab = 760, 428, 24, 56
        cols = 2
        rows = (len(shots) + 1) // 2
        sheet = Image.new("RGB", (cols * (tw + pad) + pad, rows * (th + lab + pad) + pad), (236, 236, 236))
        dr = ImageDraw.Draw(sheet)
        for i, (sid, name, pr, png) in enumerate(shots):
            x = pad + (i % cols) * (tw + pad)
            y = pad + (i // cols) * (th + lab + pad)
            sheet.paste(Image.open(png).convert("RGB").resize((tw, th)), (x, y + lab))
            dr.text((x, y + 8), f"{i + 1}.  {name}   ·   {pr['en']} + {pr['fa']}", fill=(20, 20, 20))
        sheet.save(out / "options.png")
        print(f"options → {out / 'options.png'}")
    else:
        print("no browser for screenshots; open the style-*.html files", file=sys.stderr)
    for sid in a.styles:
        print(out / f"style-{sid}.html")


if __name__ == "__main__":
    main()
