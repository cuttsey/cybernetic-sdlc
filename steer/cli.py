"""Command line interface: python -m steer <command>."""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

from . import ledger as ledger_mod
from . import standards
from .behaviour import chain, evaluate_limits, evaluate_model, validate_model
from .checks import run_checks
from . import evidence as evidence_mod
from . import brief as brief_mod
from . import grounding
from . import interviews
from .gates import run_gate, run_loop
from .measures import evaluate_intent_measures
from .model import Repo
from .report import summary_markdown, chain_text, decisions_text, markdown_report, measures_text, model_text, outcome_text, table
from .scope import git_changed_files, guard, scope_breaches
from .util import load_toml
from .validate import validate_intent, validate_repo


def resolve_intent(repo: Repo, value: str | None) -> str | None:
    if value and value != "auto":
        return value
    branch = os.environ.get("GITHUB_HEAD_REF") or subprocess.run(
        ["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=repo.root, capture_output=True, text=True
    ).stdout.strip()
    found = re.search(r"INT-\d+", branch or "")
    if found:
        return found.group(0)
    ids = repo.intent_ids()
    return ids[0] if len(ids) == 1 and value is None else None


def cmd_validate(repo, args) -> int:
    if args.file:
        data = load_toml(args.file)
        if str(data.get("id", "")).startswith("MOD-"):
            problems, warnings = validate_model(repo, data, Path(args.file).name)
            for w in warnings:
                print(f"warning: {w}")
        else:
            problems = validate_intent(repo, data)
        for p in problems:
            print(f"error: {p}")
        print("draft is complete" if not problems else f"{len(problems)} problem(s) in the draft")
        return 1 if problems else 0
    errors, warnings = validate_repo(repo)
    for w in warnings:
        print(f"warning: {w}")
    for e in errors:
        print(f"error: {e}")
    print("valid" if not errors else f"{len(errors)} error(s)")
    return 1 if errors else 0


def cmd_model(repo, args) -> int:
    intent = repo.intent(resolve_intent(repo, args.intent))
    model = repo.model(intent["model"])
    health = evaluate_model(repo, model)
    print(model_text(model, health, evaluate_limits(repo, model)))
    return 2 if health["state"] == "stop" else 0


def cmd_chain(repo, args) -> int:
    intent = repo.intent(resolve_intent(repo, args.intent))
    print(chain_text(intent, chain(repo, intent)))
    return 0


def cmd_measures(repo, args) -> int:
    intent = repo.intent(resolve_intent(repo, args.intent))
    evaluated = evaluate_intent_measures(repo, intent)
    print(measures_text(evaluated))
    print()
    print(outcome_text(evaluated["outcome"]))
    states = [m["state"] for m in evaluated["measures"].values()]
    return 2 if "stop" in states else 0


def cmd_outcome(repo, args) -> int:
    intent = repo.intent(resolve_intent(repo, args.intent))
    out = evaluate_intent_measures(repo, intent)["outcome"]
    print(outcome_text(out))
    return 0 if out["status"] in ("met", "exceeded", "not_due") else 1


def cmd_checks(repo, args) -> int:
    ev = run_checks(repo, resolve_intent(repo, args.intent), attempt=args.attempt, producer=args.producer)
    rows = [[k, v] for k, v in sorted(ev["by_check"].items())]
    print(table(["check", "result"], rows))
    m = ev["metrics"]
    print(f"\n{m['tests_total']} tests, {m['tests_failed']} failed, acceptance coverage {m['acceptance_coverage']:.0%}")
    print(f"evidence written to evidence/{ev['intent']}/test.json ({ev['run_id']})")
    return 1 if m["tests_failed"] else 0


def cmd_gate(repo, args) -> int:
    d = run_gate(repo, resolve_intent(repo, args.intent), args.stage)
    print(decisions_text([d]))
    return {"advance": 0, "return": 1, "stop": 2}[d.decision]


def cmd_loop(repo, args) -> int:
    iid = resolve_intent(repo, args.intent)
    decisions = run_loop(repo, iid)
    print(decisions_text(decisions))
    last = decisions[-1]
    if last.decision == "advance":
        print(f"\nAll {len(decisions)} gates passed for {iid}.")
    else:
        print(f"\nThe loop for {iid} did not clear the {last.stage} gate: {last.decision}.")
    return {"advance": 0, "return": 1, "stop": 2}[last.decision]


def cmd_scope(repo, args) -> int:
    iid = resolve_intent(repo, args.intent)
    if iid is None:
        print("no intent named in the branch; nothing to check")
        return 0
    branch = os.environ.get("GITHUB_HEAD_REF") or subprocess.run(
        ["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=repo.root, capture_output=True, text=True
    ).stdout.strip()
    if args.agent_only and not branch.startswith("agent/"):
        print(f"branch '{branch}' is not an agent branch; skipping the scope check")
        return 0
    files = args.files or git_changed_files(repo.root, args.git_base)
    breaches = scope_breaches(files, repo.intent(iid), repo.policy())
    for b in breaches:
        print(f"breach: {b}")
    print(f"{len(files)} changed file(s), {len(breaches)} breach(es) for {iid}")
    return 1 if breaches else 0


def cmd_guard(repo, args) -> int:
    return guard(repo)


def cmd_ledger(repo, args) -> int:
    if args.action == "add":
        entry = ledger_mod.append_entry(repo, args.intent, args.kind, args.what, args.by)
        print(f"recorded {entry['kind']} for {entry['intent']}")
        return 0
    summary = ledger_mod.summarise(ledger_mod.read_entries(repo))
    print(table(["kind", "count"], [[k, v] for k, v in summary["counts"].items()]))
    print(f"\n{summary['total']} corrections, {summary['work_fixed_share']:.0%} only fixed the work")
    if summary["warning"]:
        print(f"warning: {summary['warning']}")
    return 0


def cmd_verify_standards(repo, args) -> int:
    problems = standards.verify(repo)
    for p in problems:
        print(f"error: {p}")
    print("standards match the lock" if not problems else "standards changed without an approved lock update; run `python -m steer lock`")
    return 1 if problems else 0


def cmd_lock(repo, args) -> int:
    try:
        standards.write_lock(repo, args.reason, args.proposed_by, args.approved_by)
    except ValueError as exc:
        print(f"error: {exc}")
        return 1
    print(f"lock updated: {args.reason}")
    return 0


def cmd_new(repo, args) -> int:
    template = repo.root / "templates" / f"{args.what}.toml"
    text = template.read_text(encoding="utf-8").replace("INT-0000", args.id).replace("MOD-0000", args.id)
    folder = repo.root / {"intent": "intents/drafts", "model": "models/drafts", "measure": "measures"}[args.what]
    target = folder / (f"{args.id}.toml" if args.what == "measure" else f"{args.id}-{args.slug}.toml")
    folder.mkdir(parents=True, exist_ok=True)
    if target.exists():
        print(f"error: {target.relative_to(repo.root)} already exists")
        return 1
    target.write_text(text, encoding="utf-8")
    print(f"created {target.relative_to(repo.root)}")
    if args.what in ("intent", "model"):
        print("fill it in, then check it with: python -m steer validate --file " + str(target.relative_to(repo.root)))
    return 0


def cmd_evidence(repo, args) -> int:
    iid = resolve_intent(repo, args.intent)
    try:
        metrics = evidence_mod.parse_metrics(args.metric)
    except ValueError as err:
        print(f"error: {err}")
        return 1
    touched = args.touched
    if touched is None and args.from_git:
        touched = git_changed_files(repo.root, args.from_git)
    ev, problems = evidence_mod.write_evidence(repo, iid, args.stage, args.by, args.artefact or [], metrics, touched, args.attempt)
    if problems:
        print("evidence not written:")
        for p in problems:
            print(f"  - {p}")
        return 1
    print(f"evidence written to evidence/{iid}/{args.stage}.json (attempt {ev['attempts']}, produced by {ev['produced_by']})")
    return 0


def cmd_approve(repo, args) -> int:
    iid = resolve_intent(repo, args.intent)
    ev, problems = evidence_mod.approve(repo, iid, args.stage, args.by)
    if problems:
        print("approval not recorded:")
        for p in problems:
            print(f"  - {p}")
        return 1
    print(f"{args.by} approved the {args.stage} gate for {iid}; approvals now: {', '.join(ev['approvals'])}")
    return 0


def _model_for(repo, args):
    if getattr(args, "model", None):
        return repo.model(args.model)
    iid = resolve_intent(repo, args.intent)
    if iid:
        return repo.model(repo.intent(iid)["model"])
    return load_toml(repo.model_files()[0])


def cmd_raw(repo, args) -> int:
    if args.action == "verify":
        problems = grounding.verify_raw(repo)
        for p in problems:
            print(f"  - {p}")
        print("raw store intact" if not problems else f"{len(problems)} problem(s)")
        return 1 if problems else 0
    for need in ("kind", "file", "source", "captured"):
        if not getattr(args, need):
            print(f"error: raw add needs {need}")
            return 1
    try:
        rid = grounding.add_raw(repo, args.kind, Path(args.file), args.source, args.captured, args.privacy, args.by, args.observed_by,
                                 args.consent_ref, args.moderator, args.guide, args.attach)
    except ValueError as err:
        print(f"error: {err}")
        return 1
    print(f"added {rid} ({args.kind}, graded {grounding.KIND_GRADE[args.kind]}). Cite it from the model with an [[evidence]] entry holding a verbatim quotation.")
    return 0


def cmd_goals(repo, args) -> int:
    from . import goals
    tree = goals.load(repo)
    if not tree:
        print("no goals/tree.toml in this repository")
        return 1
    errors, warnings = goals.validate(repo, tree)
    if args.action == "tree":
        print(goals.tree_text(repo, tree))
        return 0
    if args.action == "test":
        rows = goals.test_links(repo, tree)
        print(f"{'link':<18}{'claim':<9}{'grade':<10}{'points':>6}{'r':>8}  verdict")
        for r in rows:
            rv = "-" if r["r"] is None else f"{r['r']:+.2f}"
            print(f"{r['link']:<18}{r['claim']:<9}{r['grade']:<10}{r['n']:>6}{rv:>8}  {r['verdict']}")
        print("\nA link that agrees with the readings is a clue, not proof. Only an experiment earns the grade 'tested'.")
        return 1 if any("CONTRADICTED" in r["verdict"] for r in rows) else 0
    if args.action == "sight":
        intent = repo.intent(resolve_intent(repo, args.intent))
        lines = goals.sight_lines(repo, intent, tree)
        if not lines:
            print(f"{intent['id']}: its outcome measure is not in the goal tree, so nobody can say what it is worth to the business")
            return 1
        for line in lines:
            print("- " + line)
        return 0
    for e in errors:
        print(f"  error: {e}")
    for w in warnings:
        print(f"  warning: {w}")
    print("goal tree sound" if not errors else f"{len(errors)} error(s)")
    return 1 if errors else 0


def cmd_sources(repo, args) -> int:
    from . import connect
    errors, warnings = connect.validate(repo)
    for e in errors:
        print(f"  error: {e}")
    for w in warnings:
        print(f"  warning: {w}")
    print(f"{'source':<28}{'status':<9}{'grade':<10}{'privacy':<18}{'latest':<12}verdict")
    for r in connect.freshness(repo):
        print(f"{r['id']:<28}{r['status']:<9}{r['grade']:<10}{r['privacy']:<18}{r['latest']:<12}{r['verdict']}")
    return 1 if errors else 0


def cmd_ingest(repo, args) -> int:
    from . import connect
    try:
        if args.action == "raw":
            if not args.captured:
                raise ValueError("ingest raw needs --captured")
            rid = connect.ingest_raw(repo, args.source, Path(args.file), args.captured, args.by, args.consent_ref, args.redact)
            print(f"stored as {rid} from {args.source}, graded {grounding.KIND_GRADE[connect.load(repo)[args.source]['lands_as'][4:]]}. Cite it from the model with an [[evidence]] entry.")
        else:
            if not args.series:
                raise ValueError("ingest readings needs --series")
            added, same = connect.ingest_readings(repo, args.source, Path(args.file), args.series, args.by)
            print(f"{args.series}: {added} new reading(s), {same} already held")
    except ValueError as err:
        print(f"error: {err}")
        return 1
    return 0


def cmd_trace(repo, args) -> int:
    model = _model_for(repo, args)
    ok, reasons, a = grounding.check(repo, model)
    print(grounding.trace_text(a))
    for r in reasons:
        print(f"  - {r}")
    print("grounded" if ok else "not grounded")
    return 0 if ok else 1


def cmd_gaps(repo, args) -> int:
    model = _model_for(repo, args)
    rows = grounding.gaps(repo, model)
    print(f"{'circ':<7}{'opp':>4}  {'now':<10}{'where to go next'}")
    for r in rows:
        print(f"{r['circumstance']:<7}{r['opportunity']:>4}  {r['best']:<10}{r['need'] or 'covered'}")
    return 0


def cmd_brief(repo, args) -> int:
    model = _model_for(repo, args)
    try:
        text = brief_mod.build(repo, model, args.circumstance)
    except KeyError as err:
        print(f"error: {err.args[0]}")
        return 1
    if args.write:
        out = repo.root / "observations" / "briefs" / f"BRIEF-{model['id']}-{args.circumstance}.md"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(f"wrote {out.relative_to(repo.root)}")
    else:
        print(text)
    return 0


def cmd_interview(repo, args) -> int:
    path = repo.root / args.file
    if args.action == "lint":
        if not path.exists():
            print(f"error: {args.file} does not exist")
            return 1
        findings = interviews.lint(path.read_text(encoding="utf-8"))
        for f in findings:
            where = f"line {f['line']}: " if f["line"] else ""
            print(f"  {f['severity']}: {where}{f['rule']}: {f['advice']}" + (f"  [{f['text']}]" if f["text"] else ""))
        errors = [f for f in findings if f["severity"] == "error"]
        print("guide is clean" if not findings else f"{len(errors)} error(s), {len(findings) - len(errors)} warning(s)")
        return 1 if errors else 0
    ok, problems = interviews.approve(repo, args.file, args.by or "")
    if not ok:
        print("guide not approved:")
        for p in problems:
            print(f"  - {p}")
        return 1
    print(f"{args.by} approved {args.file}. Any later change to the guide removes the approval.")
    return 0


def cmd_report(repo, args) -> int:
    iid = resolve_intent(repo, args.intent)
    intent = repo.intent(iid)
    text = markdown_report(repo, intent, run_loop(repo, iid))
    out = repo.root / "reports" / f"{iid}.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(f"report written to reports/{iid}.md")
    return 0


def cmd_summary(repo, args) -> int:
    iid = resolve_intent(repo, args.intent)
    intent = repo.intent(iid)
    text = summary_markdown(repo, intent, run_loop(repo, iid))
    out = repo.root / "reports" / f"{iid}-summary.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(text)
    print(f"written to reports/{iid}-summary.md")
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="steer", description="Steer AI-assisted delivery by goals, measures and exit criteria.")
    ap.add_argument("--root", help="repository root (default: where steer is installed)")
    ap.add_argument("--overlay", help="directory whose files take precedence, used by the demo scenarios")
    ap.add_argument("--as-of", help="evaluate as of this date, YYYY-MM-DD (default: today)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add(name, fn, help_, intent=True):
        p = sub.add_parser(name, help=help_)
        p.set_defaults(fn=fn)
        if intent:
            p.add_argument("--intent", help="intent id, or 'auto' to read it from the branch name")
        return p

    p = add("validate", cmd_validate, "check intents, measure cards and stage cards", intent=False)
    p.add_argument("--file", help="validate a draft intent file instead of the repository")
    add("model", cmd_model, "show the health of the behaviour model: residual, predictions, limits")
    add("chain", cmd_chain, "trace each desired outcome forward to its behaviour, measure and checks")
    add("measures", cmd_measures, "show the state of every measure against its baseline")
    add("outcome", cmd_outcome, "compare the outcome reading with its target")
    p = add("checks", cmd_checks, "run the example acceptance tests and write test evidence")
    p.add_argument("--attempt", type=int, default=1)
    p.add_argument("--producer", help="who produced the work, for the evidence record")
    p = add("gate", cmd_gate, "evaluate one stage's exit criteria")
    p.add_argument("stage")
    add("loop", cmd_loop, "evaluate every gate in order")
    p = add("scope", cmd_scope, "check changed files against the intent's scope")
    p.add_argument("--git-base", default="origin/main")
    p.add_argument("--files", nargs="*")
    p.add_argument("--agent-only", action="store_true", help="skip branches that do not start with agent/")
    add("guard", cmd_guard, "Claude Code hook: block edits to protected standards", intent=False)
    p = add("ledger", cmd_ledger, "summarise or add to the correction ledger", intent=False)
    p.add_argument("action", nargs="?", choices=["summary", "add"], default="summary")
    p.add_argument("--intent", default="*")
    p.add_argument("--kind", choices=ledger_mod.KINDS)
    p.add_argument("--what", default="")
    p.add_argument("--by", default="agent:unknown")
    add("verify-standards", cmd_verify_standards, "check standards against the lock", intent=False)
    p = add("lock", cmd_lock, "record an approved change to the standards", intent=False)
    p.add_argument("--reason", required=True)
    p.add_argument("--proposed-by", required=True)
    p.add_argument("--approved-by", required=True)
    p = add("new", cmd_new, "scaffold a behaviour model, an intent draft or a measure card", intent=False)
    p.add_argument("what", choices=["model", "intent", "measure"])
    p.add_argument("id")
    p.add_argument("slug", nargs="?", default="draft")
    p = add("raw", cmd_raw, "add to or verify the raw store of first-hand material", intent=False)
    p.add_argument("action", choices=["add", "verify"])
    p.add_argument("kind", nargs="?", help="for add: what the material is: " + ", ".join(grounding.KIND_GRADE))
    p.add_argument("file", nargs="?", help="for add: the file to copy in")
    p.add_argument("--source", help="where it came from, in words")
    p.add_argument("--captured", help="the date it was captured, like 2026-11-30")
    p.add_argument("--privacy", default="consented", help="consented, redacted or no-personal-data")
    p.add_argument("--by", default="", help="who is adding it")
    p.add_argument("--observed-by", help="for an observation: the person who made it, human:<name>")
    p.add_argument("--consent-ref", help="the reference of the consent record, required for consented material")
    p.add_argument("--moderator", help="who ran an interview, agent:<name> or human:<name>")
    p.add_argument("--guide", help="for an agent-moderated interview: the approved guide, as a repository path")
    p.add_argument("--attach", action="append", help="a file that belongs with it, such as a screenshot (repeatable)")
    p = add("brief", cmd_brief, "prepare an observation brief for a person who is going to see a circumstance")
    p.add_argument("--model", help="a model id; defaults to the intent's model")
    p.add_argument("--circumstance", required=True)
    p.add_argument("--write", action="store_true", help="write to observations/briefs/ instead of printing")
    p = add("interview", cmd_interview, "lint an interview guide, or record a person's approval of it", intent=False)
    p.add_argument("action", choices=["lint", "approve"])
    p.add_argument("file")
    p.add_argument("--by", help="for approve: the approving person, human:<name>")
    p = add("trace", cmd_trace, "show how close to real people each circumstance's evidence sits, and check every quotation")
    p.add_argument("--model", help="a model id; defaults to the intent's model")
    p = add("gaps", cmd_gaps, "rank where to go and see next")
    p.add_argument("--model", help="a model id; defaults to the intent's model")
    p = add("evidence", cmd_evidence, "record the work an agent produced for a stage, for the gate to read")
    p.add_argument("stage")
    p.add_argument("--by", required=True, help="the producing agent, for example agent:researcher")
    p.add_argument("--artefact", action="append", help="a file this stage produced (repeatable)")
    p.add_argument("--metric", action="append", help="key=value, for example rework_cycles=1 (repeatable)")
    p.add_argument("--touched", nargs="*", help="files touched, for the build stage")
    p.add_argument("--from-git", help="take touched files from git changes against this base, for example origin/main")
    p.add_argument("--attempt", type=int, help="override the attempt number, which otherwise counts up by one")
    p = add("approve", cmd_approve, "record a person's approval of a gate (Claude Code asks the person first)")
    p.add_argument("stage")
    p.add_argument("--by", required=True, help="the approving person, for example human:research-lead")
    p = add("goals", cmd_goals, "check the goal hierarchy, show it, test its links against the readings, or show an intent's line of sight to the business")
    p.add_argument("action", nargs="?", default="check", choices=["check", "tree", "test", "sight"])
    add("sources", cmd_sources, "list the registered data sources with their grade, privacy class and freshness", intent=False)
    p = add("ingest", cmd_ingest, "land data from a registered connector, with the personal-data guard", intent=False)
    p.add_argument("action", choices=["raw", "readings"])
    p.add_argument("--source", required=True, help="the id of the source in connectors/registry.toml")
    p.add_argument("--file", required=True, help="the file the MCP server's output was saved to")
    p.add_argument("--captured", help="for raw: the date the material was captured")
    p.add_argument("--series", help="for readings: the series name, written to data/readings/<series>.csv")
    p.add_argument("--by", required=True, help="agent:<name> or human:<name>")
    p.add_argument("--consent-ref", help="for consented sources: the consent record reference")
    p.add_argument("--redact", action="store_true", help="store a redacted copy if personal data is found")
    add("report", cmd_report, "write a Markdown report to reports/")
    add("summary", cmd_summary, "write a one-page plain-English summary to reports/: opportunity brief, success brief, gate decisions, what to learn next")
    return ap


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    repo = Repo(root=args.root, overlay=args.overlay, as_of=args.as_of)
    return args.fn(repo, args)


if __name__ == "__main__":
    sys.exit(main())
