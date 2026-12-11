"""Controlled change of standards.

Targets, tolerances, stage cards and policy are standards. They are hashed in
policy/standards.lock. Changing any of them means updating the lock with a reason,
a proposer and a different human approver, and the change lands in the ledger.
This stops the quiet lowering of a bar to turn a red reading green.
"""

from __future__ import annotations

from pathlib import Path

from .ledger import append_entry
from .util import iter_files, matches, sha256_file

LOCK = "policy/standards.lock"


def standards_files(repo) -> list[str]:
    patterns = repo.policy().get("standards", {}).get("paths", [])
    return [rel for rel in iter_files(repo.root) if matches(rel, patterns)]


def compute(repo) -> dict[str, str]:
    return {rel: sha256_file(repo.root / rel) for rel in standards_files(repo)}


def read_lock(repo) -> dict[str, str]:
    path = repo.root / LOCK
    locked = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.startswith("#"):
                digest, rel = line.split(None, 1)
                locked[rel.strip()] = digest
    return locked


def verify(repo) -> list[str]:
    current, locked = compute(repo), read_lock(repo)
    problems = []
    for rel, digest in current.items():
        if rel not in locked:
            problems.append(f"{rel}: new standard not in the lock")
        elif locked[rel] != digest:
            problems.append(f"{rel}: changed since the lock was approved")
    for rel in locked:
        if rel not in current:
            problems.append(f"{rel}: in the lock but no longer present")
    return problems


def write_lock(repo, reason: str, proposed_by: str, approved_by: str) -> None:
    if not reason.strip():
        raise ValueError("a reason is required")
    if not approved_by.startswith("human:"):
        raise ValueError("the approver must be a human (human:<name>)")
    if approved_by == proposed_by:
        raise ValueError("the approver must be someone other than the proposer")
    current = compute(repo)
    header = [
        "# steer standards lock. Do not edit by hand: run `python -m steer lock`.",
        f"# last change: {reason}",
        f"# proposed by {proposed_by}; approved by {approved_by}",
    ]
    body = [f"{digest}  {rel}" for rel, digest in sorted(current.items())]
    (repo.root / LOCK).write_text("\n".join(header + body) + "\n", encoding="utf-8")
    append_entry(repo, intent="*", kind="standard_changed", what=reason, by=approved_by)
