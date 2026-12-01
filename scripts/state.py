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
  python3 state.py add-source smith2020 --path source/smith.pdf --range 11-21 --extract source/smith.txt \
          --title "Smith (2020)" --key Smith      # several sources (seminar, literature review): one entry each;
                                                 # check.py source then reads every extract it lists
  python3 state.py facts [--lang fa]             # the card as cover "facts" rows (committee roles for a defense)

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
# a defense or proposal names the committee by role instead of one "professor"
COMMITTEE = ["supervisors", "advisors", "reviewers"]
COMMITTEE_VENUES = ("defense", "defence", "proposal", "viva", "دفاع", "پروپوزال", "پیشنهاده")
FACT_LABELS = {
    "fa": {"presenters": ("ارائه‌دهنده", "ارائه‌دهندگان"), "professor": ("استاد درس", "استادان"),
           "supervisors": ("استاد راهنما", "استادان راهنما"), "advisors": ("استاد مشاور", "استادان مشاور"),
           "reviewers": ("استاد داور", "استادان داور"), "course": ("درس", "درس"), "date": ("تاریخ", "تاریخ")},
    "ar": {"presenters": ("المقدّم", "المقدّمون"), "professor": ("أستاذ المقرر", "الأساتذة"),
           "supervisors": ("المشرف", "المشرفون"), "advisors": ("المشرف المشارك", "المشرفون المشاركون"),
           "reviewers": ("المناقش", "المناقشون"), "course": ("المقرر", "المقرر"), "date": ("التاريخ", "التاريخ")},
    "en": {"presenters": ("Presenter", "Presenters"), "professor": ("Instructor", "Instructors"),
           "supervisors": ("Supervisor", "Supervisors"), "advisors": ("Advisor", "Advisors"),
           "reviewers": ("Reviewer", "Reviewers"), "course": ("Course", "Course"), "date": ("Date", "Date")},
}


def is_committee(card):
    return any(v in str(card.get("venue") or "").lower() for v in COMMITTEE_VENUES)


def as_list(v):
    if v in (None, "", [], "none", "None"):
        return []
    if isinstance(v, list):
        return [str(x) for x in v if str(x).strip()]
    return [x.strip() for x in str(v).replace("،", ",").split(",") if x.strip()]


def card_facts(card, lang=None):
    """the card's people as cover facts rows [[label, value], …]: a defense lists supervisor(s), advisor(s) and
    reviewer(s) by role (several names joined with the language's comma); a class talk lists the professor"""
    lang = (lang or card.get("language") or "en").split("-")[0]
    lab = FACT_LABELS.get(lang, FACT_LABELS["en"])
    sep = "، " if lang in ("fa", "ar", "ur", "ps") else ", "
    keys = ["presenters"] + (COMMITTEE if is_committee(card) else ["professor"]) + ["course", "date"]
    rows = []
    for k in keys:
        names = as_list(card.get(k)) if k != "date" else ([str(card["date"])] if card.get("date") else [])
        if names:
            rows.append([lab[k][1 if len(names) > 1 else 0], sep.join(names)])
    return rows


RTL_LANGS = ("fa", "ar", "ur", "ps", "ckb", "he", "iw", "ug", "yi", "dv", "sd")
NONE_WORDS = ("none", "no", "-", "ندارد", "هیچ", "نیست", "لا يوجد")
DERIVED = ("direction", "slide_count")      # filled from language and duration: never asked


def is_none(v):
    return isinstance(v, str) and v.strip().lower() in NONE_WORDS


def derive(card):
    """fill the fields the card derives instead of asking: direction from the language, slides from the minutes"""
    lang = str(card.get("language") or "").lower().split("-")[0]
    if lang and not card.get("direction"):
        card["direction"] = "rtl" if lang in RTL_LANGS or lang in ("persian", "farsi", "arabic", "urdu", "hebrew",
                                                                  "فارسی", "عربی") else "ltr"
    m = card.get("duration_min")
    if not card.get("slide_count") and str(m or "").strip().isdigit():
        card["slide_count"] = f"about {max(4, round(int(m) / 1.5))}"
    if is_none(card.get("institute")) and not card.get("logo"):
        card["logo"] = "none"


def missing_fields(card):
    keys = [k for k in CARD if k not in DERIVED and not (k == "professor" and is_committee(card))]
    if is_committee(card):
        keys += COMMITTEE                  # "none" is an answer (no advisor); a blank is not

    return [k for k in keys if card.get(k) in (None, "", [])]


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
    missing = missing_fields(st["card"])
    print(f"\ncard: {json.dumps(card, ensure_ascii=False)}")
    if missing and cur in ("source", "intake"):
        print(f"card fields still needed: {', '.join(missing)}")
    src = {k: v for k, v in st["source"].items() if v}
    if src:
        print(f"source: {json.dumps(src, ensure_ascii=False)}")
    for sid, s in (st.get("sources") or {}).items():
        ok = "" if not s.get("extract") or (p.parent / s["extract"]).exists() else "  [extract missing]"
        print(f"source {sid}: {json.dumps({k: v for k, v in s.items() if v}, ensure_ascii=False)}{ok}")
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
    if a.key.startswith("card."):
        derive(st["card"])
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


def cmd_add_source(a):
    """one of several approved sources; the single-source "source" block stays as it is (older projects keep
    working), and the first source added also fills it when it is empty"""
    p, st = load(a)
    entry = {"path": a.path, "title": a.title, "range": a.range, "extract": a.extract,
             "printed_numbers": a.printed, "keys": as_list(a.key)}
    st.setdefault("sources", {})[a.id] = {k: v for k, v in entry.items() if v not in (None, [], False)}
    if not st["source"].get("extract") and not st["source"].get("path"):
        st["source"].update({k: v for k, v in entry.items() if k in st["source"] and v is not None})
    st["log"].append({"at": now(), "text": f"source {a.id} added" + (f": {a.title}" if a.title else "")})
    save(p, st)
    print(f"source {a.id} = {json.dumps(st['sources'][a.id], ensure_ascii=False)} ({len(st['sources'])} source(s))")


def cmd_facts(a):
    p, st = load(a)
    print(json.dumps(card_facts(st["card"], a.lang), ensure_ascii=False))


def cmd_card_json(a):
    """card.json for preview_styles.py, from the confirmed card: title, people, institute, logo"""
    p, st = load(a)
    c = st["card"]
    lang = (c.get("language") or "en").split("-")[0]
    lang = {"persian": "fa", "farsi": "fa", "فارسی": "fa", "arabic": "ar", "english": "en"}.get(lang.lower(), lang)
    keep = lambda v: v if v and not is_none(v) else ""
    out = {"lang": lang, "title": keep(c.get("title")), "kicker": keep(c.get("course")),
           "facts": card_facts(c, lang), "institute": keep(c.get("institute")), "faculty": keep(c.get("faculty")),
           "logo": keep(c.get("logo"))}
    extras = c.get("extras") or {}
    if isinstance(extras, dict) and extras.get("cover_line"):
        out["top_line"] = extras["cover_line"]
    dest = p.parent / a.out
    dest.write_text(json.dumps({k: v for k, v in out.items() if v}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {dest}")


def cmd_file(a):
    p, st = load(a)
    st["files"][a.role] = a.path
    src = st.setdefault("source", {})
    if a.role == "extract" and not src.get("extract"):
        src["extract"] = a.path             # keep `show` complete: the source block names its extract too
    elif a.role == "source" and not src.get("path"):
        src["path"] = a.path
    elif a.role == "logo":
        st["card"]["logo"] = a.path        # the approved logo is the card's logo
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
    s = sub.add_parser("add-source", parents=[common]); s.add_argument("id"); s.add_argument("--path")
    s.add_argument("--range"); s.add_argument("--extract"); s.add_argument("--title")
    s.add_argument("--key", help="author surname(s) or short title that this source's citations contain, comma-separated")
    s.add_argument("--printed", action="store_true", help="the range uses printed page numbers")
    s = sub.add_parser("facts", parents=[common]); s.add_argument("--lang")
    s = sub.add_parser("card-json", parents=[common]); s.add_argument("--out", default="card.json")
    a = ap.parse_args()
    {"init": cmd_init, "show": cmd_show, "set": cmd_set, "approve": cmd_approve, "reopen": cmd_reopen, "file": cmd_file,
     "log": cmd_log, "add-source": cmd_add_source, "facts": cmd_facts,
     "card-json": cmd_card_json}[a.cmd](a)

    sys.exit(0)
