"""Plain text and Markdown output for the command line and reports/."""

from __future__ import annotations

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
