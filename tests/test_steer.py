"""Tests for the steer engine. Standard library only: python3 -m unittest discover -s tests -t ."""

import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from steer import ledger, standards  # noqa: E402
from steer.gates import run_gate, run_loop  # noqa: E402
from steer.measures import evaluate_measure, evaluate_outcome  # noqa: E402
from steer.model import Repo  # noqa: E402
from steer.scope import guard, scope_breaches  # noqa: E402
from steer.util import matches  # noqa: E402
from steer.validate import validate_intent  # noqa: E402

AS_OF = "2026-12-11"


def card(direction="lower_better", points=30, **extra):
    base = {"id": "m.test", "kind": "flow", "unit": "h", "direction": direction, "baseline_points": points}
    base.update(extra)
    return base


def series(baseline, current):
    """Baseline with mean 10 and sd close to 1, then the current readings."""
    rows, day = [], 0
    for value in baseline + current:
        rows.append((f"2026-01-{day + 1:02d}" if day < 31 else f"2026-02-{day - 30:02d}", float(value)))
        day += 1
    return rows


BASE = [9, 11] * 15  # mean 10, sd about 1.0


class MeasureRules(unittest.TestCase):
    def state(self, current, **kw):
        return evaluate_measure(card(**kw), series(BASE, current), "2026-12-31")

    def test_quiet_series_is_ok(self):
        self.assertEqual(self.state([10, 9, 11, 10])["state"], "ok")

    def test_r1_single_point_beyond_three_sigma_stops(self):
        self.assertEqual(self.state([10, 10, 14.5])["state"], "stop")

    def test_r2_two_of_three_beyond_two_sigma_needs_a_look(self):
        self.assertEqual(self.state([10, 12.5, 12.5])["state"], "look")

    def test_r3_four_of_five_beyond_one_sigma_needs_a_look(self):
        self.assertEqual(self.state([11.6, 11.6, 11.6, 11.6, 10])["state"], "look")

    def test_r4_eight_on_the_worse_side_stops(self):
        self.assertEqual(self.state([10.3] * 8)["state"], "stop")

    def test_improvement_is_reported_as_a_better_shift_not_an_alarm(self):
        result = self.state([7.5, 7.5, 7.5, 7.5])
        self.assertTrue(result["shift_better"])
        self.assertEqual(result["state"], "ok")

    def test_higher_better_direction_flips_the_sign(self):
        self.assertEqual(self.state([7.5, 7.5, 7.5], direction="higher_better")["state"], "look")

    def test_hard_limit_stops(self):
        self.assertEqual(self.state([10, 10, 10], limit_max=9.5)["state"], "stop")


class OutcomeStatus(unittest.TestCase):
    intent = {"outcome": {"baseline": 4000, "target": 2800, "tolerance_low": 2600, "tolerance_high": 3000,
                          "release_date": "2026-09-01", "review_date": "2026-11-01"}}
    card = {"id": "o", "direction": "lower_better"}

    def status(self, value, as_of="2026-12-01"):
        return evaluate_outcome(self.intent, self.card, [("2026-10-28", value)], as_of)["status"]

    def test_inside_tolerance_is_met(self):
        self.assertEqual(self.status(2850), "met")

    def test_better_than_tolerance_is_exceeded(self):
        self.assertEqual(self.status(2400), "exceeded")

    def test_worse_than_tolerance_is_not_met(self):
        self.assertEqual(self.status(3400), "not_met")

    def test_before_the_review_date_is_not_due(self):
        self.assertEqual(self.status(3400, as_of="2026-10-30"), "not_due")


class Scope(unittest.TestCase):
    def setUp(self):
        self.repo = Repo(root=ROOT, as_of=AS_OF)
        self.intent = self.repo.intent("INT-0001")
        self.policy = self.repo.policy()

    def test_glob_matching(self):
        self.assertTrue(matches("example/app/address.py", ["example/**"]))
        self.assertTrue(matches("a/b/c.py", ["**/c.py"]))
        self.assertFalse(matches("examples/app.py", ["example/**"]))
        self.assertTrue(matches("./example/x.py", ["example/**"]))

    def test_in_scope_files_pass(self):
        files = ["example/app/address.py", "specs/INT-0001/spec.toml", "evidence/INT-0001/build.json"]
        self.assertEqual(scope_breaches(files, self.intent, self.policy), [])

    def test_protected_path_is_a_breach(self):
        self.assertTrue(scope_breaches(["policy/autonomy.toml"], self.intent, self.policy))

    def test_unlisted_path_is_a_breach(self):
        self.assertTrue(scope_breaches(["README.md"], self.intent, self.policy))

    def test_drafts_folder_is_agent_writable(self):
        self.assertEqual(scope_breaches(["intents/drafts/INT-0002-x.toml"], self.intent, self.policy), [])

    def test_guard_blocks_protected_edit_with_exit_two(self):
        payload = json.dumps({"tool_input": {"file_path": str(ROOT / "stages" / "deploy.toml")}})
        err = io.StringIO()
        self.assertEqual(guard(self.repo, io.StringIO(payload), err), 2)
        self.assertIn("protected", err.getvalue().lower())

    def test_guard_allows_an_ordinary_edit(self):
        payload = json.dumps({"tool_input": {"file_path": str(ROOT / "example" / "app" / "address.py")}})
        self.assertEqual(guard(self.repo, io.StringIO(payload), io.StringIO()), 0)


class Validation(unittest.TestCase):
    def setUp(self):
        self.repo = Repo(root=ROOT, as_of=AS_OF)
        self.intent = self.repo.intent("INT-0001")

    def mutate(self, fn):
        import copy
        data = copy.deepcopy(self.intent)
        fn(data)
        return validate_intent(self.repo, data)

    def test_the_example_intent_is_valid(self):
        self.assertEqual(validate_intent(self.repo, self.intent), [])

    def test_target_outside_tolerance_is_rejected(self):
        self.assertTrue(self.mutate(lambda d: d["outcome"].update(target=5000)))

    def test_flow_measure_without_guardrail_is_rejected(self):
        self.assertTrue(self.mutate(lambda d: d["measures"].remove("health.escaped_defects")))

    def test_no_acceptance_checks_is_rejected(self):
        self.assertTrue(self.mutate(lambda d: d.update(acceptance=[])))

    def test_numbers_in_the_purpose_are_rejected(self):
        self.assertTrue(self.mutate(lambda d: d["purpose"].update(statement="Cut contacts by 30 per cent.")))

    def test_placeholder_text_is_rejected(self):
        self.assertTrue(self.mutate(lambda d: d.update(title="<short title>")))

    def test_agent_owner_is_rejected(self):
        self.assertTrue(self.mutate(lambda d: d.update(owner="agent:builder")))


class Gates(unittest.TestCase):
    def loop(self, overlay=None):
        repo = Repo(root=ROOT, overlay=ROOT / "scenarios" / overlay if overlay else None, as_of=AS_OF)
        return run_loop(repo, "INT-0001")

    def test_happy_path_clears_every_gate(self):
        decisions = self.loop()
        self.assertEqual(len(decisions), 6)
        self.assertTrue(all(d.decision == "advance" for d in decisions))

    def test_scope_breach_returns_to_design(self):
        last = self.loop("scope-breach")[-1]
        self.assertEqual((last.stage, last.decision, last.target), ("build", "return", "design"))

    def test_gaming_stops_at_deploy(self):
        last = self.loop("gaming")[-1]
        self.assertEqual((last.stage, last.decision), ("deploy", "stop"))
        self.assertIn("gaming", " ".join(last.reasons))

    def test_attempt_limit_stops_and_escalates(self):
        last = self.loop("attempts")[-1]
        self.assertEqual((last.stage, last.decision), ("test", "stop"))
        self.assertEqual(last.target, "human:tech-lead")

    def test_a_checker_that_is_also_the_producer_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copytree(ROOT / "evidence", Path(tmp) / "evidence")
            path = Path(tmp) / "evidence" / "INT-0001" / "plan.json"
            data = json.loads(path.read_text())
            data["checked_by"] = data["produced_by"]
            path.write_text(json.dumps(data))
            d = run_gate(Repo(root=ROOT, overlay=tmp, as_of=AS_OF), "INT-0001", "plan")
        self.assertEqual(d.decision, "return")
        self.assertIn("independent", d.reasons[0])

    def test_missing_evidence_returns(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "r"
            shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns(".git", "__pycache__"))
            (work / "evidence" / "INT-0001" / "maintain.json").unlink()
            d = run_gate(Repo(root=work, as_of=AS_OF), "INT-0001", "maintain")
        self.assertEqual(d.decision, "return")
        self.assertIn("evidence missing", d.reasons[0])

    def test_stale_test_evidence_returns(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "r"
            shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns(".git", "__pycache__"))
            target = work / "example" / "app" / "address.py"
            target.write_text(target.read_text() + "\n# changed after the checks ran\n")
            d = run_gate(Repo(root=work, as_of=AS_OF), "INT-0001", "test")
        self.assertEqual(d.decision, "return")
        self.assertIn("stale", d.reasons[0])


class StandardsAndLedger(unittest.TestCase):
    def copy(self, tmp):
        work = Path(tmp) / "r"
        shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        return work

    def test_the_committed_lock_matches(self):
        self.assertEqual(standards.verify(Repo(root=ROOT, as_of=AS_OF)), [])

    def test_quietly_lowering_a_target_is_caught(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = self.copy(tmp)
            path = work / "intents" / "INT-0001-address-change.toml"
            path.write_text(path.read_text().replace("target = 2800", "target = 3000"))
            problems = standards.verify(Repo(root=work, as_of=AS_OF))
        self.assertTrue(any("changed since the lock" in p for p in problems))

    def test_lock_needs_a_different_human_approver(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Repo(root=self.copy(tmp), as_of=AS_OF)
            with self.assertRaises(ValueError):
                standards.write_lock(repo, "x", "agent:a", "agent:b")
            with self.assertRaises(ValueError):
                standards.write_lock(repo, "x", "human:a", "human:a")

    def test_an_approved_change_updates_lock_and_ledger(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = self.copy(tmp)
            repo = Repo(root=work, as_of=AS_OF)
            path = work / "intents" / "INT-0001-address-change.toml"
            path.write_text(path.read_text().replace("target = 2800", "target = 2900"))
            standards.write_lock(repo, "Re-read the baseline", "agent:drafter", "human:product-owner")
            self.assertEqual(standards.verify(repo), [])
            last = ledger.read_entries(repo)[-1]
        self.assertEqual(last["kind"], "standard_changed")

    def test_ledger_warns_when_corrections_only_fix_the_work(self):
        entries = [{"kind": "work_fixed"}] * 10
        self.assertIsNotNone(ledger.summarise(entries)["warning"])
        self.assertIsNone(ledger.summarise(entries[:5])["warning"])


class EndToEnd(unittest.TestCase):
    def test_fresh_copy_passes_checks_and_loop(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "r"
            shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns(".git", "__pycache__"))
            for args in (["checks", "--intent", "INT-0001"], ["loop", "--intent", "INT-0001"]):
                run = subprocess.run([sys.executable, "-m", "steer", "--as-of", AS_OF, *args], cwd=work, capture_output=True, text=True)
                self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == "__main__":
    unittest.main()
