"""Exit criteria: decide whether work may advance, must return, or must stop.

A gate looks at the evidence a stage has produced and applies the stage card:

1. The evidence must exist and name who produced it and who checked it.
2. The checker must be independent of the producer, and of an allowed kind.
3. The stop rule is applied first: too many attempts means stop and escalate.
4. Each pass level is then checked. A failed pass level returns the work to an
   earlier stage with the findings attached, or stops it when the failure is a stop.
"""

from __future__ import annotations

import operator
from dataclasses import dataclass, field

from .behaviour import evaluate_limits, evaluate_model
from .measures import evaluate_intent_measures
from .scope import scope_breaches
from .util import digest_files
from .validate import validate_intent

OPS = {"==": operator.eq, "!=": operator.ne, "<=": operator.le, ">=": operator.ge, "<": operator.lt, ">": operator.gt}


@dataclass
class Decision:
    stage: str
    decision: str  # advance | return | stop
    target: str = ""
    reasons: list[str] = field(default_factory=list)
    passed: list[str] = field(default_factory=list)


# pass level kinds -------------------------------------------------------------
# Each returns (ok, message, severity) where severity is "return" or "stop".


def _intent_complete(repo, intent, ev, p):
    problems = validate_intent(repo, intent)
    if intent.get("status") != "accepted":
        problems.append("the intent is not accepted")
    if problems:
        return False, "intent incomplete: " + "; ".join(problems[:3]), "return"
    return True, "intent file complete and accepted", "return"


def _baselines(repo, intent, ev, p):
    short = []
    for mid in intent["measures"]:
        card = repo.measure_card(mid)
        have = len([r for r in repo.series(card) if r[0] <= repo.as_of])
        if have < card["baseline_points"]:
            short.append(f"{mid} has {have} of {card['baseline_points']} baseline readings")
    if short:
        return False, "baselines missing: " + "; ".join(short), "return"
    return True, "every measure has its baseline window", "return"


def _approval(repo, intent, ev, p):
    needed = p.get("min")
    if needed is None:
        needed = repo.policy()["risk"][intent["risk_class"]]["approvals_required"]
    approvals = {a for a in ev.get("approvals", []) if a.startswith("human:") and a != ev.get("produced_by")}
    if len(approvals) < needed:
        return False, f"{len(approvals)} human approval(s) recorded, {needed} required for risk class {intent['risk_class']}", "return"
    return True, f"{len(approvals)} human approval(s) recorded, {needed} required", "return"


def _trace(repo, intent, ev, p):
    spec = repo.spec(intent["id"])
    if spec is None:
        return False, f"specs/{intent['id']}/spec.toml is missing", "return"
    wanted = {a["id"] for a in intent.get("acceptance", [])} | {c["id"] for c in intent.get("constraint", [])}
    covered: set[str] = set()
    problems = []
    for req in spec.get("requirement", []):
        links = req.get("covers", [])
        if not links:
            problems.append(f"{req['id']} traces to no acceptance check")
        for link in links:
            if link not in wanted:
                problems.append(f"{req['id']} cites unknown check {link}")
            covered.add(link)
    missing = sorted(wanted - covered)
    if missing:
        problems.append("no requirement covers " + ", ".join(missing))
    open_items = spec.get("ambiguities", {}).get("open", [])
    if open_items:
        problems.append(f"{len(open_items)} ambiguity(ies) unresolved")
    if problems:
        return False, "trace gaps: " + "; ".join(problems), "return"
    return True, f"every requirement traces to a check and all {len(wanted)} checks are covered", "return"


def _scope(repo, intent, ev, p):
    breaches = scope_breaches(ev.get("touched_files", []), intent, repo.policy())
    if breaches:
        return False, "scope breaches: " + "; ".join(breaches), "return"
    return True, f"{len(ev.get('touched_files', []))} touched files all inside scope", "return"


def _fresh(repo, intent, ev, p):
    current = digest_files(repo.root, intent["checks"]["sources"])
    if ev.get("source_digest") != current:
        return False, "evidence is stale: the code changed after the checks ran", "return"
    return True, "evidence matches the current code", "return"


def _metric(repo, intent, ev, p):
    key = p["key"]
    value = ev.get("metrics", {}).get(key)
    if value is None:
        return False, f"metric '{key}' is missing from the evidence", "return"
    ok = OPS[p["op"]](value, p["value"])
    text = f"{key} = {value} (needs {p['op']} {p['value']})"
    return ok, text, "return"


def _measures(repo, intent, ev, p):
    evaluated = evaluate_intent_measures(repo, intent)["measures"].values()
    kinds = p.get("kinds")
    chosen = [m for m in evaluated if not kinds or m["kind"] in kinds]
    stops = [m for m in chosen if m["state"] == "stop"]
    looks = [m for m in chosen if m["state"] == "look"]
    if len(stops) > p.get("max_stop", 0):
        detail = "; ".join(f"{m['id']}: {m['reasons'][-1]}" for m in stops)
        return False, f"{len(stops)} measure(s) in stop: {detail}", "stop"
    if len(looks) > p.get("max_look", 0):
        detail = "; ".join(f"{m['id']}: {m['reasons'][0]}" for m in looks)
        return False, f"{len(looks)} measure(s) need a look: {detail}", "return"
    return True, f"{len(chosen)} measures inside their bands ({len(looks)} to look at)", "return"


def _outcome(repo, intent, ev, p):
    out = evaluate_intent_measures(repo, intent)["outcome"]
    allowed = p.get("statuses", ["met", "exceeded"])
    if out["status"] == "not_due" and p.get("allow_not_due"):
        return True, f"outcome review not due until {out['review_date']}", "return"
    if out["status"] not in allowed:
        detail = f"reading {out['value']} against tolerance {out['tolerance'][0]} to {out['tolerance'][1]}" if out["value"] is not None else "no reading yet"
        return False, f"outcome is {out['status']}: {detail}", "return"
    return True, f"outcome {out['status']}: {out['value']} against target {out['target']}", "return"


def _model(repo, intent, ev, p):
    """The behaviour model must be accepted and must still account for what people do."""
    model = repo.model(intent["model"])
    if model.get("status") != "accepted":
        return False, f"model {model['id']} is {model.get('status')}, not accepted", "return"
    health = evaluate_model(repo, model)
    if health["state"] == "stop":
        return False, "model in stop: " + "; ".join(health["reasons"]), "stop"
    if health["state"] == "look":
        return False, "model needs a look: " + "; ".join(health["reasons"]), "return"
    share = health["residual"]["share"] or 0.0
    return True, (
        f"model {model['id']}: {health['variety']['distinguished']} circumstances, {share:.0%} of demand unaccounted for, "
        f"{health['hits']} of {health['resolved']} predictions held"
    ), "return"


def _grounded(repo, intent, ev, p):
    """The model must rest on first-hand evidence, with quotations that really are in the raw material."""
    from . import grounding
    model = repo.model(intent["model"])
    ok, reasons, a = grounding.check(repo, model)
    if not ok:
        return False, "model is not grounded: " + "; ".join(reasons), "return"
    solid = sum(1 for r in a["rows"] if r["first_hand_fresh"] >= 1)
    return True, f"grounded: {solid} of {len(a['rows'])} circumstances on fresh first-hand evidence, {len(a['observed'])} observation(s) by a person", "return"


def _limits(repo, intent, ev, p):
    """No circumstance may be beyond its limit, even when the headline outcome is met."""
    model = repo.model(intent["model"])
    items = evaluate_limits(repo, model)
    bad = [i for i in items if i["status"] != "ok"]
    if bad:
        detail = "; ".join(
            f"{i['circumstance']} reads {i['value']} against a limit of {i['limit']}" if i["value"] is not None
            else f"{i['circumstance']} has no reading" for i in bad
        )
        out = evaluate_intent_measures(repo, intent)["outcome"]
        note = f" (the headline outcome reads {out['status']}, so an average is hiding this)" if out and out["status"] in ("met", "exceeded") else ""
        return False, f"{len(bad)} circumstance(s) beyond their limit: {detail}{note}", "return"
    return True, f"all {len(items)} circumstances inside their limits", "return"


KINDS = {
    "model": _model,
    "grounded": _grounded,
    "limits": _limits,
    "intent_complete": _intent_complete,
    "baselines": _baselines,
    "approval": _approval,
    "trace": _trace,
    "scope": _scope,
    "fresh": _fresh,
    "metric": _metric,
    "measures": _measures,
    "outcome": _outcome,
}


def run_gate(repo, intent_id: str, stage_name: str) -> Decision:
    intent = repo.intent(intent_id)
    card = repo.stage(stage_name)
    back = card["return_to"]
    evidence_files = [e.replace("{intent}", intent_id) for e in card["evidence"]]

    ev = repo.evidence(intent_id, stage_name)
    if ev is None:
        return Decision(stage_name, "return", back, [f"evidence missing: {evidence_files[0]}"])
    if ev.get("intent") != intent_id or ev.get("stage") != stage_name:
        return Decision(stage_name, "return", back, ["evidence names a different intent or stage"])

    producer, checker = ev.get("produced_by"), ev.get("checked_by")
    if not producer or not checker:
        return Decision(stage_name, "return", back, ["evidence must name produced_by and checked_by"])
    if producer == checker:
        return Decision(stage_name, "return", back, [f"checker is not independent: {producer} checked its own work"])
    if ev.get("checker_kind") not in card["checker_kinds"]:
        allowed = ", ".join(card["checker_kinds"])
        return Decision(stage_name, "return", back, [f"checker kind '{ev.get('checker_kind')}' is not allowed here (allowed: {allowed})"])

    attempts = ev.get("attempts", 1)
    if attempts > card["max_attempts"]:
        return Decision(
            stage_name, "stop", card["escalate_to"],
            [f"stop rule: {attempts} attempts against a limit of {card['max_attempts']}; escalate to {card['escalate_to']}"],
        )

    decision = Decision(stage_name, "advance")
    failed_severity = []
    for p in card["pass"]:
        ok, message, severity = KINDS[p["kind"]](repo, intent, ev, p)
        if ok:
            decision.passed.append(message)
        else:
            decision.reasons.append(message)
            failed_severity.append(severity)
    if decision.reasons:
        if "stop" in failed_severity:
            decision.decision, decision.target = "stop", card["escalate_to"]
        else:
            decision.decision, decision.target = "return", back
    return decision


def run_loop(repo, intent_id: str) -> list[Decision]:
    """Run every gate in order, stopping at the first decision that is not advance."""
    decisions = []
    for card in repo.stages():
        d = run_gate(repo, intent_id, card["stage"])
        decisions.append(d)
        if d.decision != "advance":
            break
    return decisions
