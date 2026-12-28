"""End-to-end checks of a standalone workspace and a genuinely independent application."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from fixtures.business.specification import write_specification

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/software-engineering"
FIXTURES = ROOT / "tests/fixtures/business"


class VerificationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.project = Path(tmp.name)
        self.root = self.project / "business-logic"
        self.cli(SKILL / "scripts/create.py", self.project, "--validation", "prolog")
        write_specification(self.root)
        self.config = self.root / "scenarios.json"
        self.model = self.root / "model.pl"
        self.rules = self.root / "rules.pl"
        self.driver = self.root / "adapters/run.py"
        self.service = self.project / "orders.py"

    def cli(self, script, *args, status=0):
        result = subprocess.run([sys.executable, "-I", "-S", script, *args], cwd=self.project.parent,
                                text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, status, result.stderr + result.stdout)

    def verify(self, mode="model", status=0):
        self.cli(self.root / "verify.py", mode, status=status)
        report = json.loads((self.root / "reports/report.json").read_text())
        self.assertEqual(report["status"], ("verified", "violation", "inconclusive")[status])
        return report

    def install_app(self):
        shutil.copy(FIXTURES / "orders.py", self.service)
        shutil.copy(FIXTURES / "run.py", self.driver)

    def change(self, path, old, new):
        original = path.read_text()
        self.assertIn(old, original)
        path.write_text(original.replace(old, new))

    def test_model_explores_every_prefix_without_running_an_adapter(self):
        self.driver.write_text("open('executed', 'w').close()")
        (self.root / "json.py").write_text("raise RuntimeError('unexpected local import')")
        result = self.verify()
        self.assertFalse((self.project / "executed").exists())
        self.assertEqual(result["software"], "not_run")
        self.assertEqual(result["coverage"]["modeled"], 78)
        self.assertEqual(result["coverage"]["attempted_steps"], 204)
        self.assertTrue(all(rule["modeled_steps"] > 0 for rule in result["policies"].values()))
        traces = {(case["initial"]["payment"], tuple(case["actions"])): case for case in result["cases"]}
        self.assertEqual(len(traces), 78)
        steps = traces["unpaid", ("pay", "cancel", "ship")]["steps"]
        self.assertEqual([s["decision"] for s in steps], ["allow", "allow", "deny"])
        self.assertEqual(steps[-1]["after"], {"state": "cancelled", "payment": "paid", "buyer": ["alice"]})
        self.assertIn("br006", steps[-1]["proof"])
        self.assertIn("current(cancelled)", str(steps[-1]["proof"]))
        self.assertIn("br007", steps[-1]["final_proof"])
        for name in ("states.puml", "classes.puml"):
            self.assertTrue((self.root / "diagrams" / name).is_file())
        self.assertFalse(list(self.root.rglob("*.pyc")))

    def test_actual_decisions_and_persisted_state_are_both_required(self):
        self.install_app()
        result = self.verify("check")
        self.assertEqual(result["coverage"]["verified"], 78)
        self.assertEqual(result["coverage"]["matched_steps"], 204)
        self.assertTrue(all(p["matched_steps"] == p["modeled_steps"] for p in result["policies"].values()))
        guard = 'if order["payment"] == "unpaid":'
        self.change(self.service, guard, guard + '\n                order["state"] = "shipped"')
        result = self.verify("check", 1)
        self.assertEqual(result["model"], "verified")
        self.assertEqual(result["coverage"]["violation"], 13)
        case = next(c for c in result["cases"] if c["status"] == "violation" and c["actions"] == ["ship"])
        step = case["steps"][0]
        self.assertEqual(step["decision"], step["observed"]["decision"])
        self.assertEqual(step["after"]["state"], "open")
        self.assertEqual(step["observed"]["after"]["state"], "shipped")
        self.assertIn(case["id"], result["policies"]["br001"]["counterexample_cases"])
        self.assertIn("br001", (self.root / "reports/report.md").read_text())

    def test_incomplete_or_untrustworthy_evidence_cannot_pass(self):
        result = self.verify("check", 2)
        self.assertEqual(result["model"], "verified")
        self.assertEqual(result["coverage"]["inconclusive"], 78)
        self.install_app()
        original = self.driver.read_text()
        for change in ["after = None", 'before["payment"] = "unknown"', 'action = "different"',
                       'decision = None', 'before.pop("buyer")']:
            with self.subTest(change=change):
                self.driver.write_text(original.replace("steps.append(", change + "\n        steps.append("))
                report = self.verify("check", 2)
                self.assertEqual(report["coverage"]["matched_steps"], 0)
                self.assertTrue(report["issues"])

    def test_preserve_defect_despite_extra_or_missing_evidence(self):
        self.install_app()
        self.change(self.driver, "after = service.read(entity)", 'after = None\n        decision = "allow"')
        self.change(self.driver, '"steps": steps', '"steps": steps + [{}]')
        report = self.verify("check", 1)
        self.assertGreater(report["coverage"]["violation"], 0)
        self.assertGreater(report["coverage"]["inconclusive"], 0)
        self.assertTrue(report["issues"])

    def test_invalid_seed_does_not_hide_an_independent_counterexample(self):
        self.install_app()
        self.change(self.config, '"payment": "*"', '"payment": [null, "paid", "unpaid"]')
        self.change(self.service, 'if order["payment"] == "unpaid":', 'if False:')
        report = self.verify("check", 1)
        self.assertEqual(report["model"], "inconclusive")
        self.assertEqual(report["coverage"]["expected"], 117)
        self.assertEqual(report["coverage"]["modeled"], 78)
        self.assertEqual(report["coverage"]["violation"], 13)
        self.assertIn("Initial snapshot", str(report["issues"]))

    def test_mandatory_counter_change_at_numeric_limit(self):
        self.model.write_text("""
            subject(reader). instance(reader,r1). state(active). action(renew).
            transition(active,renew,active). changes(renew,renewals).
            domain(renewals,1). domain(renewals,2). domain(renewals,3).
        """)
        self.rules.write_text("""
            decision(eligible,allow) :- field(renewals,N), N < 3.
            decision(limit,deny) :- field(renewals,N), N >= 3.
            successor(1,2). successor(2,3).
            effect(eligible,renewals,M) :- decision(eligible,allow), field(renewals,N), successor(N,M).
        """)
        self.config.write_text(json.dumps({
            "policies": {"eligible": "Increase by one", "limit": "Reject at three"}, "pending": [],
            "processes": [{"name": "renew", "entity": "r1", "initial": {"state": "*", "renewals": "*"},
                           "actions": ["renew"], "depth": 2}],
        }))
        for case in self.verify()["cases"]:
            count = case["initial"]["renewals"]
            for step in case["steps"]:
                self.assertEqual(step["decision"], "allow" if count < 3 else "deny")
                count = min(3, count + 1)
                self.assertEqual(step["after"]["renewals"], count)
        self.change(self.rules, "successor(2,3).", "")
        report = self.verify(status=2)
        self.assertIn("renew must change renewals", str(report["issues"]))

    def test_wrong_observed_cardinality_is_a_violation(self):
        self.install_app()
        self.change(self.driver, "after = service.read(entity)", 'after = service.read(entity)\n        after["buyer"] = []')
        report = self.verify("check", 1)
        self.assertEqual(report["coverage"]["violation"], 78)
        self.assertIn("1..1", str(report["cases"][0]["steps"][0]["violations"]))

    def test_unresolved_questions_and_unreachable_policies_block_success(self):
        self.install_app()
        config = json.loads(self.config.read_text())
        config["pending"] = ["May a settled order be cancelled?"]
        config["policies"]["unused"] = "No action triggers this policy."
        self.config.write_text(json.dumps(config))
        result = self.verify("check", 2)
        self.assertEqual(result["coverage"]["verified"], 78)
        self.assertEqual(result["model"], "inconclusive")
        self.assertIn("unused", str(result["issues"]))
        self.assertIn("settled", str(result["issues"]))

    def test_inconsistent_missing_and_dead_effects(self):
        original = self.rules.read_text()
        for old, new, message in [
            ("decision(br001, deny)", "decision(br001, allow)", "Conflicting"),
            ("decision(br001, deny)", "helper(br001, deny)", "No decision"),
            ("invariant(br007, ok) :- current(open)", "invariant(br007, broken) :- current(open)", "br007"),
            ("effect(br003, payment, paid)", "effect(br003, payment, unpaid)", "must change payment"),
            ("effect(br003, payment, paid)", "effect(br003, payment, paid) :- decision(br003, allow).\n"
             "effect(br003, payment, unpaid)", "Conflicting effects"),
        ]:
            with self.subTest(reason=message):
                self.rules.write_text(original.replace(old, new))
                self.assertIn(message, str(self.verify(status=2)["issues"]))
        self.change(self.model, "changes(pay, payment).", "")
        self.rules.write_text(original.replace(":- decision(br003, allow).",
                                               ":- decision(br003, allow), current(shipped)."))
        self.assertIn("effect for payment", str(self.verify(status=2)["issues"]))

    def test_declarative_history_and_links(self):
        self.model.write_text("""
            subject(ticket). instance(ticket,t1). state(open). action(toggle).
            transition(open,toggle,open). role(owner,user,0,1). instance(user,ada).
            changes(toggle,owner).
        """)
        self.rules.write_text("""
            decision(first,allow) :- step(1), count(owner,0).
            attach(first,owner,ada) :- decision(first,allow).
            decision(second,allow) :- prior(1,toggle,allow), link(owner,ada).
            detach(second,owner,ada) :- decision(second,allow).
        """)
        self.config.write_text(json.dumps({
            "policies": {"first": "First assigns", "second": "Second releases"}, "pending": [],
            "processes": [{"name": "toggle", "entity": "t1", "initial": {"state": "*", "owner": [[]]},
                           "actions": ["toggle"], "depth": 2}],
        }))
        steps = self.verify()["cases"][1]["steps"]
        self.assertEqual(steps[0]["after"]["owner"], ["ada"])
        self.assertEqual(steps[1]["after"]["owner"], [])
        self.assertIn("prior(1, toggle, allow)", str(steps[1]["proof"]))

    def test_malformed_input_and_no_exploration_are_inconclusive(self):
        original = self.config.read_text()
        invalid_configs = ["{}", '["buyer"]', original.replace('"pending": [],', '"pending": [], "pending": [],')]
        for field, value in [("depth", 0), ("buyer", []), ("payment", [None])]:
            config = json.loads(original)
            process = config["processes"][0]
            target = process if field == "depth" else process["initial"]
            target[field] = value
            invalid_configs.append(json.dumps(config))
        for invalid in invalid_configs:
            with self.subTest(config=invalid):
                self.config.write_text(invalid)
                self.assertTrue(self.verify(status=2)["issues"])
        self.config.write_text(original)
        self.change(self.model, "transition(open, ship, shipped).", "")
        self.assertIn("unique target", str(self.verify(status=2)["issues"]))

    def test_truncated_search_reports_true_denominator(self):
        self.change(self.root / "verifier/spec.py", "MAX_CASES = 2000", "MAX_CASES = 10")
        report = self.verify(status=2)
        self.assertEqual(report["coverage"]["expected"], 78)
        self.assertEqual(report["coverage"]["modeled"], 10)
        self.assertIn("limit", str(report["issues"]))

    def test_cannot_publish_through_linked_paths(self):
        other = self.project / "other"
        other.write_text("preserve")
        try:
            (self.root / "reports/report.json").symlink_to(other)
        except OSError:
            self.skipTest("Symlinks unavailable")
        self.cli(self.root / "verify.py", "model", status=2)
        self.assertEqual(other.read_text(), "preserve")
