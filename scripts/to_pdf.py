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
Exit code 2 = no PDF was made. The message names each converter tried and why it failed.
For slides, the PDF of the HTML deck built from the same slides.json (export_slides.py) is a fallback.
"""
import platform
import time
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
        return None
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
    return f"LibreOffice exited {r.returncode}: {(r.stderr or r.stdout).strip()[-300:]}"


OSA_ERRORS = {
    "-9074": "{app} could not open the file. Usually {app} is showing a dialog (sign-in, update, recovered "
             "files, a 'grant access' prompt) or has no permission for this folder. Bring {app} to the front, "
             "close the dialog, and run this again; or open the file once in {app} yourself.",
    "-1708": "{app} did not understand the command: it is sandboxed and could not open this folder. Open the "
             "file once in {app} to grant access, or keep the project under Documents or Desktop.",
    "-1743": "macOS blocked automation: allow the terminal (or agent app) to control {app} in System Settings → "
             "Privacy & Security → Automation.",
    "-600": "{app} is not running or did not answer.",
}


def explain(app, stderr):
    for code, msg in OSA_ERRORS.items():
        if code in stderr:
            return msg.format(app=app)
    return stderr.strip()[-300:]


def mac_office(src, out):
    app = "Microsoft Word" if src.suffix.lower() == ".docx" else "Microsoft PowerPoint"
    if not Path(f"/Applications/{app}.app").exists():
        return None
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
    for attempt in (1, 2):                    # Office often fails once while it is still starting up
        r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=300)
        if r.returncode == 0 and Path(out).exists():
            return True
        if attempt == 1:
            time.sleep(3)
    return f"{app} (AppleScript): {explain(app, r.stderr)}"



def win_office(src, out):
    if platform.system() != "Windows":
        return None
    if src.suffix.lower() == ".docx":
        ps = (f"$w=New-Object -ComObject Word.Application; $d=$w.Documents.Open('{src}'); "
              + f"$d.SaveAs([ref]'{out}',[ref]17); $d.Close(); $w.Quit()")
    else:
        ps = (f"$p=New-Object -ComObject PowerPoint.Application; $d=$p.Presentations.Open('{src}',$true,$false,$false); "
              f"$d.SaveAs('{out}',32); $d.Close(); $p.Quit()")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=300)
    return True if r.returncode == 0 and Path(out).exists() else f"Office (PowerShell COM): {(r.stderr or r.stdout).strip()[-300:]}"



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
    if not src.exists():
        raise SystemExit(f"no such file: {src}")
    failures = []
    for fn in (soffice, mac_office, win_office):
        res = fn(src, out)
        if res is True:
            print(f"wrote {out} via {fn.__name__}")
            return
        if isinstance(res, str):
            failures.append(res)
    if failures:
        print("no PDF made. Tried:\n  - " + "\n  - ".join(failures), file=sys.stderr)
    else:
        print("no converter installed (LibreOffice or Microsoft Office).", file=sys.stderr)
    tip = (" For slides, export_slides.py makes the PDF from the HTML deck built from the same slides.json."
           if src.suffix.lower() == ".pptx" else "")
    print("Ask the user to open the file and use File → Save as PDF, or install LibreOffice." + tip, file=sys.stderr)
    sys.exit(2)


if __name__ == "__main__":
    if any(a in ("-h", "--help") for a in sys.argv[1:]):
        print((__doc__ or "").strip())
        sys.exit(0)
    main()
