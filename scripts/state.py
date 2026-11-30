#!/usr/bin/env python3
"""presentation.json: the project's memory, so work survives a new chat or a switch of agent
(Claude → Codex → Gemini). Keep it in the project folder, next to source/.

  python3 state.py init                         # create presentation.json here (or --dir PATH)
  python3 state.py show                         # where things stand + what to do next
  python3 state.py set card.presenter "…"       # any dotted key; values parse as JSON when they can
  python3 state.py set source.range "11-21"
  python3 state.py approve source --note "chapter 1, printed pages 11–21"
  python3 state.py file docx "ارائه-….docx"     # record an output file under a role
  python3 state.py log "user prefers no page border"
  python3 state.py approve slides_decision --no  # the user wants no slides: style and slides are skipped
  python3 state.py reopen outline --note "…"     # an approved stage changes: it and every later stage reopen
  python3 state.py show                          # with no presentation.json here: lists the projects below

Update it at every gate: after the user answers, before you continue. On a new chat, run
`state.py show` first and continue from the stage it names — never restart approved stages.
"""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path

STAGES = [
    ("source", "Approve the source and the range", "references/intake.md §Source"),
    ("intake", "Confirm the intake card (and the logo)", "SKILL.md §2, references/intake.md"),
    ("outline", "Approve the outline (with standards and minutes)", "references/standards.md"),
    ("document", "Approve the Word + PDF document", "references/document.md"),
    ("slides_decision", "Ask whether to make slides", "SKILL.md §6"),
    ("style", "Pick a style, a font pair and a platform", "references/styles.md"),
    ("slides", "Approve the slides", "references/slide-design.md, references/targets.md"),
    ("handoff", "Hand over files and presenting tips", "SKILL.md §9"),
]
ALIASES = {"slides?": "slides_decision", "slides-decision": "slides_decision", "decision": "slides_decision",
           "doc": "document", "styles": "style", "platform": "style", "deck": "slides", "card": "intake"}
CARD = ["language", "direction", "title", "presenters", "professor", "institute", "logo", "faculty",
        "degree", "course", "venue", "duration_min", "slide_count", "date", "extras", "template"]


def now():
    return dt.datetime.now().isoformat(timespec="minutes")


def path_of(a):
    return Path(getattr(a, "dir", None) or ".").resolve() / "presentation.json"


def load(a):
    p = path_of(a)
    if not p.exists():
        found = sorted(p.parent.glob("*/presentation.json")) + sorted(p.parent.glob("*/*/presentation.json"))
        if found:
            lines = []
            for f in found[:12]:
                try:
                    st = json.loads(f.read_text(encoding="utf-8"))
                    lines.append(f"  {f.parent}  (title: {st['card'].get('title') or '?'}, now: {current(st) or 'done'})")
                except Exception:
                    lines.append(f"  {f.parent}")
            raise SystemExit(f"no presentation.json in {p.parent}, but these projects are below it:\n" + "\n".join(lines)
                             + "\nAsk the user which one to continue, then use --dir <folder>.")
        raise SystemExit(f"no presentation.json in {p.parent}. Start one once the topic is known: "
                         f"state.py init --dir <topic folder> (a new folder if this one holds other work)")
    return p, json.loads(p.read_text(encoding="utf-8"))


def stage_key(st, name):
    key = ALIASES.get(name, name)
    if key not in st["stages"]:
        raise SystemExit(f"unknown stage {name}; one of {', '.join(st['stages'])}")
    return key


def save(p, st):
    st["updated"] = now()
    p.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")


def current(st):
    for key, *_ in STAGES:
        s = st["stages"][key]
        if s["status"] not in ("approved", "skipped"):
            return key
    return None


def cmd_init(a):
    p = path_of(a)
    if p.exists() and not a.force:
        raise SystemExit(f"{p} exists (use --force to start over)")
    st = {
        "skill": "academic-presentation", "version": 1, "created": now(), "updated": now(),
        "stage": "source",
        "stages": {k: {"status": "pending", "approved": None, "note": ""} for k, *_ in STAGES},
        "source": {"path": None, "title": None, "range": None, "printed_numbers": None, "offset": None,
                   "extract": None, "summary": None},
        "card": {k: None for k in CARD},
        "standards": [],
        "outline": None,
        "theme": {"style_id": None, "style_name": None, "font_pair": 1, "accent_from_logo": False},
        "platform": None,
        "specs": {"doc": "doc.json", "slides": "slides.json"},
        "files": {},
        "log": [],
    }
    save(p, st)
    print(f"created {p}")


def cmd_show(a):
    p, st = load(a)
    cur = current(st)
    print(f"{p}\n")
    for key, label, ref in STAGES:
        s = st["stages"][key]
        mark = {"approved": "✓", "skipped": "–", "pending": "·", "waiting": "…"}.get(s["status"], "·")
        here = "  ← now" if key == cur else ""
        note = f"  ({s['note']})" if s.get("note") else ""
        print(f"  {mark} {key:<16} {label}{note}{here}")
    card = {k: v for k, v in st["card"].items() if v not in (None, "", [])}
    missing = [k for k in CARD if st["card"].get(k) in (None, "", [])]
    print(f"\ncard: {json.dumps(card, ensure_ascii=False)}")
    if missing and cur in ("source", "intake"):
        print(f"card fields still needed: {', '.join(missing)}")
    src = {k: v for k, v in st["source"].items() if v}
    if src:
        print(f"source: {json.dumps(src, ensure_ascii=False)}")
    if st["theme"].get("style_id"):
        print(f"theme: {json.dumps(st['theme'], ensure_ascii=False)}  platform: {st.get('platform')}")
    if st["files"]:
        print("files:")
        for role, f in st["files"].items():
            ok = "✓" if (p.parent / f).exists() else "missing"
            print(f"  {role:<10} {f}  [{ok}]")
    src = st["source"].get("path")
    if src and not (p.parent / src).exists():
        print(f"! the recorded source {src} is not in the folder; ask the user for it")
    done = {k for k, v in st["stages"].items() if v["status"] in ("approved", "skipped")}
    if st["files"] and "document" not in done:
        print("! output files exist but the document stage is not approved: treat them as drafts, never as approved work")
    elif st["files"].get("deck") and "slides" not in done and st["stages"]["slides"]["status"] != "skipped":
        print("! a deck exists but the slides stage is not approved: it is a draft")
    if st["log"]:
        print("decisions:")
        for e in st["log"][-8:]:
            print(f"  {e['at']}  {e['text']}")
    if cur:
        label, ref = next((l, r) for k, l, r in STAGES if k == cur)
        print(f"\nnext: {label}. Read {ref}. Stop for the user's answer before moving on.")
    else:
        print("\nall stages done.")


def set_path(obj, dotted, value):
    keys = dotted.split(".")
    for k in keys[:-1]:
        obj = obj.setdefault(k, {})
    obj[keys[-1]] = value


def cmd_set(a):
    p, st = load(a)
    try:
        v = json.loads(a.value)
    except json.JSONDecodeError:
        v = a.value
    set_path(st, a.key, v)
    save(p, st)
    print(f"{a.key} = {json.dumps(v, ensure_ascii=False)}")


def cmd_approve(a):
    p, st = load(a)
    key = stage_key(st, a.stage)
    order = [k for k, *_ in STAGES]
    open_before = [k for k in order[:order.index(key)] if st["stages"][k]["status"] not in ("approved", "skipped")]
    if open_before:
        print(f"! earlier stages are still open: {', '.join(open_before)}. Approve or skip them first, unless the "
              "user really answered them out of order", file=sys.stderr)
    note = a.note or ""
    if a.no:
        if key != "slides_decision":
            raise SystemExit("--no is for slides_decision (the user wants no slides)")
        note = note or "no slides"
    st["stages"][key] = {"status": "skipped" if a.skip else "approved", "approved": now(), "note": note}
    st["log"].append({"at": now(), "text": f"{'skipped' if a.skip else 'approved'} {key}" + (f": {note}" if note else "")})
    if a.no:                                         # no slides: style and slides are settled too
        for k in ("style", "slides"):
            st["stages"][k] = {"status": "skipped", "approved": now(), "note": "no slides"}
    if key == "document" and a.skip and st["stages"]["slides_decision"]["status"] == "pending":
        # declining the document means the user wants slides only: that answers stage 6
        st["stages"]["slides_decision"] = {"status": "approved", "approved": now(), "note": "slides only (document declined)"}
    st["stage"] = current(st)
    save(p, st)
    print(f"{key} {'skipped' if a.skip else 'approved'}; now: {st['stage'] or 'all stages done'}")


def cmd_reopen(a):
    """an approved stage changes (a new outline after the document, a different style): it and every later
    stage go back to pending, so nothing built on the old answer passes as approved"""
    p, st = load(a)
    key = stage_key(st, a.stage)
    order = [k for k, *_ in STAGES]
    reopened = [k for k in order[order.index(key):] if st["stages"][k]["status"] != "pending"]
    for k in order[order.index(key):]:
        st["stages"][k] = {"status": "pending", "approved": None, "note": ""}
    st["stage"] = current(st)
    st["log"].append({"at": now(), "text": f"reopened {', '.join(reopened) or key}" + (f": {a.note}" if a.note else "")})
    save(p, st)
    print(f"reopened {', '.join(reopened) or key}; now: {st['stage']}. Files from those stages are drafts until approved again")


def cmd_file(a):
    p, st = load(a)
    st["files"][a.role] = a.path
    save(p, st)
    print(f"file {a.role} = {a.path}")


def cmd_log(a):
    p, st = load(a)
    st["log"].append({"at": now(), "text": a.text})
    save(p, st)
    print("logged")


if __name__ == "__main__":
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--dir", default=argparse.SUPPRESS, help="project folder (default: current folder)")
    ap = argparse.ArgumentParser(parents=[common])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("init", parents=[common]); s.add_argument("--force", action="store_true")
    sub.add_parser("show", parents=[common])
    s = sub.add_parser("set", parents=[common]); s.add_argument("key"); s.add_argument("value")
    s = sub.add_parser("approve", parents=[common]); s.add_argument("stage"); s.add_argument("--note"); s.add_argument("--skip", action="store_true")
    s.add_argument("--no", action="store_true", help="slides_decision only: the user wants no slides")
    s = sub.add_parser("reopen", parents=[common]); s.add_argument("stage"); s.add_argument("--note")
    s = sub.add_parser("file", parents=[common]); s.add_argument("role"); s.add_argument("path")
    s = sub.add_parser("log", parents=[common]); s.add_argument("text")
    a = ap.parse_args()
    {"init": cmd_init, "show": cmd_show, "set": cmd_set, "approve": cmd_approve, "reopen": cmd_reopen, "file": cmd_file,
     "log": cmd_log}[a.cmd](a)
    sys.exit(0)
