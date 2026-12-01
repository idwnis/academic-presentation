# Slide platforms

All platforms build from the approved document and share theme.json (colors) and one font pair.

## HTML deck (default)

The best-looking option, and it runs anywhere: one folder, any browser, offline. It has the interactive engine (drag, swipe, keyboard, notes drawer) and exports to PDF.

```
python3 <skill>/scripts/styles.py theme --style <id> [--accent-from-logo source/logo.png] --out-json theme.json
python3 <skill>/scripts/check.py spec slides.json --fix
python3 <skill>/scripts/build_html.py slides.json slides/          # writes index.html + assets, fonts, theme, logo
python3 <skill>/scripts/check.py deck slides/index.html             # browser-measured QA; fix every ✗
python3 <skill>/scripts/export_slides.py slides/index.html "<name>-slides.pdf" [--framed]
python3 <skill>/scripts/render_pages.py "<name>-slides.pdf" slide-pages --sheet
```

`slides.json` takes `"theme": "theme.json"`, `"font_pair": N`, `"logo"`, `"lang"`, optional `"labels"` (HUD and hint text, with defaults for fa/ar/en), and the shared layouts: cover, agenda, divider, points, steps, compare, stats, table, quote, image, diagram, equation, code, keys, questions, glossary, references.
- `equation`: `"tex"` (a string, or a list of lines), `"where": [["N", "meaning"], …]`, `"cite"`. Rendered as vector SVG in HTML and as images in PowerPoint and Word, always left to right.
- `code`: `"code"`, `"caption"`. Monospace on a panel, left to right, never wrapped; keep it under about 15 lines.
- `"reveal": true` on a points, steps, keys, questions, compare or diagram-with-side slide: the items appear one per click (next), in the HTML deck and as PowerPoint click animations. Going back to a slide shows it complete. The PDF and the QA show every item.
- `"backup": true` (defenses, proposals): backup slides go after the closing slide, for the committee's questions. They are numbered B1, B2… (پ۱، پ۲… in Persian) outside the talk's `05 / 15` count, their minutes stay out of the timing check and the presenter pace, and the dots skip them. In the presenter view (**P**) a strip lists every backup slide by title, plus ↩ back to the closing slide; keys **1–9** jump to B1–B9 and **End** returns to the closing slide. The PDF bookmarks gather them under *Backup* / *پیوست*, PowerPoint numbers them B1… too, and the rehearsal pack lists them apart from the timed script.
- `"presenter": "<name>"` (group talks): who speaks from this slide on. The presenter view shows the speaker and the next handoff ("→ Ali"); PowerPoint notes begin with the name at each handoff. The rehearsal pack gets a speaker column and each person's share of the time, and `check.py spec` warns when one share is under half the average. Every slide takes `"notes"` (speaker notes, shown with **N**; when the user declined notes, set top-level `"notes": false` — or `card.extras.speaker_notes` false in presentation.json — and `check.py spec`/`pptx` stop warning about missing notes) and an optional short `"nav"` label for the HUD. In titles, `**term**` becomes the marker-stroke key term. `"art": {diagram spec}` on the cover draws a diagram in the cover panel instead of the logo.

For a moment the layouts can't express, such as a custom SVG illustration on one slide, edit the generated `index.html` after building and note it in `state.py log` (a rebuild overwrites the edit). `assets/html-deck/index.html` documents every layout's markup by hand, for reference. Motion helpers: `class="a" style="--i:N"` staggers an entrance, `class="draw" style="--len:…"` draws SVG lines in, and `data-count="42"` counts a number up.

Check it in a browser: open the file, or serve it with `python3 -m http.server --directory slides`. Step through every slide and try reduced motion.

**One file to send:** `build_html.py slides.json slides/ --single-file` also writes `slides/deck-standalone.html` (or `--single-file <name>.html`): the theme, fonts (as base64 woff2), deck.js and every photo inlined, so it can go over Telegram, an LMS or email and open anywhere with its fonts. Presenter view (**P**) works from it, also from `file://`. Expect 1–3 MB plus the photos; resize large photos first. `check.py deck` works on it directly.

Presenting: open `index.html`, press **F** for fullscreen. Arrows, space, swipe or drag change slides, **N** shows notes, and `#s5` in the URL opens slide 5.

**Presenter view:** **P** opens a second window with the current and next slide, the notes, a clock, the elapsed time and the pace against plan (from each slide's `"min"`, or `"duration_min"` spread across the deck). It shows **+2′** when behind and **−1′** when ahead. Arrows work in either window and both stay in sync, including from `file://`. **T** restarts the timer. Put the audience window on the projector (fullscreen) and the presenter window on the laptop screen.

### Handouts

`handout.py <slides.pdf> slides.json handout.pdf --layout notes|3up|6up` lays out A4 or Letter pages (`--paper letter`) with Chrome and places the real slide pages in as vectors. notes = one slide and its speaker notes per page; 3up = three slides with writing lines on the end side; 6up = six per page in reading order. It works for any slide PDF: the HTML export, or PowerPoint's.

## impress.js

Use when the user asks for impress.js or for 3D canvas transitions: `build_html.py slides.json slides/ --engine impress` writes `impress.html`. Steps lay out along the reading direction, with section dividers raised, and in RTL decks ← advances. For choreography, set `data-x`, `data-y`, `data-z`, `data-rotate` and `data-scale` by hand on chosen `<section>`s in the generated file (for example an overview step with `data-scale="4"`). Keep it to one spatial idea, such as moving along a path or zooming into a section, and never a random spin. impress.js 1.1.0 (MIT) is bundled. For the PDF, build the carousel deck from the same spec and export that.

## PowerPoint (.pptx)

```
python3 <skill>/scripts/build_pptx.py slides.json "<name>.pptx"       # exits 1 naming slides that overflow
python3 <skill>/scripts/check.py pptx "<name>.pptx"
python3 <skill>/scripts/build_html.py slides.json slides/             # same content: its PDF is the one to look at
python3 <skill>/scripts/export_slides.py slides/index.html "<name>-slides.pdf" --spec slides.json
```

With `"template": "source/template.pptx"` in slides.json, the deck is built into the department's template. It keeps the template's slide size (4:3 or 16:9), masters, bands and logos, and its title placeholders and styles. Content stays inside the safe area between the template's top and bottom decorations (`template.py inspect` shows it), and empty placeholders are removed. Name unusual layouts with `"template_layouts": {"cover": "…", "divider": "…", "default": "…"}`. Without a template, the same `slides.json` as the HTML deck. The deck is native and editable: text boxes and shapes, theme colors, speaker notes, mirrored for RTL. `diagram` slides are placed as crisp 2× PNGs rendered by the same kit (Chrome is needed), so they look identical to the HTML deck. Fonts must be installed on the presenting computer (see rtl-and-scripts.md); offer `fonts.py install` (ask first) and always also deliver the PDF.

**Long lists continue on another slide:** a `references`, `glossary` or `table` slide that is taller than the slide is split automatically into continuation slides titled «… (ادامه)» / "… (cont.)", in order, with a table's header row repeated; the HTML deck keeps them on one slide (it fits more). Set `"paginate": false` on the slide to get the overflow error instead.

**Fit check:** `build_pptx.py` measures every text box with the real fonts (`textfit.py`, calibrated against PowerPoint's own line spacing), shrinks text up to 20% where needed, stacks list items by their measured height, and exits 1 naming each slide that still overflows: shorten or split it. `check.py pptx deck.pptx` re-measures any .pptx, including one the user made, and reports text running into the next shape or off the slide, tables taller than the slide, tiny text and missing notes.

**Office stays closed.** Nothing in the workflow opens PowerPoint or Word. When the user wants PowerPoint's own PDF, `to_pdf.py "<name>.pptx"` can make it, but ask first: it automates PowerPoint, and macOS asks the user to allow that. PowerPoint and Word are also sandboxed. The first time they convert a file in a new folder they may need permission, or show a dialog that blocks automation (`to_pdf.py` then reports "could not open the file"). Ask the user to open the file once in PowerPoint, or to bring PowerPoint to the front and close the dialog, then run it again.

If a `pptx` skill exists in the environment, it can be used for advanced edits on the generated file.

## Google Slides

Build the .pptx as above, then:
- If a Google Drive/Slides connector or skill is available, upload the .pptx to Drive with conversion to Google Slides (ask before creating files in the user's Drive) and share the link.
- Otherwise, tell the user: Drive → New → File upload → right-click the file → Open with → Google Slides.
Use a Google-Fonts pair (all except Shabnam and Parastoo) so the fonts survive the conversion. After converting, check RTL paragraphs: Slides keeps the paragraph direction from the .pptx, but verify one slide.

## Keynote

Build the .pptx and open it in Keynote (File → Open), or on macOS: `open -a Keynote "<name>.pptx"`, then save as .key. Install the fonts first, or Keynote substitutes them. Keynote's Magic Move matches the HTML deck's motion style if the user wants transitions.

## PDF only

Build the HTML deck (best typography) and export it with `export_slides.py`. Use `--framed` for a handout look. There is no interactivity, but it prints and shares everywhere.
