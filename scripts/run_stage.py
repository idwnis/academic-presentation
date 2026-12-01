#!/usr/bin/env python3
"""Run a whole build stage in one command, stopping at the first failure with a short summary.

  python3 run_stage.py doc doc.json --out "ارائه-<topic>"
      check.py source → check.py spec --fix → build_doc_html.py (PDF) → accessible.py → build_docx.py
      → fonts.py embed-docx → check.py pdf → render_pages.py (contact sheet in pages/)

  python3 run_stage.py slides slides.json --platform html|pptx|impress --out "اسلاید-<topic>"
      check.py source → check.py spec --fix → build_html.py → check.py deck → (pptx: build_pptx.py → check.py pptx)
      → export_slides.py (PDF, tagged, outline) → check.py pdf → render_pages.py (contact sheet in slide-pages/)

Options: --deck-dir slides (HTML output folder) · --pages-dir (contact sheet folder) · --single-file (also the
one-file HTML deck) · --source a.txt,b.txt (passed to check.py source) · --no-fix (check.py spec without --fix)
· --skip-source (only when the user approved working without a source; it is said in the summary).

Every step is one of the individual scripts, which stay available for targeted fixes. A step that exits non-zero
stops the run; warnings are counted and shown, never hidden. Output names are used as given (no extension).
"""
import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


def run(steps, label):
    """steps: [(name, argv)]; prints one line per step, the tail of a failing step's output, and a summary"""
    done, t0 = [], time.time()
    for name, argv in steps:
        t = time.time()
        r = subprocess.run([sys.executable, *map(str, argv)], capture_output=True, text=True)
        out = (r.stdout or "") + (r.stderr or "")
        warns = sum(int(n) for n in re.findall(r"(\d+) warning\(s\)", out))
        mark = "✓" if r.returncode == 0 else "✗"
        extra = f"  ({warns} warning(s))" if warns else ""
        print(f"{mark} {name:<26} {time.time() - t:5.1f}s{extra}", flush=True)
        if r.returncode != 0:
            tail = [l for l in out.strip().splitlines() if l.strip()][-25:]
            print("\n".join("    " + l for l in tail))
            print(f"\n{label}: stopped at «{name}». Fix it, then rerun this command (or the single script: "
                  f"python3 {Path(argv[0]).name} {' '.join(map(str, argv[1:]))})")
            return 1
        if warns:
            for l in out.splitlines():
                if l.startswith("! "):
                    print("    " + l)
        done.append((name, out))
    print(f"\n{label}: {len(done)} step(s) passed in {time.time() - t0:.0f}s")
    return 0


def source_steps(a, spec):
    if a.skip_source:
        print("· check.py source skipped (--skip-source): nothing was verified against the source")
        return []
    argv = [HERE / "check.py", "source", spec] + (["--source", a.source] if a.source else [])
    return [("check.py source", argv)]


def spec_steps(a, spec):
    return [("check.py spec" + ("" if a.no_fix else " --fix"), [HERE / "check.py", "spec", spec] + ([] if a.no_fix else ["--fix"]))]


def doc_stage(a):
    import fonts as F
    spec = Path(a.spec)
    data = json.loads(spec.read_text(encoding="utf-8"))
    out = a.out or spec.stem
    pdf, docx = f"{out}.pdf", f"{out}.docx"
    pages = a.pages_dir or "pages"
    steps = source_steps(a, spec) + spec_steps(a, spec) + [
        ("build_doc_html.py → PDF", [HERE / "build_doc_html.py", spec, a.html_dir or "doc", "--pdf", pdf]),
        ("accessible.py", [HERE / "accessible.py", pdf, "--spec", spec]),
        ("build_docx.py", [HERE / "build_docx.py", spec, docx]),
        ("fonts.py embed-docx", [HERE / "fonts.py", "embed-docx", docx, "--pair", str(F.resolve_pair(data))]),
        ("check.py pdf", [HERE / "check.py", "pdf", pdf]),
        ("render_pages.py", [HERE / "render_pages.py", pdf, pages, "--sheet"]),
    ]
    code = run(steps, "document stage")
    if not code:
        print(f"files: {docx} · {pdf} · look at {pages}/sheet.png before showing the user")
    return code


def slides_stage(a):
    spec = Path(a.spec)
    out = a.out or spec.stem
    deck = a.deck_dir or "slides"
    pdf = f"{out}.pdf"
    pages = a.pages_dir or "slide-pages"
    steps = source_steps(a, spec) + spec_steps(a, spec)
    html = [HERE / "build_html.py", spec, deck] + (["--single-file"] if a.single_file else [])
    if a.platform == "impress":
        steps.append(("build_html.py --engine impress", [HERE / "build_html.py", spec, deck, "--engine", "impress"]))
    steps += [("build_html.py", html), ("check.py deck", [HERE / "check.py", "deck", Path(deck) / "index.html"])]
    if a.platform == "pptx":
        steps += [("build_pptx.py", [HERE / "build_pptx.py", spec, f"{out}.pptx"]),
                  ("check.py pptx", [HERE / "check.py", "pptx", f"{out}.pptx", "--spec", spec])]
    steps += [
        ("export_slides.py → PDF", [HERE / "export_slides.py", Path(deck) / "index.html", pdf, "--spec", spec]),
        ("check.py pdf", [HERE / "check.py", "pdf", pdf]),
        ("render_pages.py", [HERE / "render_pages.py", pdf, pages, "--sheet"]),
    ]
    code = run(steps, "slides stage")
    if not code:
        files = [f"{deck}/index.html"] + ([f"{deck}/deck-standalone.html"] if a.single_file else []) \
            + ([f"{deck}/impress.html"] if a.platform == "impress" else []) \
            + ([f"{out}.pptx"] if a.platform == "pptx" else []) + [pdf]
        print(f"files: {' · '.join(files)} · look at {pages}/sheet.png before showing the user")
    return code


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stage", choices=["doc", "slides"])
    ap.add_argument("spec")
    ap.add_argument("--out", help="output name without extension (default: the spec's name)")
    ap.add_argument("--platform", choices=["html", "pptx", "impress"], default="html")
    ap.add_argument("--deck-dir", help="HTML deck folder (default: slides)")
    ap.add_argument("--html-dir", help="document HTML folder (default: doc)")
    ap.add_argument("--pages-dir", help="contact-sheet folder (default: pages / slide-pages)")
    ap.add_argument("--single-file", action="store_true", help="also write the one-file HTML deck")
    ap.add_argument("--source", help="extract file(s) for check.py source, comma-separated")
    ap.add_argument("--no-fix", action="store_true", help="run check.py spec without --fix")
    ap.add_argument("--skip-source", action="store_true", help="skip check.py source (only with the user's consent)")
    a = ap.parse_args()
    if not Path(a.spec).exists():
        raise SystemExit(f"no such spec: {a.spec}")
    sys.exit(doc_stage(a) if a.stage == "doc" else slides_stage(a))


if __name__ == "__main__":
    main()
