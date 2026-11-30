#!/usr/bin/env python3
"""SVG illustrations the agent draws for a deck or document, themed by the deck's colours.

The agent writes each SVG by hand (references/illustration.md has the style rules and recipes), using
these class names instead of colours, so one drawing fits all 80 styles and both light and dark slides:

  ink      fill: main text colour        ink2   fill: secondary          ink3   fill: muted
  accent   fill: the one accent          soft   fill: raised surface      paper  fill: slide background
  line     stroke: muted hairline (no fill)        stroke   stroke: ink (no fill)   astroke  stroke: accent

  python3 illustration.py check art/*.svg                 # safety + style rules; exit 1 on errors
  python3 illustration.py png art/growth.svg out.png --theme theme.json [--width 1200]
  python3 illustration.py sheet art/*.svg --theme theme.json --out art/sheet.png      # look at them together

Builders inline the SVG (HTML deck: it takes the live theme) or render it to PNG at 2× (PowerPoint, Word).
"""
import argparse
import html
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
CLASSES = {"ink", "ink2", "ink3", "accent", "soft", "paper", "line", "stroke", "astroke"}
FORBIDDEN = [(r"<script\b", "script"), (r"\son\w+\s*=", "event handler"), (r"<foreignObject\b", "foreignObject"),
             (r"(href|src)\s*=\s*[\"'](?!#)", "external reference"), (r"<image\b", "embedded raster"),
             (r"@import|url\((?!#)", "external CSS")]


def css(theme=None):
    """the class palette, in CSS variables (HTML deck) or literal theme colours (PNG render)"""
    t = theme or {}
    v = lambda name, var, default: t.get(name) or f"var({var}, {default})"   # noqa: E731
    ink, ink2, ink3 = v("ink", "--ink", "#19324D"), v("ink2", "--ink-2", "#3E5468"), v("ink3", "--ink-3", "#5C6B79")
    acc, soft, paper = v("accent", "--accent", "#2A9D8F"), v("raised", "--raised", "#F1F4F7"), v("paper", "--paper", "#FFFFFF")
    return (f".illus svg .ink{{fill:{ink}}} .illus svg .ink2{{fill:{ink2}}} .illus svg .ink3{{fill:{ink3}}} "
            f".illus svg .accent{{fill:{acc}}} .illus svg .soft{{fill:{soft}}} .illus svg .paper{{fill:{paper}}} "
            f".illus svg .line{{fill:none;stroke:{ink3};stroke-width:2;stroke-linecap:round;stroke-linejoin:round}} "
            f".illus svg .stroke{{fill:none;stroke:{ink};stroke-width:3;stroke-linecap:round;stroke-linejoin:round}} "
            f".illus svg .astroke{{fill:none;stroke:{acc};stroke-width:3;stroke-linecap:round;stroke-linejoin:round}}")


def check_text(src, name="svg"):
    """(errors, warnings) for one SVG source"""
    err, warn = [], []
    if not re.search(r"<svg\b", src):
        return [f"{name}: not an SVG"], []
    for pat, what in FORBIDDEN:
        if re.search(pat, src, re.I):
            err.append(f"{name}: {what} is not allowed (illustrations must be self-contained and safe to inline)")
    if not re.search(r'viewBox="[\d.\s-]+"', src):
        err.append(f"{name}: needs a viewBox")
    colours = set(re.findall(r'(?:fill|stroke)\s*[:=]\s*"?(#[0-9a-fA-F]{3,8}|rgb\([^)]*\)|[a-z]+)', src))
    colours -= {"none", "currentColor", "transparent", "inherit"}
    if colours:
        warn.append(f"{name}: literal colours {sorted(colours)[:5]}: use the classes ({', '.join(sorted(CLASSES))}) "
                    "so the drawing follows the theme")
    used = set(re.findall(r'class="([^"]+)"', src))
    used = {c for group in used for c in group.split()}
    if not used & CLASSES:
        warn.append(f"{name}: uses none of the theme classes")
    if src.count("accent") > 6:
        warn.append(f"{name}: accent used {src.count('accent')} times; keep it to one focal element")
    if re.search(r"<text\b", src):
        warn.append(f"{name}: text inside the drawing: put words on the slide instead (they don't translate, "
                    "mirror or scale with the deck)")
    if len(src) > 60000:
        warn.append(f"{name}: {len(src) // 1000} KB; simplify the paths")
    return err, warn


def inline(path, alt=""):
    """sanitized <svg> markup for the HTML deck; raises SystemExit on unsafe content"""
    path = Path(path)
    if not path.exists():
        raise SystemExit(f"illustration not found: {path}")
    src = path.read_text(encoding="utf-8")
    err, _ = check_text(src, path.name)
    if err:
        raise SystemExit("\n".join(err))
    src = re.sub(r"<\?xml[^>]*\?>|<!DOCTYPE[^>]*>|<!--.*?-->", "", src, flags=re.S).strip()
    src = re.sub(r"<svg\b", f'<svg role="img" aria-label="{html.escape(alt)}" preserveAspectRatio="xMidYMid meet"', src, count=1)
    return re.sub(r'\s(width|height)="[^"]*"', "", src.split(">", 1)[0]) + ">" + src.split(">", 1)[1]


def png(svg_path, out, theme=None, width=1200, height=None):
    """render with the theme's literal colours, transparent background, 2×"""
    sys.path.insert(0, str(HERE))
    from export_slides import browser
    exe = browser()
    if not exe:
        raise SystemExit("no Chrome/Chromium: cannot render the illustration to PNG")
    src = Path(svg_path).read_text(encoding="utf-8")
    m = re.search(r'viewBox="([\d.\s-]+)"', src)
    vb = [float(x) for x in m.group(1).split()] if m else [0, 0, 400, 300]
    height = height or round(width * vb[3] / vb[2])
    page = (f'<!doctype html><html><head><style>html,body{{margin:0;background:transparent}}'
            f'.illus{{width:{width}px;height:{height}px}}.illus svg{{width:100%;height:100%}}{css(theme)}</style></head>'
            f'<body><div class="illus">{inline(svg_path)}</div></body></html>')
    out = Path(out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / "i.html"
        f.write_text(page, encoding="utf-8")
        subprocess.run([exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=2",
                        "--default-background-color=00000000", f"--window-size={width},{height}",
                        f"--screenshot={out}", f.as_uri()], capture_output=True, timeout=60)
    if not out.exists():
        raise SystemExit("render failed")
    return out


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check"); c.add_argument("files", nargs="+")
    p = sub.add_parser("png"); p.add_argument("svg"); p.add_argument("out"); p.add_argument("--theme"); p.add_argument("--width", type=int, default=1200)
    sh = sub.add_parser("sheet"); sh.add_argument("files", nargs="+"); sh.add_argument("--theme"); sh.add_argument("--out", required=True)
    a = ap.parse_args()
    theme = json.loads(Path(a.theme).read_text(encoding="utf-8")) if getattr(a, "theme", None) else None
    if a.cmd == "check":
        bad = 0
        for f in a.files:
            err, warn = check_text(Path(f).read_text(encoding="utf-8"), Path(f).name)
            for e in err:
                print("✗", e)
            for w in warn:
                print("!", w)
            bad += bool(err)
            if not err and not warn:
                print("✓", Path(f).name)
        sys.exit(1 if bad else 0)
    if a.cmd == "png":
        print(f"wrote {png(a.svg, a.out, theme, a.width)}")
    if a.cmd == "sheet":
        from PIL import Image
        tiles = []
        with tempfile.TemporaryDirectory() as td:
            for i, f in enumerate(a.files):
                tiles.append(Image.open(png(f, Path(td) / f"{i}.png", theme, 480)).convert("RGBA"))
            bg = (theme or {}).get("paper", "#FFFFFF")
            cols = min(3, len(tiles))
            w = 960; h = max(t.height for t in tiles)
            sheet = Image.new("RGB", (cols * (w + 32) + 32, ((len(tiles) + cols - 1) // cols) * (h + 32) + 32), bg)
            for i, t in enumerate(tiles):
                sheet.paste(t, (32 + (i % cols) * (w + 32), 32 + (i // cols) * (h + 32)), t)
            sheet.save(a.out)
        print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
