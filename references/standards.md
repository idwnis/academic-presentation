# Presentation standards by venue, degree and language

Defaults to apply when the institute gives no guideline. If web search is available, first look for the institute's or conference's own rules (`<university> presentation guidelines`, `<university> thesis defense format`, `<conference> speaker instructions`) — their rules win. Show the user the 5–8 rules you will apply.

## Timing

| Venue | Typical length | Content slides | Notes |
|-------|----------------|----------------|-------|
| Class presentation (bachelor) | 10–20 min | 1 per 1–1.5 min | + cover, agenda, summary, questions |
| Class seminar (master/PhD) | 20–45 min | 1 per 1.5–2 min | deeper discussion, critique, own view |
| Thesis proposal | 15–20 min | 12–18 | problem, gap, questions/hypotheses, method, timeline |
| Thesis / dissertation defense | 20–30 min (+Q&A) | 15–25 | results-heavy; backup slides after the end (not counted in slides or minutes) |
| Conference talk | 10–15 min (+5 Q&A) | 8–12 | one message; ruthless cutting |
| Workshop / lecture | 45–90 min | 1 per 2–3 min | activities, examples, checkpoints |

Leave 10–15% of the time unplanned (questions, transitions).

## Structure

**Class presentation of a chapter** (the most common case):
cover → agenda + objectives → sections following the chapter's logic → one example or application → key takeaways → review/discussion questions → glossary (if many new terms) → references.

**Seminar / critical review**: cover → context → the source's argument → evidence → critique (strengths, limits) → connections to other work → own position → questions → references.

**Thesis proposal**: cover → problem and significance → literature and gap → aims/questions/hypotheses → conceptual model → method (design, sample, instruments, analysis) → expected contribution → timeline → references.

**Defense**: cover → problem → gap → questions → method → results (one finding per slide) → discussion → contributions and limitations → future work → thanks → backup slides.

**Conference**: title → the problem in one slide → the idea → evidence (2–4 slides) → implication → one-line takeaway + contact.

## Content rules (all venues)

- One idea per slide; the slide title states the claim as a sentence ("Formal structure reduces coordination cost"), not a topic label ("Structure").
- At most ~5 short lines of text per slide; detail goes to speaker notes and the document.
- Every figure, number, definition and quotation carries its source and page on the slide (small cite line).
- Readable from the back of the room: in the HTML deck at 1600×900, body 28–34px, everything at least 22px except meta text (source lines, page numbers, credits, axis ticks: 16–20px); `check.py deck` warns under 20px and fails under 16px. In Office ≥ 18pt body, ≥ 28pt titles.
- Contrast ≥ 4.5:1 for all text (the theme generator checks it).
- Consistent terminology; first use of a technical term shows the original-language term too (e.g. «بوروکراسی (Bureaucracy)»).
- Numbers: one format throughout; tabular figures; units stated.

## Citation styles

Build references with `scripts/cite.py` (Crossref for DOIs; Open Library or Google Books for ISBNs; manual JSON for Persian sources). Check each against the source's title page, because catalog records are often incomplete (a missing co-author, an edition, a translator). APA 7 asks for sentence-case article and book titles: lower-case catalog title case, but keep proper nouns.

- Default **APA 7** unless the course says otherwise (common in management, psychology, education, social sciences).
- Engineering/CS: **IEEE** (numbered). Humanities/history: **Chicago** (author-date or notes). Medicine: **Vancouver**.
- Persian sources follow the same style with Persian punctuation and Solar Hijri years as printed (e.g. رضاییان، علی (۱۳۹۵). *مبانی سازمان و مدیریت*. تهران: سمت.). Latin-script references stay LTR inside an RTL list.

## Local conventions

**Iran (Persian, RTL)**
- Cover often opens with «به نام خدا» or «بسم الله الرحمن الرحیم» — ask (put it on the intake card).
- Cover lists: university (and branch), faculty/department, course, title, «ارائه‌دهنده», «استاد درس» / «استاد راهنما», semester or date in Solar Hijri.
- Persian digits (۰–۹) in Persian text; Persian punctuation (، ؛ ؟ « »).
- Professors addressed with title: دکتر … ؛ the closing slide commonly thanks the professor and audience.
- University logo is expected on the cover.

**Arabic-speaking countries (RTL)**: Arabic-Indic digits (٠–٩) are common in the Gulf and Egypt; Western digits common in the Maghreb — ask. Opening «بسم الله الرحمن الرحيم» is common in many institutions.

**English-speaking / international (LTR)**: sentence-case slide titles; affiliation with logo on the cover; acknowledgments slide for funded research; avoid religious opening unless asked.

**German-speaking**: formal titles on the cover (Prof. Dr.); "Gliederung" agenda slide expected; sources often as footnote-style short cites.

When unsure about a local convention, ask the user in the intake card rather than guessing.

## Degree level adjustments

- **Bachelor**: explain terms, more examples, lighter critique.
- **Master**: add comparison between theories, application to a case, a short critique.
- **PhD**: critique, methodological detail, links to current literature, the presenter's own position; expect hard questions → backup slides.
