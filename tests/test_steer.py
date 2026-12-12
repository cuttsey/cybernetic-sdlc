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

from steer import brief, evidence, grounding, interviews, ledger, standards  # noqa: E402
from steer.behaviour import chain, compass_mode, evaluate_limits, evaluate_model, opportunity, validate_model  # noqa: E402
from steer.gates import run_gate, run_loop  # noqa: E402
from steer.measures import evaluate_measure, evaluate_outcome  # noqa: E402
from steer.model import Repo  # noqa: E402
from steer.scope import guard, scope_breaches  # noqa: E402
from steer.util import matches  # noqa: E402
from steer.report import summary_markdown  # noqa: E402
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


class BehaviourModel(unittest.TestCase):
    def setUp(self):
        self.repo = Repo(root=ROOT, as_of=AS_OF)
        self.intent = self.repo.intent("INT-0001")
        self.model = self.repo.model("MOD-0001")

    def mutate_intent(self, fn):
        import copy
        data = copy.deepcopy(self.intent)
        fn(data)
        return validate_intent(self.repo, data)

    def mutate_model(self, fn):
        import copy
        data = copy.deepcopy(self.model)
        fn(data)
        return validate_model(self.repo, data, "MOD-0001-address-change.toml")[0]

    def test_opportunity_score_follows_ulwick(self):
        self.assertEqual(opportunity(10, 3), 17)
        self.assertEqual(opportunity(5, 8), 5)  # satisfaction above importance adds nothing

    def test_the_example_model_is_valid(self):
        self.assertEqual(self.mutate_model(lambda m: None), [])

    def test_an_intent_without_a_model_is_rejected(self):
        self.assertTrue(any("model" in p for p in self.mutate_intent(lambda d: d.pop("model"))))

    def test_an_acceptance_check_that_serves_no_one_is_rejected(self):
        problems = self.mutate_intent(lambda d: d["acceptance"][0].pop("serves"))
        self.assertTrue(any("AC-1" in p and "serves no desired outcome" in p for p in problems))

    def test_an_outcome_nothing_checks_is_rejected(self):
        problems = self.mutate_intent(lambda d: d.update(acceptance=[a for a in d["acceptance"] if a["id"] != "AC-5"]))
        self.assertTrue(any("DO-3" in p and "covers" in p for p in problems))

    def test_the_headline_measure_must_be_the_reading_of_its_behaviour(self):
        problems = self.mutate_intent(lambda d: d["outcome"].update(behaviour="B-3"))
        self.assertTrue(problems)

    def test_a_circumstance_nobody_watches_is_rejected(self):
        problems = self.mutate_model(lambda m: m["behaviour"][1]["limits"].pop("CIR-3"))
        self.assertTrue(any("CIR-3 is not watched" in p for p in problems))

    def test_a_desired_outcome_with_no_behaviour_is_rejected(self):
        problems = self.mutate_model(lambda m: m["behaviour"][2].update(serves=["DO-1"]))
        self.assertTrue(any("DO-4 has no behaviour" in p for p in problems))

    def test_a_desired_outcome_needs_a_source_and_no_numbers(self):
        self.assertTrue(self.mutate_model(lambda m: m["desired_outcome"][0].update(source="")))
        self.assertTrue(self.mutate_model(lambda m: m["desired_outcome"][0].update(statement="Done in 5 minutes.")))

    def test_a_merge_decided_by_an_agent_is_rejected(self):
        self.assertTrue(self.mutate_model(lambda m: m["attenuation"][0].update(decided_by="agent:researcher")))

    def test_the_example_model_is_healthy(self):
        health = evaluate_model(self.repo, self.model)
        self.assertEqual(health["state"], "ok")
        self.assertEqual((health["hits"], health["resolved"]), (4, 4))

    def test_a_prediction_that_misses_needs_a_look(self):
        import copy
        model = copy.deepcopy(self.model)
        model["prediction"][2]["value"] = 90  # CIR-3 reads 77
        health = evaluate_model(self.repo, model)
        self.assertEqual(health["state"], "look")
        self.assertIn("P-3 missed", " ".join(health["reasons"]))

    def test_a_model_that_mostly_mispredicts_stops(self):
        import copy
        model = copy.deepcopy(self.model)
        for p in model["prediction"][:3]:
            p["value"] = 99
        self.assertEqual(evaluate_model(self.repo, model)["state"], "stop")

    def test_an_overdue_merge_needs_a_look(self):
        late = Repo(root=ROOT, as_of="2027-03-02")
        self.assertEqual(evaluate_model(late, self.model)["state"], "look")

    def test_the_backward_chain_orders_by_opportunity(self):
        rows = chain(self.repo, self.intent)
        self.assertEqual([r["id"] for r in rows], ["DO-2", "DO-1", "DO-3", "DO-4"])
        self.assertTrue(all(r["behaviours"] and r["checks"] for r in rows))

    def test_a_good_average_cannot_hide_a_group(self):
        repo = Repo(root=ROOT, overlay=ROOT / "scenarios" / "hidden-group", as_of=AS_OF)
        bad = [i for i in evaluate_limits(repo, repo.model("MOD-0001")) if i["status"] != "ok"]
        self.assertEqual([i["circumstance"] for i in bad], ["CIR-3"])

    def test_the_ledger_has_a_kind_for_changing_the_model(self):
        self.assertIn("model_changed", ledger.KINDS)


class Compass(unittest.TestCase):
    """The customer compass: name the corner before planning, and write it so people can read it."""

    def setUp(self):
        self.repo = Repo(root=ROOT, as_of=AS_OF)
        self.model = self.repo.model("MOD-0001")

    def errors(self, fn):
        import copy
        data = copy.deepcopy(self.model)
        fn(data)
        return validate_model(self.repo, data, "MOD-0001-address-change.toml")[0]

    def test_the_example_is_discovery_because_the_method_is_unknown(self):
        self.assertEqual(compass_mode(self.model), "discovery")

    def test_only_a_known_outcome_and_a_known_method_make_a_recipe(self):
        both = {"compass": {"outcome_known": True, "method_known": True}}
        self.assertEqual(compass_mode(both), "recipe")
        self.assertEqual(compass_mode({"compass": {"outcome_known": False, "method_known": True}}), "discovery")
        self.assertEqual(compass_mode({}), "discovery")

    def test_an_accepted_model_without_a_compass_is_rejected(self):
        self.assertTrue(any("compass" in e for e in self.errors(lambda m: m.pop("compass"))))

    def test_the_customer_must_be_a_served_actor(self):
        self.assertTrue(any("compass.customer" in e for e in self.errors(lambda m: m["compass"].update(customer="A-2"))))

    def test_known_flags_must_be_true_or_false(self):
        self.assertTrue(any("outcome_known" in e for e in self.errors(lambda m: m["compass"].update(outcome_known="yes"))))

    def test_the_summary_is_plain_english_and_carries_the_briefs(self):
        intent = self.repo.intent("INT-0001")
        text = summary_markdown(self.repo, intent, run_loop(self.repo, "INT-0001"))
        for heading in ("## Opportunity brief", "## Success brief", "## Gate decisions", "## What to learn next"):
            self.assertIn(heading, text)
        self.assertIn(self.model["compass"]["vision"], text)
        self.assertNotIn("—", text)


class Gates(unittest.TestCase):
    def loop(self, overlay=None):
        repo = Repo(root=ROOT, overlay=ROOT / "scenarios" / overlay if overlay else None, as_of=AS_OF)
        return run_loop(repo, "INT-0001")

    def test_happy_path_clears_every_gate(self):
        decisions = self.loop()
        self.assertEqual(len(decisions), 7)
        self.assertTrue(all(d.decision == "advance" for d in decisions))

    def test_the_loop_starts_with_understanding_people(self):
        self.assertEqual(self.loop()[0].stage, "understand")

    def test_hidden_group_returns_to_understand_even_though_the_outcome_is_met(self):
        last = self.loop("hidden-group")[-1]
        self.assertEqual((last.stage, last.decision, last.target), ("maintain", "return", "understand"))
        self.assertIn("average is hiding this", " ".join(last.reasons))

    def test_unmodelled_demand_stops_before_anything_is_built(self):
        decisions = self.loop("unmodelled-demand")
        self.assertEqual(len(decisions), 1)
        self.assertEqual((decisions[0].stage, decisions[0].decision), ("understand", "stop"))
        self.assertEqual(decisions[0].target, "human:research-lead")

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

    def test_quietly_loosening_a_limit_in_the_model_is_caught(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = self.copy(tmp)
            path = work / "models" / "MOD-0001-address-change.toml"
            path.write_text(path.read_text().replace('"CIR-3" = 70', '"CIR-3" = 50'))
            problems = standards.verify(Repo(root=work, as_of=AS_OF))
        self.assertTrue(any("MOD-0001" in p and "changed since the lock" in p for p in problems))

    def test_agents_may_not_edit_the_model_but_may_draft_one(self):
        repo = Repo(root=ROOT, as_of=AS_OF)
        intent = repo.intent("INT-0001")
        self.assertTrue(scope_breaches(["models/MOD-0001-address-change.toml"], intent, repo.policy()))
        self.assertEqual(scope_breaches(["models/drafts/MOD-0002-x.toml"], intent, repo.policy()), [])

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


class AgentEvidence(unittest.TestCase):
    def copy(self, tmp):
        work = Path(tmp) / "r"
        shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        shutil.rmtree(work / "evidence" / "INT-0001", ignore_errors=True)
        return work

    def repo(self, work):
        return Repo(root=work, as_of=AS_OF)

    def test_evidence_refuses_a_human_producer(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.repo(self.copy(tmp))
            _, problems = evidence.write_evidence(repo, "INT-0001", "understand", "human:someone", [], {}, None)
        self.assertTrue(problems)

    def test_evidence_refuses_a_missing_artefact(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.repo(self.copy(tmp))
            _, problems = evidence.write_evidence(repo, "INT-0001", "understand", "agent:researcher", ["nope.toml"], {}, None)
        self.assertTrue(any("does not exist" in p for p in problems))

    def test_attempts_count_up_and_approvals_reset(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.repo(self.copy(tmp))
            art = "models/MOD-0001-address-change.toml"
            first, _ = evidence.write_evidence(repo, "INT-0001", "understand", "agent:researcher", [art], {}, None)
            evidence.approve(repo, "INT-0001", "understand", "human:research-lead")
            second, _ = evidence.write_evidence(repo, "INT-0001", "understand", "agent:researcher", [art], {}, None)
        self.assertEqual((first["attempts"], second["attempts"]), (1, 2))
        self.assertEqual(second["approvals"], [])

    def test_agents_cannot_approve_and_producers_cannot_approve_themselves(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.repo(self.copy(tmp))
            art = "models/MOD-0001-address-change.toml"
            evidence.write_evidence(repo, "INT-0001", "understand", "agent:researcher", [art], {}, None)
            _, by_agent = evidence.approve(repo, "INT-0001", "understand", "agent:challenger")
            _, by_nobody = evidence.approve(repo, "INT-0001", "understand", "human:research-lead")
        self.assertTrue(by_agent)
        self.assertEqual(by_nobody, [])

    def test_machine_stages_cannot_be_approved_by_a_person(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.repo(self.copy(tmp))
            evidence.write_evidence(repo, "INT-0001", "build", "agent:builder", [], {}, ["src/a.py"])
            _, problems = evidence.approve(repo, "INT-0001", "build", "human:tech-lead")
        self.assertTrue(problems)

    def test_metrics_are_typed(self):
        self.assertEqual(evidence.parse_metrics(["a=1", "b=2.5", "c=true", "d=x"]), {"a": 1, "b": 2.5, "c": True, "d": "x"})
        with self.assertRaises(ValueError):
            evidence.parse_metrics(["nokey"])


class AgentDefinitions(unittest.TestCase):
    STAGES = ["understand", "plan", "design", "build", "test", "deploy", "maintain"]

    def test_every_stage_has_a_skill_and_the_loop_exists(self):
        for name in ["steer-loop", "steer-observe", "steer-walk", "steer-interview"] + [f"steer-{s}" for s in self.STAGES]:
            text = (ROOT / ".claude" / "skills" / name / "SKILL.md").read_text()
            self.assertIn(f"name: {name}", text)
            self.assertIn("description:", text)

    def test_agents_are_defined_with_tools_and_the_challenger_cannot_write(self):
        agents = ROOT / ".claude" / "agents"
        names = {p.stem for p in agents.glob("*.md")}
        self.assertEqual(names, {"researcher", "drafter", "designer", "builder", "releaser", "monitor", "challenger", "walker", "interviewer"})
        challenger = (agents / "challenger.md").read_text()
        tools = [l for l in challenger.splitlines() if l.startswith("tools:")][0]
        self.assertNotIn("Write", tools)
        self.assertNotIn("Edit", tools)

    def test_no_agent_is_told_to_approve(self):
        for path in (ROOT / ".claude" / "agents").glob("*.md"):
            self.assertNotIn("steer approve", path.read_text(), path.name)

    def test_approval_commands_ask_the_person(self):
        import json
        settings = json.loads((ROOT / ".claude" / "settings.json").read_text())
        ask = settings["permissions"]["ask"]
        self.assertTrue(any("steer approve" in r for r in ask))
        self.assertTrue(any("steer lock" in r for r in ask))

    def test_every_command_in_the_skills_exists(self):
        import re
        cli = (ROOT / "steer" / "cli.py").read_text()
        for path in (ROOT / ".claude").rglob("*.md"):
            for cmd in re.findall(r"python3 -m steer (\w+)", path.read_text()):
                self.assertIn(f'"{cmd}"', cli, f"{path.name}: unknown command {cmd}")


OBSERVATION = "\n".join(f"## {s}\nSomething real and specific that was written down on the day.\n" for s in grounding.OBSERVATION_SECTIONS)
WALK = "Real customer data used: no\nSubmitted real transactions: no\n" + "\n".join(f"## {s}\nSomething real and specific that was written down on the day.\n" for s in grounding.WALK_SECTIONS)


class Grounding(unittest.TestCase):
    def copy(self, tmp):
        work = Path(tmp) / "r"
        shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        return work

    def model(self, work):
        repo = Repo(root=work, as_of=AS_OF)
        return repo, repo.model("MOD-0001")

    def test_example_is_grounded(self):
        repo, model = self.model(ROOT)
        ok, reasons, a = grounding.check(repo, model)
        self.assertTrue(ok, reasons)
        self.assertEqual(len(a["observed"]), 1)

    def test_grade_comes_from_the_kind_of_material(self):
        raw = grounding.items(Repo(root=ROOT, as_of=AS_OF))
        self.assertEqual(grounding.grade_of(raw["RAW-0004"]), "observed")
        self.assertEqual(grounding.grade_of(raw["RAW-0001"]), "recorded")
        self.assertEqual(grounding.grade_of(raw["RAW-0005"]), "reported")

    def test_a_made_up_quotation_is_caught(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = self.copy(tmp)
            path = work / "models" / "MOD-0001-address-change.toml"
            path.write_text(path.read_text().replace("say it once and have it follow me everywhere", "say it once and it follows me wherever"))
            repo, model = self.model(work)
            problems = grounding.model_errors(repo, model)
        self.assertTrue(any("not in RAW-0001" in p for p in problems))

    def test_editing_raw_material_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = self.copy(tmp)
            target = next((work / "raw").glob("RAW-0001-*"))
            target.write_text(target.read_text() + "\nParticipant: And I also said something I never said.")
            repo, _ = self.model(work)
            problems = grounding.verify_raw(repo)
        self.assertTrue(any("has changed" in p for p in problems))

    def test_only_a_person_can_add_an_observation(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = self.copy(tmp)
            repo, _ = self.model(work)
            note = Path(tmp) / "n.md"
            note.write_text(OBSERVATION)
            with self.assertRaises(ValueError):
                grounding.add_raw(repo, "observation", note, "x", "2026-11-01", "redacted", "agent:researcher", "human:someone")
            rid = grounding.add_raw(repo, "observation", note, "x", "2026-11-01", "redacted", "human:someone", "human:someone")
        self.assertEqual(rid, "RAW-0008")

    def test_summaries_alone_do_not_ground_a_model(self):
        repo = Repo(root=ROOT, overlay=ROOT / "scenarios" / "second-hand", as_of=AS_OF)
        ok, reasons, _ = grounding.check(repo, repo.model("MOD-0001"))
        self.assertFalse(ok)
        decision = run_gate(repo, "INT-0001", "understand")
        self.assertEqual(decision.decision, "return")

    def test_stale_evidence_is_not_fresh(self):
        repo = Repo(root=ROOT, as_of="2028-01-01")
        ok, reasons, _ = grounding.check(repo, repo.model("MOD-0001"))
        self.assertFalse(ok)

    def test_gaps_rank_the_most_at_stake_first(self):
        repo, model = self.model(ROOT)
        rows = grounding.gaps(repo, model)
        self.assertEqual(rows[0]["circumstance"], "CIR-2")
        self.assertIsNone(rows[-1]["need"])

    def test_a_model_without_a_grounding_policy_does_not_pass(self):
        repo, model = self.model(ROOT)
        model = dict(model)
        model.pop("grounding")
        ok, reasons, _ = grounding.check(repo, model)
        self.assertFalse(ok)


class FirstHandRungs(unittest.TestCase):
    def copy(self, tmp):
        work = Path(tmp) / "r"
        shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        return work

    def add(self, work, kind, text, **kw):
        repo = Repo(root=work, as_of=AS_OF)
        f = Path(work).parent / "f.txt"
        f.write_text(text)
        args = dict(source="x", captured="2026-11-01", privacy="no-personal-data", by="agent:walker", observed_by=None)
        args.update(kw)
        return grounding.add_raw(repo, kind, f, **args)

    def test_simulated_participants_are_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = self.copy(tmp)
            for kind in ("simulation", "synthetic", "persona"):
                with self.assertRaises(ValueError) as ctx:
                    self.add(work, kind, "x")
                self.assertIn("rehearsal", str(ctx.exception))

    def test_an_observation_without_its_sections_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                self.add(self.copy(tmp), "observation", "I went and it was fine.", by="human:a", observed_by="human:a")

    def test_a_walk_must_say_no_real_data_and_no_real_transactions(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = self.copy(tmp)
            self.add(work, "walk", WALK)
            with self.assertRaises(ValueError):
                self.add(work, "walk", WALK.replace("customer data used: no", "customer data used: yes"))
            with self.assertRaises(ValueError):
                self.add(work, "walk", WALK.replace("Real customer data used: no\n", ""))

    def test_a_walk_sits_above_a_report_and_below_a_real_persons_words(self):
        r = grounding.RANK
        self.assertTrue(r["reported"] < r["walked"] < r["recorded"] < r["observed"])
        self.assertLess(r["walked"], grounding.FIRST_HAND)

    def test_consented_material_needs_a_consent_reference(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                self.add(self.copy(tmp), "transcript", "x", privacy="consented", by="agent:researcher")

    def test_attachments_are_hashed_and_tampering_is_caught(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = self.copy(tmp)
            shot = next((work / "raw").glob("RAW-0006-files/*"))
            shot.write_bytes(b"changed")
            problems = grounding.verify_raw(Repo(root=work, as_of=AS_OF))
        self.assertTrue(any("attachment" in p for p in problems))

    def test_lint_catches_hypotheticals_leading_questions_and_missing_consent(self):
        bad = "## Questions\n1. Would you use an app that fixes this?\n2. Don't you think the checks are annoying?\n3. How much would you pay?\n"
        rules = {f["rule"] for f in interviews.lint(bad)}
        self.assertTrue({"hypothetical", "leading", "price", "consent"} <= rules)
        good = (ROOT / "interviews" / "guides" / "lost-phone-checks.md").read_text()
        self.assertEqual([f for f in interviews.lint(good) if f["severity"] == "error"], [])

    def test_only_a_person_approves_a_guide_and_a_change_removes_the_approval(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = self.copy(tmp)
            repo = Repo(root=work, as_of=AS_OF)
            guide = work / "interviews" / "guides" / "new.md"
            guide.write_text((ROOT / "interviews" / "guides" / "lost-phone-checks.md").read_text())
            self.assertFalse(interviews.approve(repo, "interviews/guides/new.md", "agent:interviewer")[0])
            self.assertTrue(interviews.approve(repo, "interviews/guides/new.md", "human:research-lead")[0])
            digest = grounding.sha256_file(guide)
            self.assertTrue(interviews.is_approved(repo, "interviews/guides/new.md", digest))
            guide.write_text(guide.read_text() + "\n5. And would you recommend us?\n")
            self.assertFalse(interviews.is_approved(repo, "interviews/guides/new.md", grounding.sha256_file(guide)))

    def test_an_agent_moderated_interview_needs_an_approved_guide(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = self.copy(tmp)
            guide = work / "interviews" / "guides" / "lost-phone-checks.md"
            with self.assertRaises(ValueError):
                self.add(work, "transcript", "x", privacy="consented", consent_ref="C-1", moderator="agent:interviewer", by="agent:interviewer")
            guide.write_text(guide.read_text() + "\nA late change.\n")
            with self.assertRaises(ValueError):
                self.add(work, "transcript", "x", privacy="consented", consent_ref="C-1", moderator="agent:interviewer",
                         guide="interviews/guides/lost-phone-checks.md", by="agent:interviewer")

    def test_a_brief_names_what_would_show_the_model_wrong_and_who_must_go(self):
        repo = Repo(root=ROOT, as_of=AS_OF)
        text = brief.build(repo, repo.model("MOD-0001"), "CIR-2")
        self.assertIn("P-2", text)
        self.assertIn("cannot go", text)
        self.assertIn("Record where the model was wrong or silent", text)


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
