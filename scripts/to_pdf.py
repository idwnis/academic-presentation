#!/usr/bin/env python3
"""Convert .docx or .pptx to PDF with whatever office suite this machine has.

  python3 to_pdf.py in.docx [out.pdf]

Order tried:
  1. LibreOffice (soffice) headless — Linux, macOS, Windows.
  2. Microsoft Word / PowerPoint on macOS via AppleScript.
  3. Microsoft Word / PowerPoint on Windows via PowerShell COM.
The PDF always carries its fonts. To make the .docx itself portable, run
fonts.py embed-docx before converting. Fonts must be installed (or embedded) for
Word/LibreOffice to render them; otherwise they substitute a fallback.
Exit code 2 = no converter found; tell the user to open the file and use Save as PDF.
"""
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def soffice(src, out):
    exe = shutil.which("soffice") or shutil.which("libreoffice")
    mac = Path("/Applications/LibreOffice.app/Contents/MacOS/soffice")
    if not exe and mac.exists():
        exe = str(mac)
    if not exe:
        return False
    with tempfile.TemporaryDirectory() as td:
        # tagged PDF + bookmarks from headings (accessibility); same filter options for Writer and Impress
        filt = ('pdf:writer_pdf_Export:{"UseTaggedPDF":{"type":"boolean","value":"true"},'
                '"ExportBookmarks":{"type":"boolean","value":"true"}}') if src.suffix.lower() == ".docx" else \
               ('pdf:impress_pdf_Export:{"UseTaggedPDF":{"type":"boolean","value":"true"},'
                '"ExportBookmarks":{"type":"boolean","value":"true"},"ExportNotes":{"type":"boolean","value":"false"}}')
        r = subprocess.run([exe, "--headless", "--convert-to", filt, "--outdir", td, str(src)],
                           capture_output=True, text=True, timeout=300)
        made = Path(td) / (src.stem + ".pdf")
        if not made.exists():      # LibreOffice < 7.4 rejects JSON filter options: plain export
            r = subprocess.run([exe, "--headless", "--convert-to", "pdf", "--outdir", td, str(src)],
                               capture_output=True, text=True, timeout=300)
        if r.returncode == 0 and made.exists():
            shutil.move(str(made), out)
            return True
    return False


def mac_office(src, out):
    app = "Microsoft Word" if src.suffix.lower() == ".docx" else "Microsoft PowerPoint"
    if not Path(f"/Applications/{app}.app").exists():
        return False
    if app == "Microsoft Word":
        script = f'''
tell application "Microsoft Word"
    open (POSIX file "{src}")
    set theDoc to active document
    save as theDoc file name "{out}" file format format PDF
    close theDoc saving no
end tell'''
    else:
        script = f'''
tell application "Microsoft PowerPoint"
    open (POSIX file "{src}")
    set thePres to active presentation
    save thePres in (POSIX file "{out}" as string) as save as PDF
    close thePres
end tell'''
    r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        print(f"{app} via AppleScript failed: {r.stderr.strip()}", file=sys.stderr)
        if "understand" in r.stderr or "-1708" in r.stderr:
            print(f"  {app} could not open the file. It is sandboxed: open the file once in {app} to grant access "
                  "to its folder, or keep the project under Documents/Desktop.", file=sys.stderr)
    return r.returncode == 0 and Path(out).exists()


def win_office(src, out):
    if platform.system() != "Windows":
        return False
    if src.suffix.lower() == ".docx":
        ps = (f"$w=New-Object -ComObject Word.Application; $d=$w.Documents.Open('{src}'); "
              + f"$d.SaveAs([ref]'{out}',[ref]17); $d.Close(); $w.Quit()")
    else:
        ps = (f"$p=New-Object -ComObject PowerPoint.Application; $d=$p.Presentations.Open('{src}',$true,$false,$false); "
              f"$d.SaveAs('{out}',32); $d.Close(); $p.Quit()")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=300)
    return r.returncode == 0 and Path(out).exists()


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        raise SystemExit(__doc__)
    src = Path(args[0]).resolve()
    out = Path(args[1]).resolve() if len(args) > 1 else src.with_suffix(".pdf")
    # converters refuse or prompt when the target exists (Word: "doesn't understand save as");
    # this path is the build output being regenerated, so clear it first
    if out.exists():
        out.unlink()
    for fn in (soffice, mac_office, win_office):
        ok = fn(src, out)
        if ok:
            print(f"wrote {out} via {fn.__name__}")
            return
    print("no converter found (LibreOffice or Microsoft Office). Ask the user to open the file and "
          "export it as PDF, or install LibreOffice.", file=sys.stderr)
    sys.exit(2)


if __name__ == "__main__":
    main()
