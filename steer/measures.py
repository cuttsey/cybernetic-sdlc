"""Readings, baselines, tolerance bands and the paired guardrail check.

Each measure is judged against a baseline taken from its own history. A reading
is turned into a z score in which a positive number always means "worse", so
the same rules work for measures where lower is better and where higher is better.

Rules, applied to the end of the series (the current state of the loop):

    R1  a reading in the last three is beyond 3 sigma on the worse side   -> stop
    R2  two of the last three readings are beyond 2 sigma on the worse side -> look
    R3  four of the last five readings are beyond 1 sigma on the worse side -> look
    R4  the last eight readings are all on the worse side of the baseline   -> stop

These follow the logic of the Western Electric run rules from industrial quality control.
A hard limit on a measure (limit_max or limit_min) is an immediate stop.
"""

from __future__ import annotations

import statistics

STATE_ORDER = {"ok": 0, "look": 1, "stop": 2}


def baseline_stats(values: list[float]) -> tuple[float, float]:
    mean = statistics.fmean(values)
    sd = statistics.stdev(values) if len(values) > 1 else 0.0
    if sd <= 0:
        sd = max(abs(mean) * 0.01, 1e-9)
    return mean, sd


def fire_rules(z: list[float]) -> list[tuple[str, str, str]]:
    """Return (rule, severity, description) for every rule that fires on z."""
    fired: list[tuple[str, str, str]] = []
    if any(x > 3 for x in z[-3:]):
        fired.append(("R1", "stop", "a recent reading is more than 3 sigma on the worse side"))
    last3 = z[-3:]
    if len(last3) == 3 and sum(x > 2 for x in last3) >= 2:
        fired.append(("R2", "look", "two of the last three readings are beyond 2 sigma on the worse side"))
    last5 = z[-5:]
    if len(last5) == 5 and sum(x > 1 for x in last5) >= 4:
        fired.append(("R3", "look", "four of the last five readings are beyond 1 sigma on the worse side"))
    last8 = z[-8:]
    if len(last8) == 8 and all(x > 0 for x in last8):
        fired.append(("R4", "stop", "the last eight readings all sit on the worse side of the baseline"))
    return fired


def evaluate_measure(card: dict, rows: list[tuple[str, float]], as_of: str) -> dict:
    """Judge one flow or health measure against its own baseline."""
    rows = [r for r in rows if r[0] <= as_of]
    needed = card["baseline_points"]
    result = {
        "id": card["id"],
        "kind": card["kind"],
        "unit": card.get("unit", ""),
        "direction": card["direction"],
        "state": "ok",
        "reasons": [],
        "rules": [],
        "shift_better": False,
        "guardrail": card.get("guardrail"),
        "owner": card.get("owner", ""),
        "on_breach": card.get("on_breach", ""),
    }
    if len(rows) < needed:
        result["state"] = "look"
        result["reasons"].append(f"only {len(rows)} of {needed} baseline readings exist")
        return result

    base = [v for _, v in rows[:needed]]
    current = [v for _, v in rows[needed:]]
    mean, sd = baseline_stats(base)
    result.update(mean=mean, sd=sd, n_current=len(current), latest=rows[-1][1], latest_date=rows[-1][0])
    if not current:
        result["reasons"].append("no readings after the baseline window yet")
        return result

    sign = 1 if card["direction"] == "lower_better" else -1
    worse = [sign * (v - mean) / sd for v in current]
    result["latest_worse_z"] = worse[-1]

    state = "ok"
    for rule, severity, text in fire_rules(worse):
        result["rules"].append(rule)
        result["reasons"].append(f"{rule}: {text}")
        if STATE_ORDER[severity] > STATE_ORDER[state]:
            state = severity

    better_rules = [r for r in fire_rules([-x for x in worse]) if r[0] != "R1"]
    result["shift_better"] = bool(better_rules)

    if "limit_max" in card and any(v > card["limit_max"] for v in current):
        state = "stop"
        result["reasons"].append(f"hard limit exceeded: a reading is above {card['limit_max']}")
    if "limit_min" in card and any(v < card["limit_min"] for v in current):
        state = "stop"
        result["reasons"].append(f"hard limit exceeded: a reading is below {card['limit_min']}")

    result["state"] = state
    return result


def evaluate_outcome(intent: dict, card: dict, rows: list[tuple[str, float]], as_of: str) -> dict:
    """Compare the outcome reading with its target at the review date."""
    out = intent["outcome"]
    since_release = [r for r in rows if out["release_date"] <= r[0] <= as_of]
    result = {
        "id": card["id"],
        "baseline": out["baseline"],
        "target": out["target"],
        "tolerance": (out["tolerance_low"], out["tolerance_high"]),
        "review_date": out["review_date"],
        "status": "no_reading",
        "value": None,
        "date": None,
    }
    if not since_release:
        return result
    date, value = since_release[-1]
    low, high = out["tolerance_low"], out["tolerance_high"]
    if card["direction"] == "lower_better":
        status = "exceeded" if value < low else "met" if value <= high else "not_met"
    else:
        status = "exceeded" if value > high else "met" if value >= low else "not_met"
    if as_of < out["review_date"]:
        status = "not_due"
    result.update(status=status, value=value, date=date)
    result["change_vs_baseline_pct"] = round(100 * (value - out["baseline"]) / out["baseline"], 1)
    return result


def evaluate_intent_measures(repo, intent: dict) -> dict:
    """Evaluate every measure of an intent, including the paired guardrail check.

    A flow measure that has improved while its guardrail has slipped is a
    suspected case of gaming the measure, and is raised to stop.
    """
    results: dict[str, dict] = {}
    outcome = None
    for mid in intent.get("measures", []):
        card = repo.measure_card(mid)
        rows = repo.series(card)
        if card["kind"] == "outcome":
            outcome = evaluate_outcome(intent, card, rows, repo.as_of)
        else:
            results[mid] = evaluate_measure(card, rows, repo.as_of)

    for res in results.values():
        guard = res.get("guardrail")
        if res["kind"] == "flow" and guard in results:
            if res["shift_better"] and results[guard]["state"] != "ok":
                res["state"] = "stop"
                res["gaming_suspected"] = True
                res["reasons"].append(
                    f"gaming suspected: this reading improved while its guardrail {guard} is {results[guard]['state']}"
                )
    return {"measures": results, "outcome": outcome}
