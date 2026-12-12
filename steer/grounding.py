"""Grounding: how close to the customer is what the model says?

Go and see for yourself. An agent cannot be at the customer's side, so the engine measures how
near each claim sits to something a real person said, did or was watched doing, and refuses a model
whose claims all rest on someone else's summary.

Raw material goes into raw/ through `steer raw add`, which records a hash. A model cites it with an
[[evidence]] entry holding a verbatim quote, and the engine checks the quote really is in the file.
The grade of each item comes from its kind, never from what a producer says about it:

    observed  a named person watched or listened, and recorded it (kind observation)
    recorded  an unprocessed artefact of a real person: transcript, ticket, replay, events, recording
    walked    an agent used the real product and logged what it met (kind walk): the place, not the customer
    reported  somebody's summary or study (kind report)

Simulated participants are never evidence. They are rehearsal, and the store refuses them.
"""

from __future__ import annotations

import datetime
import re
import shutil
from pathlib import Path

from .util import load_toml, sha256_file

INDEX = "raw/INDEX.toml"
KIND_GRADE = {
    "observation": "observed",
    "transcript": "recorded",
    "ticket": "recorded",
    "replay": "recorded",
    "events": "recorded",
    "recording": "recorded",
    "walk": "walked",
    "report": "reported",
}
REFUSED = {"simulation", "simulated", "synthetic", "persona", "synthetic-user"}
RANK = {"none": 0, "reported": 1, "walked": 2, "recorded": 3, "observed": 4}
TEXT_SUFFIXES = {".txt", ".md", ".csv", ".tsv", ".json", ".log", ".vtt", ".srt"}
PRIVACY = {"consented", "redacted", "no-personal-data"}
FIRST_HAND = RANK["recorded"]  # a walk shows the place, so only a real person's recorded words or actions count


OBSERVATION_SECTIONS = ["Where and when", "What I saw", "What I heard", "What surprised me", "Where the model was wrong or silent"]
WALK_SECTIONS = ["Environment", "Walked as", "Steps", "Friction", "What this cannot tell us"]


def _sections(text: str) -> dict[str, str]:
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    out: dict[str, str] = {}
    current = None
    for line in text.splitlines():
        m = re.match(r"##\s+(.*\S)\s*$", line)
        if m:
            current = m.group(1)
            out[current] = ""
        elif current is not None:
            out[current] += line + "\n"
    return out


def template_problems(kind: str, text: str) -> list[str]:
    """Observations and walks must follow their template, with every section written."""
    need = {"observation": OBSERVATION_SECTIONS, "walk": WALK_SECTIONS}.get(kind)
    if not need:
        return []
    got = _sections(text)
    problems = [f"section '{s}' is missing or empty" for s in need if len(got.get(s, "").strip()) < 20]
    if kind == "walk":
        for line, label in (("real customer data used", "Real customer data used"), ("submitted real transactions", "Submitted real transactions")):
            m = re.search(rf"^{line}:\s*(\w+)", text, flags=re.I | re.M)
            if not m:
                problems.append(f"the walk log must state '{label}: no'")
            elif m.group(1).lower() != "no":
                problems.append(f"a walk may not use real customer data or submit real transactions ({label}: {m.group(1)})")
    return problems


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _days(a: str, b: str) -> int:
    return (datetime.date.fromisoformat(a) - datetime.date.fromisoformat(b)).days


def items(repo) -> dict[str, dict]:
    path = repo.path(INDEX)
    if not path.exists():
        return {}
    data = load_toml(path)
    return {i["id"]: i for i in data.get("item", []) if "id" in i}


def grade_of(item: dict | None) -> str:
    return KIND_GRADE.get((item or {}).get("kind"), "none")


def item_text(repo, item: dict) -> str | None:
    path = repo.path(item["path"])
    if path.suffix.lower() not in TEXT_SUFFIXES or not path.exists():
        return None
    return path.read_text(encoding="utf-8", errors="replace")


def verify_raw(repo) -> list[str]:
    """Integrity of the raw store: files present, hashes unchanged, observations by people."""
    problems = []
    for item in items(repo).values():
        rid = item["id"]
        if item.get("kind") not in KIND_GRADE:
            problems.append(f"{rid}: kind must be one of {', '.join(KIND_GRADE)}")
        path = repo.path(item.get("path", ""))
        if not path.exists():
            problems.append(f"{rid}: file {item.get('path')} is missing")
        elif sha256_file(path) != item.get("sha256"):
            problems.append(f"{rid}: {item['path']} has changed since it was added, and raw material is never edited")
        if item.get("kind") == "observation" and not str(item.get("observed_by", "")).startswith("human:"):
            problems.append(f"{rid}: an observation must name the person who made it (observed_by = human:<name>)")
        if not str(item.get("captured", "")):
            problems.append(f"{rid}: no capture date")
        if item.get("privacy") not in PRIVACY:
            problems.append(f"{rid}: privacy must be one of {', '.join(sorted(PRIVACY))}")
        if item.get("privacy") == "consented" and not item.get("consent_ref"):
            problems.append(f"{rid}: consented material needs a consent reference")
        for rel, digest in zip(item.get("attachments", []), item.get("attachment_sha256", [])):
            ap = repo.path(rel)
            if not ap.exists():
                problems.append(f"{rid}: attachment {rel} is missing")
            elif sha256_file(ap) != digest:
                problems.append(f"{rid}: attachment {rel} has changed since it was added")
        if str(item.get("moderator", "")).startswith("agent:"):
            from . import interviews
            guide = item.get("guide")
            if not guide or not interviews.is_approved(repo, guide, item.get("guide_sha256")):
                problems.append(f"{rid}: an agent moderated this interview, so it needs a guide that a person approved, unchanged since")
    return problems


def model_errors(repo, model: dict) -> list[str]:
    """Every evidence entry points at real raw material, a real claim and a real quotation."""
    mid = model.get("id", "?")
    raw = items(repo)
    known = {c["id"] for c in model.get("circumstance", [])} | {d["id"] for d in model.get("desired_outcome", [])}
    problems = []
    seen = set()
    for ev in model.get("evidence", []):
        eid = ev.get("id", "?")
        if eid in seen:
            problems.append(f"{mid}: duplicate evidence id {eid}")
        seen.add(eid)
        item = raw.get(ev.get("raw"))
        if item is None:
            problems.append(f"{mid}: {eid} cites raw item {ev.get('raw')}, which is not in {INDEX}")
            continue
        supports = ev.get("supports", [])
        if not supports:
            problems.append(f"{mid}: {eid} supports nothing")
        for target in supports:
            if target not in known:
                problems.append(f"{mid}: {eid} supports {target}, which is not in the model")
        quote = _norm(ev.get("quote", ""))
        if not quote:
            problems.append(f"{mid}: {eid} has no quotation")
            continue
        text = item_text(repo, item)
        if text is None:
            problems.append(f"{mid}: {eid} quotes {item['id']}, which is not a text file, so the quotation cannot be checked")
        elif quote not in _norm(text):
            problems.append(f"{mid}: {eid} quotes words that are not in {item['id']}")
    return problems


def assess(repo, model: dict) -> dict:
    """How well grounded is each circumstance? Best grade, how fresh, how many independent items."""
    raw = items(repo)
    policy = model.get("grounding", {})
    max_age = policy.get("max_age_days", 365)
    dos = {d["id"]: d for d in model.get("desired_outcome", [])}
    from .behaviour import opportunity
    rows = []
    for c in model.get("circumstance", []):
        targets = {c["id"]} | {d["id"] for d in dos.values() if d["circumstance"] == c["id"]}
        cited = [ev for ev in model.get("evidence", []) if targets & set(ev.get("supports", []))]
        used = {ev["raw"]: raw[ev["raw"]] for ev in cited if ev.get("raw") in raw}
        best = max((grade_of(i) for i in used.values()), key=lambda g: RANK[g], default="none")
        fresh_items = [i for i in used.values() if _days(repo.as_of, i["captured"]) <= max_age and RANK[grade_of(i)] >= FIRST_HAND]
        newest = max((i["captured"] for i in used.values()), default=None)
        opp = max((opportunity(d["importance"], d["satisfaction"]) for d in dos.values() if d["circumstance"] == c["id"]), default=0)
        rows.append({
            "circumstance": c["id"], "situation": c["situation"], "best": best,
            "items": sorted(used), "first_hand_fresh": len(fresh_items), "newest": newest,
            "age_days": _days(repo.as_of, newest) if newest else None, "opportunity": opp,
        })
    observed = [i for i in {ev["raw"]: raw[ev["raw"]] for ev in model.get("evidence", []) if ev.get("raw") in raw}.values()
                if grade_of(i) == "observed" and _days(repo.as_of, i["captured"]) <= max_age]
    return {"rows": rows, "observed": observed, "policy": policy}


def check(repo, model: dict) -> tuple[bool, list[str], dict]:
    """The grounding gate. Returns (passed, reasons, assessment)."""
    reasons: list[str] = []
    policy = model.get("grounding")
    if not policy:
        return False, ["the model has no [grounding] policy, so nobody has said how close to the customer it must be"], {"rows": [], "observed": [], "policy": {}}
    reasons += verify_raw(repo)
    reasons += model_errors(repo, model)
    a = assess(repo, model)
    rows = a["rows"]
    if rows:
        solid = [r for r in rows if r["first_hand_fresh"] >= 1]
        share = len(solid) / len(rows)
        need = policy.get("min_first_hand_share", 0.75)
        if share < need:
            weak = ", ".join(f"{r['circumstance']} ({r['best']})" for r in rows if r["first_hand_fresh"] < 1)
            reasons.append(f"{share:.0%} of circumstances rest on fresh first-hand evidence, {need:.0%} are required; weak: {weak}")
    need_obs = policy.get("min_observed", 1)
    if len(a["observed"]) < need_obs:
        reasons.append(f"{len(a['observed'])} fresh observation(s) by a person, {need_obs} required: someone has to go and see")
    return not reasons, reasons, a


def gaps(repo, model: dict) -> list[dict]:
    """Where to go next: the weakest grounding where the most is at stake."""
    a = assess(repo, model)
    out = []
    for r in a["rows"]:
        need = None
        if r["first_hand_fresh"] < 1:
            need = {"none": "anything first-hand: a transcript, ticket or recording of a real person", "reported": "a raw recording or transcript, because only a summary exists", "walked": "a recording or transcript of a real person, because a walk shows the place and not the customer"}.get(r["best"], "fresher first-hand evidence, because what exists is out of date")
        elif r["best"] != "observed":
            need = "a person to watch or listen in the real setting"
        out.append({**r, "need": need})
    out.sort(key=lambda r: (r["need"] is None, -(r["opportunity"]), RANK[r["best"]]))
    return out


def add_raw(repo, kind: str, src: Path, source: str, captured: str, privacy: str, by: str, observed_by: str | None,
            consent_ref: str | None = None, moderator: str | None = None, guide: str | None = None,
            attach: list[str] | None = None) -> str:
    if kind in REFUSED:
        raise ValueError("simulated participants are rehearsal, not evidence, and the raw store never holds them")
    if kind not in KIND_GRADE:
        raise ValueError(f"kind must be one of {', '.join(KIND_GRADE)}")
    if privacy not in PRIVACY:
        raise ValueError(f"privacy must be one of {', '.join(sorted(PRIVACY))}")
    if not src.exists():
        raise ValueError(f"{src} does not exist")
    try:
        datetime.date.fromisoformat(captured)
    except ValueError:
        raise ValueError("captured must be a date like 2026-11-30")
    if kind == "observation":
        if not (observed_by or "").startswith("human:") or not by.startswith("human:"):
            raise ValueError("an observation is made by a person: use --by human:<name> and --observed-by human:<name>")
    elif not by:
        raise ValueError("--by is required")
    if observed_by and kind != "observation":
        raise ValueError("--observed-by applies only to observations")
    if privacy == "consented" and not consent_ref:
        raise ValueError("consented material needs --consent-ref, the reference of the consent record")
    if moderator and not (moderator.startswith("agent:") or moderator.startswith("human:")):
        raise ValueError("--moderator must be agent:<name> or human:<name>")
    guide_sha = None
    if moderator and moderator.startswith("agent:"):
        from . import interviews
        if not guide:
            raise ValueError("an agent-moderated interview needs --guide, a guide that a person approved")
        guide_sha = sha256_file(repo.root / guide) if (repo.root / guide).exists() else None
        if not interviews.is_approved(repo, guide, guide_sha):
            raise ValueError(f"{guide} has no current approval: lint it, then a person runs `steer interview approve`")
    if kind in ("observation", "walk"):
        problems = template_problems(kind, src.read_text(encoding="utf-8", errors="replace"))
        if problems:
            raise ValueError(f"the {kind} does not follow templates/{ {'walk': 'walk-log'}.get(kind, kind) }.md: " + "; ".join(problems))
    existing = items(repo)
    nxt = max((int(i.split("-")[1]) for i in existing if re.fullmatch(r"RAW-\d+", i)), default=0) + 1
    rid = f"RAW-{nxt:04d}"
    safe = re.sub(r"[^A-Za-z0-9._-]+", "-", src.name)
    rel = f"raw/{rid}-{safe}"
    dest = repo.root / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dest)
    block = [
        "", "[[item]]", f'id = "{rid}"', f'path = "{rel}"', f'kind = "{kind}"',
        f'source = "{source.replace(chr(34), chr(39))}"', f'captured = "{captured}"', f'privacy = "{privacy}"',
        f'added_by = "{by}"', f'sha256 = "{sha256_file(dest)}"',
    ]
    if observed_by:
        block.append(f'observed_by = "{observed_by}"')
    if consent_ref:
        block.append(f'consent_ref = "{consent_ref}"')
    if moderator:
        block.append(f'moderator = "{moderator}"')
    if guide_sha:
        block += [f'guide = "{guide}"', f'guide_sha256 = "{guide_sha}"']
    if attach:
        folder = repo.root / f"raw/{rid}-files"
        folder.mkdir(parents=True, exist_ok=True)
        rels, digests = [], []
        for a in attach:
            ap = Path(a)
            if not ap.exists():
                raise ValueError(f"attachment {a} does not exist")
            target = folder / re.sub(r"[^A-Za-z0-9._-]+", "-", ap.name)
            shutil.copyfile(ap, target)
            rels.append(target.relative_to(repo.root).as_posix())
            digests.append(sha256_file(target))
        block.append("attachments = [" + ", ".join(f'"{r}"' for r in rels) + "]")
        block.append("attachment_sha256 = [" + ", ".join(f'"{d}"' for d in digests) + "]")
    index = repo.root / INDEX
    if not index.exists():
        index.write_text("# The raw store. Never edited by hand; add with `steer raw add`. Hashes are checked.\n", encoding="utf-8")
    with open(index, "a", encoding="utf-8") as handle:
        handle.write("\n".join(block) + "\n")
    return rid


def trace_text(a: dict) -> str:
    lines = [f"{'circ':<7}{'grade':<10}{'fresh':>6}{'newest':>12}{'age':>6}  items"]
    for r in a["rows"]:
        age = f"{r['age_days']}d" if r["age_days"] is not None else "-"
        lines.append(f"{r['circumstance']:<7}{r['best']:<10}{r['first_hand_fresh']:>6}{(r['newest'] or '-'):>12}{age:>6}  {', '.join(r['items']) or '-'}")
    lines.append(f"fresh observations by a person: {len(a['observed'])}")
    return "\n".join(lines)
