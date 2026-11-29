#!/usr/bin/env python3
"""Render a diagram spec to PNG (2× scale, transparent background) for PowerPoint and Word.

  python3 render_diagram.py diagram.json out.png --lang fa --theme theme.json --pair 1 [--w 1456 --h 600]

Used automatically by build_pptx.py ("diagram" layout) and build_docx.py ("diagram" block).
The PNG uses the same CSS, theme and fonts as the HTML deck, so all outputs match.
Needs Chrome/Chromium/Edge. Results are cached by content hash in ~/.cache/academic-presentation/diagrams.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import diagrams as D          # noqa: E402
import fonts as F             # noqa: E402
import styles as S            # noqa: E402
from export_slides import browser  # noqa: E402

DECK = HERE.parent / "assets" / "html-deck"
CACHE = F.CACHE.parent / "diagrams"


def trim(png, pad=12):
    """crop transparent margins (keeps a small pad); returns the new size in CSS px"""
    from PIL import Image
    im = Image.open(png)
    box = im.getchannel("A").getbbox() if im.mode == "RGBA" else None
    if box:
        l, t, r, b = box
        im = im.crop((max(0, l - pad), max(0, t - pad), min(im.width, r + pad), min(im.height, b + pad)))
        im.save(png)
    return im.size


def render_png(spec, out_png, lang="en", theme=None, pair=1, w=1456, h=600, scale=2, crop=False):
    """theme: dict from theme.json (or None for the default). Returns the PNG path.
    crop=True trims empty margins (used for documents, where the picture's size follows its content)."""
    key = hashlib.sha1(json.dumps([spec, lang, theme, pair, w, h, scale, crop], sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]
    cached = CACHE / f"{key}.png"
    out_png = Path(out_png)
    if cached.exists() and not os.environ.get("AP_NO_DIAGRAM_CACHE"):     # evals set this to re-render for real
        out_png.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(cached, out_png)
        return out_png
    exe = browser()
    if not exe:
        raise SystemExit("render_diagram needs Chrome/Chromium/Edge")
    d = "rtl" if lang.split("-")[0] in D.RTL else "ltr"
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        shutil.copy2(DECK / "style.css", td / "style.css")
        theme_css = S.theme_css(theme) if theme else (DECK / "theme.css").read_text(encoding="utf-8")
        (td / "theme.css").write_text(theme_css, encoding="utf-8")
        F.cmd_css(argparse.Namespace(quiet=True, pair=pair, dest=str(td / "fonts"), out=str(td / "fonts.css")))
        body = D.render(spec, lang, w, h)
        page = f"""<!doctype html><html lang="{lang}" dir="{d}"><head><meta charset="utf-8">
<link rel="stylesheet" href="theme.css"><link rel="stylesheet" href="fonts.css"><link rel="stylesheet" href="style.css">
<style>html,body{{background:transparent;overflow:hidden;margin:0}} .diagram-page{{width:{w}px;height:{h}px;font-family:var(--font-body)}}</style>
</head><body><div class="diagram-page">{body}</div></body></html>"""
        (td / "d.html").write_text(page, encoding="utf-8")
        png = td / "d.png"
        subprocess.run([exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--window-size={w},{h}",
                        f"--force-device-scale-factor={scale}", "--default-background-color=00000000",
                        "--virtual-time-budget=4000", f"--screenshot={png}", (td / "d.html").as_uri()],
                       capture_output=True, timeout=120)
        if not png.exists():
            raise SystemExit("diagram screenshot failed")
        if crop:
            trim(png)
        CACHE.mkdir(parents=True, exist_ok=True)
        shutil.copy2(png, cached)
        out_png.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(png, out_png)
    return out_png


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("spec"); ap.add_argument("out")
    ap.add_argument("--lang", default="en"); ap.add_argument("--theme"); ap.add_argument("--pair", default=1)
    ap.add_argument("--w", type=int, default=1456); ap.add_argument("--h", type=int, default=600)
    a = ap.parse_args()
    th = json.loads(Path(a.theme).read_text(encoding="utf-8")) if a.theme else None
    print(render_png(json.loads(Path(a.spec).read_text(encoding="utf-8")), a.out, a.lang, th, a.pair, a.w, a.h))
