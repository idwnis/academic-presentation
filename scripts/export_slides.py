#!/usr/bin/env python3
"""Export the HTML deck to PDF (one slide per page) with headless Chrome/Chromium/Edge.

  python3 export_slides.py slides/index.html out.pdf [--framed] [--spec slides.json]

Uses the deck's print mode (index.html?print). --framed puts each slide as a rounded
card on the room colour, which reads better when the PDF is shared as a handout.
The PDF is tagged (reading order, alt text from <img alt>) with the document language; --spec also
writes a clean outline of slide titles, the title/author and RTL reading direction (accessible.py).
"""
import shutil
import subprocess
import sys
from pathlib import Path

CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
]


def browser():
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "msedge", "chrome"):
        p = shutil.which(name)
        if p:
            return p
    for c in CANDIDATES:
        if Path(c).exists():
            return c
    return None


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--spec" in sys.argv:
        if sys.argv.index("--spec") + 1 >= len(sys.argv):
            raise SystemExit("--spec needs the slides.json path")
        args = [a for a in args if a != sys.argv[sys.argv.index("--spec") + 1]]
    if len(args) < 2:
        raise SystemExit(__doc__)
    html, out = Path(args[0]).resolve(), Path(args[1]).resolve()
    exe = browser()
    if not exe:
        raise SystemExit("no Chrome/Chromium/Edge found. Open index.html?print in a browser and use Print → Save as PDF.")
    query = "?print&framed" if "--framed" in sys.argv else "?print"
    url = html.as_uri() + query
    cmd = [exe, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--run-all-compositor-stages-before-draw",
           "--export-tagged-pdf", "--generate-pdf-document-outline",
           "--virtual-time-budget=8000", f"--print-to-pdf={out}", url]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if not out.exists():
        print(r.stderr[-2000:], file=sys.stderr)
        raise SystemExit("export failed")
    if "--spec" in sys.argv:
        spec = sys.argv[sys.argv.index("--spec") + 1]
        r = subprocess.run([sys.executable, str(Path(__file__).resolve().parent / "accessible.py"), str(out), "--spec", spec],
                           capture_output=True, text=True)
        if r.returncode != 0:
            print(f"! accessible.py failed, the PDF has no outline: {r.stderr.strip()[-300:]}", file=sys.stderr)
    print(f"wrote {out}")


if __name__ == "__main__":
    if any(a in ("-h", "--help") for a in sys.argv[1:]):
        print((__doc__ or "").strip())
        sys.exit(0)
    main()
