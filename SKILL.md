---
name: academic-presentation
description: Use when someone needs a class presentation, seminar talk, thesis or proposal defense, conference talk or lecture built from a source (book chapter, paper, PDF, notes) — as a designed Word/PDF handout and optionally slides in HTML (impress.js), PowerPoint, Google Slides or Keynote. Triggers on "make a presentation from this chapter", "ارائه بساز", "presentation for my professor", "slides for my defense", or a source file plus a page range. Handles RTL languages (Persian, Arabic, Urdu, Hebrew), institute logos, presenter/professor details and academic presentation standards.
license: MIT
metadata:
  version: "1.1.2"
  includes: "Adapted design rules from unslop by Damir Sokolovsky (CC BY 4.0, heydamir.design/unslop) and Apple design principles"
---

# Academic Presentation

Turn an approved source into a document (Word + PDF), then, if wanted, slides. The user approves each stage; they own the content, you research, write and design. `<skill>` = this file's folder; run `python3 <skill>/scripts/…`. Every script and flag: [references/commands.md](references/commands.md).

## Two rules that hold everywhere

1. **Talk in the user's language**, switching if they switch; polite plural (شما, Sie, vous) unless they write informally.
2. **Direction follows the presentation language, not the chat.** Persian, Arabic, Urdu, Pashto, Sorani, Hebrew, Uyghur, Yiddish, Dhivehi, Sindhi are RTL; the rest LTR. A Persian speaker asking for an English deck gets LTR slides and a Persian conversation. Read [references/rtl-and-scripts.md](references/rtl-and-scripts.md) before any RTL output.

## Project memory: presentation.json

- **Start of every conversation:** `state.py show` (or `--dir <folder>`). Continue from the stage it names; never redo approved stages or re-ask what the card answers. None → after the source names the topic, `state.py init --dir <topic>/`.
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

Ask with your question tool, else one numbered message, then stop; batch questions (about 6 per message). A multiple-choice-only tool (Antigravity's `ask_question`) is for discrete gates (slides yes/no, style, platform, visuals); free-text fields (names, titles, dates, ranges) go in one numbered message. Whatever you *show* (logo, previews, sheets, pages) must reach the user as a link or attachment, not only as an image you read ([references/platforms.md](references/platforms.md)).

- **First message:** open the file to identify it; ask the range together with the missing intake fields. Gates limit what you *build*, not what one message asks.
- **Silence:** keep waiting; when they return, repeat the open question in one line. Non-interactive run: stop at the gate and report the open question.
- **Declined stages:** no document ("only slides") → `state.py approve document --skip --note "<reason>"` (records stage 6 as slides only), go to stage 7; slides then trace to the approved outline and source pages, references on a `references` slide via `cite.py`. No slides → `state.py approve slides_decision --no`, go to handoff. Never skip a stage on your own.
- **Express path** (the user explicitly says not to stop: "I trust you, just make it"): keep only the source+range and intake gates. `state.py log "express: …"` and `approve <stage> --skip --note "express: review at the end"` for outline, document, slides_decision, style; build with defaults (style 14 or the template; HTML deck plus PowerPoint unless they named a platform or said no slides), run every check, stop once with everything. "Use what you have" at intake: empty fields read "not given" and are listed again at that stop. A deadline alone is not a waiver: offer this path.
- **Existing work** (their deck, slides.json, Word file): record it, confirm the card, ask for the source (without one, add no facts). Their content is the outline: continue at stage 7 (8 if they keep their style), run every check.

### 1. Source ⛔

[references/intake.md](references/intake.md) §Source has the flags (printed pages, OCR, scans, several sources).
- **Given a source:** confirm what it is, ask the range (printed or PDF page numbers). `extract_source.py … --out source/extract.txt`, then `state.py file extract source/extract.txt`; report pages, words, OCR and every `!` line. Several sources: `state.py add-source <id> …` each.
- **Only a topic:** search, present 3–5 candidates (author, year, type, why it fits, access), use only what the user approves, download only after approval and name the file. Never invent a source, page or quotation.

Before stage 2, summarize the approved range in 3–5 lines. After approval: `extract_figures.py <source.pdf> --pages <range> --out source/figures` (ruled tables → native tables; charts/pictures → images with caption and page).

### 2. Intake card ⛔

Fill it from what you know, ask only the missing fields in one message, then show the whole card. Every field is required; "none" is an answer, a blank is not.

```
Presentation language: …            (sets direction: RTL / LTR)
Title: …                            (proposed from the source)
Presenter name(s): …               (several → who presents which section)
Professor / instructor: … or none   (with title, e.g. Dr.)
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

- **Group talk:** who takes which section; slides where the speaker changes get `"presenter"`.
- **Template:** ask for the file, `template.py inspect`; builders take `"template"`, and stage 7 offers only the font pair and platform.
- **Logo:** find the official one (intake.md §Logo), download into `source/`, ask "is this the right logo?". Never draw or generate a logo.
- **Defense/proposal:** committee by role (`state.py set card.supervisors|advisors|reviewers`; `state.py facts` gives the cover lines), and 3–6 backup slides (`"backup": true`) for likely committee questions, outside the timed talk.
- **No speaker notes** chosen → `"notes": false` in slides.json.

### 3. Standards

[references/standards.md](references/standards.md): structure, minutes per slide, citation style, local conventions for this venue, degree, language, country (check the institute's own guidelines if you can search). List the 5–8 rules at the top of the outline message.

### 4. Outline ⛔

From the approved range only: numbered sections, each with a heading, 2–4 points, source pages and minutes summing to the duration (they become slides' `"min"`). Add the standard opening and closing. If the user fears questions, add 3–5 likely professor questions now.

### 5. Document ⛔

Read [references/document.md](references/document.md). Theme: the template's (`template.py theme`), else style 14 with font pair 1 (Inter + Vazirmatn), optionally `--accent-from-logo`. Write `doc.json` (cover, contents, objectives, sections, key messages, review questions, glossary, references via `cite.py`; `[?]` = ask, never guess). Use the source's figures/tables, `diagram` blocks for frameworks, `equation`/`code` blocks. Then:

```
python3 <skill>/scripts/run_stage.py doc doc.json --out "<name>"    # check source → spec --fix → PDF → Word → accessibility → render
```

It stops at the first ✗; fix with the single scripts (a quote not word for word in the source is invented). Don't drive Word or PowerPoint (`to_pdf.py` only when asked, after warning about the macOS permission prompt). Run `doctor.py` once at the start and say before stage 5 what this machine can't produce. Name files in the presentation language.

Before sending: ☐ checks passed and you looked at `pages/sheet.png` · ☐ both files and the sheet reach the user as links · ☐ the slides question (stage 6) is in this message.

### 6. Slides?

Asked with the document. No slides → `state.py approve slides_decision --no`, then the handoff.

### 7. Style and platform ⛔

Read [references/styles.md](references/styles.md). With a required template: one preview, ask only font pair and platform. Otherwise `styles.py suggest …` + `fonts.py pick`, show 3–4 options (name, why it fits, colors, font pair, rendered cover preview). In the same message: the platform (recommend the **HTML deck**; impress.js, PowerPoint, Google Slides, Keynote, PDF only; a faculty .pptx means PowerPoint), visuals (illustrations by default, photos, none: [references/illustration.md](references/illustration.md)), and whether to rebuild the document in the chosen style. One root `theme.json` serves both.

Before sending: ☐ style, platform, visuals in one message · ☐ `previews/options.png` reaches the user as a link · ☐ the numbers match the preview sheet.

### 8. Slides ⛔

Read [references/slide-design.md](references/slide-design.md), [references/diagrams.md](references/diagrams.md) and the platform's section of [references/targets.md](references/targets.md).

1. One `slides.json` from the approved document (or outline + source pages). Frameworks → `diagram`, numbers → `stats`, formulas → `equation` with `where`, code → `code`; notes on every slide in the presentation language (unless declined); `"reveal": true` only where an argument builds.
2. Visuals per illustration.md (photos: ⛔ download only the ones the user picks, credit each).
3. `run_stage.py slides slides.json --platform html|pptx|impress --out "<name>"`: source and spec checks, build, browser/pptx QA, PDF export, render. Never hand-write a deck the spec could produce.
4. Look at every slide of the rendered PDF before showing it.
5. Deck approved → rehearsal pack: add `"rehearsal": {"questions": [...]}` (4–8, answered from the source), then `rehearsal.py slides.json rehearsal.docx --pdf rehearsal.pdf`.

### 9. Handoff

List each file and its purpose; how to present on the platform (targets.md: HTML keys F/N/P/T, `--single-file`; PowerPoint Presenter View + fonts; Keynote; Google Slides); rehearse against the timing table; offer `handout.py`; say what to check (names, numbers, logo) and what you couldn't verify.

## Mistakes this skill exists to prevent

| Tempting move | Do this instead |
|---------------|-----------------|
| Building on assumptions while the user is slow | Stop at the gate |
| Asking only length and slide count | Fill the whole intake card |
| Covering "the whole book" without a range | Ask for the range |
| Choosing the style yourself | 3–4 fitted options with previews; the user picks |
| A quote, number or page from memory, or a "tidied" quote | Only from the extract, word for word; `check.py source` fails the rest |
| Fallback fonts (Tahoma, B Nazanin, Arial) | The fonts.json pair, bundled and embedded |
| Gradients, glows, emoji bullets, twelve bullet slides | slide-design.md: one accent, diagrams, varied layouts |
| Saying "done" without seeing the output | Run the checks, render, look, before every gate |
| Ignoring or restyling the department's template | Build into it (`"template"`) |
