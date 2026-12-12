"""An observation brief: what a person should look for when they go and see.

An agent can prepare it. Only a person can go, and only that person records what they saw.
"""

from __future__ import annotations

from . import grounding
from .behaviour import opportunity

OPPOSITE = {">=": "below", "<=": "above", ">": "at or below", "<": "at or above", "==": "different from"}


def build(repo, model: dict, circumstance: str) -> str:
    circ = next((c for c in model.get("circumstance", []) if c["id"] == circumstance), None)
    if circ is None:
        raise KeyError(f"{circumstance} is not in {model['id']}")
    actor = next((a for a in model.get("actor", []) if a["id"] == circ["actor"]), {"name": "?", "kind": "served"})
    dos = [d for d in model.get("desired_outcome", []) if d["circumstance"] == circumstance]
    raw = grounding.items(repo)
    a = next(r for r in grounding.assess(repo, model)["rows"] if r["circumstance"] == circumstance)
    lines = [
        f"# Observation brief: {circumstance}, {model['id']}",
        "",
        f"Prepared {repo.as_of} for a person to use. The agent that prepared this cannot go, and cannot record the visit.",
        "",
        "## The situation, in their words",
        f"{actor['name']} ({actor['kind']}): {circ['situation']}",
        "",
        "## What the model believes",
    ]
    for d in dos:
        lines.append(f"- {d['id']}: {d['statement']} Importance {d['importance']}, satisfaction {d['satisfaction']}, opportunity {opportunity(d['importance'], d['satisfaction'])}.")
    lines += ["", "## What we already have", f"Best grade: {a['best']}. Newest evidence: {a['newest'] or 'none'}."]
    for rid in a["items"]:
        item = raw[rid]
        lines.append(f"- {rid}: {item['kind']}, {item['source']}, captured {item['captured']}")
    if not a["items"]:
        lines.append("- Nothing yet.")
    lines += ["", "## What would show the model is wrong"]
    preds = [p for p in model.get("prediction", []) if p["circumstance"] == circumstance]
    for p in preds:
        lines.append(f"- {p['id']}: the model says that if {p['if']}, {p['then']}. Look for people for whom that is not so.")
    for b in model.get("behaviour", []):
        if circumstance in b.get("limits", {}):
            lines.append(f"- {b['id']}: the worst acceptable reading is {b['limits'][circumstance]} ({b['unit']}). Watch for the moments that would push people past it.")
    if not preds:
        lines.append("- The model makes no prediction here. Write down what you would expect to see before you go.")
    place = "at the colleague's desk with the real tools open and a real call, case or task in front of them" if actor["kind"] == "serving" else "where they do this: at home, in a branch, on the phone or in the app, at the moment it happens"
    lines += [
        "",
        "## Where to go",
        f"Go {place}. Visit more than once, and do not rely on one person. If you wrote the model, take someone who did not.",
        "",
        "## What to do there",
        "1. Watch before you ask. Write down what happens in order, with times, before you interpret it.",
        "2. Stay until you have seen something you did not expect.",
        "3. Write what people said word for word, and mark your own words as yours.",
        "4. At the spot, ask why up to five times about anything that surprised you, about the real case in front of you and never in general.",
        "5. Ask about the last time, not the usual time and never the imagined time.",
        "6. Do not describe or pitch anything we are building.",
        "7. Record where the model was wrong or silent. A visit that confirms everything has probably not looked hard enough.",
        "",
        "## Afterwards",
        "Write the notes with templates/observation.md, then record them yourself:",
        "",
        "    python3 -m steer raw add observation notes.md --source \"<where>\" --captured <date> --privacy <redacted|consented> --by human:<you> --observed-by human:<you>",
        "",
    ]
    return "\n".join(lines)
