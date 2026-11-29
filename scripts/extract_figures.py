#!/usr/bin/env python3
"""Pull figures and tables out of the source PDF for slides and the document.

  python3 extract_figures.py book.pdf --pages 24-40 [--printed] --out source/figures
      → finds embedded images, vector-drawn figures/tables and their captions (شکل/جدول/نمودار,
        Figure/Table), crops each at 200 dpi to PNG, extracts table cells as data when the
        table is ruled, and writes source/figures/figures.json
  python3 extract_figures.py book.pdf --grid 33 --out source/figures
      → page 33 rendered with a coordinate grid, for picking a region by eye (scans, odd layouts)
  python3 extract_figures.py book.pdf --crop 33 --bbox 190,120,420,290 --out source/figures [--name fig-2-1]
      → crop exactly that region (PDF points, origin top-left)

figures.json entries: {id, kind: figure|table, page (PDF), printed_page, bbox, path, caption,
caption_needs_review, table: [[cells]] | null}. Captions from RTL PDFs often come out in
visual order («۱. عنوان-۲ شکل»); those are flagged, so rewrite them from the page image.

Use in slides.json:  {"layout": "image", "path": "source/figures/fig-p33-1.png", "caption": "شکل ۲-۱. … (ص ۲۸)"}
or, for a ruled table, the extracted cells as a native "table" slide (editable, mirrors in RTL).
"""
import argparse
import json
import re
import sys
from pathlib import Path
try:
    import pymupdf as fitz  # PyMuPDF ≥ 1.24
except ImportError:
    import fitz

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from extract_source import find_offset, normalize, parse_range  # noqa: E402

CAPTION = re.compile(r"(شکل|جدول|نمودار|تصویر|Figure|Fig\.|Table|Chart)\s*[\d۰-۹٠-٩]|[\d۰-۹٠-٩]+\s*(شکل|جدول|نمودار)", re.I)
GAP = 24   # points: drawings closer than this belong to the same figure/table (row bands are often 18pt apart)
TABLE_WORD = re.compile(r"جدول|Table", re.I)


def caption_blocks(page):
    out = []
    for b in page.get_text("blocks"):
        t = b[4].strip()
        if t and len(t) < 160 and CAPTION.search(t):
            kind = "table" if TABLE_WORD.search(t) else "figure"
            visual = bool(re.search(r"[\d۰-۹٠-٩]\s*(شکل|جدول|نمودار)\s*$", t))  # keyword at the end = visual order
            out.append({"rect": fitz.Rect(b[:4]), "text": " ".join(t.split()), "kind": kind, "visual": visual})
    return out


def drawing_clusters(page):
    """group vector drawings (rules, boxes, arrows) into regions; drop page frames and hairline decorations"""
    W, H = page.rect.width, page.rect.height
    rects = []
    for d in page.get_drawings():
        r = d["rect"]
        if r.width > W * 0.9 and r.height > H * 0.5:      # page frame
            continue
        if r.height < 1.5 and r.width > W * 0.6 and (r.y0 < H * 0.08 or r.y0 > H * 0.92):   # header/footer rule
            continue
        rects.append(fitz.Rect(r))
    clusters = []
    for r in sorted(rects, key=lambda r: r.y0):
        for c in clusters:
            grown = fitz.Rect(c.x0 - GAP, c.y0 - GAP, c.x1 + GAP, c.y1 + GAP)
            if grown.intersects(r):
                c.include_rect(r)
                break
        else:
            clusters.append(fitz.Rect(r))
    merged = True
    while merged:                                        # merge clusters that grew into each other
        merged = False
        for i in range(len(clusters)):
            for j in range(i + 1, len(clusters)):
                a, b = clusters[i], clusters[j]
                if fitz.Rect(a.x0 - GAP, a.y0 - GAP, a.x1 + GAP, a.y1 + GAP).intersects(b):
                    a.include_rect(b); clusters.pop(j); merged = True
                    break
            if merged:
                break
    def running_band(c):   # header/footer decoration repeated on every page
        return (c.y1 < H * 0.1 or c.y0 > H * 0.9) and c.height < H * 0.1
    return [c for c in clusters if c.width * c.height > W * H * 0.03 and c.height > 40 and not running_band(c)]


def with_text(page, rect):
    """grow a region to include text blocks that sit mostly inside it (labels on a chart, cells of a table)"""
    r = fitz.Rect(rect)
    for b in page.get_text("blocks"):
        br = fitz.Rect(b[:4])
        inter = br & rect
        if inter.is_valid and not inter.is_empty and inter.get_area() > 0.5 * br.get_area():
            r.include_rect(br)
    return r


def table_cells(page, rect):
    """cells of a table: PyMuPDF's ruled-table finder, else rows rebuilt from text lines
    (shaded-band tables without cell borders, common in Persian textbooks)"""
    try:
        for t in getattr(page.find_tables(clip=rect), "tables", []):
            # read each cell box as text: logical order even when the PDF stores RTL glyphs visually
            rows = [[normalize(" ".join(page.get_textbox(fitz.Rect(c)).split())) if c else "" for c in row.cells] for row in t.rows]
            filled = sum(1 for r in rows for c in r if c)
            if len(rows) >= 2 and filled >= len(rows):
                arabic = sum(1 for r in rows for c in r if re.search(r"[\u0600-\u06FF]", c))
                return [r[::-1] for r in rows] if arabic > filled / 2 else rows   # RTL: start column first
    except Exception:
        pass
    lines = []
    for b in page.get_text("dict", clip=rect)["blocks"]:
        for ln in b.get("lines", []):
            if not "".join(sp["text"] for sp in ln["spans"]).strip():
                continue
            # dict spans can hold RTL glyphs in visual order; reading the same box as text
            # returns them in logical order (as extract_source.py sees them)
            bb = fitz.Rect(ln["bbox"])
            t = normalize(" ".join(page.get_textbox(fitz.Rect(bb.x0 - 0.5, bb.y0 + 1, bb.x1 + 0.5, bb.y1 - 1)).split()))
            if t:
                lines.append((ln["bbox"], t))
    if not lines:
        return None
    rtl = sum(1 for _, t in lines if re.search(r"[\u0600-\u06FF]", t)) > len(lines) / 2
    rows = []
    for bb, t in sorted(lines, key=lambda x: (x[0][1] + x[0][3]) / 2):
        mid = (bb[1] + bb[3]) / 2
        if rows and abs(rows[-1][0] - mid) < 4:
            rows[-1][1].append((bb, t))
        else:
            rows.append([mid, [(bb, t)]])
    table = [[t for bb, t in sorted(cells, key=lambda c: -c[0][2] if rtl else c[0][0])] for _, cells in rows]
    width = max(len(r) for r in table)
    if len(table) < 2 or width < 2:
        return None
    return [r + [""] * (width - len(r)) for r in table]


def nearest_caption(caps, rect, page_h):
    best, dist = None, 1e9
    for c in caps:
        if c.get("used"):
            continue
        d = min(abs(c["rect"].y0 - rect.y1), abs(rect.y0 - c["rect"].y1))
        overlap_x = min(c["rect"].x1, rect.x1) - max(c["rect"].x0, rect.x0)
        if d < dist and d < page_h * 0.12 and overlap_x > -40:
            best, dist = c, d
    return best


def crop(page, rect, path, dpi=200):
    r = fitz.Rect(rect.x0 - 6, rect.y0 - 6, rect.x1 + 6, rect.y1 + 6) & page.rect
    page.get_pixmap(clip=r, dpi=dpi).save(path)
    return r


def find(doc, pages, out, offset):
    found = []
    for pn in pages:
        page = doc[pn - 1]
        caps = caption_blocks(page)
        regions = []
        for im in page.get_images(full=True):
            for r in page.get_image_rects(im[0]):
                if r.width * r.height > page.rect.width * page.rect.height * 0.02:
                    regions.append(("figure", fitz.Rect(r)))
        for c in drawing_clusters(page):
            if not any(c.intersects(r) for _, r in regions):
                regions.append(("drawing", with_text(page, c)))
        for n, (src, r) in enumerate(regions, 1):
            cap = nearest_caption(caps, r, page.rect.height)
            kind = cap["kind"] if cap else ("table" if src == "drawing" and table_cells(page, r) else "figure")
            if cap:
                cap["used"] = True
            name = f"{'tab' if kind == 'table' else 'fig'}-p{pn}-{n}.png"
            box = crop(page, r, out / name)
            found.append({
                "id": name[:-4], "kind": kind, "page": pn,
                "printed_page": pn + offset if offset is not None else None,
                "bbox": [round(v, 1) for v in box],
                "path": str((out / name)),
                "caption": cap["text"] if cap else None,
                "caption_needs_review": bool(cap and cap["visual"]) or cap is None,
                "table": table_cells(page, r) if kind == "table" else None,
            })
        for c in caps:          # a caption with no region found: report it, the agent crops by --grid
            if not c.get("used"):
                found.append({"id": f"missing-p{pn}", "kind": c["kind"], "page": pn,
                              "printed_page": pn + offset if offset is not None else None,
                              "bbox": None, "path": None, "caption": c["text"], "caption_needs_review": True,
                              "table": None, "note": "caption found but no region detected; use --grid and --crop"})
    return found


def grid(doc, pn, out):
    from PIL import Image, ImageDraw
    page = doc[pn - 1]
    zoom = 2
    pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom))
    png = out / f"grid-p{pn}.png"
    pix.save(png)
    im = Image.open(png).convert("RGB")
    dr = ImageDraw.Draw(im)
    for x in range(0, int(page.rect.width) + 1, 50):
        dr.line([(x * zoom, 0), (x * zoom, im.height)], fill=(230, 60, 60) if x % 100 == 0 else (240, 170, 170), width=1)
        dr.text((x * zoom + 3, 3), str(x), fill=(200, 0, 0))
    for y in range(0, int(page.rect.height) + 1, 50):
        dr.line([(0, y * zoom), (im.width, y * zoom)], fill=(230, 60, 60) if y % 100 == 0 else (240, 170, 170), width=1)
        dr.text((3, y * zoom + 3), str(y), fill=(200, 0, 0))
    im.save(png)
    print(f"grid → {png}  (coordinates in PDF points; pass --crop {pn} --bbox x0,y0,x1,y1)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("--pages")
    ap.add_argument("--printed", action="store_true")
    ap.add_argument("--out", default="source/figures")
    ap.add_argument("--grid", type=int)
    ap.add_argument("--crop", type=int)
    ap.add_argument("--bbox")
    ap.add_argument("--name")
    ap.add_argument("--dpi", type=int, default=200)
    a = ap.parse_args()
    doc = fitz.open(a.pdf)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if a.grid:
        return grid(doc, a.grid, out)
    if a.crop:
        x0, y0, x1, y1 = (float(v) for v in a.bbox.split(","))
        name = (a.name or f"fig-p{a.crop}-manual") + ".png"
        crop(doc[a.crop - 1], fitz.Rect(x0, y0, x1, y1), out / name, a.dpi)
        print(out / name)
        return
    offset = find_offset([p.get_text("text") for p in doc])
    spec = a.pages
    if a.printed and spec and offset is not None:
        spec = ",".join("-".join(str(int(x) - offset) for x in part.split("-")) for part in spec.split(","))
    pages = parse_range(spec, len(doc))
    found = find(doc, pages, out, offset)
    index = out / "figures.json"
    old = json.loads(index.read_text(encoding="utf-8")) if index.exists() else []
    keep = [f for f in old if f["page"] not in pages]
    index.write_text(json.dumps(keep + found, ensure_ascii=False, indent=1), encoding="utf-8")
    for f in found:
        where = f"p{f['page']}" + (f" (printed {f['printed_page']})" if f["printed_page"] else "")
        extra = " + table data" if f.get("table") else ""
        flag = " [caption needs review]" if f["caption_needs_review"] else ""
        print(f"{f['kind']:<6} {where:<22} {f['path'] or '—'}{extra}{flag}\n       {f['caption'] or '(no caption)'}")
    print(f"\n{len([f for f in found if f['path']])} region(s) → {index}")


if __name__ == "__main__":
    main()
