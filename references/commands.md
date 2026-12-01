# Command reference

Every script, by task. Run them as `python3 <skill>/scripts/<name>`; each prints its own `--help`.

| Need | Command |
|------|---------|
| Extract pages 11–21 (printed numbers) | `extract_source.py book.pdf --pages 11-21 --printed --out source/extract.txt` (`--ocr-lang fas` for a fully scanned PDF; also .docx, .txt, .html or a URL) |
| What this machine can produce | `doctor.py` (Chrome, Office, OCR, fonts: run once at the start) |
| Style previews to choose from | `state.py card-json` (writes `card.json` from the confirmed card) → `preview_styles.py card.json --styles 56 14 7 17 --out previews` → show `previews/options.png` |
| Suggest styles | `styles.py suggest --venue class --degree master --field management --logo logo.png` |
| Theme files | `styles.py theme --style 56 --accent-from-logo logo.png --out-css slides/theme.css --out-json theme.json` |
| Font pair for a style | `fonts.py pick --style 56` → `fonts.py css --pair 1 --dest slides/fonts --out slides/fonts.css [--mono]` (the builders do this themselves) |
| Document PDF (no Office) | `build_doc_html.py doc.json doc/ --pdf out.pdf` → `accessible.py out.pdf --spec doc.json` |
| Word document | `build_docx.py doc.json out.docx` → `fonts.py embed-docx out.docx --pair <doc.json's font_pair>` |
| Illustrations | `illustration.py check art/*.svg` · `illustration.py sheet art/*.svg --theme theme.json --out art/sheet.png` |
| Photos | `find_images.py search "words" --out source/images` → user picks → `find_images.py get 2 5` · `find_images.py credits --lang fa` |
| Office's own PDF (ask first) | `to_pdf.py file.docx` / `to_pdf.py deck.pptx` |
| PowerPoint | `build_pptx.py slides.json deck.pptx` → `check.py pptx deck.pptx` (PDF from the HTML deck) |
| HTML deck | `build_html.py slides.json slides/` (`--engine impress` for impress.js, `--single-file` for one self-contained .html) → `check.py deck slides/index.html` → `export_slides.py slides/index.html slides.pdf` |
| Whole stage in one command | `run_stage.py doc doc.json --out "ارائه-<topic>"` · `run_stage.py slides slides.json --platform html\|pptx\|impress --out "اسلاید-<topic>"` (stops at the first ✗; the scripts below stay for targeted fixes) |
| Several sources | `state.py add-source <id> --extract source/<id>.txt --key <surname>` (then `check.py source` reads all of them) |
| Committee on the cover | `state.py facts` → the cover facts rows for a defense or proposal |
| Scanned pages without OCR data | `extract_source.py book.pdf --pages 3-9 --dump-images source/scans` (PNG per scanned page, to read and transcribe) |
| One diagram as PNG | `render_diagram.py diagram.json out.png --lang fa --theme theme.json` |
| Figures and tables from the source | `extract_figures.py book.pdf --pages 21-40 --printed --out source/figures` (`--grid N`, `--crop N --bbox …`) |
| Faculty template | `template.py inspect tpl.pptx` · `template.py theme tpl.pptx --out-json theme.json` · `"template": "tpl.pptx"` in the spec |
| Reference from DOI / ISBN / BibTeX | `cite.py doi 10.… --style apa` · `cite.py isbn 978… ` · `cite.py bib library.bib --keys a,b` · `cite.py manual '{…}'` · `cite.py batch refs.txt` |
| Rehearsal pack | `rehearsal.py slides.json rehearsal.docx --pdf rehearsal.pdf` |
| Handouts | `handout.py slides.pdf slides.json handout.pdf --layout notes\|3up\|6up` |
| Persian text | `fa_normalize.py spec doc.json --write [--ezafe hamza\|ye]` (also inside `check.py spec --fix`) |
| Accessible PDF | `accessible.py file.pdf --spec <spec>` · `accessible.py file.pdf --report` |
| After editing the skill | `python3 evals/run.py` (scripts) and `evals/scenarios.md` (agent behavior) |
| QA | `check.py source slides.json` · `check.py spec slides.json --fix` · `check.py deck slides/index.html` · `check.py pptx deck.pptx` · `check.py pdf file.pdf` · `check.py docx file.docx` |
| One equation | `mathrender.py "\\frac{a}{b}" eq.png` (or `.svg`) |
| Will this text fit? | `textfit.py "…" --size 23 --width 708` (points) |
| Where are we? | `state.py show` (in the project folder; elsewhere it lists the projects below; `direction`, `slide_count` and an absent logo are filled from the card) · `state.py approve slides_decision --no` · `state.py reopen <stage>` |
| Look at the result | `render_pages.py file.pdf pages --sheet`, then view `pages/sheet.png` |
