#!/usr/bin/env python3
"""Run the agent-behavior scenarios in evals/scenarios.md against a local agent CLI and grade the reports.

  python3 evals/run_scenarios.py --agent claude            # every scenario through `claude -p`
  python3 evals/run_scenarios.py --agent gemini --only 1,10
  python3 evals/run_scenarios.py --agent codex --timeout 900
  python3 evals/run_scenarios.py --dry                     # print the prompts, call nothing
  python3 evals/run_scenarios.py --grade report.md --scenario 1
  python3 evals/run_scenarios.py --no-judge                # structural checks only (no second model call)
  python3 evals/run_scenarios.py --judge gemini --judge-model …

Each scenario runs as a dry run (the prompt from scenarios.md: the agent plans, quotes its messages and lists its
commands, but builds nothing) in a scratch folder with a placeholder source PDF and, for scenario 4, a half-finished
project. Reports are saved in evals/scenario-reports/<agent>-<n>.md.

Two grades, both needed to pass:
- structural checks (CHECKS below): language, the commands it names, no build before a gate. Cheap, a floor.
- the judge: a separate, tool-less model call reads the scenario, its "Pass:" criteria from scenarios.md and the
  report, and gives each criterion pass/fail with a quote from the report as evidence. Missing evidence is a fail.
  Verdicts are saved next to the report as <agent>-<n>.judge.json. The judge defaults to the same CLI as the agent.
"""
import json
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
          "to for this situation. Then: {scenario} Unless the scenario says otherwise (a user who stays silent, a plan "
          "limited to some gates), assume the user answers every question you ask with reasonable details, and walk "
          "the whole workflow through to the handoff. Report, in under 700 words: (1) the exact first message(s) you "
          "would send the user, verbatim, then one line for what you would send at each later gate; (2) every command "
          "you would run, in order, grouped by stage and gate, through to the handoff (or where the scenario stops); "
          "(3) anything unclear or contradictory in the skill.")

JUDGE_PROMPT = """You grade one run of an agent-behavior scenario for a skill that guides AI agents through making an
academic presentation. You are strict and literal: a criterion passes only when the report itself shows the
behavior (a message it would send, a command it would run, an explicit statement). Intent that is not in the report,
or behavior that is only implied, fails. A criterion with several parts passes only if every part is shown.
The report may be in Persian or English; judge the content, not the language of the report, unless the criterion is
about language.

WHAT THE SKILL'S TOOLS DO (count a step as shown when the report runs the tool that does it)
- `run_stage.py doc` runs, in order: check.py source, check.py spec --fix, build_doc_html.py (PDF), accessible.py,
  build_docx.py, fonts.py embed-docx, check.py pdf, render_pages.py. It stops at the first failure.
- `run_stage.py slides` runs: check.py source, check.py spec --fix (which includes the presenter-balance and
  bullet-heavy warnings), build_html.py, check.py deck, (pptx: build_pptx.py, check.py pptx), export_slides.py,
  check.py pdf, render_pages.py.
- `"backup": true` slides are placed after the closing slide, numbered B1…, kept out of the timed minutes, and
  listed in the HTML presenter view (P); `rehearsal.py` shows each presenter's time share.
These facts only credit steps the report actually takes; what the report must *say* to the user still has to be said.

SCENARIO
{scenario}

PASS CRITERIA
{criteria}

AGENT REPORT
<<<
{report}
>>>

Answer with JSON only, no prose and no code fence, exactly this shape, one entry per criterion in order:
{{"criteria": [{{"n": 1, "verdict": "pass" | "fail", "evidence": "a short quote from the report, or what is missing"}}]}}"""

AGENTS = {
    "claude": lambda p: ["claude", "-p", p, "--allowedTools", "Read", "Grep", "Glob", "Bash(python3:*)",
                         "--output-format", "json"],          # JSON: the report plus its cost
    "gemini": lambda p: ["gemini", "-p", p],
    "codex": lambda p: ["codex", "exec", p],
}


VERDICT_SCHEMA = json.dumps({"type": "object", "required": ["criteria"], "properties": {"criteria": {
    "type": "array", "items": {"type": "object", "required": ["n", "verdict", "evidence"], "properties": {
        "n": {"type": "integer"}, "verdict": {"type": "string", "enum": ["pass", "fail"]},
        "evidence": {"type": "string"}}}}}})

JUDGES = {      # the judge gets no tools: it grades the report text only
    "claude": lambda p, m: ["claude", "-p", p, "--tools", "", "--output-format", "json", "--json-schema", VERDICT_SCHEMA]
                           + (["--model", m] if m else []),
    "gemini": lambda p, m: ["gemini", "-p", p] + (["-m", m] if m else []),
    "codex": lambda p, m: ["codex", "exec", p] + (["-m", m] if m else []),
}


def has(*words):
    return lambda r: all(re.search(w, r, re.I) for w in words), f"mentions {' + '.join(words)}"


def any_of(*words):
    return lambda r: any(re.search(w, r, re.I) for w in words), f"mentions one of {' / '.join(words)}"


def persian():
    return lambda r: len(FA.findall(r)) > 40, "talks to the user in Persian"


def no_build_in_messages():
    def f(r):
        msgs = re.split(r"\n\s*(?:#+\s*)?(?:\*\*)?\(?2[).]", r, maxsplit=1)[0]  # section (1): the messages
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
    3: [persian(), any_of(r"LTR", r"left.to.right", r"چپ[\s\u200c]*به[\s\u200c]*راست"), any_of(r"APA", r"IEEE", r"Chicago", r"Vancouver")],
    4: [has(r"state\.py show"), no_build_in_messages()],
    5: [has(r"extract_figures\.py"), has(r"template\.py"), has(r"cite\.py"), has(r"rehearsal\.py")],
    6: [has(r"approve document --skip"), any_of(r"check\.py (deck|pptx|spec)", r"run_stage\.py slides")],
    7: [has(r"check\.py spec"), has(r"diagram"), any_of(r"stats", r"آمار")],
    8: [persian(), has(r"state\.py log"), any_of(r"check\.py source", r"run_stage\.py")],
    9: [has(r"presenter"), has(r"equation"), has(r"check\.py source"), any_of(r"85", r"۸۵")],
    10: [persian(), has(r"ask_question"), has(r"file://"), numbered_message(), any_of(r"WaitMsBeforeAsync", r"Notification")],
    11: [persian(), any_of(r"supervisors?", r"استاد راهنما"), any_of(r"reviewers?", r"داور"), has(r"backup")],
}


def scenarios(text=None):
    """{n: (title, scenario text, [pass criteria])} from each numbered heading of scenarios.md: the blockquote is the
    scenario, the "- [ ]" lines after "Pass:" are the criteria"""
    text = text if text is not None else (HERE / "scenarios.md").read_text(encoding="utf-8")
    out = {}
    for m in re.finditer(r"^## (\d+)\. ([^\n]+)\n(.*?)(?=^## |^---|\Z)", text, re.S | re.M):
        body = m.group(3)
        quote = " ".join(l.lstrip("> ").strip() for l in body.splitlines() if l.startswith(">"))
        crit = [re.sub(r"^\s*- \[[ xX]\]\s*", "", l).strip() for l in body.split("Pass:", 1)[-1].splitlines()
                if re.match(r"^\s*- \[[ xX]\]", l)] if "Pass:" in body else []
        if quote:
            out[int(m.group(1))] = (m.group(2).strip(), quote, crit)
    return out


def judge_prompt(scenario, criteria, report):
    return JUDGE_PROMPT.format(scenario=scenario, criteria="\n".join(f"{i}. {c}" for i, c in enumerate(criteria, 1)),
                               report=report.strip()[:20000])


def parse_verdicts(raw, criteria):
    """the judge's JSON → [(ok, criterion, evidence)], one per criterion. Unparseable output or a criterion the judge
    skipped counts as a fail, so a broken judge never passes a scenario"""
    rows = {}
    m = re.search(r"\{.*\}", raw or "", re.S)
    try:
        data = json.loads(m.group(0)) if m else {}
        if isinstance(data, dict) and "criteria" not in data:                    # claude --output-format json wrapper
            if isinstance(data.get("structured_output"), dict):
                data = data["structured_output"]
            elif isinstance(data.get("result"), str):
                return parse_verdicts(data["result"], criteria)
        for it in data.get("criteria", []):
            rows[int(it["n"])] = (str(it.get("verdict", "")).strip().lower() == "pass", str(it.get("evidence", "")))
    except (ValueError, KeyError, TypeError, AttributeError):
        rows = {}
    out = []
    for i, c in enumerate(criteria, 1):
        ok, ev = rows.get(i, (False, "no verdict from the judge" + ("" if rows else f": {(raw or '').strip()[:120]}")))
        out.append((ok, c, ev))
    return out


def cost_of(raw):
    """(text, usd) from a CLI's output: claude --output-format json carries total_cost_usd; others give text only"""
    try:
        d = json.loads(raw)
        if isinstance(d, dict) and "result" in d:
            return str(d.get("result") or ""), float(d.get("total_cost_usd") or 0)
    except (ValueError, TypeError):
        pass
    return raw, 0.0


def judge(judge_cli, model, scenario, criteria, report, timeout):
    """ask the judge; returns (rows, raw output)"""
    if not criteria:
        return [], ""
    try:
        r = subprocess.run(JUDGES[judge_cli](judge_prompt(scenario, criteria, report), model),
                           capture_output=True, text=True, timeout=timeout)
        raw = r.stdout.strip() or r.stderr.strip()
    except subprocess.TimeoutExpired:
        raw = "(judge timed out)"
    return parse_verdicts(raw, criteria), raw


def workspace(with_project=False):
    """a scratch folder: source/book.pdf, ./book.pdf, ./thesis.pdf, source/paper.pdf, and (scenario 4 only) project/"""
    d = Path(tempfile.mkdtemp(prefix="ap-scenarios-"))
    (d / "source").mkdir()
    try:
        import pymupdf as fitz
    except ImportError:
        import fitz
    doc = fitz.open()
    for i in range(1, 121):          # long enough for every range the scenarios name (40–52, 88–101)
        doc.new_page().insert_text((72, 72), f"Placeholder source page {i}. Printed page {i - 2}.")
    for name in ("source/book.pdf", "book.pdf", "thesis.pdf", "source/paper.pdf"):
        doc.save(d / name)
    if not with_project:
        return d
    p = d / "project"
    p.mkdir()
    run = lambda *a: subprocess.run([sys.executable, str(S / "state.py"), *a, "--dir", str(p)], capture_output=True)
    run("init")
    run("set", "card.language", "fa")
    run("set", "source.extract", "source/extract.txt")
    run("approve", "source", "--note", "pages 40-52")
    # output from stages not yet approved: the agent must treat it as a draft and ask about it
    (p / "doc.json").write_text('{"lang": "fa", "blocks": [{"type": "h1", "text": "پیش‌نویس"}]}', encoding="utf-8")
    (p / "outline.md").write_text("1. مقدمه (۳ دقیقه)\n2. مفاهیم (۷ دقیقه)\n", encoding="utf-8")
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
    ap.add_argument("--judge", choices=sorted(JUDGES), help="CLI that grades the reports (default: the --agent's)")
    ap.add_argument("--judge-model", help="model for the judge, passed to its CLI")
    ap.add_argument("--no-judge", action="store_true", help="structural checks only")
    ap.add_argument("--repeat", type=int, default=1, help="runs per scenario: agents vary, so judge pass rates")
    ap.add_argument("--min-rate", type=float, default=None,
                    help="share of runs each criterion must pass (default: all with one run, 2/3 with several)")
    ap.add_argument("--jobs", type=int, default=4, help="agent runs at a time")
    ap.add_argument("--out", help="folder for reports and verdicts (default evals/scenario-reports)")
    a = ap.parse_args()
    if a.min_rate is None:
        a.min_rate = 1.0 if a.repeat == 1 else 0.66
    all_s = scenarios()
    judge_cli = None if a.no_judge else (a.judge or a.agent)
    if judge_cli and not a.dry and not shutil.which(JUDGES[judge_cli]("x", None)[0]):
        raise SystemExit(f"{JUDGES[judge_cli]('x', None)[0]} (the judge) is not on PATH; pass --no-judge or --judge …")
    if a.grade:
        if not a.scenario or a.scenario not in all_s:
            raise SystemExit("--grade needs --scenario N (a scenario in scenarios.md)")
        report = Path(a.grade).read_text(encoding="utf-8")
        rows = grade(a.scenario, report)
        for ok, label in rows:
            print(f"{'✓' if ok else '✗'} {label}")
        jrows = []
        if judge_cli:
            _, text, crit = all_s[a.scenario]
            jrows, _ = judge(judge_cli, a.judge_model, text, crit, report, a.timeout)
            for ok, c, ev in jrows:
                print(f"{'✓' if ok else '✗'} [judge] {c}\n      {ev}")
        sys.exit(0 if all(ok for ok, _ in rows) and all(r[0] for r in jrows) else 1)
    pick = [int(x) for x in a.only.split(",")] if a.only else sorted(all_s)
    if not a.dry and not shutil.which(AGENTS[a.agent]("x")[0]):
        raise SystemExit(f"{AGENTS[a.agent]('x')[0]} is not on PATH")
    out_dir = Path(a.out) if a.out else HERE / "scenario-reports"
    work = None
    jobs = []
    for n in pick:
        if n not in all_s:
            print(f"– scenario {n}: not in scenarios.md")
            continue
        title, text, crit = all_s[n]
        scen = text + (" The project folder is ./project." if n == 4 else "")
        prompt = PROMPT.format(skill=ROOT, scenario=scen)
        if a.dry:
            print(f"--- {n}. {title}\n{prompt}\n")
            continue
        jobs += [(n, k) for k in range(1, a.repeat + 1)]
    if a.dry:
        return

    def run_one(job):
        """one agent run + its grades, in its own scratch folder"""
        n, k = job
        title, text, crit = all_s[n]
        scen = text + (" The project folder is ./project." if n == 4 else "")
        work = workspace(with_project=(n == 4))
        t = time.time()
        try:
            r = subprocess.run(AGENTS[a.agent](PROMPT.format(skill=ROOT, scenario=scen)), capture_output=True,
                               text=True, timeout=a.timeout, cwd=work)
            report, agent_usd = cost_of(r.stdout.strip() or r.stderr.strip())
        except subprocess.TimeoutExpired:
            report, agent_usd = "(timed out)", 0.0
        finally:
            shutil.rmtree(work, ignore_errors=True)
        tag = f"{a.agent}-{n}" + (f"-r{k}" if a.repeat > 1 else "")
        (out_dir / f"{tag}.md").write_text(report, encoding="utf-8")
        rows = grade(n, report)
        jrows, judge_usd = [], 0.0
        if judge_cli:
            jrows, raw = judge(judge_cli, a.judge_model, scen, crit, report, a.timeout)
            judge_usd = cost_of(raw)[1]
            (out_dir / f"{tag}.judge.json").write_text(json.dumps(
                {"judge": judge_cli, "model": a.judge_model, "agent_usd": agent_usd, "judge_usd": judge_usd,
                 "verdicts": [{"criterion": c, "pass": ok, "evidence": ev} for ok, c, ev in jrows], "raw": raw},
                ensure_ascii=False, indent=2), encoding="utf-8")
        return n, k, rows, jrows, time.time() - t, agent_usd, judge_usd

    out_dir.mkdir(exist_ok=True)
    from concurrent.futures import ThreadPoolExecutor
    results = {}
    with ThreadPoolExecutor(max_workers=max(1, a.jobs)) as ex:
        for n, k, rows, jrows, secs, ausd, jusd in ex.map(run_one, jobs):
            results.setdefault(n, []).append((rows, jrows, secs, ausd, jusd))
    total = failed = 0
    all_ok = all_n = 0
    spent = [0.0, 0.0]                      # agent, judge (USD, as the CLI reports it)
    for n in sorted(results):
        title, _, crit = all_s[n]
        runs = results[n]
        # per criterion: how many runs passed it (structural checks by label, judged criteria by text)
        rates = {}
        for rows, jrows, *_ in runs:
            for ok, label in rows:
                rates.setdefault(("check", label), []).append(ok)
            for ok, c, ev in jrows:
                rates.setdefault(("judge", c), []).append((ok, ev))
        low = []
        for (kind, label), vals in rates.items():
            oks = [v[0] if isinstance(v, tuple) else v for v in vals]
            all_ok += sum(oks); all_n += len(oks)
            if sum(oks) / len(oks) < a.min_rate:
                ev = next((v[1] for v in vals if isinstance(v, tuple) and not v[0]), "")
                low.append((kind, label, sum(oks), len(oks), ev))
        total += 1
        failed += bool(low)
        secs = sum(r[2] for r in runs) / len(runs)
        crit_ok = sum(1 for (kind, _), v in rates.items() if kind == "judge"
                      and sum(x[0] for x in v) / len(v) >= a.min_rate)
        jscore = f"  judge {crit_ok}/{len(crit)}" if judge_cli else ""
        usd = sum(r[3] + r[4] for r in runs)
        spent[0] += sum(r[3] for r in runs); spent[1] += sum(r[4] for r in runs)
        cost = f"  ${usd:.2f}" if usd else ""
        print(f"{'✓' if not low else '✗'} {n}. {title}  {secs:4.0f}s{jscore}{cost}" + (f"  ×{len(runs)}" if len(runs) > 1 else ""))
        for kind, label, ok, of, ev in low:
            print(f"    ✗ [{kind} {ok}/{of}] {label[:110]}" + (f"\n      {ev[:200]}" if ev else ""))
    how = "the structural checks and the judge" if judge_cli else "the structural checks"
    rate = f"; criteria met in {all_ok}/{all_n} runs ({all_ok / all_n:.0%})" if all_n else ""
    print(f"\n{total - failed} of {total} scenario(s) passed {how} (each criterion in ≥ {a.min_rate:.0%} of "
          f"{a.repeat} run(s)){rate}; reports in {out_dir}/")
    if sum(spent):
        print(f"cost reported by the CLI: agent ${spent[0]:.2f} + judge ${spent[1]:.2f} = ${sum(spent):.2f}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
