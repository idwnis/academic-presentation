# The presentation document (Word + PDF)

The document is the full written version of the talk: the user reads it to prepare, the professor may receive it, and the slides are cut from it. It comes before slides and is approved on its own.

## Content structure

1. **Cover** — optional top line (e.g. «به نام خدا»), logo, institute, faculty, kicker ("Class presentation · Chapter 1"), title, subtitle, source line with range, facts (presenter, professor, course), date.
2. **Contents** — h1/h2. In the PDF with real page numbers; in the .docx a static list of headings without page numbers (Word fields would need a manual update).
3. **Objectives** — 3–5 bullets: what the audience will understand.
4. **Sections** — follow the approved outline. Per section: short paragraphs (3–5 sentences), bullets for enumerations, a table where the source compares things, a `note` box for a presenter's remark or a definition, a quote with page for a key definition.
5. **Key messages** — 3–6 numbered one-liners.
6. **Review questions** — 3–6, with short answers (helps the presenter prepare).
7. **Glossary** — terms in the presentation language with the original term.
8. **References** — in the agreed style; the source first.

Write from the extracted text only; cite pages `(p. 14)` / «(ص ۱۴)» after claims taken from the source. Paraphrase; quote only short definitions, marked as quotes.

**Source figures and tables** (from `extract_figures.py`): a ruled table becomes a `table` block from its `table` cells, with the caption rewritten cleanly and the page (`"caption": "جدول ۱-۱. … (ص ۲۱)"`). A chart or picture becomes an `image` block with its PNG. Keep the book's numbering in the caption, so readers can find it.

**References:** generate each with `cite.py`. The output uses `*italic*` for Latin titles and journals, which the builders render in italics. Persian references have no italics, use «،» separators and native digits, and add «ترجمهٔ …» for translated books. Sort APA/Chicago lists alphabetically, and number IEEE lists in citation order.

**Faculty template:** with `"template": "source/template.docx"`, the template's page setup, styles, header and footer stay. The builder adds only paragraph direction and the Arabic-script font, and takes accent colors from the template's theme. Its look wins over the default design below.

## Spec format (build_docx.py)

The full schema is in the script's header. Minimal example:

```json
{
  "lang": "fa", "theme": "theme.json", "font_pair": 1,
  "header": "عنوان کوتاه · نام ارائه‌دهنده", "number_headings": true,
  "toc": {"title": "فهرست", "depth": 2},
  "cover": {"top_line": "به نام خدا", "logo": "source/logo.png", "institute": "…", "faculty": "…",
            "kicker": "ارائهٔ کلاسی", "title": "…", "subtitle": "…",
            "source_line": "بر اساس …، فصل ۱، صفحات ۱۱ تا ۲۱",
            "facts": [["ارائه‌دهنده", "…"], ["استاد درس", "دکتر …"]], "date": "آذر ۱۴۰۵"},
  "blocks": [
    {"type": "h1", "text": "اهداف ارائه"},
    {"type": "bullets", "items": ["…", "…"]},
    {"type": "h1", "text": "…"}, {"type": "h2", "text": "…"},
    {"type": "p", "text": "متن با **تأکید** و ارجاع (ص ۱۴)."},
    {"type": "table", "header": ["…", "…"], "rows": [["…", "…"]], "widths": [3, 7], "caption": "جدول ۱. …"},
    {"type": "note", "label": "نکتهٔ ارائه", "text": "…"},
    {"type": "diagram", "diagram": {"kind": "cycle", "items": [{"title": "…"}]}, "caption": "شکل ۱. …"},
    {"type": "equation", "tex": "\\frac{dN}{dt} = rN\\left(1-\\frac{N}{K}\\right)", "number": "1",
     "where": [["N", "اندازهٔ جمعیت"], ["K", "ظرفیت محیط"]], "cite": "…، ص ۴۱"},
    {"type": "code", "code": "def f(x):\n    return x * 2", "caption": "کد ۱. …"},
    {"type": "keys", "items": ["…"]},
    {"type": "qa", "items": [{"q": "…", "a": "…"}]},
    {"type": "glossary", "items": [["نظریه", "Theory"]]},
    {"type": "references", "items": ["…"]}
  ]
}
```

For a conference talk or a defense, the document is an extended abstract of the talk: the paper's own sections (problem, method, results, contribution), its figures and tables, and references. Leave out the classroom parts (objectives, review questions, glossary) unless the user wants them.

Equations are TeX in matplotlib's mathtext subset (fractions, roots, sums, integrals, Greek, sub/superscripts, `\left( \right)`; no `align`/`matrix` environments: write a derivation as a list of lines; for a matrix or a system the subset can't set, crop the equation from the source page with `extract_figures.py --crop` and use it as an image). They render as images at text size, always left to right, with the number at the end. Code blocks are monospace (`"mono_font"`, default IBM Plex Mono, bundled into the PDF and embedded into the .docx by `fonts.py embed-docx`) on a tinted panel, left to right in every document. `check.py spec --fix` never touches `code`, `tex` or file paths.

**Pagination:** `"chapters_on_new_page": true` starts every h1 after the first on a new page (PDF and Word; `"new_page"` on one h1 does it for that one). Put the text that introduces a figure *before* the figure and give it `"keep_with_next": true`: the two stay on one page, and move to the next page together when they don't fit, so no paragraph is left at a page bottom with its picture overleaf. Several flagged blocks in a row form one group (a lead-in, a list, then the screenshot); keep each group well under a page. Headings always stay with the block after them.

Paths in the spec are relative to the spec file. Write ASCII digits freely; the builder converts digits to Persian/Arabic-Indic in Arabic-script paragraphs (`"digits": "latin"` turns that off) and leaves Latin-only lines (English references) LTR.

**Bilingual documents** (an ESP / «زبان تخصصی» class: an English passage, then its translation): in an RTL document a `p` block or list item written wholly in Latin script is set left to right in both the PDF and the .docx, with its digits as written; no hand edits are needed. Mixed paragraphs stay RTL.

**Superscripts:** `**term**^1`, `word^12` or `x^{2}` set the number (or the braced text) as a superscript in both builders: vocabulary markers, footnote numbers. `check.py spec --fix` leaves them alone.

**Inline citations:** a page citation inside the text, «(Smith, 2023, pp. 11–12)» or «(…، صص ۱۱–۱۲)», counts as the block's cited pages for `check.py source` (checked against the extracted range); its page numbers, and the year of an author-year citation («(Lee et al., 2021)», «Smith (2023)»), are not treated as facts. A year in the prose itself («between 2019 and 2021») is still checked.

**Normalizer:** `check.py spec --fix` runs `fa_normalize.py` on Persian specs (letters, digits, half-spaces, punctuation, one ezafe style); set `"ezafe": "ye"` for «خانه‌ی» instead of the default «خانهٔ».

## Build

```
python3 <skill>/scripts/check.py source doc.json                               # quotes, numbers, pages vs the source
python3 <skill>/scripts/check.py spec doc.json --fix                          # Persian hygiene, references present
python3 <skill>/scripts/build_doc_html.py doc.json doc/ --pdf "ارائه-<topic>.pdf"  # the PDF: HTML printed by Chrome
python3 <skill>/scripts/accessible.py "ارائه-<topic>.pdf" --spec doc.json          # bookmarks, language, direction
python3 <skill>/scripts/build_docx.py doc.json "ارائه-<topic>.docx"            # the editable Word file
python3 <skill>/scripts/fonts.py embed-docx "ارائه-<topic>.docx" --pair <font_pair>  # fonts travel with the file (doc.json's pair; 1 by default)
python3 <skill>/scripts/check.py pdf "ارائه-<topic>.pdf"                       # fallback fonts, empty pages, edges
python3 <skill>/scripts/render_pages.py "ارائه-<topic>.pdf" pages --sheet
```

Neither step opens Word. The PDF and the .docx come from the same doc.json, so they say the same thing. Pagination differs a little, since Word lays out its own pages, and the contents page in the .docx lists the headings without page numbers. `to_pdf.py` (Word or LibreOffice) is only for a user who wants Word's own PDF. It automates Office, so ask first: macOS will ask them to allow it.

Then **look at `pages/sheet.png`** (and individual pages where something looks off). Check:

- [ ] cover: logo visible and not distorted, names spelled as on the card, date in the right calendar
- [ ] direction: RTL paragraphs right-aligned, tables mirrored (first column on the right), bullets on the start side
- [ ] digits native in Arabic-script text; English references left intact with punctuation at the end
- [ ] no heading alone at the bottom of a page; no table overflowing the margin; no empty page
- [ ] fonts: `check.py pdf` warns about any font outside the catalog (a system fallback for missing glyphs)
- [ ] header text from page 2; page numbers in the footer

## Design

Driven by theme.json (colors) and the font pair; defaults are calm and academic:

- A4, 2.2 cm margins, body 11.5 pt, justified paragraphs. Line spacing: Word "1.5 lines" for Arabic script (1.3 Latin); the PDF uses 1.95 (1.75 Latin) in CSS terms, which looks the same.
- Heading 1 in ink with a hairline rule beneath; Heading 2 in the accent ink; numbered headings optional (`1.` / `1-1.`).
- Tables: dark header row (panel color), zebra rows in the raised tone, hairline borders, first column emphasized.
- Note/quote boxes: raised fill with a hairline border — no colored side bars, no shadows, no icons.
- Optional classic page border (`"page": {"border": true}`) — common in Iranian university handouts; ask if unsure.
- One accent color, used for headings level 2, key-message numbers and labels only.

## Accessibility

After the PDF exists, run `accessible.py <pdf> --spec doc.json`. It writes bookmarks for every h1/h2, matched to the page where each heading really appears (it skips the contents page), the document language (fa-IR …), title and author, and right-to-left reading direction for RTL documents. Pictures, diagrams and the logo carry alt text from their captions (set `"alt"` on a block to override). The PDF's own tags (reading order for screen readers) come from the exporter: Chrome prints `build_doc_html.py`'s PDF tagged, with alt text from every image, diagram, equation and illustration. `check.py pdf` reports what is missing.

## Revisions

Edit `doc.json`, rebuild, re-render, re-check. Report what changed in one line per change. Keep the approved file names; put a version suffix only if the user asks.
