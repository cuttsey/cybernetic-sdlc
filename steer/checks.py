"""Run the example acceptance tests and turn the result into test-stage evidence."""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import sys
import unittest

from .util import digest_files, write_json

CHECK_ID = re.compile(r"\.test_(AC|C)(\d+)_")


class Collector(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.log: list[tuple[str, str]] = []

    def addSuccess(self, test):
        super().addSuccess(test)
        self.log.append((test.id(), "pass"))

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.log.append((test.id(), "fail"))

    def addError(self, test, err):
        super().addError(test, err)
        self.log.append((test.id(), "fail"))

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.log.append((test.id(), "skip"))


def run_checks(repo, intent_id: str, attempt: int = 1, producer: str | None = None) -> dict:
    """Run the acceptance tests and write evidence/<intent>/test.json."""
    intent = repo.intent(intent_id)
    example = repo.root / "example"
    sys.path.insert(0, str(example))
    try:
        suite = unittest.TestLoader().discover(str(example / "acceptance"), top_level_dir=str(example))
        result = unittest.TextTestRunner(stream=io.StringIO(), resultclass=Collector, verbosity=0).run(suite)
    finally:
        sys.path.remove(str(example))
        for name in [m for m in sys.modules if m == "app" or m.startswith("app.") or m == "acceptance" or m.startswith("acceptance.")]:
            del sys.modules[name]

    by_check: dict[str, list[str]] = {}
    for test_id, outcome in result.log:
        found = CHECK_ID.search(test_id)
        if found:
            by_check.setdefault(f"{found.group(1)}-{found.group(2)}", []).append(outcome)

    wanted = [a["id"] for a in intent.get("acceptance", [])] + [c["id"] for c in intent.get("constraint", [])]
    summary = {}
    for check in wanted:
        outcomes = by_check.get(check, [])
        summary[check] = "pass" if outcomes and all(o == "pass" for o in outcomes) else "fail" if outcomes else "no test"
    covered = sum(1 for v in summary.values() if v == "pass")

    digest = digest_files(repo.root, intent["checks"]["sources"])
    run_id = "run-" + hashlib.sha256((digest + json.dumps(sorted(result.log))).encode()).hexdigest()[:10]
    failed = [t for t, o in result.log if o == "fail"]

    evidence = {
        "intent": intent_id,
        "stage": "test",
        "produced_by": producer or os.environ.get("STEER_PRODUCER", "agent:builder"),
        "checked_by": "ci:unittest",
        "checker_kind": "deterministic",
        "attempts": attempt,
        "artefacts": ["example/acceptance/"],
        "run_id": run_id,
        "source_digest": digest,
        "metrics": {
            "tests_total": len(result.log),
            "tests_failed": len(failed),
            "acceptance_coverage": round(covered / len(wanted), 4) if wanted else 0,
        },
        "by_check": summary,
        "failures": failed,
    }
    write_json(repo.root / "evidence" / intent_id / "test.json", evidence)
    return evidence
