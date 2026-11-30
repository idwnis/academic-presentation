---
name: academic-presentation
description: Use when someone needs a class presentation, seminar talk, thesis or proposal defense, conference talk or lecture built from a source (book chapter, paper, PDF, notes) — as a designed Word/PDF handout and optionally slides in HTML (impress.js), PowerPoint, Google Slides or Keynote. Triggers on "make a presentation from this chapter", "ارائه بساز", "presentation for my professor", "slides for my defense", or a source file plus a page range. Handles RTL languages (Persian, Arabic, Urdu, Hebrew), institute logos, presenter/professor details and academic presentation standards.
license: MIT
metadata:
  version: "1.0.0"
  includes: "Adapted design rules from unslop by Damir Sokolovsky (CC BY 4.0, heydamir.design/unslop) and Apple design principles"
---

# Academic Presentation

Turn an approved source into a presentation document (Word + PDF), then, if the user wants, slides. The user approves each stage before the next one starts. They own the content; you are the researcher, writer and designer.

**Skill folder:** wherever this file lives. Below, `<skill>` means that folder. Run the scripts with `python3 <skill>/scripts/…`.

## Two rules that hold everywhere

1. **Talk in the user's language.** Every question, summary and approval request uses the language the user writes in, and switches if they switch. Match their register: polite plural (شما, Sie, vous) by default, informal only if they write informally. These instructions are in English, but the user never sees English unless they write it.
2. **Direction follows the presentation language, not the chat language.** Persian, Arabic, Urdu, Pashto, Sorani Kurdish, Hebrew, Uyghur, Yiddish, Dhivehi and Sindhi are RTL. Everything else is LTR. A Persian speaker asking for an English deck gets LTR slides and a Persian conversation. Read [references/rtl-and-scripts.md](references/rtl-and-scripts.md) before producing any RTL output.

## Project memory: presentation.json

Every presentation lives in a project folder with a `presentation.json` (written by `scripts/state.py`):
- **At the start of every conversation**, run `python3 <skill>/scripts/state.py show` in the project folder (or `state.py show --dir <folder>`). If it exists, continue from the stage it names. Never redo approved stages, and never re-ask questions the card already answers. If it doesn't exist, run `state.py init`.
- **After every user answer at a gate**, record it before continuing: `state.py set card.<field> …`, `state.py approve <stage> --note "…"`, `state.py file <role> <path>`, `state.py log "<decision>"`.

This is what lets a user stop mid-way and continue later, or switch between Claude, Codex and Gemini. Give each presentation its own folder: if the working folder already holds other work, create `<topic>/` inside it and init there.

Files in the folder from stages that are not yet approved are drafts. Mention them, and ask whether to reuse or redo them, but never present them as approved work. If the recorded source file is missing, ask for it before going on.

## The stages and their gates

Each ⛔ is a stop. Send the message, end your turn, and wait for the user's answer. A slow reply is not consent. When the user is silent, the job is still waiting, and nothing gets built "on assumptions so far".

| # | Stage | Output | Gate |
|---|-------|--------|------|
| 1 | Source | the approved source, its range, and extracted text | ⛔ the user approves the source and the range |
| 2 | Intake | the intake card (below), confirmed | ⛔ the user confirms the card (and the logo, if any) |
| 3 | Standards | 5–8 rules for this venue, degree and language | shown with the outline |
| 4 | Outline | the section plan with minutes, from the source | ⛔ the user approves the outline |
| 5 | Document | `.docx` + `.pdf`, checked visually | ⛔ the user approves the document; revisions loop here |
| 6 | Slides? | ask once whether they want slides | ⛔ yes or no |
| 7 | Style + platform | 3–4 style options with previews, and a platform choice | ⛔ the user picks a style and a platform |
| 8 | Slides | the deck, notes and PDF export, checked visually | ⛔ the user reviews it; revisions loop here |
| 9 | Handoff | file list, how to present, what to check | done |

Ask through whatever question tool your environment has (AskUserQuestion, a choices UI). Otherwise use a short numbered message and stop. Batch the questions and never send a drip of single ones. Keep it to about 6 numbered questions per message; one question may group related fields (professor, institute and faculty).

- **First message:** you may open the file to identify it, and combine the stage 1 questions (range) with the intake questions you already know are missing (language, professor, institute, duration, date). Gates limit what you *build*, not how many questions one message holds.
- **Silence:** keep waiting. When the user comes back, repeat the open question in one short line. In a non-interactive run (no user to ask), stop at the gate and report the open question as the result.
- **Declined stages:** if the user says they don't want the Word/PDF document ("the professor only wants slides"), record `state.py approve document --skip --note "<their reason>"` and go to stage 7 (that answers stage 6). The slides then trace to the approved outline and the source pages; references go on a `references` slide via `cite.py`. Never skip a stage on your own.
- **Express path:** when the user explicitly asks you to go through without stopping ("I trust you", "no time, just make it"), keep only the two gates nothing can replace: the source with its range, and the intake card. Then record it (`state.py log "express: …"`, and `state.py approve <stage> --skip --note "express: review at the end"` for outline, document, slides? and style), build outline → document → slides with the defaults (style 14 or the template; the HTML deck plus PowerPoint, unless they named a platform or said no slides), run every check, and stop once with everything to review. Card fields they didn't give become "not given" and are listed at that stop. Ask the remaining questions there, as revisions. A deadline alone is not a waiver: offer this path, don't assume it.
- **Arriving with existing work** (their draft deck, slides.json or Word file): record it, confirm the card and ask for the source. Without a source, only restructure what their text says (a list becomes a diagram only when it *is* the framework) and add no facts. Their content is the outline: once confirmed, continue at stage 7 (or 8 if they keep their style), and run every check.

### 1. Source ⛔

Read [references/intake.md](references/intake.md) §Source. Two paths:

- **The user gives a source** (a file, a link, pasted text): confirm what it is and ask for the range (chapter or pages; say whether those are printed page numbers or PDF pages). Extract it with `scripts/extract_source.py … --out source/extract.txt`, record it with `state.py file extract source/extract.txt` (`check.py source` reads it from there), and report the pages, word count, and any scanned pages that needed OCR. With several approved sources, extract each and pass them as `check.py source spec.json --source a.txt,b.txt`.
- **The user gives only a topic**: search, then present 3–5 candidate sources (author, year, type, why it fits, how reachable it is). Discuss them, and use only what the user approves. Never invent a source, a page number or a quotation.

Before stage 2, reply with a 3–5 line summary of what the approved range covers. This catches the wrong-chapter mistake early.

Once the user approves the source and range, pull the range's figures and tables: `scripts/extract_figures.py <source.pdf> --pages <range> [--printed] --out source/figures`. Ruled tables come out as cell data, which become native `table` slides and document tables. Charts and pictures come out as cropped PNGs for `image` slides. Captions marked "needs review" are scrambled (RTL PDFs store them in visual order), so rewrite them from the page image. For a scanned page, or a region the detector missed, use `--grid <page>` to see coordinates, then `--crop <page> --bbox …`.

### 2. Intake card ⛔

Fill this card from what you already know. Ask only for the missing fields, in one message. Then show the full card for confirmation. Every field is required. "None" counts as an answer, and a blank does not.

```
Presentation language: …            (sets direction: RTL / LTR)
Title: …                            (proposed from the source; the user may change it)
Presenter name(s): …               (several → who presents which section)
Professor / instructor: … or none   (with title, e.g. Dr.)
Institute: … or none                → logo: found at <url>, shown for approval / none
Faculty / department: … or none
Degree level: bachelor / master / PhD / other
Course name: … or none
Venue and audience: class / seminar / thesis proposal / defense / conference / workshop / other
Duration: … minutes                 (→ about N content slides)
Date: …
Extras: speaker notes yes/no, and their language · Q&A slide yes/no · cover line (e.g. «به نام خدا») yes/no
Faculty template: .pptx / .docx the department requires … or none
```

**Group talk:** with several presenters, ask who takes which section, and mark the outline with the names. Every slide where the speaker changes gets `"presenter": "<name>"` (it carries forward). The presenter view then shows the speaker and the upcoming handoff, the PowerPoint notes start with the name, the rehearsal pack gets a speaker column and each person's share of the time, and `check.py spec` warns when one share is under half the average.

**Template:** if the department requires a template, ask for the file. Inspect it with `scripts/template.py inspect <file>`. It then supplies the colors, the masters and the styles: the builders take `"template": "<file>"` and stage 7 offers only the font pair and the platform, unless the user says the template is optional.

**Logo:** if an institute is given, find the official logo: the institute's own site first, then Wikipedia or Wikimedia Commons. Say where it comes from, then download it into the project's `source/` folder. Name every download as you make it: the logo, a source the user approved, and fonts other than the bundled pair. Show it to the user and ask "is this the right logo?" before using it. Prefer PNG with transparency or SVG. Never draw or generate a logo.

### 3. Standards

Read [references/standards.md](references/standards.md). For this venue, degree level, language and country, take the structure, the timing (minutes per slide), the citation style and the local conventions. If you have web search, check the institute's or conference's own guidelines. List the 5–8 rules you will apply at the top of the outline message, so the user can correct them.

### 4. Outline ⛔

From the approved range only, write a numbered outline. For each section give a heading, 2–4 bullet points, the source pages it draws on, and its minutes. The minutes must add up to the duration. They later become each slide's `"min"`: a section's minutes are split across its slides. Add the standard opening and closing sections from stage 3. Show it, and wait.

If the user is worried about questions, add 3–5 likely professor questions under the outline now. They grow into the rehearsal pack's Q&A later.

### 5. Document ⛔

Read [references/document.md](references/document.md). In order:

1. Choose the document theme:
   - With a faculty template: `scripts/template.py theme <template> --out-json theme.json`. A .docx template also goes into doc.json as `"template"`. If the faculty gave only a .pptx, the document takes that file's theme without a Word template; ask whether a Word template exists too.
   - Otherwise, with no style chosen yet: style 14 (Modern Academic), or the institute color as accent: `scripts/styles.py theme --style 14 [--accent-from-logo logo.png] --out-json theme.json`.
2. Write `doc.json`: cover, table of contents, objectives, the sections, key messages, review questions, glossary and references. Use the source's own figures and tables from stage 1, each with its caption and page. Build each reference with `scripts/cite.py` (DOI, ISBN, a `.bib` export from Zotero/Mendeley with `cite.py bib`, or manual JSON for Persian books) in the agreed style. Where a field is missing it shows `[?]`, so ask the user instead of guessing.
   Equations go in `equation` blocks as TeX (`mathrender.py` typesets them, no LaTeX needed), code in `code` blocks; both stay left to right in RTL documents.
   Where the source has a framework, process, hierarchy, timeline or comparison, use a `diagram` block (the kit in [references/diagrams.md](references/diagrams.md)). The slides reuse the same diagrams later.
3. `scripts/check.py source doc.json` matches every quotation, number and cited page against the extracted text. Fix every ✗: a quote that isn't in the source is invented, whatever page it cites. Then `scripts/check.py spec doc.json --fix` runs the Persian normalizer (`fa_normalize.py`: letters, digits, half-spaces, punctuation, and one ezafe style throughout; set `"ezafe": "ye"` for «خانه‌ی»), fixes the text hygiene, and flags missing references. Then build both files, neither of which needs Word or Office:
   - PDF: `scripts/build_doc_html.py doc.json doc/ --pdf <name>.pdf`. It lays the document out as an HTML page in the deck's theme and fonts, and Chrome prints it (contents page with real page numbers, running header, page numbers in the document's digits). This is the PDF the user gets.
   - Word: `scripts/build_docx.py doc.json <name>.docx`, then `scripts/fonts.py embed-docx <name>.docx --pair 1`. It is written directly, for the user to edit.
4. **Don't drive Word or PowerPoint.** `to_pdf.py` automates Office, which makes macOS ask the user to allow control of the app, and Office may stop on its own dialogs. Run it only when the user asks for Word's own PDF, and say first that a permission prompt will appear.
5. `scripts/accessible.py <name>.pdf --spec doc.json` adds the outline (headings → pages), language, title and reading direction. Then `scripts/check.py pdf <name>.pdf` and `scripts/render_pages.py <name>.pdf pages --sheet`. Look at `sheet.png` and fix what you see: overflow, wrong direction, digits, empty pages, a missing logo. Then send the user both files.

Name files in the presentation language (for example `ارائه-<topic>.docx`).

### 6–7. Slides? Style and platform ⛔

Ask whether they want slides. If yes, read [references/styles.md](references/styles.md). With a required template, skip the style options. Show one preview of the template's look, and ask only for the font pair and the platform.

- Run `scripts/styles.py suggest --venue … --degree … --field … [--logo …] [--images N]` (N = usable images: the source's figures plus photos the user wants; image-led styles need 3 or more) and `scripts/fonts.py pick --style <id>` for each result. Show 3–4 options. Each gets a name, one line on why it fits this user, its three colors, its font pair, and a rendered preview of the cover slide in that style (an image, or a small HTML file).
- Ask for the platform in the same message, recommending the **HTML deck**: it is the main way to present (any browser, offline, presenter view, motion, the best typography) and it exports its own PDF. Alternatives: **impress.js** (3D canvas transitions), **PowerPoint** (when the professor or the department wants a .pptx, or the user prefers it), **Google Slides** and **Keynote** (both built as .pptx), or **PDF only**. A faculty .pptx template means PowerPoint.
- Ask about visuals in the same message: **illustrations** drawn for this talk (default), **photos** (openly licensed, credited), or **none**. Read [references/illustration.md](references/illustration.md).

### 8. Slides ⛔

Read [references/slide-design.md](references/slide-design.md), [references/diagrams.md](references/diagrams.md), and the section of [references/targets.md](references/targets.md) for the chosen platform.

1. Write **one** `slides.json` from the approved document (or, when the document was declined, from the approved outline and the source pages). Every slide traces back to a section of the document. Turn frameworks and processes into `diagram` slides instead of bullet lists (the kit also has `scatter` and `pie`), formulas into `equation` slides with a `where` legend, and code into `code` slides. Write speaker notes in the presentation language on every slide. Add `"reveal": true` where the talk builds an argument one point at a time; the items then appear one per click in HTML and PowerPoint. Don't use it everywhere.
2. `scripts/check.py source slides.json`, then `scripts/check.py spec slides.json --fix`. Resolve everything: invented quotations, numbers not in the source, pages outside the range, density, missing notes, minutes that don't add up to the duration, repetition, bullet-heavy decks.
3. Visuals: draw the SVG illustrations in `art/` following [references/illustration.md](references/illustration.md), check them (`illustration.py check`), look at them together (`illustration.py sheet … --theme theme.json`), then add `"visual"` to the cover, the dividers and two or three content slides. For photos: `find_images.py search`, show the contact sheet, ⛔ download only the ones the user picks (`find_images.py get`), and put each credit on its slide.
   Build for the chosen platform from that same file: `build_html.py` (HTML deck, or `--engine impress`) or `build_pptx.py` (PowerPoint, Google Slides, Keynote). Never hand-write a deck that the spec could produce. Hand-edit the generated HTML only for a moment the layouts can't express, such as a custom cover illustration.
4. QA gate before showing anything:
   - HTML or impress: `scripts/check.py deck <dir>/index.html`. It measures overflow, clipped text, small text and contrast in a real browser. Fix every ✗ and rebuild until it passes.
   - PowerPoint, Google Slides or Keynote: `build_pptx.py` measures every text box with the real fonts, shrinks text up to 20% to fit, and exits 1 naming each slide that still overflows. Shorten or split those slides. Then `check.py pptx deck.pptx` re-measures the saved file (it also works on a .pptx the user brings). Also build the HTML deck from the same slides.json: its PDF is the one you render and look at, so PowerPoint never has to be opened.
5. Export to PDF with `export_slides.py <dir>/index.html <name>-slides.pdf --spec slides.json` (Chrome: tagged, with a slide-title outline), for every platform. Render it, look at every slide, and only then show the user.
6. With the deck approved, build the **rehearsal pack**: `scripts/rehearsal.py slides.json rehearsal.docx --pdf rehearsal.pdf` (Word and PDF, no Office). It holds a timing table, the speaking script per slide with start times, Q&A preparation and a checklist. Before running it, add `"rehearsal": {"questions": [...]}` to slides.json with 4–8 questions the professor is likely to ask, each with a short answer drawn from the source. Give slides `"min"` values, or set `"duration_min"`.

### 9. Handoff

List each file with one line on what it is for: the document, the deck and its PDF, and the rehearsal pack. Say how to present on the chosen platform:
- **HTML deck:** **F** fullscreen, **N** notes, **P** presenter view (current and next slide, notes, timer, ahead/behind pace, synced both ways), **T** in the presenter view restarts the timer.
- **PowerPoint:** Slide Show → *Use Presenter View* (with the projector as the slide show monitor), then F5. The speaker notes from slides.json appear there. Install the fonts on that computer first (`fonts.py install`, after asking), or present the PDF.
- **Keynote:** Play → *Use Alternate Display* for the presenter display. **Google Slides:** Slideshow → *Presenter view*.

In every case, rehearse once against the rehearsal pack's timing table. Offer handouts when they help: `scripts/handout.py <slides.pdf> slides.json handout.pdf --layout notes` (a slide with its notes, for the presenter or a professor who wants the script), `3up` (three slides with writing lines, for the audience), or `6up` (compact, for the professor). Say what the user should check: names, titles, numbers, the logo. Mention anything you could not verify.

## Commands

Every script by task, with flags: [references/commands.md](references/commands.md). Each environment's tool names, file-upload behavior and install paths are in [references/platforms.md](references/platforms.md). Run `scripts/doctor.py` once at the start: where Chrome or Office is missing (claude.ai's sandbox, a bare server), it says which outputs and checks can't run there. Tell the user before stage 5, never after.

## Mistakes this skill exists to prevent

| Tempting move | Do this instead |
|---------------|-----------------|
| "Student is slow to answer, I'll build on assumptions and fix later" | Stop at the gate. The answer decides the content, the names and the logo. Rework costs more than waiting |
| Asking only length and slide count | Fill the whole intake card: presenter, professor, institute, degree, venue, date |
| Covering "the whole book" when no range was given | Ask for the range. A class talk covers the assigned pages |
| Going straight to slides | The document comes first and gets approved. The slides are made from it |
| Choosing the style yourself | Offer 3–4 fitted options with previews, and let the user pick |
| Opening Word or PowerPoint to make a PDF | Chrome prints the document and the slides; Office automation needs the user's permission, so only on request |
| A stock-looking picture on every slide | One idea per drawing, in the theme's classes, on the cover, the dividers and a few slides; photos only when real things matter, credited |
| Fallback fonts (Tahoma, B Nazanin, Arial) | Use the pair from fonts.json, Inter + Vazirmatn by default. Bundle them in the deck and embed them in the .docx |
| A quote, number or page from memory | Only from the extracted text; `check.py source` catches the rest |
| Copying whole paragraphs of the book onto slides or into the document | Paraphrase. Quote only short definitions (a sentence or two), marked and cited. Reproduce figures and tables from the source with caption and source line, for class use |
| An RTL deck with LTR arrows, Latin digits, a left-aligned table | Run the checks in rtl-and-scripts.md and look at the render |
| Purple gradients, glows, emoji bullets, "✨" | Follow slide-design.md: quiet chrome, one accent, one rich moment per slide |
| Saying "done" without seeing the output | Run the checks, render it, and look at it before every gate. A script that failed is not "done" |
| Twelve bullet slides | Diagrams, stats, tables, quotes and compare slides; check.py flags decks that are mostly bullet lists |
| Ignoring the department's template, or restyling it | Build into it (`"template"`). Its masters, colors and title styles win |
