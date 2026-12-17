"""Validation: are the goals, measures and exit cards complete enough to steer by?"""

from __future__ import annotations

import re

from .behaviour import validate_intent_against_model, validate_model
from .util import load_json, load_toml

KINDS = {"outcome", "flow", "health"}
DIRECTIONS = {"lower_better", "higher_better"}
PLACEHOLDER = re.compile(r"<[^<>\n]+>")


def _walk_strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _walk_strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _walk_strings(item)


def validate_intent(repo, intent: dict) -> list[str]:
    """Check an intent file against the goal ladder. Returns a list of problems."""
    problems: list[str] = []
    iid = intent.get("id", "?")

    for key in ("id", "title", "status", "owner", "risk_class"):
        if not intent.get(key):
            problems.append(f"{iid}: missing '{key}'")
    if intent.get("status") not in {"draft", "accepted", "closed"}:
        problems.append(f"{iid}: status must be draft, accepted or closed")
    if not str(intent.get("owner", "")).startswith("human:"):
        problems.append(f"{iid}: the owner must be a human (human:<name>)")
    try:
        if intent.get("risk_class") not in repo.policy().get("risk", {}):
            problems.append(f"{iid}: risk_class is not defined in policy/autonomy.toml")
    except FileNotFoundError:
        problems.append("policy/autonomy.toml is missing")

    # rung 1: purpose
    purpose = intent.get("purpose", {}).get("statement", "")
    if not purpose.strip():
        problems.append(f"{iid}: purpose.statement is empty")
    elif re.search(r"\d", purpose):
        problems.append(f"{iid}: the purpose should contain no numbers; put them in the outcome")

    # rung 2: outcome
    out = intent.get("outcome", {})
    for key in ("measure", "baseline", "target", "tolerance_low", "tolerance_high", "release_date", "review_date"):
        if key not in out:
            problems.append(f"{iid}: outcome.{key} is missing")
    if all(k in out for k in ("target", "tolerance_low", "tolerance_high")):
        if not out["tolerance_low"] <= out["target"] <= out["tolerance_high"]:
            problems.append(f"{iid}: the target must sit inside the tolerance range")
    if "release_date" in out and "review_date" in out and out["review_date"] <= out["release_date"]:
        problems.append(f"{iid}: review_date must be after release_date")

    # rung 3: acceptance
    acceptance = intent.get("acceptance", [])
    if not acceptance:
        problems.append(f"{iid}: at least one acceptance check is required")
    for item in acceptance:
        if not re.fullmatch(r"AC-\d+", item.get("id", "")):
            problems.append(f"{iid}: acceptance ids look like AC-1, got '{item.get('id')}'")
        if not item.get("description", "").strip():
            problems.append(f"{iid}: {item.get('id')} has no description")

    # rung 4: constraint
    constraints = intent.get("constraint", [])
    if not constraints:
        problems.append(f"{iid}: at least one constraint is required")
    for item in constraints:
        if not re.fullmatch(r"C-\d+", item.get("id", "")):
            problems.append(f"{iid}: constraint ids look like C-1, got '{item.get('id')}'")

    if not intent.get("scope", {}).get("allow"):
        problems.append(f"{iid}: scope.allow is empty, so no agent may change anything")
    if not intent.get("checks", {}).get("sources"):
        problems.append(f"{iid}: checks.sources is empty, so test evidence cannot be tied to the code")

    # the ladder starts with people: trace back to the behaviour model
    problems += validate_intent_against_model(repo, intent)

    # measures
    listed = intent.get("measures", [])
    outcome_cards, flow_cards, health_cards = [], [], []
    for mid in listed:
        try:
            card = repo.measure_card(mid)
        except KeyError:
            problems.append(f"{iid}: measure '{mid}' has no card in measures/")
            continue
        {"outcome": outcome_cards, "flow": flow_cards, "health": health_cards}.get(card.get("kind"), []).append(card)
    if len(outcome_cards) != 1:
        problems.append(f"{iid}: exactly one outcome measure is required, found {len(outcome_cards)}")
    elif out.get("measure") and outcome_cards[0]["id"] != out["measure"]:
        problems.append(f"{iid}: outcome.measure does not match the outcome card in the measure list")
    if not health_cards:
        problems.append(f"{iid}: at least one health measure is required as a guardrail")
    for card in flow_cards:
        guard = card.get("guardrail")
        if not guard:
            problems.append(f"{card['id']}: a flow measure needs a paired guardrail")
        elif guard not in listed:
            problems.append(f"{card['id']}: guardrail {guard} is not in the intent's measure list")
    if not 3 <= len(listed) <= 5:
        problems.append(f"{iid}: use three to five measures, found {len(listed)}")

    for text in _walk_strings(intent):
        if PLACEHOLDER.search(text):
            problems.append(f"{iid}: unresolved placeholder in '{text[:50]}'")
            break
    return problems


def validate_measure_card(repo, card: dict, filename: str) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    mid = card.get("id", "?")
    if f"{mid}.toml" != filename:
        errors.append(f"{filename}: the file name must match the id '{mid}'")
    for key in ("question", "kind", "unit", "direction", "source", "owner", "cadence", "on_breach", "review_by"):
        if not card.get(key):
            errors.append(f"{mid}: missing '{key}'")
    if card.get("kind") not in KINDS:
        errors.append(f"{mid}: kind must be one of {sorted(KINDS)}")
    if card.get("direction") not in DIRECTIONS:
        errors.append(f"{mid}: direction must be one of {sorted(DIRECTIONS)}")
    if not isinstance(card.get("baseline_points"), int) or card.get("baseline_points", 0) < 2:
        errors.append(f"{mid}: baseline_points must be an integer of at least 2")
    if card.get("source") and not repo.exists(card["source"]):
        errors.append(f"{mid}: source file {card['source']} does not exist")
    if card.get("review_by") and card["review_by"] < repo.as_of:
        warnings.append(f"{mid}: review_by {card['review_by']} has passed; review or retire this measure")
    return errors, warnings


def validate_stage_card(card: dict, filename: str) -> list[str]:
    errors = []
    name = card.get("stage", "?")
    if f"{name}.toml" != filename:
        errors.append(f"{filename}: the file name must match the stage '{name}'")
    for key in ("order", "goal", "evidence", "checker_kinds", "return_to", "max_attempts", "escalate_to", "pass"):
        if key not in card:
            errors.append(f"stage {name}: missing '{key}'")
    for item in card.get("pass", []):
        if "kind" not in item:
            errors.append(f"stage {name}: a pass level has no kind")
    return errors


def validate_repo(repo) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    ids = set()

    for path in repo.intent_files():
        data = load_toml(path)
        if data.get("id") in ids:
            errors.append(f"duplicate intent id {data.get('id')}")
        ids.add(data.get("id"))
        if data.get("status") == "closed":
            continue
        errors += validate_intent(repo, data)

    model_ids = set()
    for path in repo.model_files():
        data = load_toml(path)
        if data.get("id") in model_ids:
            errors.append(f"duplicate model id {data.get('id')}")
        model_ids.add(data.get("id"))
        e, w = validate_model(repo, data, path.name)
        errors += e
        warnings += w

    for path in sorted((repo.root / "measures").glob("*.toml")):
        e, w = validate_measure_card(repo, load_toml(path), path.name)
        errors += e
        warnings += w

    from . import connect as connect_mod, goals as goals_mod
    e, w = connect_mod.validate(repo)
    errors += e
    warnings += w
    e, w = goals_mod.validate(repo)
    errors += e
    warnings += w

    stage_names = []
    for path in sorted((repo.root / "stages").glob("*.toml")):
        card = load_toml(path)
        errors += validate_stage_card(card, path.name)
        stage_names.append(card.get("stage"))
    for path in sorted((repo.root / "stages").glob("*.toml")):
        card = load_toml(path)
        if card.get("return_to") not in stage_names:
            errors.append(f"stage {card.get('stage')}: return_to '{card.get('return_to')}' is not a stage")

    for path in sorted((repo.root / "evidence").glob("*/*.json")):
        try:
            load_json(path)
        except ValueError as exc:
            errors.append(f"{path.relative_to(repo.root)}: not valid JSON ({exc})")
    return errors, warnings
