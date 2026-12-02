---
name: academic-presentation
description: Use when someone needs a class presentation, seminar talk, thesis or proposal defense, conference talk or lecture built from a source (book chapter, paper, PDF, notes) — as a designed Word/PDF handout and optionally slides in HTML (impress.js), PowerPoint, Google Slides or Keynote. Triggers on "make a presentation from this chapter", "ارائه بساز", "presentation for my professor", "slides for my defense", or a source file plus a page range. Handles RTL languages (Persian, Arabic, Urdu, Hebrew), institute logos, presenter/professor details and academic presentation standards.
license: MIT
metadata:
  version: "1.2.0"
  includes: "Adapted design rules from unslop by Damir Sokolovsky (CC BY 4.0, heydamir.design/unslop) and Apple design principles"
---

# Academic Presentation

Turn an approved source into a document (Word + PDF), then, if wanted, slides. The user approves each stage; they own the content, you research, write and design. `<skill>` = this file's folder; run `python3 <skill>/scripts/…`. Every script and flag: [references/commands.md](references/commands.md).

## Two rules that hold everywhere

1. **Talk in the user's language**, switching if they switch; polite plural (شما, Sie, vous) unless they write informally.
2. **Direction follows the presentation language, not the chat.** Persian, Arabic, Urdu, Pashto, Sorani, Hebrew, Uyghur, Yiddish, Dhivehi, Sindhi are RTL. A Persian speaker wanting an English deck gets LTR slides and a Persian chat. RTL output: native digits (۱۲۳) and font pair 1 (Inter + Vazirmatn); LTR: Western digits and the style's Latin pair. Read [references/rtl-and-scripts.md](references/rtl-and-scripts.md) before any RTL output.

## Project memory: presentation.json

- **Start of every conversation:** `state.py show` (or `--dir <folder>`). Continue from the stage it names; never redo approved stages. Filled card fields are shown, not asked again (no "is the language Persian?"); ask only the empty ones. None → `state.py init --dir <topic>/` as soon as the topic is known.
- **After every answer at a gate**, record it first: `state.py set card.<field> …`, `approve <stage> --note "…"`, `file <role> <path>`, `log "<decision>"`. Stages: source, intake, outline, document, slides_decision, style, slides, handoff.
- **An approved stage changes** → `state.py reopen <stage>` (it and later stages become pending, their files drafts).
- Files from unapproved stages are drafts: mention them, ask reuse or redo, never present them as approved. A missing recorded source file → ask for it.

## The stages and their gates

Each ⛔ is a stop: send, end your turn, wait. A slow reply is not consent.

| # | Stage | Output | Gate |
|---|-------|--------|------|
| 1 | Source | approved source, range, extracted text | ⛔ source and range |
| 2 | Intake | the intake card, confirmed | ⛔ card (and logo) |
| 3 | Standards | 5–8 rules for venue, degree, language | shown with the outline |
| 4 | Outline | sections with minutes, from the source | ⛔ outline |
| 5 | Document | `.docx` + `.pdf`, checked visually | ⛔ document; revisions loop here |
| 6 | Slides? | asked with the document | answered with stage 5 |
| 7 | Style + platform | 3–4 style previews, platform, visuals | ⛔ style and platform |
| 8 | Slides | deck, notes, PDF, checked visually | ⛔ review; revisions loop here |
| 9 | Handoff | files, how to present, what to check | done |

Ask with your question tool, else one numbered message (about 6 questions), then stop. A multiple-choice-only tool (Antigravity's `ask_question`) is for discrete gates (slides yes/no, style, platform, visuals); free-text fields (names, titles, dates, ranges) go in one numbered message. What you *show* (logo, previews, sheets) reaches the user as a link or attachment, not only an image you read ([references/platforms.md](references/platforms.md)).

- **First message:** open the file to identify it; ask the range together with the missing intake fields. Gates limit what you *build*, not what one message asks.
- **Silence:** keep waiting; when they return, repeat the open question in one line. Non-interactive: stop and report it.
- **Declined stages:** no document ("only slides") → `state.py approve document --skip --note "<reason>"` (stage 6 = slides only), go to stage 7; slides trace to the outline and source pages, references on a `references` slide (`cite.py`). No slides → `state.py approve slides_decision --no`, go to handoff. Never skip a stage on your own.
- **Express path** (the user explicitly says not to stop: "I trust you, just make it"): keep only the source+range and intake gates. `state.py log "express: …"`, `approve <stage> --skip --note "express"` for outline, document, slides_decision, style; build with defaults (style 14 or the template; HTML deck + PowerPoint unless told otherwise), run every check (`check.py source` and `spec` inside `run_stage.py`), stop once with everything. "Use what you have" at intake: empty fields read "not given" and are listed again at that stop. A deadline alone is not a waiver: offer this path.
- **Existing work** (deck, slides.json, Word file): record it, run `check.py spec` on it first and report the warnings, confirm the card, ask for the source (without one, add no facts). Their content is the outline: continue at stage 7 (8 if they keep their style).

### 1. Source ⛔

[references/intake.md](references/intake.md) §Source has the flags (printed pages, OCR, scans, several sources).
- **Given a source:** confirm what it is, ask the range (printed or PDF page numbers). `extract_source.py … --out source/extract.txt`, then `state.py file extract source/extract.txt`; report pages, words and every `!` line. Several sources: `state.py add-source <id> …` each.
- **Only a topic:** search, present 3–5 candidates (author, year, type, why it fits, access), use only what the user approves, download only after approval and name the file. Never invent a source, page or quotation.

Before stage 2, summarize the approved range in 3–5 lines. After approval: `extract_figures.py <source.pdf> --pages <range> --out source/figures` (ruled tables → native tables; charts/pictures → images with caption and page).

### 2. Intake card ⛔

Fill it from what you know, ask only missing fields in one message, then show the whole card. "None" is an answer; a blank is not.

```
Presentation language: …            (sets direction: RTL / LTR)
Title: …
Presenter name(s): …               (several → who presents which section)
Professor / instructor: … or none
Committee (defense / proposal only, instead of the professor line):
  supervisor(s): … · advisor(s): … or none · reviewers: …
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

- **Template:** ask for the file, `template.py inspect`; builders take `"template"` (stage 7 shrinks, below).
- **Logo:** find the official one (intake.md §Logo), download into `source/`, ask "is this the right logo?". Never draw or generate a logo.
- **Defense/proposal:** committee by role (`state.py set card.supervisors|advisors|reviewers`; `state.py facts` gives the cover lines), and backup slides (outline, below).
- **No notes** → `"notes": false` in slides.json.

### 3. Standards

[references/standards.md](references/standards.md): structure, minutes per slide, citation style and local conventions for this venue, degree, language, country. List the 5–8 rules (with the venue's minutes and slide count) atop the outline message.

### 4. Outline ⛔

From the approved range only: numbered sections, each with a heading, 2–4 points, source pages and minutes summing to the duration, less any reserve standards.md sets (they become slides' `"min"`). Add the standard opening and closing. If the user fears questions (always for a defense), add 3–5 likely questions. Defense/proposal: also plan 3–6 backup slides (`"backup": true`) after the closing slide, for the committee's likely questions; tell the user they sit outside the timed minutes, reached from the presenter view (P).

### 5. Document ⛔

Read [references/document.md](references/document.md). The first `theme.json`: `template.py theme <tpl> --out-json theme.json`, else `styles.py theme --style 14 [--accent-from-logo logo.png] --out-json theme.json` (stage 7 may replace it). Write `doc.json` (cover, contents, objectives, sections, key messages, review questions, glossary, references via `cite.py`; `[?]` = ask, never guess). Use the source's figures/tables, `diagram` blocks for frameworks, `equation`/`code` blocks. Then:

```
python3 <skill>/scripts/run_stage.py doc doc.json --out "<name>"   # check.py source, check.py spec --fix, PDF, Word, accessible.py, check.py pdf, render
```

It stops at the first ✗; fix with the single scripts. Never drive Word or PowerPoint (`to_pdf.py` only on request). Run `doctor.py` at the start; say before stage 5 what this machine can't produce. Name files in the presentation language.

Before sending: ☐ checks passed and you looked at `pages/sheet.png` · ☐ both files and the sheet reach the user as links · ☐ the message names direction, digits and font pair (Inter + Vazirmatn…) · ☐ the slides question (stage 6) is in this message.

### 6. Slides?

Asked with the document. No slides → `state.py approve slides_decision --no`, then handoff.

### 7. Style and platform ⛔

Read [references/styles.md](references/styles.md). A required template: one preview; ask font pair and platform. Otherwise `styles.py suggest …`, `fonts.py pick`, `state.py card-json`, `preview_styles.py card.json --styles … --out previews`; show 3–4 options (name, why it fits, colors, font pair, the cover preview). In the same message: the platform (recommend the **HTML deck**; impress.js, PowerPoint, Google Slides, Keynote, PDF; a faculty .pptx → PowerPoint), visuals (illustrations by default, photos, none: [references/illustration.md](references/illustration.md)), and whether to rebuild the document in the chosen style. One root `theme.json` serves both.

Before sending: ☐ style, platform, visuals in one message · ☐ `previews/options.png` reaches the user as a link · ☐ the numbers match the preview sheet.

### 8. Slides ⛔

Read [references/slide-design.md](references/slide-design.md), [references/diagrams.md](references/diagrams.md) and the platform's section of [references/targets.md](references/targets.md).

1. One `slides.json` from the approved document (or outline + source pages). Frameworks → `diagram`, numbers → `stats`, data the source prints → `scatter`/`bars` (else its figure as `image` with caption and page), formulas → `equation` with `where`, code → `code`; notes on every slide in the card's notes language (unless declined); group talks: `"presenter"` at each handoff (the rehearsal pack shows each share; `check.py spec` warns on an unbalanced one); `"reveal": true` only where an argument builds.
2. Visuals per illustration.md (photos: ⛔ download only the ones the user picks, credit each).
3. `run_stage.py slides slides.json --platform html|pptx|impress --out "<name>"`: `check.py source`, `check.py spec --fix`, build, `check.py deck`/`pptx`, PDF, render. Never hand-write a deck the spec could produce.
4. Look at every rendered slide before showing it.
5. Deck approved → rehearsal pack: add `"rehearsal": {"questions": [...]}` (4–8, answered from the source), then `rehearsal.py slides.json rehearsal.docx --pdf rehearsal.pdf`.

### 9. Handoff

List each file and its purpose; how to present on the platform (targets.md: HTML keys F/N/P/T, `--single-file`; PowerPoint Presenter View + fonts; Keynote; Google Slides); rehearse against the timing table; offer `handout.py`; say what to check (names, numbers, logo) and what you couldn't verify.

## Mistakes this skill exists to prevent

| Tempting move | Do this instead |
|---------------|-----------------|
| Building on assumptions while the user is silent | Stop at the gate |
| Choosing the style yourself | 3–4 fitted options with previews; the user picks |
| A quote, number or page from memory, or a "tidied" quote | Only from the extract, word for word (`check.py source`) |
| Fallback fonts (Tahoma, B Nazanin, Arial) | The fonts.json pair, bundled and embedded |
| Gradients, glows, emoji bullets, twelve bullet slides | slide-design.md: one accent, diagrams, varied layouts |
