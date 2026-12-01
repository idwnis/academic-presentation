#!/usr/bin/env python3
"""Render PDF pages to PNG so the agent can look at the result before the user does.

  python3 render_pages.py file.pdf outdir [--dpi 80] [--sheet]

Writes outdir/page-01.png … and, with --sheet, outdir/sheet.png: every page as a
thumbnail grid (one image to inspect instead of many). Also prints, per page, the
fraction of the page covered by content near the bottom edge, a quick overflow hint.
"""
import sys
from pathlib import Path
try:
    import pymupdf as fitz  # PyMuPDF ≥ 1.24
except ImportError:
    import fitz


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) < 2:
        raise SystemExit(__doc__)
    dpi = 80
    if "--dpi" in sys.argv:
        dpi = int(sys.argv[sys.argv.index("--dpi") + 1])
        args = [a for a in args if a != str(dpi)]
    pdf, outdir = Path(args[0]), Path(args[1])
    outdir.mkdir(parents=True, exist_ok=True)
    doc = fitz.open(pdf)
    paths = []
    for i, page in enumerate(doc, 1):
        pix = page.get_pixmap(dpi=dpi)
        p = outdir / f"page-{i:02d}.png"
        pix.save(p)
        paths.append(p)
        # overflow hint: text blocks that end within 3% of the bottom edge
        h = page.rect.height
        low = [b for b in page.get_text("blocks") if b[3] > h * 0.97 and b[4].strip()]
        if low:
            print(f"page {i}: text touches the bottom edge — check for overflow")
    print(f"{len(paths)} pages → {outdir}")
    if "--sheet" in sys.argv and paths:
        from PIL import Image
        thumbs = [Image.open(p) for p in paths]
        w = max(t.width for t in thumbs)
        h = max(t.height for t in thumbs)
        cols = 4 if len(thumbs) > 6 else min(3, len(thumbs))
        scale = min(1.0, 1800 / (cols * w))
        tw, th = int(w * scale), int(h * scale)
        rows = (len(thumbs) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * (tw + 16) + 16, rows * (th + 16) + 16), (200, 200, 200))
        for k, t in enumerate(thumbs):
            t = t.convert("RGB").resize((tw, th))
            sheet.paste(t, (16 + (k % cols) * (tw + 16), 16 + (k // cols) * (th + 16)))
        sheet.save(outdir / "sheet.png")
        print(f"sheet → {outdir / 'sheet.png'}")


if __name__ == "__main__":
    if any(a in ("-h", "--help") for a in sys.argv[1:]):
        print((__doc__ or "").strip())
        sys.exit(0)
    main()
