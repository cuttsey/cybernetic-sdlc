"""Interview guides: lint them against the known ways of getting bad data, and record approval.

An agent may draft a guide and an agent may moderate an interview with real, consenting people. It may
only do so with a guide that a person approved, and the approval is tied to the guide's hash, so a guide
changed after approval is no longer approved. The lint follows Fitzpatrick's rules in The Mom Test: talk
about their life and not your idea, ask about specifics in the past and not opinions about the future,
and listen more than you talk.
"""

from __future__ import annotations

import re

from .util import load_toml, sha256_file

APPROVED = "interviews/APPROVED.toml"

# (rule, severity, pattern, advice)
RULES = [
    ("hypothetical", "error", r"\b(would|could|will) you\b|\bif (we|there|you) (had|offered|built|could)\b|\bimagine\b", "asks for a guess about the future: ask what they did last time"),
    ("leading", "error", r"\b(don't|doesn't|wouldn't|isn't|aren't) (you|it|that)\b|\bdo you (like|love|agree)\b|\bdo you think (this|it|that|we)\b", "invites agreement: ask for the story instead"),
    ("pitch", "error", r"\b(we are building|we're building|our new|our feature|we plan to|we are planning)\b", "pitches the idea: talk about their life instead"),
    ("price", "error", r"\bhow much would you (pay|spend)\b", "a hypothetical price: ask what they pay now"),
    ("generic", "warning", r"\bhow often do you\b|\bwhat do you usually\b|\bin general\b|\bnormally\b|\btypically\b", "asks for a generalisation: ask when they last did it"),
    ("closed", "warning", r"^(do|did|is|are|have|has|can) (you|it|they|that)\b", "a yes or no question: ask for the story"),
]


def lint(text: str) -> list[dict]:
    findings: list[dict] = []
    sections: dict[str, list[tuple[int, str]]] = {}
    current = None
    for n, line in enumerate(re.sub(r"<!--.*?-->", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S).splitlines(), 1):
        m = re.match(r"##\s+(.*\S)\s*$", line)
        if m:
            current = m.group(1).lower()
            sections[current] = []
        elif current is not None and line.strip():
            sections[current].append((n, line.strip()))
    if len(" ".join(t for _, t in sections.get("consent", []))) < 40:
        findings.append({"line": 0, "rule": "consent", "severity": "error", "text": "", "advice": "the guide must open with a '## Consent' section: what is said, what is recorded, how to withdraw"})
    questions = [(n, re.sub(r"^([-*]|\d+[.)])\s*", "", t)) for n, t in sections.get("questions", []) if re.match(r"^([-*]|\d+[.)])\s", t)]
    if not questions:
        findings.append({"line": 0, "rule": "questions", "severity": "error", "text": "", "advice": "the guide needs a '## Questions' section with a numbered or bulleted list"})
    for n, q in questions:
        for rule, severity, pattern, advice in RULES:
            if re.search(pattern, q, flags=re.I):
                findings.append({"line": n, "rule": rule, "severity": severity, "text": q, "advice": advice})
    return findings


def _entries(repo) -> list[dict]:
    path = repo.path(APPROVED)
    return load_toml(path).get("approval", []) if path.exists() else []


def is_approved(repo, rel: str, digest: str | None) -> bool:
    current = sha256_file(repo.root / rel) if (repo.root / rel).exists() else None
    return bool(digest) and digest == current and any(e["path"] == rel and e["sha256"] == digest for e in _entries(repo))


def approve(repo, rel: str, by: str) -> tuple[bool, list[str]]:
    path = repo.root / rel
    if not by.startswith("human:"):
        return False, [f"{by!r} is not a person: only a human: identity can approve a guide"]
    if not path.exists():
        return False, [f"{rel} does not exist"]
    errors = [f"line {f['line']}: {f['rule']}: {f['advice']}" for f in lint(path.read_text(encoding="utf-8")) if f["severity"] == "error"]
    if errors:
        return False, errors
    digest = sha256_file(path)
    out = repo.root / APPROVED
    if not out.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("# Interview guides a person has approved, tied to their hash. Written only by `steer interview approve`.\n", encoding="utf-8")
    with open(out, "a", encoding="utf-8") as handle:
        handle.write(f'\n[[approval]]\npath = "{rel}"\nsha256 = "{digest}"\napproved_by = "{by}"\ndate = "{repo.as_of}"\n')
    return True, []
