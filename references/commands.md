# Command reference

Every script, by task. Run them as `python3 <skill>/scripts/<name>`; each prints its own `--help`.

| Need | Command |
|------|---------|
| Extract pages 11–21 (printed numbers) | `extract_source.py book.pdf --pages 11-21 --printed --out src.txt --ocr-lang fas` |
| Suggest styles | `styles.py suggest --venue class --degree master --field management --logo logo.png` |
| Theme files | `styles.py theme --style 56 --accent-from-logo logo.png --out-css slides/theme.css --out-json theme.json` |
| Font pair for a style | `fonts.py pick --style 56` → `fonts.py css --pair 1 --dest slides/fonts --out slides/fonts.css` |
| Word document | `build_docx.py doc.json out.docx` → `fonts.py embed-docx out.docx --pair 1` → `to_pdf.py out.docx` |
| PowerPoint | `build_pptx.py slides.json deck.pptx` → `to_pdf.py deck.pptx` |
| HTML deck | `build_html.py slides.json slides/` (`--engine impress` for impress.js) → `check.py deck slides/index.html` → `export_slides.py slides/index.html slides.pdf` |
| One diagram as PNG | `render_diagram.py diagram.json out.png --lang fa --theme theme.json` |
| Figures and tables from the source | `extract_figures.py book.pdf --pages 21-40 --printed --out source/figures` (`--grid N`, `--crop N --bbox …`) |
| Faculty template | `template.py inspect tpl.pptx` · `template.py theme tpl.pptx --out-json theme.json` · `"template": "tpl.pptx"` in the spec |
| Reference from DOI / ISBN / BibTeX | `cite.py doi 10.… --style apa` · `cite.py isbn 978… ` · `cite.py bib library.bib --keys a,b` · `cite.py manual '{…}'` · `cite.py batch refs.txt` |
| Rehearsal pack | `rehearsal.py slides.json rehearsal.docx` |
| Handouts | `handout.py slides.pdf slides.json handout.pdf --layout notes\|3up\|6up` |
| Persian text | `fa_normalize.py spec doc.json --write [--ezafe hamza\|ye]` (also inside `check.py spec --fix`) |
| Accessible PDF | `accessible.py file.pdf --spec <spec>` · `accessible.py file.pdf --report` |
| After editing the skill | `python3 evals/run.py` (scripts) and `evals/scenarios.md` (agent behavior) |
| QA | `check.py source slides.json` · `check.py spec slides.json --fix` · `check.py deck slides/index.html` · `check.py pptx deck.pptx` · `check.py pdf file.pdf` · `check.py docx file.docx` |
| One equation | `mathrender.py "\\frac{a}{b}" eq.png` (or `.svg`) |
| Will this text fit? | `textfit.py "…" --size 23 --width 708` (points) |
| Where are we? | `state.py show` (in the project folder) |
| Look at the result | `render_pages.py file.pdf pages --sheet`, then view `pages/sheet.png` |
