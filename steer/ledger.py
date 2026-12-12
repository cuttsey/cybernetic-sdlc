"""The correction ledger: every correction is tagged by what kind of learning it was."""

from __future__ import annotations

import collections
import datetime
import json

KINDS = ("work_fixed", "rule_added", "standard_changed", "goal_changed", "model_changed")
PATH = "ledger/corrections.jsonl"


def append_entry(repo, intent: str, kind: str, what: str, by: str, ts: str | None = None) -> dict:
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {', '.join(KINDS)}")
    entry = {
        "ts": ts or datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "intent": intent,
        "kind": kind,
        "what": what,
        "by": by,
    }
    path = repo.root / PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, sort_keys=True) + "\n")
    return entry


def read_entries(repo) -> list[dict]:
    path = repo.root / PATH
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def summarise(entries: list[dict]) -> dict:
    counts = collections.Counter(e["kind"] for e in entries)
    total = sum(counts.values())
    share = counts["work_fixed"] / total if total else 0.0
    warning = None
    if total >= 10 and share > 0.9:
        warning = "more than 90 per cent of corrections only fix the work: the loop may be treating symptoms"
    return {"counts": {k: counts.get(k, 0) for k in KINDS}, "total": total, "work_fixed_share": share, "warning": warning}
