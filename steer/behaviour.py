"""The behaviour model: the customer side of the loop, and the start of the goal ladder.

Work is steered backwards from what people want. A model file records, for each
circumstance people are in, the outcomes they want (in their words), the behaviour
that would show those outcomes being met, and the predictions we are willing to be
wrong about. An intent must trace to it, rung by rung:

    desired outcome  ->  behaviour  ->  outcome measure  ->  acceptance check

The model is judged in the same way as every other standard:

    residual     the share of observed demand that no circumstance in the model accounts for
    predictions  what the model said would happen, set against what did
    attenuation  what the team chose to merge or ignore, with an owner and a review date
    limits       the worst acceptable reading for each circumstance, so that an average cannot hide a group

Standard library only.
"""

from __future__ import annotations

import csv
import operator
import re

OPS = {"==": operator.eq, "<=": operator.le, ">=": operator.ge, "<": operator.lt, ">": operator.gt}
PLACEHOLDER = re.compile(r"<[^<>\n]+>")
DIRECTIONS = {"lower_better", "higher_better"}
STATE_ORDER = {"ok": 0, "look": 1, "stop": 2}


def opportunity(importance: int, satisfaction: int) -> int:
    """Ulwick's opportunity score: importance plus any shortfall of satisfaction against it."""
    return importance + max(importance - satisfaction, 0)


def read_rows(path) -> list[tuple[str, str, float]]:
    """Read a three column CSV (date,circumstance,value)."""
    rows: list[tuple[str, str, float]] = []
    with open(path, newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if not row.get("date") or row.get("value") in (None, ""):
                continue
            rows.append((row["date"].strip(), row["circumstance"].strip(), float(row["value"])))
    rows.sort(key=lambda r: (r[0], r[1]))
    return rows


def _by_id(items) -> dict:
    return {item.get("id"): item for item in items}


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)


# the customer compass ----------------------------------------------------------


def compass_mode(model: dict) -> str:
    """Name the corner before planning. Only when the outcome and the method are both known is the work a recipe.

    Anywhere else it is discovery, and discovery is judged by what it learns, not by a date.
    """
    compass = model.get("compass") or {}
    return "recipe" if compass.get("outcome_known") is True and compass.get("method_known") is True else "discovery"


# validation --------------------------------------------------------------------


def validate_model(repo, model: dict, filename: str) -> tuple[list[str], list[str]]:
    """Check a model file for completeness. Returns (errors, warnings)."""
    errors: list[str] = []
    warnings: list[str] = []
    mid = model.get("id", "?")

    if not filename.startswith(f"{mid}-") and filename != f"{mid}.toml":
        errors.append(f"{filename}: the file name must start with the id '{mid}'")
    for key in ("id", "title", "status", "owner", "demand"):
        if not model.get(key):
            errors.append(f"{mid}: missing '{key}'")
    if model.get("status") not in {"draft", "accepted", "retired"}:
        errors.append(f"{mid}: status must be draft, accepted or retired")
    if not str(model.get("owner", "")).startswith("human:"):
        errors.append(f"{mid}: the owner must be a human (human:<name>)")
    if model.get("demand") and not repo.exists(model["demand"]):
        errors.append(f"{mid}: demand file {model['demand']} does not exist")

    health = model.get("health", {})
    for key in ("residual_look", "residual_stop"):
        if not isinstance(health.get(key), (int, float)):
            errors.append(f"{mid}: health.{key} is missing")
    if all(isinstance(health.get(k), (int, float)) for k in ("residual_look", "residual_stop")):
        if not 0 < health["residual_look"] < health["residual_stop"] <= 1:
            errors.append(f"{mid}: residual_look must be above 0 and below residual_stop, which cannot exceed 1")

    # grounding: evidence must point at real raw material and real quotations
    from . import grounding
    errors += grounding.model_errors(repo, model)
    if not model.get("evidence"):
        warnings.append(f"{mid}: no [[evidence]] entries, so no claim in the model is traced to anything a person said or did")

    # actors
    actors = _by_id(model.get("actor", []))
    for a in model.get("actor", []):
        if not re.fullmatch(r"A-\d+", a.get("id", "")):
            errors.append(f"{mid}: actor ids look like A-1, got '{a.get('id')}'")
        if a.get("kind") not in {"served", "serving"}:
            errors.append(f"{mid}: {a.get('id')} kind must be served or serving")
        if not a.get("name", "").strip():
            errors.append(f"{mid}: {a.get('id')} has no name")
    if not any(a.get("kind") == "served" for a in actors.values()):
        errors.append(f"{mid}: at least one served actor (the people the software is for) is required")
    if not any(a.get("kind") == "serving" for a in actors.values()):
        warnings.append(f"{mid}: no serving actor; the people who serve are part of the system too")

    # the customer compass: vision, outcome and customer, and whether the outcome and method are known
    compass = model.get("compass")
    if compass is None:
        text = f"{mid}: no [compass]. Name the vision, the outcome and the customer, and say whether the outcome and the method are known, before planning"
        (errors if model.get("status") == "accepted" else warnings).append(text)
    else:
        for key in ("vision", "outcome"):
            if not str(compass.get(key, "")).strip():
                errors.append(f"{mid}: compass.{key} is empty")
        cust = actors.get(compass.get("customer"))
        if cust is None or cust.get("kind") != "served":
            errors.append(f"{mid}: compass.customer must name a served actor in the model")
        for key in ("outcome_known", "method_known"):
            if not isinstance(compass.get(key), bool):
                errors.append(f"{mid}: compass.{key} must be true or false")

    # circumstances
    circs = _by_id(model.get("circumstance", []))
    if not circs:
        errors.append(f"{mid}: at least one circumstance is required")
    for c in circs.values():
        cid = c.get("id", "?")
        if not re.fullmatch(r"CIR-\d+", cid):
            errors.append(f"{mid}: circumstance ids look like CIR-1, got '{cid}'")
        if c.get("actor") not in actors:
            errors.append(f"{mid}: {cid} names an actor that is not in the model")
        if not c.get("situation", "").strip():
            errors.append(f"{mid}: {cid} has no situation")

    # desired outcomes
    dos = _by_id(model.get("desired_outcome", []))
    if not dos:
        errors.append(f"{mid}: at least one desired outcome is required")
    for d in dos.values():
        did = d.get("id", "?")
        if not re.fullmatch(r"DO-\d+", did):
            errors.append(f"{mid}: desired outcome ids look like DO-1, got '{did}'")
        if d.get("circumstance") not in circs:
            errors.append(f"{mid}: {did} names a circumstance that is not in the model")
        statement = d.get("statement", "")
        if not statement.strip():
            errors.append(f"{mid}: {did} has no statement")
        elif re.search(r"\d", statement):
            errors.append(f"{mid}: {did} should be in the person's words, with no numbers")
        for key in ("importance", "satisfaction"):
            value = d.get(key)
            if not isinstance(value, int) or not 1 <= value <= 10:
                errors.append(f"{mid}: {did} {key} must be a whole number from 1 to 10")
        if not d.get("source", "").strip():
            errors.append(f"{mid}: {did} needs a source: where do we know this from?")

    # behaviours
    behaviours = _by_id(model.get("behaviour", []))
    for b in behaviours.values():
        bid = b.get("id", "?")
        if not re.fullmatch(r"B-\d+", bid):
            errors.append(f"{mid}: behaviour ids look like B-1, got '{bid}'")
        if not b.get("target", "").strip():
            errors.append(f"{mid}: {bid} has no target behaviour")
        if not b.get("serves"):
            errors.append(f"{mid}: {bid} serves no desired outcome")
        for ref in b.get("serves", []):
            if ref not in dos:
                errors.append(f"{mid}: {bid} serves unknown outcome {ref}")
        if b.get("measure"):
            try:
                repo.measure_card(b["measure"])
            except KeyError:
                errors.append(f"{mid}: {bid} names measure {b['measure']}, which has no card")
        elif not b.get("reading"):
            errors.append(f"{mid}: {bid} needs a measure card or a reading file")
        if b.get("reading") and not repo.exists(b["reading"]):
            errors.append(f"{mid}: {bid} reading file {b['reading']} does not exist")
        if b.get("limits"):
            if not b.get("reading"):
                errors.append(f"{mid}: {bid} has limits, so it needs a reading file by circumstance")
            if b.get("direction") not in DIRECTIONS:
                errors.append(f"{mid}: {bid} direction must be one of {sorted(DIRECTIONS)}")
            for ref in b["limits"]:
                if ref not in circs:
                    errors.append(f"{mid}: {bid} sets a limit for unknown circumstance {ref}")
    served_by_a_behaviour = {ref for b in behaviours.values() for ref in b.get("serves", [])}
    for did in dos:
        if did not in served_by_a_behaviour:
            errors.append(f"{mid}: {did} has no behaviour that would show it being met")

    # every circumstance is watched
    limited = {c for b in behaviours.values() for c in (b.get("limits") or {})}
    for cid, c in circs.items():
        watcher = c.get("watched_by")
        if cid in limited:
            continue
        if watcher in behaviours:
            continue
        errors.append(f"{mid}: {cid} is not watched: give it a limit in a behaviour, or name one in watched_by")

    # predictions
    for p in model.get("prediction", []):
        pid = p.get("id", "?")
        if not re.fullmatch(r"P-\d+", pid):
            errors.append(f"{mid}: prediction ids look like P-1, got '{pid}'")
        b = behaviours.get(p.get("behaviour"))
        if b is None or not b.get("reading"):
            errors.append(f"{mid}: {pid} must name a behaviour that has a reading file")
        if p.get("circumstance") not in circs:
            errors.append(f"{mid}: {pid} names a circumstance that is not in the model")
        if p.get("op") not in OPS or not isinstance(p.get("value"), (int, float)):
            errors.append(f"{mid}: {pid} needs an op ({', '.join(OPS)}) and a numeric value")
        if not p.get("due"):
            errors.append(f"{mid}: {pid} needs a due date")
        if not p.get("if", "").strip() or not p.get("then", "").strip():
            errors.append(f"{mid}: {pid} needs an 'if' and a 'then'")

    # attenuations and trade-offs: choices that must have an owner and a review date
    for kind, items in (("attenuation", model.get("attenuation", [])), ("tradeoff", model.get("tradeoff", []))):
        for item in items:
            iid = item.get("id", "?")
            if not str(item.get("decided_by", "")).startswith("human:"):
                errors.append(f"{mid}: {iid} must be decided by a human (human:<name>)")
            if not item.get("review_by"):
                errors.append(f"{mid}: {iid} needs a review_by date")
            elif item["review_by"] < repo.as_of:
                warnings.append(f"{mid}: {iid} review_by {item['review_by']} has passed")
    for a in model.get("attenuation", []):
        if a.get("into") not in circs:
            errors.append(f"{mid}: {a.get('id')} merges into a circumstance that is not in the model")
        if not a.get("merged") or not a.get("reason", "").strip():
            errors.append(f"{mid}: {a.get('id')} needs what was merged and why")
    for t in model.get("tradeoff", []):
        refs = t.get("between", [])
        if len(refs) < 2 or any(r not in dos for r in refs):
            errors.append(f"{mid}: {t.get('id')} must set two or more known desired outcomes against each other")
        if not t.get("decision", "").strip():
            errors.append(f"{mid}: {t.get('id')} records no decision")

    for text in _strings(model):
        if PLACEHOLDER.search(text):
            errors.append(f"{mid}: unresolved placeholder in '{text[:50]}'")
            break
    return errors, warnings


def validate_intent_against_model(repo, intent: dict) -> list[str]:
    """Check that an intent traces back, rung by rung, to the behaviour model."""
    problems: list[str] = []
    iid = intent.get("id", "?")
    mid = intent.get("model")
    if not mid:
        return [f"{iid}: 'model' is missing. Start from the people: name the behaviour model this work serves"]
    try:
        model = repo.model(mid)
    except KeyError:
        return [f"{iid}: model '{mid}' has no file in models/"]

    dos = _by_id(model.get("desired_outcome", []))
    behaviours = _by_id(model.get("behaviour", []))
    actors = _by_id(model.get("actor", []))

    served = intent.get("purpose", {}).get("serves", [])
    if not served:
        problems.append(f"{iid}: purpose.serves must list the desired outcomes this work is for")
    for ref in served:
        if ref not in dos:
            problems.append(f"{iid}: purpose serves {ref}, which is not a desired outcome in {mid}")

    behaviour = intent.get("outcome", {}).get("behaviour")
    if behaviour not in behaviours:
        problems.append(f"{iid}: outcome.behaviour must name a behaviour in {mid}")
    else:
        b = behaviours[behaviour]
        if b.get("measure") != intent.get("outcome", {}).get("measure"):
            problems.append(f"{iid}: outcome.measure is not the measure of behaviour {behaviour}")
        if served and not set(b.get("serves", [])) & set(served):
            problems.append(f"{iid}: behaviour {behaviour} does not serve any outcome the purpose serves")

    covered: set[str] = set()
    for a in intent.get("acceptance", []):
        serves, protects = a.get("serves", []), a.get("protects", [])
        if not serves and not protects:
            problems.append(f"{iid}: {a.get('id')} serves no desired outcome and protects no one. Remove it, or say whose outcome it is for")
        for ref in serves:
            if ref not in served:
                problems.append(f"{iid}: {a.get('id')} serves {ref}, which the purpose does not serve")
            covered.add(ref)
        for ref in protects:
            if ref not in dos and ref not in actors:
                problems.append(f"{iid}: {a.get('id')} protects {ref}, which is not in {mid}")
            covered.add(ref)
    for c in intent.get("constraint", []):
        refs = c.get("protects", [])
        if not refs:
            problems.append(f"{iid}: {c.get('id')} protects no actor or outcome")
        for ref in refs:
            if ref not in dos and ref not in actors:
                problems.append(f"{iid}: {c.get('id')} protects {ref}, which is not in {mid}")
            covered.add(ref)
    for ref in served:
        if ref in dos and ref not in covered:
            problems.append(f"{iid}: no acceptance check or constraint covers {ref}")
    return problems


# evaluation --------------------------------------------------------------------


def evaluate_limits(repo, model: dict) -> list[dict]:
    """The latest reading for each circumstance, against the worst acceptable value."""
    out: list[dict] = []
    for b in model.get("behaviour", []):
        limits = b.get("limits")
        if not limits:
            continue
        rows = [r for r in repo.rows(b["reading"]) if r[0] <= repo.as_of]
        for circ, limit in limits.items():
            mine = [r for r in rows if r[1] == circ]
            item = {"behaviour": b["id"], "circumstance": circ, "limit": limit, "direction": b["direction"],
                    "unit": b.get("unit", ""), "value": None, "date": None, "status": "no_reading"}
            if mine:
                date, _, value = mine[-1]
                worse = value < limit if b["direction"] == "higher_better" else value > limit
                item.update(value=value, date=date, status="beyond_limit" if worse else "ok")
            out.append(item)
    return out


def evaluate_predictions(repo, model: dict) -> list[dict]:
    behaviours = _by_id(model.get("behaviour", []))
    out: list[dict] = []
    for p in model.get("prediction", []):
        item = {"id": p["id"], "circumstance": p["circumstance"], "op": p["op"], "expected": p["value"],
                "due": p["due"], "status": "pending", "value": None, "if": p["if"], "then": p["then"]}
        if p["due"] <= repo.as_of:
            rows = [r for r in repo.rows(behaviours[p["behaviour"]]["reading"])
                    if r[1] == p["circumstance"] and r[0] <= p["due"]]
            if rows:
                value = rows[-1][2]
                item.update(value=value, status="hit" if OPS[p["op"]](value, p["value"]) else "miss")
        out.append(item)
    return out


def evaluate_model(repo, model: dict) -> dict:
    """Judge the model itself: does it still account for what people are doing?"""
    health = model["health"]
    circ_ids = {c["id"] for c in model.get("circumstance", [])}
    state = "ok"
    reasons: list[str] = []

    def raise_to(level: str, text: str) -> None:
        nonlocal state
        reasons.append(text)
        if STATE_ORDER[level] > STATE_ORDER[state]:
            state = level

    rows = [r for r in repo.rows(model["demand"]) if r[0] <= repo.as_of]
    residual = {"date": None, "share": None, "total": 0}
    if not rows:
        raise_to("look", "no demand data, so the model cannot be checked against what people are doing")
    else:
        latest = rows[-1][0]
        window = [r for r in rows if r[0] == latest]
        total = sum(v for _, _, v in window)
        unmapped = sum(v for _, c, v in window if c not in circ_ids)
        share = unmapped / total if total else 0.0
        residual = {"date": latest, "share": share, "total": total}
        if share > health["residual_stop"]:
            raise_to("stop", f"{share:.0%} of observed demand on {latest} is not accounted for by any circumstance (stop above {health['residual_stop']:.0%})")
        elif share > health["residual_look"]:
            raise_to("look", f"{share:.0%} of observed demand on {latest} is not accounted for by any circumstance (look above {health['residual_look']:.0%})")

    predictions = evaluate_predictions(repo, model)
    hits = sum(1 for p in predictions if p["status"] == "hit")
    misses = [p for p in predictions if p["status"] == "miss"]
    resolved = hits + len(misses)
    for p in misses:
        raise_to("look", f"{p['id']} missed: {p['circumstance']} read {p['value']}, the model expected {p['op']} {p['expected']}")
    if resolved >= 3 and hits / resolved < 0.5:
        raise_to("stop", f"only {hits} of {resolved} predictions held: the model is not predicting this system")

    for kind in ("attenuation", "tradeoff"):
        for item in model.get(kind, []):
            if item["review_by"] < repo.as_of:
                raise_to("look", f"{item['id']} is overdue for review (due {item['review_by']})")

    merged = sum(len(a["merged"]) for a in model.get("attenuation", []))
    return {
        "id": model["id"],
        "state": state,
        "reasons": reasons,
        "residual": residual,
        "predictions": predictions,
        "hits": hits,
        "resolved": resolved,
        "variety": {"distinguished": len(circ_ids), "merged": merged},
    }


# the backward chain ------------------------------------------------------------


def chain(repo, intent: dict) -> list[dict]:
    """For each desired outcome the intent serves: who, what they want, what shows it, what checks it."""
    model = repo.model(intent["model"])
    dos = _by_id(model.get("desired_outcome", []))
    circs = _by_id(model.get("circumstance", []))
    actors = _by_id(model.get("actor", []))
    rows = []
    for ref in intent.get("purpose", {}).get("serves", []):
        d = dos.get(ref)
        if d is None:
            continue
        circ = circs.get(d["circumstance"], {})
        rows.append({
            "id": ref,
            "actor": actors.get(circ.get("actor"), {}).get("name", "?"),
            "circumstance": circ.get("id", "?"),
            "situation": circ.get("situation", ""),
            "statement": d["statement"],
            "importance": d["importance"],
            "satisfaction": d["satisfaction"],
            "opportunity": opportunity(d["importance"], d["satisfaction"]),
            "behaviours": [b["id"] for b in model.get("behaviour", []) if ref in b.get("serves", [])],
            "checks": [a["id"] for a in intent.get("acceptance", []) if ref in a.get("serves", [])]
            + [c["id"] for c in intent.get("constraint", []) if ref in c.get("protects", [])],
        })
    return sorted(rows, key=lambda r: -r["opportunity"])
