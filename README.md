<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="brand/samples/readme-banner-dark.png">
  <img src="brand/samples/readme-banner.png" alt="academic presentation · ارائهٔ آکادمیک — from the source to the slide" width="720">
</picture>

# academic-presentation

**An AI agent skill that turns a book chapter, paper or PDF into an academic presentation: a designed Word + PDF document, then slides in HTML, PowerPoint, Google Slides or Keynote. Fully right-to-left for Persian (Farsi), Arabic, Urdu and Hebrew.**

[![License: MIT](https://img.shields.io/badge/license-MIT-19324D.svg)](LICENSE)
[![Agent Skill](https://img.shields.io/badge/Agent%20Skill-SKILL.md-0F7A6E.svg)](SKILL.md)
[![RTL ready](https://img.shields.io/badge/RTL-Persian%20%C2%B7%20Arabic%20%C2%B7%20Hebrew-19324D.svg)](references/rtl-and-scripts.md)
[![Evals](https://img.shields.io/badge/evals-32%20checks-0F7A6E.svg)](evals/)
[![Python](https://img.shields.io/badge/python-3.9%2B-19324D.svg)](scripts/doctor.py)

[Features](#features) · [Quick start](#quick-start) · [How it works](#how-it-works) · [Outputs](#outputs) · [Persian and RTL](#persian-and-rtl-support) · [FAQ](#faq) · [فارسی](#فارسی)

</div>

![Sample output of the academic-presentation skill: a Persian right-to-left slide deck, an English slide deck and a Word document exported to PDF](brand/samples/gallery.png)

## What it is

`academic-presentation` is an [Agent Skill](https://agentskills.io): a `SKILL.md` with references and Python scripts that an AI coding agent follows to build a **class presentation, seminar talk, thesis or proposal defense, conference talk or lecture** from a source you provide.

Most AI slide generators guess what you need and output a deck in one go. This skill works like a careful teaching assistant:
- It reads only the pages you approve.
- It asks who presents, for which professor, institute, degree and venue.
- It looks up the presentation standards for that venue.
- It writes the document first, and offers slides only after you approve the document.

You approve every stage, so nothing is built on assumptions.

It works with **Claude Code, OpenAI Codex CLI, Gemini CLI, GitHub Copilot CLI** and any agent that can read a `SKILL.md` and run Python. On Claude.ai it runs with fewer checks ([see the FAQ](#faq)).

## Features

- **Source first:** upload a PDF or scan and give a page range (printed or PDF page numbers), or let the agent propose real sources for your approval. It extracts text with OCR fallback, and pulls figures, tables and charts with their captions.
- **Intake card:** collects the language, presenter, professor, institute (with its logo), degree, venue, duration and date in one message, and remembers them in `presentation.json` so the work can resume in a new chat or another agent.
- **Venue standards:** timing, slide counts, structure and citation style for a class, seminar, defense, proposal or conference.
- **Word + PDF document, no Office needed:** a designed, accessible document with a cover, a contents page with real page numbers, tables, diagrams, equations, key points, Q&A, glossary and references. The PDF is laid out as a web page in the deck's theme and printed by Chrome; the .docx is written directly with embedded fonts. Word and PowerPoint are never opened, so there are no permission prompts.
- **Slides, with the HTML deck as the main way to present:**
  - an interactive **HTML deck** (recommended), with type set for projection, content composed to fill the slide, a spring-physics engine, swipe and keyboard navigation, and a presenter view with notes and a timer
  - **impress.js**
  - **PowerPoint (.pptx)**, which also builds into your faculty template
  - **Google Slides**
  - **Keynote**
  - **PDF**
- **Style suggestions:** 80 presentation design systems (Swiss, Modern Academic, Editorial, Scientific, Consulting, Bauhaus and more) scored for your venue, field and degree. You see previews and choose the style.
- **Fonts:** 10 English + Persian pairings (Inter + Vazirmatn by default; also Estedad, Shabnam and Lalezar) and an English + Hebrew pair (Inter + Noto Sans Hebrew), downloaded from pinned versions with checksums and embedded automatically.
- **Visuals made for the talk:** the agent draws SVG illustrations for the cover, section dividers and key slides, in a shared style whose colours come from the chosen theme. Or, if you prefer photos, it searches openly licensed images (Openverse, Wikimedia Commons), shows you a contact sheet, downloads only the ones you pick and credits each one on its slide.
- **Diagram kit:** cycle, matrix/SWOT, hierarchy, timeline, pyramid, Venn, process, bar, line, scatter (with a trend line) and donut charts, all native vector and direction-aware.
- **Equations and code:** TeX equations with a symbol legend, typeset without a LaTeX install, and monospace code slides, in HTML, PowerPoint and Word. Both stay left to right in Persian decks.
- **References:** APA, IEEE and Chicago from a DOI (Crossref), an ISBN (Open Library, Google Books) or a BibTeX export from Zotero or Mendeley, plus Persian references.
- **Source fidelity check:** every quotation, number and cited page is matched against the pages you approved. An invented quote fails the build.
- **Step-by-step reveal:** bullets appear one per click, in the HTML deck and as PowerPoint animations.
- **Group presentations:** each student's sections, handoffs in the presenter view and notes, and each person's share of the time in the rehearsal pack.
- **Express path:** when you say so, it keeps only the source and intake approvals and shows you everything at the end.
- **Rehearsal pack:** a timed speaker script, likely questions with answers, and a checklist.
- **Handouts:** notes pages, 3-up with writing lines, and 6-up.
- **Quality checks:**
  - text overflow, clipping, contrast, density and missing citations, measured in a real browser
  - PowerPoint text measured with the real fonts: shrunk to fit, or the build fails with the slide number
  - minutes that don't add up to the talk length, and missing speaker notes
  - Persian orthography (half-spaces, ی/ک, ezafe)
  - fonts and PDF accessibility
- **Design rules** adapted from Apple's interface principles and *unslop*: no gradients for decoration, no emoji bullets, no walls of text.

## Quick start

```bash
git clone https://github.com/idwnis/academic-presentation.git
cd academic-presentation
bash install.sh --deps        # link the skill into every agent's skills folder + install Python packages
python3 scripts/doctor.py     # check Chrome, Office/LibreOffice, Tesseract and fonts
```

`install.sh` symlinks the skill into `~/.claude/skills`, `~/.codex/skills`, `~/.gemini/skills` and `~/.agents/skills`. For **Claude.ai** or the Claude desktop app, run `bash install.sh --zip` and upload `academic-presentation.zip` as a custom skill in Claude's settings.

Then ask your agent, in any language:

> Make a 15-minute seminar presentation from pages 40–52 of `book.pdf` for my Organizational Theory class.

> «از صفحه‌های ۲۶ تا ۳۴ این کتاب یه ارائه برای کلاس مدیریت استراتژیک بساز.»

### Requirements

| Need | For |
|------|-----|
| Python 3.9+ with the packages in [`requirements.txt`](requirements.txt) | everything (`install.sh --deps`) |
| Google Chrome, Chromium, Edge or Brave | HTML deck QA, slide PDF, diagrams, handouts |
| Microsoft Office or LibreOffice (optional) | only if you want Word's or PowerPoint's own PDF; the skill makes every PDF with Chrome |
| Tesseract (optional) | OCR for scanned books |

## How it works

```mermaid
flowchart LR
  A[Source + page range] -->|approve| B[Intake card]
  B -->|confirm| C[Standards + outline]
  C -->|approve| D[Word + PDF document]
  D -->|approve| E{Slides?}
  E -->|yes| F[Style + platform]
  F -->|choose| G[Slides + notes + PDF]
  G -->|review| H[Handoff + rehearsal]
```

| Stage | You get | Gate |
|-------|---------|------|
| 1 Source | the approved source, its range and the extracted text | you approve the source and range |
| 2 Intake | language, presenter, professor, institute + logo, degree, venue, duration | you confirm the card |
| 3–4 Standards and outline | 5–8 venue rules and a section plan with minutes | you approve the outline |
| 5 Document | `.docx` + `.pdf`, checked visually | you approve, or ask for revisions |
| 6–7 Slides? Style + platform | 3–4 style previews and a platform choice | you pick |
| 8 Slides | the deck, speaker notes and PDF export, checked in a browser | you review |
| 9 Handoff | files, how to present, presenter view, rehearsal pack | done |

The conversation stays in your language. The **document and slide direction follow the presentation language**: a Persian speaker asking for an English conference talk gets left-to-right slides, while the conversation stays in Persian.

## Outputs

| Format | Built by | Notes |
|--------|----------|-------|
| Word `.docx` | `scripts/build_docx.py` | RTL paragraphs and tables, embedded fonts, alt text, faculty `.docx` templates |
| PDF document | `scripts/build_doc_html.py --pdf` + `accessible.py` | printed by Chrome: contents with page numbers, running header, bookmarks, language, RTL reading order, tagged |
| HTML deck | `scripts/build_html.py` | offline, no CDN; fullscreen (F), notes (N), presenter view (P) with a timer (T) and a backup-slide jump list; `--single-file` for one self-contained .html |
| impress.js | `build_html.py --engine impress` | 3D canvas with mirrored arrows for RTL |
| PowerPoint `.pptx` | `scripts/build_pptx.py` | native tables, speaker notes, click reveals, text fitted with the real fonts, long references/tables continue on extra slides, builds into a faculty `.pptx` template |
| Google Slides / Keynote | via `.pptx` | font guidance for each platform |
| Slide PDF | `scripts/export_slides.py` | tagged PDF with an outline of slide titles, for every platform (PowerPoint decks too) |
| Illustrations | written by the agent, `scripts/illustration.py` | themed SVG, inlined in HTML, rendered for PowerPoint and Word |
| Photos | `scripts/find_images.py` | openly licensed only, user picks, credit on the slide |
| Handouts | `scripts/handout.py` | notes, 3-up, 6-up |
| Rehearsal pack | `scripts/rehearsal.py` | timed script, Q&A, backup slides, checklist (Word) |
| One command per stage | `scripts/run_stage.py` | document or slides: checks → build → PDF → accessibility → contact sheet, stops at the first failure |

## Persian and RTL support

The skill was built for Persian (Farsi) academic presentations first, and every output is truly right to left, not just right-aligned:

- `dir="rtl"`, logical CSS, mirrored layouts, progress bars, swipes and arrow keys in the HTML deck
- `w:bidi`, `bidiVisual` tables and complex-script fonts in Word; `rtl="1"` paragraphs and mirrored positions in PowerPoint
- Persian digits (۰–۹) and Arabic-Indic digits (٠–٩), the Persian decimal separator (٫) and Solar Hijri dates
- `fa_normalize.py`: Arabic ي/ك → ی/ک, half-spaces (ZWNJ) in می‌شود and کتاب‌ها, Persian punctuation « » ، ؛ ؟, and one consistent ezafe style (ـهٔ or ـه‌ی)
- bidi isolation for English terms and citations inside Persian text
- Persian PDF bookmarks matched to their pages, `fa-IR` language tags and R2L reading direction

Details: [`references/rtl-and-scripts.md`](references/rtl-and-scripts.md).

## Project structure

```text
SKILL.md                 the workflow, gates and rules the agent follows
references/              intake, standards, document, styles (80), fonts (11 pairs), slide design, RTL, diagrams, platforms
scripts/                 28 Python tools: extract, build (docx/pptx/html), check, cite, state, handout, accessibility …
assets/html-deck/        the direction-aware slide engine, presenter view, impress.js
assets/doc/              the print stylesheet for the document (A4, RTL/LTR)
assets/fonts/            Inter + Vazirmatn (SIL OFL)
evals/                   run.py regression suite + agent-behavior scenarios (run_scenarios.py)
brand/                   logo, colours, icons, guidelines and sample images (not part of the installed skill)
agents/openai.yaml       Codex interface metadata
install.sh               links the skill into Claude, Codex, Gemini and ~/.agents; --zip, --deps
```

## Testing

```bash
python3 evals/run.py           # 60 checks: fixture books in Persian and English through every script
python3 evals/run.py --quick   # no network
python3 evals/run.py --office  # also the Office conversion check (macOS asks to allow automation)
```

[`evals/scenarios.md`](evals/scenarios.md) holds eleven agent-behavior scenarios (a silent student, no source, an English deck for a Persian speaker, resuming in a new chat, a faculty template, slides only, a bullet-heavy draft, deadline pressure, a group talk with formulas, Antigravity's question tool, a thesis defense), with pass criteria and a results log. Run them after you edit `SKILL.md`:

```bash
python3 evals/run_scenarios.py --agent claude            # each scenario through the agent, then a judge model grades every pass criterion
python3 evals/run_scenarios.py --agent claude --only 1,8 --judge-model <model>
```

GitHub Actions runs `evals/run.py --quick` on every push and pull request. The judged scenarios run by hand (Actions → scenarios → Run workflow) and need the repository secret `ANTHROPIC_API_KEY`.

## FAQ

**How is this different from AI slide generators like Gamma or Beautiful.ai?**
It doesn't invent content. Every fact comes from the pages you approved. It produces the written document a professor expects as well as the slides, and it stops for your approval at each stage. It runs inside your own agent, on your own machine, and writes standard `.docx`, `.pptx`, HTML and PDF files.

**Can it make a PowerPoint in my university's template?**
Yes. Give it the faculty `.pptx` (or `.docx`). `template.py` reads its layouts, safe area, colours and fonts, and the builder fills the template's own placeholders.

**Does it work for Arabic, Urdu or Hebrew?**
Yes. Direction, digits and fonts follow the presentation language. Persian has the deepest support, including the orthography normalizer.

**Do I need Microsoft Office?**
No. The deck is HTML, the PDFs are printed by Chrome, and the .docx and .pptx files are written directly. Office is only used if you ask for Word's or PowerPoint's own PDF, and the agent asks first, because macOS will ask you to allow it.

**Can I present without internet?**
Yes. The HTML deck bundles its fonts and engine, so it runs from a folder or a USB stick.

**Which agents are supported?**
Any agent that reads Agent Skills: Claude Code, OpenAI Codex CLI, Gemini CLI, GitHub Copilot CLI, and others that use `~/.agents/skills`. It is developed and tested in Claude Code on macOS. Reports from other agents are welcome.

**Does it work on Claude.ai?**
Partly. Claude.ai's sandbox has Python but usually no Chrome and no Office. There the skill builds the Word document, the PowerPoint deck (with its fit check) and the HTML deck, and runs the source and spec checks. It cannot render diagrams, measure the HTML deck or make PDFs. `scripts/doctor.py` lists what works on any machine, and the agent tells you before it builds the document.

## Identity

The mark is an open book standing on a progress bar: the source becomes the deck. It is symmetric, so it reads the same in Persian and English. The colours are navy `#19324D` and firoozeh (Persian turquoise) `#0F7A6E`; the type is Inter and Vazirmatn. Logo files, icons and usage rules are in [`brand/`](brand/GUIDELINES.md).

<p>
  <img src="brand/logo/ap-horizontal.svg" alt="academic presentation logo" height="56">
  &nbsp;&nbsp;&nbsp;
  <img src="brand/logo/ap-horizontal-fa.svg" alt="لوگوی ارائهٔ آکادمیک" height="56">
</p>

## فارسی

<div dir="rtl">

**ارائهٔ آکادمیک** یک «اسکیل» برای دستیارهای هوش مصنوعی (Claude، Codex، Gemini و …) است که از یک منبع، مثل فصل کتاب، مقاله یا PDF، ارائهٔ کلاسی، سمینار، دفاع پایان‌نامه یا ارائهٔ همایش می‌سازد:

- اول منبع و بازهٔ صفحه‌ها را تأیید می‌کنید (شمارهٔ چاپی یا شمارهٔ PDF).
- بعد مشخصات ارائه‌دهنده، استاد، دانشگاه (همراه لوگو)، مقطع و محل ارائه گرفته می‌شود.
- استانداردهای ارائه برای همان محل بررسی می‌شود.
- سند Word و PDF با طراحی حرفه‌ای ساخته می‌شود.
- پس از تأیید سند، اگر بخواهید، اسلاید ساخته می‌شود: HTML، impress.js، پاورپوینت، گوگل اسلایدز یا کی‌نوت.

همه‌چیز راست‌به‌چپ واقعی است و این موارد را دارد:
- اعداد فارسی
- نیم‌فاصلهٔ درست
- «ی» و «ک» فارسی
- قلم وزیرمتن
- فهرست و نشانک‌های PDF به فارسی

پیش از هر مرحله تأیید شما گرفته می‌شود و هیچ مطلبی بدون منبع اضافه نمی‌شود.

</div>

## Contributing

Issues and pull requests are welcome, especially:
- test reports from Codex, Gemini and Copilot
- LibreOffice on Linux or Windows
- new venue standards
- support for more RTL languages

Please run `python3 evals/run.py` before you open a pull request, and add a scenario to `evals/scenarios.md` when you change how the agent behaves.

## Credits and licenses

- Skill code and text: [MIT](LICENSE).
- Design rules in `references/slide-design.md` adapt **unslop** by Damir Sokolovsky ([@heydamir](https://x.com/heydamir), heydamir.design/unslop), CC BY 4.0, and Apple's published interface design principles.
- Fonts: SIL Open Font License 1.1 (license texts in `assets/fonts/*/OFL.txt`). Inter is by Rasmus Andersson and Vazirmatn by Saber Rastikerdar. The other pairs download from Google Fonts or their authors' repositories.
- impress.js 1.1.0, MIT, by Bartek Szopka and Henrik Ingo.

<sub>Keywords: AI presentation generator · academic presentation · PowerPoint generator · slide deck from PDF · thesis defense slides · seminar presentation · Persian presentation · Farsi PowerPoint · RTL slides · ساخت ارائه با هوش مصنوعی · پاورپوینت فارسی · Claude skill · Codex skill · Gemini CLI skill · Agent Skills</sub>
