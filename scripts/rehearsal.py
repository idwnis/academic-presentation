#!/usr/bin/env python3
"""Rehearsal pack: a timed speaker script + Q&A preparation + pre-talk checklist, as Word and PDF.

  python3 rehearsal.py slides.json rehearsal.docx [--duration 15] [--pdf rehearsal.pdf]

Reads the same slides.json as the decks:
  "duration_min": 15                      total talk length (or --duration)
  slide "min": 1.5                        planned minutes for a slide (optional; otherwise the time
                                          is spread: cover/dividers count half a slide)
  slide "notes": "…"                      the speaking script for that slide
  "rehearsal": {"questions": [{"q": "…", "a": "…", "slide": 5}], "checklist": ["…"]}
                                          likely questions from the professor/audience with short answers
  slide "presenter": "Sara"               group talks: who speaks from this slide on (carries forward).
                                          The pack then adds a speaker column, each speaker's share of
                                          the time, and the handoff lines ("→ Ali")

Writes rehearsal.json next to the output (the doc spec) and builds it with build_docx.py, in the
deck's language and direction. Convert to PDF with to_pdf.py.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fonts as F  # noqa: E402

HERE = Path(__file__).resolve().parent

L = {
    "fa": {"title": "متن تمرین ارائه", "timing": "زمان‌بندی", "slide": "اسلاید", "minutes": "دقیقه",
           "start": "شروع", "script": "متن گفتار", "qa": "آمادگی برای پرسش‌ها", "check": "پیش از ارائه",
           "total": "مدت کل", "no_notes": "(برای این اسلاید یادداشتی نوشته نشده است)",
           "speaker": "ارائه‌دهنده", "shares": "سهم هر ارائه‌دهنده", "handoff": "واگذاری به",
           "backup": "اسلایدهای پیوست (برای پرسش‌ها)", "backup_short": "پ",
           "checklist": ["فایل ارائه و نسخهٔ PDF آن روی فلش و در ایمیل/فضای ابری",
                         "فونت‌ها روی رایانهٔ کلاس نصب باشد (یا نسخهٔ PDF/HTML اجرا شود)",
                         "یک بار کامل با زمان‌سنج تمرین شود؛ هر بخش در زمان خود",
                         "نام استاد و عنوان‌ها روی جلد بررسی شود",
                         "شروع و پایان ارائه از حفظ؛ جملهٔ پایانی آماده باشد"]},
    "en": {"title": "Rehearsal script", "timing": "Timing", "slide": "Slide", "minutes": "min",
           "start": "Start", "script": "Script", "qa": "Preparing for questions", "check": "Before the talk",
           "total": "Total", "no_notes": "(no notes written for this slide)",
           "speaker": "Speaker", "shares": "Each speaker's time", "handoff": "hand over to",
           "backup": "Backup slides (for questions)", "backup_short": "B",
           "checklist": ["Deck and its PDF on a USB stick and in email/cloud",
                         "Fonts installed on the presenting computer (or present the PDF/HTML)",
                         "One full timed run-through; each section on time",
                         "Professor's name and titles checked on the cover",
                         "Opening and closing lines memorized"]},
}


def plain(s):
    return re.sub(r"\*\*", "", str(s or ""))


def plan(slides, duration):
    mins = [float(s["min"]) if s.get("min") else None for s in slides]
    if all(m is None for m in mins) and duration:
        w = [0.5 if s["layout"] in ("cover", "divider", "references", "glossary") else 1.0 for s in slides]
        mins = [duration * x / sum(w) for x in w]
    elif any(m is None for m in mins) and duration:
        fixed = sum(m for m in mins if m is not None)
        rest = [i for i, m in enumerate(mins) if m is None]
        each = max(0.0, duration - fixed) / len(rest) if rest else 0
        mins = [m if m is not None else each for m in mins]
    else:
        mins = [m or 0.0 for m in mins]
    return mins


def mmss(m):
    s = round(m * 60)
    return f"{s // 60:02d}:{s % 60:02d}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec"); ap.add_argument("out")
    ap.add_argument("--duration", type=float)
    ap.add_argument("--pdf", help="also print a PDF with Chrome (build_doc_html.py), no Office needed")
    a = ap.parse_args()
    sp = Path(a.spec).resolve()
    spec = json.loads(sp.read_text(encoding="utf-8"))
    lang = spec.get("lang", "en")
    t = L.get(lang.split("-")[0], L["en"])
    backups = [s for s in spec["slides"] if s.get("backup")]       # for the Q&A: not timed, listed apart
    slides = [s for s in spec["slides"] if not s.get("backup")]
    duration = a.duration or spec.get("duration_min")
    mins = plan(slides, duration)
    title = next((plain(s.get("title")) for s in slides if s["layout"] == "cover"), "")
    who, cur = [], ""
    for s in slides:                                   # "presenter" carries forward until someone else is named
        cur = s.get("presenter") or cur
        who.append(cur)
    group = len({w for w in who if w}) > 1
    rows, start = [], 0.0
    blocks = [{"type": "h1", "text": t["timing"]}]
    for i, (s, m) in enumerate(zip(slides, mins), 1):
        name = plain(s.get("title") or s.get("nav") or s.get("kicker") or s.get("text", "")[:50] or s["layout"])
        row = [str(i), name[:60], f"{m:.1f}".rstrip("0").rstrip("."), mmss(start)]
        rows.append(row + [who[i - 1]] if group else row)
        start += m
    header = [t["slide"], "", t["minutes"], t["start"]] + ([t.get("speaker", "Speaker")] if group else [])
    blocks.append({"type": "table", "header": header, "rows": rows,
                   "widths": [1, 6.4, 1.4, 1.6, 2.6] if group else [1, 8, 1.4, 1.6]})
    blocks.append({"type": "p", "text": f"**{t['total']}:** {mmss(start)}"})
    if group:
        share = {}
        for w, m in zip(who, mins):
            share[w or "—"] = share.get(w or "—", 0) + m
        blocks.append({"type": "h2", "text": t.get("shares", "Each speaker's time")})
        blocks.append({"type": "table", "header": [t.get("speaker", "Speaker"), t["minutes"]],
                       "rows": [[w, mmss(m)] for w, m in share.items()], "widths": [6, 2]})
    blocks.append({"type": "h1", "text": t["script"]})
    start = 0.0
    for i, (s, m) in enumerate(zip(slides, mins), 1):
        name = plain(s.get("title") or s.get("nav") or s.get("kicker") or s.get("text", "")[:50] or s["layout"])
        speaker = f"  ·  {who[i - 1]}" if group and who[i - 1] else ""
        blocks.append({"type": "h2", "text": f"{i}. {name}  ·  {mmss(start)}  ({m:.1f} {t['minutes']}){speaker}"})
        blocks.append({"type": "p", "text": s.get("notes") or t["no_notes"], "justify": False})
        if group and i < len(slides) and who[i] and who[i] != who[i - 1]:
            blocks.append({"type": "note", "text": f"→ {t.get('handoff', 'hand over to')} **{who[i]}**"})
        start += m
    if backups:
        blocks.append({"type": "h1", "text": t.get("backup", "Backup slides")})
        for k, s in enumerate(backups, 1):
            name = plain(s.get("title") or s.get("nav") or s.get("kicker") or s["layout"])
            blocks.append({"type": "h2", "text": f"{t.get('backup_short', 'B')}{k}. {name}"})
            blocks.append({"type": "p", "text": s.get("notes") or t["no_notes"], "justify": False})
    qs = spec.get("rehearsal", {}).get("questions", [])
    if qs:
        blocks.append({"type": "h1", "text": t["qa"]})
        blocks.append({"type": "qa", "items": [{"q": q["q"] + (f"  ({t['slide']} {q['slide']})" if q.get("slide") else ""),
                                                "a": q.get("a", "")} for q in qs]})
    blocks.append({"type": "h1", "text": t["check"]})
    blocks.append({"type": "bullets", "items": spec.get("rehearsal", {}).get("checklist") or t["checklist"]})
    doc = {"lang": lang, "font_pair": F.resolve_pair(spec), "theme": spec.get("theme"),
           "header": f"{t['title']} · {title}",
           "cover": {"kicker": t["title"], "title": title,
                     "subtitle": f"{t['total']}: {mmss(start)}" if start else ""},
           "blocks": blocks}
    out = Path(a.out).resolve()
    spec_out = out.with_suffix(".json")
    if doc["theme"]:
        doc["theme"] = str((sp.parent / doc["theme"]).resolve())
    spec_out.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    r = subprocess.run([sys.executable, str(HERE / "build_docx.py"), str(spec_out), str(out)], capture_output=True, text=True)
    if r.returncode:
        print(r.stderr, file=sys.stderr); sys.exit(r.returncode)
    print(f"wrote {out}  ({len(slides)} slides" + (f" + {len(backups)} backup" if backups else "")
          + f", {mmss(start)} planned, {len(qs)} prepared question(s))")

    if a.pdf:
        r = subprocess.run([sys.executable, str(HERE / "build_doc_html.py"), str(spec_out), str(out.parent / (out.stem + "-html")),
                            "--pdf", str(Path(a.pdf).resolve())], capture_output=True, text=True)
        if r.returncode:
            print(r.stderr, file=sys.stderr); sys.exit(r.returncode)
        print(f"wrote {a.pdf}")


if __name__ == "__main__":
    main()
