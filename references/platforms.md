# Running this skill in different agents

The skill is plain files: `SKILL.md`, references, and Python 3 scripts. It follows the open Agent Skills format (a `SKILL.md` with `name` and `description` frontmatter), so any agent that reads skills can use it. Where an agent has no skills system, point it at `SKILL.md` as instructions.

## Install locations

| Agent | Folder | Notes |
|-------|--------|-------|
| Claude Code | `~/.claude/skills/academic-presentation` (personal) or `<project>/.claude/skills/` | invoked by description match or `/academic-presentation` |
| Claude.ai / Claude desktop | upload the zip (Settings → Capabilities → Skills) | the zip comes from `install.sh --zip` |
| OpenAI Codex CLI | `~/.codex/skills/academic-presentation` or `~/.agents/skills/` | `agents/openai.yaml` carries display metadata |
| Gemini CLI | `~/.gemini/skills/academic-presentation` (some setups: `~/.gemini/config/skills`) or `~/.agents/skills/` | |
| Google Antigravity | `~/.gemini/config/skills/academic-presentation` or `~/.agents/skills/` | read §Antigravity below |
| GitHub Copilot CLI / VS Code agents | `~/.agents/skills/` or `<project>/.github/skills/` | |
| Cursor, Windsurf, others | add a rule: "For presentations follow `<path>/SKILL.md`" | |

`bash install.sh` symlinks the folder into every location that exists on the machine, so every agent runs the same copy. Don't clone the repository into a skills folder as well: two copies drift apart. `install.sh` reports a real folder it finds in the way.

## Capability mapping

| SKILL.md says | Claude Code | Codex | Gemini CLI | Antigravity | No such tool |
|---------------|-------------|-------|------------|-------------|--------------|
| ask the user (gate) | AskUserQuestion | plain message, then stop | plain message, then stop | free text: one numbered message, then stop; a discrete choice: `ask_question` | numbered message, then end the turn |
| search the web | WebSearch / web-fetch agent | web search tool, if enabled | GoogleSearch tool | its search tool | ask the user for the source, links and logo |
| read a file | Read | shell `cat`/scripts | ReadFile | `read_file` | the user pastes the text |
| run a script | Bash | shell | run_shell_command | `run_command` (see the timeout note) | give the user the exact command |
| show an image | Read the PNG / SendUserFile | open the file | ReadFile on the image | `read_file` to see it yourself **and** a clickable `file://` link for the user | tell the user the path |
| present the deck | Browser preview / artifact | open the file | open the file | local server + `browser` subagent, and a `file://` link | path + "open in a browser" |
| show progress | the task list | — | — | `update_steps` | — |

**Showing is not seeing.** In several agents, reading an image shows it to the model only. Whenever SKILL.md says *show* the user something (the logo, the style options, a contact sheet, the rendered pages), the user must get it too: a link, an attachment or an artifact, besides your own look at it.

## Antigravity

1. **Questions.** `ask_question` is multiple choice only, a poor fit for names, titles, dates and page ranges. Send the stage 1 and 2 free-text fields (presenter, professor, course, date, range) as **one numbered message** and stop. Use `ask_question` for the discrete gates: stage 6 *Slides? yes/no*, stage 7 *style 1–4*, *platform*, *visuals*, and choices such as venue or degree.
2. **Images.** `read_file` on a PNG shows it to you, not to the user. For `ut-logo.png`, `previews/options.png`, `candidates.png`, `art/sheet.png`, `pages/sheet.png` and `slide-pages/sheet.png`: look at it with `read_file`, then give the user a clickable markdown link (`[options](file:///abs/path/options.png)`), or copy it into the conversation's artifact folder (`<appDataDir>/brain/<conversation-id>/`) when you embed it in an artifact.
3. **Long commands.** `run_command` sends a command to the background after `WaitMsBeforeAsync` (at most 10 000 ms). Chrome steps (`build_doc_html.py`, `export_slides.py`, `check.py deck`, `build_pptx.py` with diagrams, `handout.py`, `run_stage.py`) take 10–70 s. Run them with `WaitMsBeforeAsync: 10000` and `NotificationTimeoutSeconds: 60` (180, with `python3 -u`, for `evals/run.py`), and wait for the completion notice instead of polling.
4. **Deck preview.** Serve the deck as a daemon: `run_command("python3 -m http.server 8765 --directory slides", IsDaemon=true)`, then hand the interactive checks (← →, **N** notes, **P** presenter view, RTL order) to the `browser` subagent at `http://localhost:8765/`. Port 8765 is only a default: if it answers `Address already in use` (an earlier preview daemon is still running), reuse that server when it serves this deck, or pick any free port (8766, 8767…) and give the subagent that URL. Give the user a `file://` link to `slides/index.html` as well.
5. **Progress.** Map the nine stages onto `update_steps`, alongside the `state.py` gates (the gates still stop the turn).
6. **One theme.** Keep one `theme.json` at the project root for both the document and the slides. When the style chosen at stage 7 differs from the document's, ask whether to rebuild the document in it (styles.md), instead of writing a second `slides/theme.json`.


## Requirements

- Python 3.9+ with the packages in `requirements.txt` (`pymupdf`, `python-docx`, `python-pptx`, `pillow`, `fonttools`, `brotli` for woff2, `matplotlib` for equations). Install with `pip install -r requirements.txt`, and ask before installing.
- For every PDF (document, slides, handouts, rehearsal pack) and for diagrams and the deck QA: Chrome, Chromium or Edge. No office suite is needed.
- Optional: Microsoft Word/PowerPoint or LibreOffice, only when the user asks for Office's own PDF (`to_pdf.py`).
- Optional: `tesseract` with `fas`/`ara` language data for scanned sources.

Check at the start of the project with `python3 <skill>/scripts/doctor.py`. It prints what is present and the one command for each missing piece.

## Sandboxes

Run `scripts/doctor.py`: its last section lists which outputs and checks work on this machine.

- **Claude.ai and other hosted sandboxes** usually have Python but no Chrome and no office suite. There the skill still builds the .docx, the .pptx (with its fit check), the HTML deck, and runs the source and spec checks. It cannot render diagrams, measure the HTML deck, or make PDFs. Say this before stage 5, deliver the files, and ask the user to open them and check by eye.
- No network: the bundled Inter + Vazirmatn still work. Other font pairs, web search and the logo need the user to supply the files.
- No office suite: nothing is lost. Every PDF comes from Chrome; Office is only for a user who wants Word's or PowerPoint's own PDF.
- Read-only home folder: set `XDG_CACHE_HOME` to a writable folder for the font cache.
