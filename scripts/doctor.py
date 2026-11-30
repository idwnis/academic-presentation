#!/usr/bin/env python3
"""Check what this machine has for the academic-presentation skill. Prints one fix per gap.

  python3 doctor.py
"""
import importlib.util
import platform
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

ok = lambda m: print(f"  ✓ {m}")      # noqa: E731
bad = lambda m, fix: print(f"  ✗ {m}  →  {fix}")  # noqa: E731

print(f"Python {platform.python_version()} on {platform.system()}")
if sys.version_info < (3, 9):
    bad("Python 3.9+ needed", "install a newer Python")

print("Python packages")
missing = []
has = lambda m: importlib.util.find_spec(m) is not None   # noqa: E731
for mod, pkg in (("fitz", "pymupdf"), ("docx", "python-docx"), ("pptx", "python-pptx"),
                 ("PIL", "pillow"), ("fontTools", "fonttools"), ("brotli", "brotli"), ("matplotlib", "matplotlib")):
    if importlib.util.find_spec(mod):
        ok(pkg)
    else:
        missing.append(pkg)
        bad(pkg, f"pip install {pkg}")
if missing:
    print(f"    all at once: pip install {' '.join(missing)}")

print("PDF export (Chrome makes every PDF)")
from export_slides import browser  # noqa: E402
b = browser()
ok(f"browser for every PDF, diagrams and deck QA: {Path(b).name}") if b else bad("no Chrome/Chromium/Edge", "install Chrome or Chromium")
print("Office (optional: only for Word's or PowerPoint's own PDF, on request)")
office = False
if shutil.which("soffice") or shutil.which("libreoffice") or Path("/Applications/LibreOffice.app").exists():
    ok("LibreOffice"); office = True
if platform.system() == "Darwin":
    for app in ("Microsoft Word", "Microsoft PowerPoint", "Keynote"):
        if Path(f"/Applications/{app}.app").exists():
            ok(app); office = True
if platform.system() == "Windows":
    ok("Windows: Word/PowerPoint used through COM if installed"); office = True
if not office:
    print("  · none (fine: nothing in the workflow needs it)")

print("OCR (only for scanned sources)")
if shutil.which("tesseract"):
    langs = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True).stdout.split()
    ok(f"tesseract ({', '.join(l for l in langs if l in ('fas', 'ara', 'eng', 'urd', 'heb'))})")
    absent = [l for l in ("fas", "ara") if l not in langs]
    if absent:
        print(f"    · no {' / '.join(absent)} data: scanned Persian/Arabic sources can't be OCRed here")
        from extract_source import install_hint
        print("  " + install_hint(absent).replace("\n", "\n  "))

else:
    bad("tesseract", "brew install tesseract tesseract-lang  |  apt install tesseract-ocr tesseract-ocr-fas")

print("Fonts")
bundled = HERE.parent / "assets" / "fonts"
for fam in ("Inter", "Vazirmatn"):
    (ok if (bundled / fam).exists() else lambda m: bad(m, "re-download the skill"))(f"bundled {fam}")


def reachable(url):
    """any HTTP answer (even 404) means the host is reachable; only a connection failure or timeout does not.
    Some networks are slow to the first TLS handshake, so one retry with a longer timeout"""
    import urllib.error
    import urllib.request
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "academic-presentation-doctor/1.0"})
    for t in (6, 12):
        try:
            urllib.request.urlopen(req, timeout=t)
            return True
        except urllib.error.HTTPError:
            return True
        except Exception:
            continue
    return False


hosts = ("https://raw.githubusercontent.com/", "https://github.com/", "https://fonts.google.com/")
if any(reachable(h) for h in hosts):
    ok("network: other font pairs can be downloaded")
else:
    print("  · no network to GitHub or Google Fonts: only the bundled Inter + Vazirmatn pair is available "
          "(no Hebrew pair, no code font)")


# ---------- what works here ----------
from export_slides import browser as _browser  # noqa: E402
chrome = bool(_browser())
pdfkit = has("fitz")
rows = [
    ("Word document (.docx)", has("docx") and has("fontTools"), "python-docx, fonttools"),
    ("PowerPoint deck (.pptx) + fit check", has("pptx") and has("fontTools"), "python-pptx, fonttools"),
    ("HTML deck (build)", True, ""),
    ("Document PDF (build_doc_html.py)", chrome, "Chrome/Chromium"),
    ("HTML deck QA (check.py deck), slide PDF, diagram PNGs, handouts", chrome and pdfkit, "Chrome/Chromium + pymupdf"),
    ("Office's own PDF (to_pdf.py, only on request)", office, "LibreOffice or Microsoft Office; optional"),
    ("Equations (mathrender.py)", has("matplotlib"), "pip install matplotlib"),
    ("Source check, citations", True, ""),
]
print("\nWhat works on this machine")
for name, yes, need in rows:
    print(f"  {'✓' if yes else '✗'} {name}" + ("" if yes else f"  (needs {need})"))
if not chrome:
    print("  → Without a browser the agent cannot see or measure the HTML deck, and diagrams in Word/PowerPoint can't be"
          " rendered, and there are no PDFs. Build the .docx/.pptx/HTML, say so before stage 5, and ask the user to open"
          " them, check by eye, and export PDFs themselves.")
