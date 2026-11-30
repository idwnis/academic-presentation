# Intake: source, range, details, logo

## Source

### Path A: the user supplies the source

Accepted: PDF (text or scanned), DOCX, PPTX, TXT/MD, HTML, a URL (the script saves it into `source/` first: say the name and size), or pasted text (save it as `source/pasted.txt`). Upload behavior differs by environment (see platforms.md); a file in the working folder or a path is enough.

Pages: PDFs have them; a DOCX has pages only as Word last laid it out (the script says so), a PPTX has slides, and a TXT has pages only when split by form feeds. A source without pages is extracted whole as "page 0" and `--pages` is not applied (the script warns): agree on the part by section, cite sections, and expect `check.py source` to skip page checks.

1. Identify it: title, author, edition/year, page count. Say it back in one line.
2. Ask for the range if not given: chapter, section, or pages. Ask whether page numbers are the ones **printed on the pages** or the **PDF viewer's** numbers — books rarely match. `--printed` lets the script detect the offset from printed page numbers.
3. Extract:
   ```
   python3 <skill>/scripts/extract_source.py source/book.pdf --pages 11-21 --printed --out source/extract.txt --ocr-lang fas
   ```
   Read the report on stderr. The OCR language is guessed from the PDF's text pages; for a fully scanned PDF pass `--ocr-lang`. When tesseract lacks the language data, no OCR runs (wrong-language OCR is garbage): the script prints the exact install commands (`brew install tesseract-lang`, the apt package, or the `.traineddata` download into this tesseract's folder). Tell the user and ask before installing. If a dedicated OCR skill exists (e.g. `per-ocr` for Persian), suggest it. If you can read images, add `--dump-images source/scans`: each scanned page of the range is saved as a 200 DPI PNG and its place in the extract says so. Read each image, type its text word for word under its `=== page N ===` line, and tell the user those pages were transcribed from images and need a spot-check of names, numbers and quotations. `check.py source` warns while a page is still untranscribed.
 A warning that printed numbers "don't follow the offset" means plates or a numbering jump inside the range: check those pages' labels.
4. Spot-check the extract: names, numbers, and whether Persian/Arabic letters came out joined and in the right order (the script already maps presentation forms back to letters and ي/ك → ی/ک for Persian).
5. Summarize the range in 3–5 lines and ask for approval ⛔.
6. After approval, extract the figures and tables of the range (`extract_figures.py`, see SKILL.md §1). Keep `source/figures/figures.json`; the document and slides cite from it.

### Path B: the agent finds the source

1. Ask what the course or assignment asks for, if unclear (assigned textbook? any reputable source?).
2. Search (scholar-type sources first: textbooks, review articles, university course pages, official reports). Present 3–5 candidates as a short table:

   | # | Source | Type | Why it fits | Access |
   |---|--------|------|-------------|--------|

3. Discuss; the user picks one or more and the range ⛔. Then extract as in Path A (download only what the user approved, and say the file name and size first).
4. Never cite what you have not read. If a source is paywalled, say so and ask the user to provide it.

## The intake card

The card in SKILL.md is the contract. Rules for filling it:

- Pre-fill from the conversation and the source; ask only for gaps, in one message.
- Presentation language defaults to the chat language — confirm it, because it decides direction.
- Names exactly as the user writes them, including titles (دکتر، استاد، Prof., Dr.). Ask for the spelling of names in the presentation language if the user wrote them in another script.
- Duration → slide count: use the venue table in standards.md. Put the number on the card.
- Defense or proposal: the committee replaces the single professor line. Ask for supervisor(s), advisor(s) (or "none") and reviewers (internal/external), record them (`state.py set card.supervisors '["Dr. A", "Dr. B"]'`, `card.advisors`, `card.reviewers`), and take the cover rows from `state.py facts` (labels in the presentation language: استاد راهنما / استاد مشاور / استاد داور; Supervisor / Advisor / Reviewer), pasted into `cover.facts` in doc.json and slides.json.
- Logo on a dark style: a JPG (or a PNG without transparency) on a white background is set on a small light plate automatically. Prefer a transparent PNG or SVG when the official site has one.
- Date: write it in the calendar the audience uses (Persian → Solar Hijri, e.g. «آذر ۱۴۰۵»; ask if unsure).
- Extras with sensible defaults for the venue (Iranian university class: cover line «به نام خدا» yes, Q&A yes, notes yes) — but shown on the card, so the user can say no.

## Logo

1. Search: `<institute name> official logo` — prefer the institute's own domain (brand/press page), then Wikipedia/Wikimedia Commons file pages (they state license and source). For branch campuses (e.g. "Islamic Azad University, Shiraz Branch") the parent university's logo is normally correct; mention it.
2. Download into `source/` with a clear name (`logo.png`/`logo.svg`). PNG with transparent background or SVG preferred; if only JPG on white exists, use it on light surfaces only.
3. Show it to the user ("Is this the right logo?") ⛔ — inside the intake confirmation.
4. Never redraw, trace, recolor, or AI-generate a logo. If none is found, ask the user to send one, or proceed without.
5. Extract its main color for theming: `styles.py theme … --accent-from-logo source/logo.png` (the script picks the most frequent color that can stand as an accent).
