# Direction, scripts, digits and fonts

## Direction comes from the presentation language

| Language (BCP-47) | Direction | Digits in running text | Default font pair |
|-------------------|-----------|------------------------|-------------------|
| fa (Persian) | RTL | Persian ۰۱۲۳۴۵۶۷۸۹ | Inter + Vazirmatn |
| ar (Arabic) | RTL | Arabic-Indic ٠١٢٣٤٥٦٧٨٩ or Western: ask | Inter + Vazirmatn |
| ur, ps, ckb, sd, ug | RTL | Extended Arabic-Indic ۰–۹ | Inter + Vazirmatn |
| he, yi | RTL | Western 0–9 | Inter + Noto Sans Hebrew (pair 11, chosen automatically) |
| everything else | LTR | Western 0–9 | Inter (+ Vazirmatn only if Arabic-script terms appear) |

The conversation language does not decide direction. A Persian speaker who wants an English deck gets LTR slides.

## What to set, per output

**HTML deck**
- `<html lang="fa" dir="rtl">`. The engine reads both: next slide waits on the left in RTL, the ← key advances, swipes are mirrored, the progress bar fills from the right, and the counters render native digits through `Intl.NumberFormat(lang)`.
- Use logical CSS only (`inset-inline-start`, `margin-inline`, `text-align: start`). Never write `left`/`right` for content.
- Mark a Latin term inside RTL text with `<span class="ltr">Bureaucracy</span>`, and citations with `.cite` (plaintext bidi). This keeps the punctuation in place.
- Number markup: write ASCII digits inside `.num` or `data-count` elements, and the engine localizes them. In normal text, type native digits directly.

**Word (build_docx.py)**: `"lang": "fa"` sets paragraph bidi, table `bidiVisual`, section bidi, the `fa-IR` complex-script language, Latin font on ascii/hAnsi and the Arabic-script font on cs, native digits in Arabic-script paragraphs, and LTR runs for Latin-only lines.

**PowerPoint (build_pptx.py)**: `"lang": "fa"` mirrors every position, sets `rtl="1"` on Arabic-script paragraphs and `rtl="0"` (right-aligned) on Latin-only lines, sets the table to RTL, puts the Latin font on `a:latin` and the Arabic-script font on `a:cs`, and uses native digits.

## Persian text hygiene (check the extract and your writing)

`fa_normalize.py` (run by `check.py spec --fix`) applies all of the rules below automatically, except the choice of words. Run it on every spec before building.

- Letters: ی and ک (not Arabic ي ك). Use ZWNJ (U+200C) in می‌شود, سازمان‌ها, ارائه‌دهنده, and never a space or a joined form.
- Ezafe on ه: «مطالعهٔ» or «مطالعه‌ی». Pick one and keep it consistent.
- Punctuation: «» quotes, the ، comma, ؛ semicolon, ؟ question mark.
- Never apply letter-spacing, italics or ALL-CAPS logic to Arabic script. Bold is fine.
- Line height ≥ 1.6 for body text in CSS terms (tall ascenders and dots). Word's "1.5 lines" (the .docx default) is about 1.8 of that.
- Mixed lines: an English term in parentheses after the Persian term, isolated as LTR.
- Dates: Solar Hijri for Iranian audiences («۹ آذر ۱۴۰۵»). Give Gregorian too only if asked.

## Fonts

- The catalog is in `fonts.json` (11 pairs, plus IBM Plex Mono for code). Inter + Vazirmatn are bundled in `assets/fonts` and work offline. Other families download on first use into `~/.cache/academic-presentation/fonts`, from pinned versions with checksums. All are SIL OFL 1.1.
- A Hebrew or Yiddish spec without `"font_pair"` gets pair 11 (Inter + Noto Sans Hebrew); a pair that can't set the language's script is replaced, with a warning. `check.py deck` fails any character the deck's fonts can't draw.
- HTML decks and the document carry one static woff2 per weight (300–700), not variable fonts: Chrome's PDF printer turns variable fonts into Type3 drawings, and static ones embed as real fonts.
- HTML deck: `fonts.py css --pair N --dest slides/fonts --out slides/fonts.css`. The Latin face is declared with a Latin `unicode-range` and listed first, so English words get Inter and Persian letters fall through to Vazirmatn. Fonts sit next to the deck, with no CDN and no network needed while presenting.
- Word: `fonts.py embed-docx file.docx --pair N` embeds Regular and Bold of both families. The file then renders correctly on a computer without the fonts.
- PowerPoint/Keynote: .pptx files cannot reliably embed these fonts on macOS. Either install them, with `fonts.py install --pair N` (it copies TTFs to the user font folder; **ask the user first**), or export a PDF for sharing. Tell the user which fonts the presenting computer needs.
- Google Slides: Vazirmatn, Inter and Noto Sans Hebrew are available in Google Slides' font menu, as are Estedad, Lalezar, Manrope and the others in the catalog that come from Google Fonts. Shabnam, Parastoo and Vazirmatn Soft are not, so use the closest Google pair.

## Quick visual check for RTL output

Look at the rendered pages or slides:
- [ ] text starts at the right edge; bullets and numbers on the right
- [ ] tables: first column on the right; header row dark
- [ ] process arrows and step order run right → left
- [ ] digits native; years, page numbers and counters included
- [ ] English references and terms read normally, with the period at the end
- [ ] no boxes or tofu (missing glyphs); Persian letters joined
