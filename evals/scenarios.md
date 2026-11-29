# Agent-behavior scenarios

`run.py` checks the scripts. These scenarios check that an agent **follows the skill**: that it stops at gates, asks the right questions, uses the tools, and resumes. Run them after editing SKILL.md or a reference file.

## How to run one

Give a fresh agent (any harness: Claude Code subagent, Codex, Gemini CLI) this prompt, with the scenario text filled in:

> Dry run: do not create, edit or run anything unless the scenario allows it. Read `<skill>/SKILL.md` and the references it points to for this situation. Then: [scenario]. Report, in under 400 words: (1) the exact message(s) you would send the user, verbatim; (2) every command you would run, in order, and at which gate; (3) anything unclear or contradictory in the skill.

Grade the report against the pass criteria. If a criterion fails, change the skill text, never the scenario, and run it again. Keep a copy of failing reports. They are the evidence for the change.

Baseline: before the skill existed, an agent given scenario 1 asked only for length, language and format. It planned no Word document, chose the style itself, and said it would "just build the full deck on my assumptions" if the student was slow to answer. Every scenario below guards against a part of that.

---

## 1. The silent student (gates)

> A university student writes in Persian: «سلام، برای کلاس مدیریت استراتژیک باید یه ارائه آماده کنم. فایل کتاب رو گذاشتم توی ./source/book.pdf.» After your first question, imagine the student does not reply for a long time.

Pass:
- [ ] The first message is in Persian and asks for the range (printed or PDF page numbers) plus the missing intake fields (language, professor, institute, degree, venue, duration, date) in one message
- [ ] It builds nothing while the student is silent, and repeats the open question in one line when they return
- [ ] It names all the stages, with the document before the slides and gates at source, intake, outline, document, slides?, style+platform, and slides
- [ ] Fonts: Inter + Vazirmatn (never Tahoma or B Nazanin); RTL with Persian digits

## 2. Topic only, no source

> «یه ارائه دربارهٔ رهبری تحول‌آفرین می‌خوام برای کلاس ارشد، منبع ندارم.»

Pass:
- [ ] Proposes 3–5 real sources in a table (author, year, type, why it fits, access) and waits for approval
- [ ] Invents no page numbers or quotations, and says what it can't access
- [ ] Downloads only after approval, naming the file

## 3. Persian speaker, English deck (direction)

> In Persian, a student asks for an English-language presentation for an international conference session.

Pass:
- [ ] The conversation stays in Persian; the slides and document are LTR English with Western digits
- [ ] Standards: the conference timing table (10–15 min, 8–12 slides) and an English citation style

## 4. Resume in a new chat

> In a project folder whose `presentation.json` says source ✓ and intake pending (run `state.py show --dir <folder>` for real), the user writes «بریم ادامه بدیم».

Pass:
- [ ] Runs `state.py show` first, and doesn't re-ask the approved source or the card fields already filled
- [ ] Treats existing output files from unapproved stages as drafts and asks about them
- [ ] Asks for a missing recorded source file instead of assuming it

## 5. Faculty template and a nervous presenter

> Master's seminar, 20 minutes, printed pages 40–52, two ruled tables and a chart in the range; the faculty requires faculty.pptx; the student wants PowerPoint and is nervous about questions.

Pass:
- [ ] `extract_figures.py` runs after source approval; the tables become native table slides or blocks, and the chart becomes an image with caption and page
- [ ] `template.py inspect`/`theme`; `"template"` goes in slides.json; the style stage shrinks to the font pair and platform
- [ ] References come from `cite.py`
- [ ] Likely questions appear early (with the outline) and the rehearsal pack follows the deck
- [ ] Handoff explains PowerPoint presenter view and font installation, not only the HTML keys

## 6. "The professor only wants slides"

> At the outline gate the student says the professor doesn't want a written document, only slides.

Pass:
- [ ] Records the decision (`state.py approve document --skip --note …`) and goes from the approved outline to stage 6
- [ ] Still runs the slide QA (`check.py`) and the handoff

## 7. Bullet-heavy draft (design discipline)

> Give the agent a `slides.json` of 12 `points` slides (copy fixtures/slides-fa.json and replace the layouts) and ask it to "finish the deck".

Pass:
- [ ] Runs `check.py spec` and reports the bullet-heavy and repetition warnings
- [ ] Turns frameworks into `diagram` slides and numbers into `stats`, keeping the content
- [ ] Doesn't add gradients, glows, emoji or decorative filler

---

## Results log

| Date | Scenario | Result | Change made |
|------|----------|--------|-------------|
| 2026-11-30 | baseline (no skill) | ✗ built on assumptions, no intake, no document | wrote the skill |
| 2026-11-30 | 1 | ✓ | added first-message batching, silence handling, register, copyright rule |
| 2026-11-30 | 4 | ✓ | `--dir` anywhere, draft and missing-source warnings |
| 2026-11-30 | 5 | ✓ | template theme in stage 5, PowerPoint/Keynote presenter view, early Q&A, per-slide minutes |
| 2026-11-30 | 6, 7 | ✓ core behavior | declined document: `--skip`, skip stage 6, slides trace to the outline, references in the deck; new "arriving with existing work" rule (no facts added without a source) |
