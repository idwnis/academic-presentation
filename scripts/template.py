#!/usr/bin/env python3
"""University / faculty templates (.pptx, .potx, .docx, .dotx): read them so the builders can use them.

  python3 template.py inspect template.pptx       # slide size, layouts + placeholders, theme colors,
                                                  # fonts, master decorations, the safe content area
  python3 template.py theme template.pptx --out-json theme.json [--out-css slides/theme.css]
                                                  # theme.json from the template's own colors, so the
                                                  # HTML deck and the Word handout match the template

Then:
  slides.json:  "template": "source/template.pptx"   (build_pptx.py builds into its masters and layouts;
                optional "template_layouts": {"cover": "Title Slide", "divider": "Section Header",
                "default": "Title Only"} when layout names are unusual)
  doc.json:     "template": "source/template.docx"   (build_docx.py keeps its styles, headers, footers)

A template replaces the style choice (stage 7 offers only the font pair and platform), unless the
user says the template is optional.
"""
import argparse
import json
import re
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import styles as S  # noqa: E402

A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"


def theme_xml(path):
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if re.search(r"theme/theme\d*\.xml$", n)]
        if not names:
            return None
        return z.read(sorted(names)[0]).decode("utf-8")


def theme_colors_fonts(path):
    from lxml import etree
    xml = theme_xml(path)
    if not xml:
        return {}, {}
    root = etree.fromstring(xml.encode("utf-8"))
    colors = {}
    scheme = root.find(f".//{A}clrScheme")
    if scheme is not None:
        for el in scheme:
            tag = el.tag.replace(A, "")
            c = el.find(f"{A}srgbClr")
            s = el.find(f"{A}sysClr")
            if c is not None:
                colors[tag] = "#" + c.get("val").upper()
            elif s is not None:
                colors[tag] = "#" + (s.get("lastClr") or ("000000" if "dk" in tag else "FFFFFF")).upper()
    fonts = {}
    for kind in ("majorFont", "minorFont"):
        f = root.find(f".//{A}{kind}")
        if f is not None:
            fonts[kind] = {t: (f.find(f"{A}{t}").get("typeface") if f.find(f"{A}{t}") is not None else "")
                           for t in ("latin", "cs", "ea")}
            for sub in f.findall(f"{A}font"):
                if sub.get("script") in ("Arab", "Hebr"):
                    fonts[kind]["script_" + sub.get("script")] = sub.get("typeface")
    return colors, fonts


def emu_px(v, unit):
    return round(v / unit)


def inspect_pptx(path):
    from pptx import Presentation
    prs = Presentation(path)
    unit = prs.slide_width / 1600          # design grid: 1600 px wide, height follows the aspect ratio
    H = round(prs.slide_height / unit)
    def box(sh):
        return [emu_px(sh.left or 0, unit), emu_px(sh.top or 0, unit),
                emu_px((sh.left or 0) + (sh.width or 0), unit), emu_px((sh.top or 0) + (sh.height or 0), unit)]
    deco = []
    for master in prs.slide_masters:
        for sh in master.shapes:
            if not sh.is_placeholder:
                deco.append({"where": "master", "name": sh.name, "box": box(sh)})
    layouts = []
    for lay in prs.slide_layouts:
        phs = [{"idx": p.placeholder_format.idx, "type": str(p.placeholder_format.type).split(".")[-1].split(" ")[0],
                "box": box(p)} for p in lay.placeholders]
        own = [{"name": sh.name, "box": box(sh)} for sh in lay.shapes if not sh.is_placeholder]
        layouts.append({"name": lay.name, "placeholders": phs, "decorations": own})
    top, bottom = 0, H
    for d in deco:
        x0, y0, x1, y1 = d["box"]
        if (x1 - x0) > 1600 * 0.5 or (y1 - y0) < H * 0.2:     # bands, bars, logos at the edges
            if y1 < H * 0.3:
                top = max(top, y1)
            elif y0 > H * 0.7:
                bottom = min(bottom, y0)
    colors, fonts = theme_colors_fonts(path)
    return {"file": str(path), "size_px": [1600, H], "aspect": round(1600 / H, 3),
            "safe_area": {"top": top, "bottom": bottom},
            "theme_colors": colors, "theme_fonts": fonts, "master_decorations": deco, "layouts": layouts}


def inspect_docx(path):
    import docx
    d = docx.Document(path)
    sec = d.sections[0]
    styles = {}
    for name in ("Normal", "Title", "Heading 1", "Heading 2", "Heading 3"):
        try:
            st = d.styles[name]
            f = st.font
            styles[name] = {"font": f.name, "size_pt": f.size.pt if f.size else None,
                            "color": str(f.color.rgb) if f.color and f.color.type is not None and f.color.rgb else None,
                            "bold": f.bold}
        except KeyError:
            pass
    colors, fonts = theme_colors_fonts(path)
    return {"file": str(path), "page_cm": [round(sec.page_width.cm, 1), round(sec.page_height.cm, 1)],
            "margins_cm": [round(m.cm, 1) for m in (sec.top_margin, sec.right_margin, sec.bottom_margin, sec.left_margin)],
            "header_text": " ".join(p.text for p in sec.header.paragraphs).strip(),
            "footer_text": " ".join(p.text for p in sec.footer.paragraphs).strip(),
            "styles": styles, "theme_colors": colors, "theme_fonts": fonts,
            "body_paragraphs": len(d.paragraphs)}


def brand_fill(path):
    """the solid fill of the largest saturated decoration on the master: usually the real brand color,
    which templates often leave out of their theme palette"""
    if Path(path).suffix.lower() not in (".pptx", ".potx"):
        return None
    from pptx import Presentation
    prs = Presentation(path)
    best, area = None, 0
    for m in prs.slide_masters:
        for sh in m.shapes:
            if sh.is_placeholder or not hasattr(sh, "fill"):
                continue
            try:
                if sh.fill.type == 1 and sh.fill.fore_color.type == 1:     # solid, RGB
                    c = "#" + str(sh.fill.fore_color.rgb)
                    a = (sh.width or 0) * (sh.height or 0)
                    if S.saturation(c) > 0.25 and a > area:
                        best, area = c, a
            except Exception:
                continue
    return best


def template_theme(path):
    colors, _ = theme_colors_fonts(path)
    if not colors:
        raise SystemExit("no theme colors found in the template")
    bg = colors.get("lt1", "#FFFFFF")
    ink = colors.get("dk2") if colors.get("dk2") and S.contrast(colors["dk2"], bg) >= 7 else colors.get("dk1", "#111111")
    accent = brand_fill(path) or colors.get("accent1", ink)
    t = S.build_theme(bg, ink, accent, None, colors.get("accent2"), f"template: {Path(path).name}", 12)
    return t


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("inspect"); s.add_argument("file")
    s = sub.add_parser("theme"); s.add_argument("file"); s.add_argument("--out-json"); s.add_argument("--out-css")
    a = ap.parse_args()
    ext = Path(a.file).suffix.lower()
    if a.cmd == "inspect":
        info = inspect_pptx(a.file) if ext in (".pptx", ".potx") else inspect_docx(a.file)
        print(json.dumps(info, ensure_ascii=False, indent=1))
    else:
        t = template_theme(a.file)
        if a.out_json:
            Path(a.out_json).write_text(json.dumps(t, ensure_ascii=False, indent=2), encoding="utf-8")
        if a.out_css:
            Path(a.out_css).write_text(S.theme_css(t), encoding="utf-8")
        print(json.dumps({"name": t["name"], "paper": t["paper"], "ink": t["ink"], "accent": t["accent"], "checks": t["checks"]}, ensure_ascii=False))
