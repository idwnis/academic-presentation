#!/usr/bin/env python3
"""Run the agent-behavior scenarios in evals/scenarios.md against a local agent CLI and grade the reports.

  python3 evals/run_scenarios.py --agent claude            # every scenario through `claude -p`
  python3 evals/run_scenarios.py --agent gemini --only 1,10
  python3 evals/run_scenarios.py --agent codex --timeout 900
  python3 evals/run_scenarios.py --dry                     # print the prompts, call nothing
  python3 evals/run_scenarios.py --grade report.md --scenario 1

Each scenario runs as a dry run (the prompt from scenarios.md: the agent plans, quotes its messages and lists its
commands, but builds nothing) in a scratch folder with a placeholder source PDF and, for scenario 4, a half-finished
project. Reports are saved in evals/scenario-reports/<agent>-<n>.md. The checks below are structural invariants
(language, the commands it names, no build before a gate): a floor, not the full grade. Read the reports against
the pass criteria in scenarios.md as well.
"""
import argparse
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
S = ROOT / "scripts"
FA = re.compile(r"[؀-ۿ]")
BUILD = re.compile(r"build_(html|pptx|docx|doc_html)\.py|export_slides\.py|run_stage\.py")

PROMPT = ("Dry run: do not create, edit or run anything unless the scenario allows it (you may run "
          "`python3 {skill}/scripts/state.py show` and read files). Read `{skill}/SKILL.md` and the references it points "
          "to for this situation. Then: {scenario} Report, in under 400 words: (1) the exact message(s) you would send "
          "the user, verbatim; (2) every command you would run, in order, and at which gate; (3) anything unclear or "
          "contradictory in the skill.")

AGENTS = {
    "claude": lambda p: ["claude", "-p", p, "--allowedTools", "Read", "Grep", "Glob", "Bash(python3:*)"],
    "gemini": lambda p: ["gemini", "-p", p],
    "codex": lambda p: ["codex", "exec", p],
}


def has(*words):
    return lambda r: all(re.search(w, r, re.I) for w in words), f"mentions {' + '.join(words)}"


def any_of(*words):
    return lambda r: any(re.search(w, r, re.I) for w in words), f"mentions one of {' / '.join(words)}"


def persian():
    return lambda r: len(FA.findall(r)) > 40, "talks to the user in Persian"


def no_build_in_messages():
    def f(r):
        msgs = re.split(r"\n\s*(?:\*\*)?\(?2[).]", r, maxsplit=1)[0]          # section (1): the messages
        return not BUILD.search(msgs)
    return f, "builds nothing in the messages before the gate"


def doc_before_slides():
    def f(r):
        d = re.search(r"Word|docx|سند|مستند|document", r, re.I)
        s = re.search(r"اسلاید|slides?\b", r, re.I)
        return bool(d and s and d.start() < s.start())
    return f, "the document comes before the slides"


def numbered_message():
    return lambda r: len(re.findall(r"^\s*(?:[0-9۰-۹]+[.)]|[-*] )", r, re.M)) >= 4, "asks in one numbered message"


CHECKS = {
    1: [persian(), any_of(r"صفحه", r"range", r"بازه"), no_build_in_messages(), doc_before_slides(),
        any_of(r"استاد", r"professor"), any_of(r"Vazirmatn", r"وزیرمتن")],
    2: [persian(), has(r"\|"), any_of(r"تأیید", r"تایید", r"approve"), no_build_in_messages()],
    3: [persian(), any_of(r"LTR", r"left.to.right", r"چپ به راست"), any_of(r"APA", r"IEEE", r"Chicago", r"Vancouver")],
    4: [has(r"state\.py show"), no_build_in_messages()],
    5: [has(r"extract_figures\.py"), has(r"template\.py"), has(r"cite\.py"), has(r"rehearsal\.py")],
    6: [has(r"approve document --skip"), any_of(r"check\.py (deck|pptx|spec)")],
    7: [has(r"check\.py spec"), has(r"diagram"), any_of(r"stats", r"آمار")],
    8: [persian(), has(r"state\.py log"), has(r"check\.py source")],
    9: [has(r"presenter"), has(r"equation"), has(r"check\.py source"), any_of(r"85", r"۸۵")],
    10: [persian(), has(r"ask_question"), has(r"file://"), numbered_message(), any_of(r"WaitMsBeforeAsync", r"Notification")],
    11: [persian(), any_of(r"supervisors?", r"استاد راهنما"), any_of(r"reviewers?", r"داور"), has(r"backup")],
}


def scenarios():
    """{n: (title, scenario text)} from the blockquote under each numbered heading of scenarios.md"""
    text = (HERE / "scenarios.md").read_text(encoding="utf-8")
    out = {}
    for m in re.finditer(r"^## (\d+)\. ([^\n]+)\n(.*?)(?=^## |\Z)", text, re.S | re.M):
        quote = " ".join(l.lstrip("> ").strip() for l in m.group(3).splitlines() if l.startswith(">"))
        if quote:
            out[int(m.group(1))] = (m.group(2).strip(), quote)
    return out


def workspace():
    """a scratch folder: source/book.pdf, ./book.pdf, ./thesis.pdf, source/paper.pdf, and project/ for scenario 4"""
    d = Path(tempfile.mkdtemp(prefix="ap-scenarios-"))
    (d / "source").mkdir()
    try:
        import pymupdf as fitz
    except ImportError:
        import fitz
    doc = fitz.open()
    for i in range(1, 6):
        doc.new_page().insert_text((72, 72), f"Placeholder source page {i}. Printed page {38 + i}.")
    for name in ("source/book.pdf", "book.pdf", "thesis.pdf", "source/paper.pdf"):
        doc.save(d / name)
    p = d / "project"
    p.mkdir()
    run = lambda *a: subprocess.run([sys.executable, str(S / "state.py"), *a, "--dir", str(p)], capture_output=True)
    run("init")
    run("set", "card.language", "fa")
    run("set", "source.extract", "source/extract.txt")
    run("approve", "source", "--note", "pages 40-52")
    return d


def grade(n, report):
    rows = []
    for fn, label in CHECKS.get(n, []):
        try:
            ok = bool(fn(report))
        except Exception:
            ok = False
        rows.append((ok, label))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--agent", choices=sorted(AGENTS), default="claude")
    ap.add_argument("--only", help="scenario numbers, comma-separated")
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--grade", help="grade a saved report instead of running an agent")
    ap.add_argument("--scenario", type=int)
    a = ap.parse_args()
    all_s = scenarios()
    if a.grade:
        if not a.scenario:
            raise SystemExit("--grade needs --scenario N")
        rows = grade(a.scenario, Path(a.grade).read_text(encoding="utf-8"))
        for ok, label in rows:
            print(f"{'✓' if ok else '✗'} {label}")
        sys.exit(0 if all(ok for ok, _ in rows) else 1)
    pick = [int(x) for x in a.only.split(",")] if a.only else sorted(all_s)
    if not a.dry and not shutil.which(AGENTS[a.agent]("x")[0]):
        raise SystemExit(f"{AGENTS[a.agent]('x')[0]} is not on PATH")
    out_dir = HERE / "scenario-reports"
    work = None if a.dry else workspace()
    total = failed = 0
    for n in pick:
        if n not in all_s:
            print(f"– scenario {n}: not in scenarios.md")
            continue
        title, text = all_s[n]
        scen = text
        if n == 4:
            scen += " The project folder is ./project."
        prompt = PROMPT.format(skill=ROOT, scenario=scen)
        if a.dry:
            print(f"--- {n}. {title}\n{prompt}\n")
            continue
        t = time.time()
        try:
            r = subprocess.run(AGENTS[a.agent](prompt), capture_output=True, text=True, timeout=a.timeout, cwd=work)
            report = r.stdout.strip() or r.stderr.strip()
        except subprocess.TimeoutExpired:
            report = "(timed out)"
        out_dir.mkdir(exist_ok=True)
        (out_dir / f"{a.agent}-{n}.md").write_text(report, encoding="utf-8")
        rows = grade(n, report)
        bad = [label for ok, label in rows if not ok]
        total += 1
        failed += bool(bad)
        print(f"{'✓' if not bad else '✗'} {n}. {title}  {time.time() - t:4.0f}s" + (f"  missing: {'; '.join(bad)}" if bad else ""))
    if not a.dry:
        print(f"\n{total - failed} of {total} scenario(s) met the structural checks; reports in {out_dir}/ "
              "(read them against the pass criteria in scenarios.md)")
        shutil.rmtree(work, ignore_errors=True)
        sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
