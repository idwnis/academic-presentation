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
CARD = ["language", "direction", "title", "presenters", "professor", "institute", "logo", "faculty",
        "degree", "course", "venue", "duration_min", "slide_count", "date", "extras", "template"]


def now():
    return dt.datetime.now().isoformat(timespec="minutes")


def path_of(a):
    return Path(getattr(a, "dir", None) or ".").resolve() / "presentation.json"


def load(a):
    p = path_of(a)
    if not p.exists():
        raise SystemExit(f"no presentation.json in {p.parent}; run: state.py init")
    return p, json.loads(p.read_text(encoding="utf-8"))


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
    if a.stage not in st["stages"]:
        raise SystemExit(f"unknown stage {a.stage}; one of {', '.join(st['stages'])}")
    st["stages"][a.stage] = {"status": "skipped" if a.skip else "approved", "approved": now(), "note": a.note or ""}
    st["stage"] = current(st)
    st["log"].append({"at": now(), "text": f"{'skipped' if a.skip else 'approved'} {a.stage}" + (f": {a.note}" if a.note else "")})
    save(p, st)
    print(f"{a.stage} {'skipped' if a.skip else 'approved'}; now: {st['stage']}")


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
    s = sub.add_parser("file", parents=[common]); s.add_argument("role"); s.add_argument("path")
    s = sub.add_parser("log", parents=[common]); s.add_argument("text")
    a = ap.parse_args()
    {"init": cmd_init, "show": cmd_show, "set": cmd_set, "approve": cmd_approve, "file": cmd_file, "log": cmd_log}[a.cmd](a)
    sys.exit(0)
