"""Plain text and Markdown output for the command line and reports/."""

from __future__ import annotations

from . import grounding
from .behaviour import chain, compass_mode, evaluate_model
from .gates import Decision
from .measures import evaluate_intent_measures


def table(headers: list[str], rows: list[list[str]]) -> str:
    widths = [max(len(str(x)) for x in col) for col in zip(headers, *rows)] if rows else [len(h) for h in headers]
    line = lambda cells: "  ".join(str(c).ljust(w) for c, w in zip(cells, widths)).rstrip()
    out = [line(headers), line(["-" * w for w in widths])]
    out += [line(r) for r in rows]
    return "\n".join(out)


def fmt(value, digits=2):
    return "-" if value is None else (f"{value:.{digits}f}" if isinstance(value, float) else str(value))


def measures_text(evaluated: dict) -> str:
    rows = []
    for m in evaluated["measures"].values():
        z = m.get("latest_worse_z")
        rows.append([
            m["id"], m["kind"], m["state"].upper(),
            fmt(m.get("mean")), fmt(m.get("sd")), fmt(m.get("latest")),
            fmt(z) if z is not None else "-", "better" if m["shift_better"] else "",
        ])
    text = table(["measure", "kind", "state", "baseline", "sd", "latest", "worse z", "shift"], rows)
    for m in evaluated["measures"].values():
        for reason in m["reasons"]:
            text += f"\n  {m['id']}: {reason}"
    return text


def outcome_text(out: dict) -> str:
    if out is None:
        return "no outcome measure"
    low, high = out["tolerance"]
    value = "-" if out["value"] is None else out["value"]
    delta = f", {out['change_vs_baseline_pct']:+.1f}% against baseline {out['baseline']}" if out.get("change_vs_baseline_pct") is not None else ""
    return (
        f"outcome {out['id']}: {out['status'].upper()} (latest {value} on {out['date']}{delta}; "
        f"target {out['target']}, tolerance {low} to {high}, review date {out['review_date']})"
    )


def model_text(model: dict, health: dict, limits: list[dict]) -> str:
    res = health["residual"]
    share = "-" if res["share"] is None else f"{res['share']:.0%}"
    lines = [
        f"{model['id']}: {model['title']}  [{health['state'].upper()}]",
        f"variety: {health['variety']['distinguished']} circumstances distinguished, {health['variety']['merged']} merged on purpose, "
        f"{share} of demand on {res['date']} unaccounted for",
        "",
    ]
    rows = [[p["id"], p["circumstance"], f"{p['op']} {p['expected']}", fmt(p["value"]), p["status"].upper(), p["due"]] for p in health["predictions"]]
    compass = model.get("compass")
    if compass:
        lines[2:2] = [f"compass: {compass_mode(model)}. Vision: {compass['vision']}", f"         Outcome: {compass['outcome']}", ""]
    lines.append(table(["prediction", "circumstance", "expected", "read", "result", "due"], rows))
    lines.append("")
    rows = [[i["circumstance"], i["behaviour"], f"{'>=' if i['direction'] == 'higher_better' else '<='} {i['limit']}", fmt(i["value"]), i["date"] or "-", i["status"].upper()] for i in limits]
    lines.append(table(["circumstance", "behaviour", "limit", "latest", "date", "status"], rows))
    for reason in health["reasons"]:
        lines.append(f"  {reason}")
    return "\n".join(lines)


def chain_text(intent: dict, rows: list[dict]) -> str:
    out = [f"{intent['id']}: {intent['title']}", "worked backwards from what people want, most underserved first", ""]
    for r in rows:
        out.append(f"{r['id']}  opportunity {r['opportunity']} (importance {r['importance']}, satisfaction {r['satisfaction']})")
        out.append(f"    who        {r['actor']}, in {r['circumstance']}: {r['situation']}")
        out.append(f"    wants      {r['statement']}")
        out.append(f"    shown by   {', '.join(r['behaviours']) or 'NOTHING'}")
        out.append(f"    checked by {', '.join(r['checks']) or 'NOTHING'}")
        out.append("")
    out.append(f"outcome measure: {intent['outcome']['measure']}, the reading of behaviour {intent['outcome']['behaviour']}")
    return "\n".join(out)


def decisions_text(decisions: list[Decision]) -> str:
    rows = []
    for d in decisions:
        arrow = {"advance": "advance", "return": f"RETURN to {d.target}", "stop": f"STOP, escalate to {d.target}"}[d.decision]
        rows.append([d.stage, arrow])
    text = table(["stage", "decision"], rows)
    for d in decisions:
        for ok in d.passed:
            text += f"\n  [{d.stage}] ok: {ok}"
        for why in d.reasons:
            text += f"\n  [{d.stage}] {d.decision}: {why}"
    return text


def markdown_report(repo, intent: dict, decisions: list[Decision]) -> str:
    evaluated = evaluate_intent_measures(repo, intent)
    lines = [
        f"# {intent['id']}: {intent['title']}",
        "",
        f"As of {repo.as_of}. Owner {intent['owner']}. Risk class {intent['risk_class']}.",
        "",
        f"Purpose: {intent['purpose']['statement']}",
        "",
        f"Behaviour model: {intent['model']}, serving {', '.join(intent['purpose']['serves'])}.",
        "",
        "## Stage decisions",
        "",
        "| Stage | Decision | Detail |",
        "| --- | --- | --- |",
    ]
    for d in decisions:
        detail = "; ".join(d.reasons or d.passed).replace("|", "/")
        word = {"advance": "advance", "return": f"return to {d.target}", "stop": f"stop, escalate to {d.target}"}[d.decision]
        lines.append(f"| {d.stage} | {word} | {detail} |")
    lines += ["", "## Measures", "", "| Measure | Kind | State | Baseline | Latest |", "| --- | --- | --- | --- | --- |"]
    for m in evaluated["measures"].values():
        lines.append(f"| {m['id']} | {m['kind']} | {m['state']} | {fmt(m.get('mean'))} | {fmt(m.get('latest'))} |")
    lines += ["", "## Outcome", "", outcome_text(evaluated["outcome"]), ""]
    return "\n".join(lines)


PLAIN = {
    "advance": "Advance. The evidence is complete.",
    "return": "Return to {target}.",
    "stop": "Stop. {target} is asked to decide.",
}


def summary_markdown(repo, intent: dict, decisions: list[Decision]) -> str:
    """A one-page account in plain English that a person can read without the engine.

    It carries the opportunity brief, the success brief, the gate decisions and the
    ranked list of what to learn next, so people can follow and challenge the loop.
    """
    model = repo.model(intent["model"])
    health = evaluate_model(repo, model)
    compass = model.get("compass")
    actors = {a["id"]: a for a in model.get("actor", [])}
    evaluated = evaluate_intent_measures(repo, intent)
    out = intent["outcome"]
    lines = [f"# {intent['title']}: one-page summary", "", f"As of {repo.as_of}. Owner {intent['owner']}. All figures in this example are synthetic.", ""]

    lines += ["## Opportunity brief", ""]
    if compass:
        who = actors.get(compass["customer"], {}).get("name", compass["customer"])
        lines += [
            f"**Who it is for:** {who}.",
            f"**Vision:** {compass['vision']}",
            f"**Outcome we want:** {compass['outcome']}",
            "**Where this stands:** " + (
                "the outcome and the method are both known, so this is a recipe and can go straight to delivery."
                if compass_mode(model) == "recipe" else
                f"the outcome is {'known' if compass['outcome_known'] else 'not yet known'} and the method is {'known' if compass['method_known'] else 'not yet known'}, so this is discovery. It is judged by what it learns."
            ),
            "",
        ]
    else:
        lines += ["No customer compass has been written for this model yet.", ""]
    lines += ["**The people, by what is least well served:**", ""]
    for r in chain(repo, intent):
        lines.append(f"- {r['situation']} They want: {r['statement']} (opportunity {r['opportunity']}).")

    lines += ["", "## Success brief", "", f"**Purpose:** {intent['purpose']['statement']}",
              f"**How we will know:** {out['measure']} moves from {out['baseline']} to {out['target']}, and anything from {out['tolerance_low']} to {out['tolerance_high']} counts as on target. Released {out['release_date']}, reviewed {out['review_date']}.",
              f"**Checked by:** {len(intent.get('acceptance', []))} acceptance checks, each tied to a person it serves. {len(intent.get('constraint', []))} {'constraint' if len(intent.get('constraint', [])) == 1 else 'constraints'} must never be crossed.", ""]

    from . import goals as goals_mod
    sight = goals_mod.sight_lines(repo, intent)
    if sight:
        lines += ["## Line of sight to the business", "",
                  "The chain from this outcome up to what the business is held to. Each step is a claim with a grade, and `steer goals test` checks it against the readings.", ""]
        lines += [f"- {s}" for s in sight]
        lines.append("")
    elif goals_mod.load(repo):
        lines += ["## Line of sight to the business", "", "This outcome is not in the goal tree, so nobody has said what it is worth to the business. Add it before the work is funded.", ""]

    lines += ["## Gate decisions", ""]
    for d in decisions:
        word = PLAIN[d.decision].format(target=d.target)
        why = "; ".join(d.reasons) if d.reasons else ""
        lines.append(f"- **{d.stage.capitalize()}.** {word}" + (f" {why}" if why else ""))

    res = health["residual"]
    share = "unknown" if res["share"] is None else f"{res['share']:.0%}"
    lines += ["", "## Where the model could be wrong", "",
              f"The model reads **{health['state']}**. {share} of observed demand fits no circumstance. " +
              f"Of {len(health['predictions'])} predictions, {sum(1 for p in health['predictions'] if p['status'] == 'hit')} have held, {sum(1 for p in health['predictions'] if p['status'] == 'miss')} have missed and {sum(1 for p in health['predictions'] if p['status'] == 'pending')} are not yet due.", ""]

    lines += ["## What to learn next", "", "Ranked by how much is at stake and how little first-hand evidence exists.", ""]
    situations = {c["id"]: c["situation"] for c in model.get("circumstance", [])}
    for i, g in enumerate(grounding.gaps(repo, model), 1):
        lines.append(f"{i}. {situations.get(g['circumstance'], g['circumstance'])} Next: " + (g["need"] or "covered by first-hand evidence, so nothing more is needed yet.") if True else "")
    lines.append("")
    return "\n".join(lines)
