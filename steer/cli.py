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
from .checks import run_checks
from .gates import run_gate, run_loop
from .measures import evaluate_intent_measures
from .model import Repo
from .report import decisions_text, markdown_report, measures_text, outcome_text, table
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
        problems = validate_intent(repo, load_toml(args.file))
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
    text = template.read_text(encoding="utf-8").replace("INT-0000", args.id)
    folder = repo.root / ("intents/drafts" if args.what == "intent" else "measures")
    target = folder / (f"{args.id}-{args.slug}.toml" if args.what == "intent" else f"{args.id}.toml")
    folder.mkdir(parents=True, exist_ok=True)
    if target.exists():
        print(f"error: {target.relative_to(repo.root)} already exists")
        return 1
    target.write_text(text, encoding="utf-8")
    print(f"created {target.relative_to(repo.root)}")
    if args.what == "intent":
        print("fill it in, then check it with: python -m steer validate --file " + str(target.relative_to(repo.root)))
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
    p = add("new", cmd_new, "scaffold an intent draft or a measure card", intent=False)
    p.add_argument("what", choices=["intent", "measure"])
    p.add_argument("id")
    p.add_argument("slug", nargs="?", default="draft")
    add("report", cmd_report, "write a Markdown report to reports/")
    return ap


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    repo = Repo(root=args.root, overlay=args.overlay, as_of=args.as_of)
    return args.fn(repo, args)


if __name__ == "__main__":
    sys.exit(main())
