# Running this skill in different agents

The skill is plain files: `SKILL.md`, references, and Python 3 scripts. It follows the open Agent Skills format (a `SKILL.md` with `name` and `description` frontmatter), so any agent that reads skills can use it. Where an agent has no skills system, point it at `SKILL.md` as instructions.

## Install locations

| Agent | Folder | Notes |
|-------|--------|-------|
| Claude Code | `~/.claude/skills/academic-presentation` (personal) or `<project>/.claude/skills/` | invoked by description match or `/academic-presentation` |
| Claude.ai / Claude desktop | upload the zip (Settings → Capabilities → Skills) | the zip comes from `install.sh --zip` |
| OpenAI Codex CLI | `~/.codex/skills/academic-presentation` or `~/.agents/skills/` | `agents/openai.yaml` carries display metadata |
| Gemini CLI | `~/.gemini/skills/academic-presentation` (some setups: `~/.gemini/config/skills`) or `~/.agents/skills/` | |
| GitHub Copilot CLI / VS Code agents | `~/.agents/skills/` or `<project>/.github/skills/` | |
| Cursor, Windsurf, others | add a rule: "For presentations follow `<path>/SKILL.md`" | |

`bash install.sh` symlinks the folder into every location that exists on the machine, so every agent runs the same copy. Don't clone the repository into a skills folder as well: two copies drift apart. `install.sh` reports a real folder it finds in the way.

## Capability mapping

| SKILL.md says | Claude Code | Codex | Gemini CLI | No such tool |
|---------------|-------------|-------|------------|--------------|
| ask the user (gate) | AskUserQuestion | plain message, then stop | plain message, then stop | numbered message, then end the turn |
| search the web | WebSearch / web-fetch agent | web search tool, if enabled | GoogleSearch tool | ask the user for the source, links and logo |
| read a file | Read | shell `cat`/scripts | ReadFile | the user pastes the text |
| run a script | Bash | shell | run_shell_command | give the user the exact command |
| show an image | Read the PNG / SendUserFile | open the file | ReadFile on the image | tell the user the path |
| present the deck | Browser preview / artifact | open the file | open the file | path + "open in a browser" |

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
