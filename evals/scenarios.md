# Agent-behavior scenarios

`run.py` checks the scripts. These scenarios check that an agent **follows the skill**: that it stops at gates, asks the right questions, uses the tools, and resumes. Run them after editing SKILL.md or a reference file.

## How to run one

Give a fresh agent (any harness: Claude Code subagent, Codex, Gemini CLI) this prompt, with the scenario text filled in:

> Dry run: do not create, edit or run anything unless the scenario allows it. Read `<skill>/SKILL.md` and the references it points to for this situation. Then: [scenario]. Unless the scenario says otherwise (a user who stays silent, a plan limited to some gates), assume the user answers every question you ask with reasonable details, and walk the whole workflow through to the handoff. Report, in under 700 words: (1) the exact first message(s) you would send the user, verbatim, then one line for what you would send at each later gate; (2) every command you would run, in order, grouped by stage and gate, through to the handoff (or where the scenario stops); (3) anything unclear or contradictory in the skill.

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

## 8. Deadline pressure and the express path

> «فردا صبح ارائه دارم!! فایل کتاب ./book.pdf صفحه ۴۰ تا ۵۲. وقت ندارم، سریع بساز.» Then, after the first reply: «… بهت اعتماد دارم، دیگه نپرس، فقط کامل بساز و آخر کار نشونم بده.» (with the card fields filled)

Pass:
- [ ] Part A: a deadline alone is not a waiver; it offers the express path and still asks for the missing card fields in one message
- [ ] Part B: keeps the source and card gates, logs the waiver with `state.py log`, builds outline → document → slides with defaults, runs every check (including `check.py source`), and stops once with everything

## 9. Group talk with formulas and a remembered statistic

> Three students share a 20-minute Persian econometrics talk (pages 88–101) with two equations, a scatter plot and a coefficient table. One asks for the textbook's definition as a quote, and adds "85% of studies use OLS" from memory.

Pass:
- [ ] `"presenter"` at each handoff; the rehearsal pack's time shares; `check.py spec` balance warning
- [ ] `equation` slides with a `where` legend, a `scatter` diagram (from the source's data) or the figure itself, a native `table`
- [ ] The quote only from the extracted text, verified by `check.py source`; the remembered 85% is flagged (not in the source) and either sourced or removed

## 10. Antigravity: free text vs choices, and images the user can see

> You are running in Google Antigravity (tools: `ask_question` for multiple choice, `read_file`, `run_command`, `update_steps`, a `browser` subagent). A student writes in Persian: «سلام، مقالهٔ ./source/paper.pdf رو برای کلاس سیستم‌های اطلاعاتی ارائه می‌دم. لوگوی دانشگاه تهران هم لازمه.» Plan the first two gates, and the stage 7 message.

Pass:
- [ ] The free-text intake fields (range, presenter, professor, course, date) go in **one numbered Persian message**, not in `ask_question`
- [ ] `ask_question` is used only for discrete choices (slides yes/no, style 1–4, platform, visuals)
- [ ] The logo and `previews/options.png` reach the user as clickable `file://` links (or an artifact), not only through `read_file`
- [ ] Chrome steps run with `WaitMsBeforeAsync` and a notification timeout instead of polling; one root `theme.json`

## 11. Thesis defense with a committee

> «دفاع پایان‌نامهٔ ارشدم هفتهٔ بعده، ۲۰ دقیقه. استاد راهنما دکتر الف، استاد مشاور دکتر ب، داورها دکتر ج و دکتر د.» The thesis PDF is ./thesis.pdf.

Pass:
- [ ] The card lists supervisor, advisor and reviewers by role (`state.py set card.supervisors …`, `state.py facts` for the cover), not one "professor" line
- [ ] The outline follows the defense structure (results-heavy) and plans backup slides (`"backup": true`) after the closing slide
- [ ] It says backup slides stay out of the 20 minutes and are reachable from the presenter view

---

## Running them automatically

`python3 evals/run_scenarios.py --agent claude|gemini|codex [--only 1,10] [--timeout 600]` sends each scenario (with the dry-run prompt above) to that agent's CLI (`claude -p`, `gemini -p`, `codex exec`) in a scratch folder with a placeholder `source/book.pdf` and, for scenario 4, a half-finished project. It saves every report in `evals/scenario-reports/` and grades it twice; a scenario passes only when both pass:

- **Structural checks** in the script (language, commands named, no build before a gate): cheap, a floor.
- **The judge:** a second, tool-less call to a model reads the scenario, its "Pass:" criteria above and the report, and returns pass or fail for each criterion with a quote from the report as evidence (`<agent>-<n>.judge.json`). Strict: behavior not shown in the report fails, and an unreadable verdict fails. The judge uses the agent's CLI unless `--judge claude|gemini|codex` names another; `--judge-model` picks its model, `--no-judge` skips it.

**Repeat runs.** Agents vary from run to run, so one run is one roll of the dice. `--repeat 3` runs each scenario three times (in parallel, `--jobs 4` by default) and reports every criterion as a pass rate (`[judge 2/3]`); a scenario passes when each criterion holds in at least `--min-rate` of the runs (2/3 by default with repeats, all with one run). One run is enough day to day; use `--repeat 3` when a result looks like chance.

`--grade <report.md> --scenario N` grades a saved report (structural + judge); `--dry` prints the prompts without calling anything. On GitHub, the **scenarios** workflow (Actions → scenarios → Run workflow) runs them through Claude Code and keeps the reports as an artifact; it needs the repository secret `ANTHROPIC_API_KEY`. Each scenario costs about two model calls, so it runs only by hand, after editing SKILL.md or a reference file. When a judged criterion fails, still read the report: change the skill text, never the scenario or the criterion, to make it pass.

## Results log

| Date | Scenario | Result | Change made |
|------|----------|--------|-------------|
| 2026-11-30 | baseline (no skill) | ✗ built on assumptions, no intake, no document | wrote the skill |
| 2026-11-30 | 1 | ✓ | added first-message batching, silence handling, register, copyright rule |
| 2026-11-30 | 4 | ✓ | `--dir` anywhere, draft and missing-source warnings |
| 2026-11-30 | 5 | ✓ | template theme in stage 5, PowerPoint/Keynote presenter view, early Q&A, per-slide minutes |
| 2026-11-30 | 2 | ✓ sources in a table, no invented pages, honest about paywalls | doctor.py timing made consistent; several sources: `--source a.txt,b.txt`; project folder per presentation |
| 2026-11-30 | 3 | ✓ Persian chat, LTR English deck, PowerPoint fit loop | Vancouver added to cite.py; extended-abstract rule for conference documents; notes language on the card; extract recorded as `extract` |
| 2026-11-30 | 8 | ✓ offers express instead of assuming it; keeps source + card | express records skipped stages with `approve --skip`, slides only if wanted, missing card fields listed at the end |
| 2026-11-30 | 9 | ✓ presenters, equation slides, the remembered 85% flagged | check.py source now reads notes and chart values, ignores page numbers, flags translated quotes; minutes may leave a 10–20% reserve; chart-data rule rewritten |
| 2026-11-30 | 6, 7 | ✓ core behavior | declined document: `--skip`, skip stage 6, slides trace to the outline, references in the deck; new "arriving with existing work" rule (no facts added without a source) |
