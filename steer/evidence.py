"""Write stage evidence for agents, and record human approvals.

Agents never write evidence JSON by hand. They call `steer evidence`, which records who produced the
work, what it produced and what was measured. It refuses to record a human as producer and it never
records an approval. Approval is a separate command, `steer approve`, and the project settings make
Claude Code ask the person before it runs.
"""

from __future__ import annotations

from .util import write_json


def _path(repo, intent_id: str, stage: str):
    return repo.path(f"evidence/{intent_id}/{stage}.json")


def parse_metrics(pairs: list[str]) -> dict:
    metrics: dict = {}
    for pair in pairs or []:
        key, _, raw = pair.partition("=")
        if not key or not _:
            raise ValueError(f"metric must look like key=value, got {pair!r}")
        text = raw.strip()
        if text.lower() in ("true", "false"):
            metrics[key] = text.lower() == "true"
        else:
            try:
                metrics[key] = int(text)
            except ValueError:
                try:
                    metrics[key] = float(text)
                except ValueError:
                    metrics[key] = text
    return metrics


def write_evidence(repo, intent_id: str, stage: str, by: str, artefacts: list[str], metrics: dict,
                   touched: list[str] | None, attempt: int | None = None) -> tuple[dict, list[str]]:
    """Return (evidence, problems). Nothing is written when there are problems."""
    card = repo.stage(stage)
    problems: list[str] = []
    if not by.startswith("agent:"):
        problems.append(f"produced by {by!r}: evidence is written by agents, and people approve with `steer approve`")
    for artefact in artefacts:
        if not repo.path(artefact).exists():
            problems.append(f"artefact {artefact} does not exist")
    previous = repo.evidence(intent_id, stage)
    attempts = attempt if attempt is not None else (previous.get("attempts", 0) + 1 if previous else 1)
    if problems:
        return {}, problems
    human = "human" in card["checker_kinds"]
    evidence = {
        "intent": intent_id,
        "stage": stage,
        "produced_by": by,
        "attempts": attempts,
        "artefacts": sorted(artefacts),
        "checked_by": None if human else "ci:steer-gate",
        "checker_kind": "human" if human else "deterministic",
    }
    if human:
        evidence["approvals"] = []
    if metrics:
        evidence["metrics"] = metrics
    if touched is not None:
        evidence["touched_files"] = sorted(touched)
    write_json(_path(repo, intent_id, stage), evidence)
    return evidence, []


def approve(repo, intent_id: str, stage: str, by: str) -> tuple[dict, list[str]]:
    card = repo.stage(stage)
    evidence = repo.evidence(intent_id, stage)
    problems: list[str] = []
    if not by.startswith("human:"):
        problems.append(f"approver {by!r} is not a person: only a human: identity can approve")
    if "human" not in card["checker_kinds"]:
        problems.append(f"the {stage} gate is checked by machines, so there is nothing for a person to approve")
    if evidence is None:
        problems.append(f"no evidence for {stage} yet: the producing agent must run `steer evidence` first")
    elif by == evidence.get("produced_by"):
        problems.append(f"{by} produced this work and cannot approve it")
    if problems:
        return {}, problems
    approvals = list(evidence.get("approvals", []))
    if by not in approvals:
        approvals.append(by)
    evidence["approvals"] = approvals
    if not evidence.get("checked_by"):
        evidence["checked_by"] = by
    write_json(_path(repo, intent_id, stage), evidence)
    return evidence, []
