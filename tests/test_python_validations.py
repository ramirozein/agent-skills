"""Run project-authored Python policies in isolated, standalone workspaces."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
CREATE = ROOT / "skills/software-engineering/scripts/create.py"
SERVICE = ROOT / "tests/fixtures/business/orders.py"


class PythonValidationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.project = Path(tmp.name) / "sample project"
        self.project.mkdir()
        subprocess.run([sys.executable, "-I", "-S", CREATE, self.project, "--validation", "python"],
                       check=True, capture_output=True, timeout=10)
        self.workspace = self.project / "business-logic"
        self.scenarios = self.workspace / "scenarios.json"
        self.rules = self.workspace / "validations.py"
        self.adapter = self.workspace / "adapters/run.py"
        self.inventory = {
            "policies": {"session": "A failed identity check must leave the session inactive."},
            "pending": [],
            "cases": [{"id": "failed", "inputs": {"identity": "failed"}, "policies": ["session"]}],
        }
        self.rules.write_text('def predict(inputs): return {"session": {"active": False}}')

    def verify(self, mode, status=0, raw=None):
        self.scenarios.write_text(json.dumps(self.inventory) if raw is None else raw)
        result = subprocess.run([sys.executable, "-I", "-S", self.workspace / "verify.py", mode],
                                cwd=self.project.parent, text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, status, result.stderr + result.stdout)
        self.assertNotIn("Traceback", result.stderr)
        report = json.loads((self.workspace / "reports/report.json").read_text())
        self.assertEqual(report["status"], ("verified", "violation", "inconclusive")[status])
        self.assertEqual(report["mode"], mode)
        self.assertTrue((self.workspace / "reports/report.md").is_file())
        return report

    def test_clarification_adds_evidence_without_granting_access_by_role_name(self):
        self.inventory["pending"].append("Who monitors payments?")
        self.adapter.write_text('raise RuntimeError("never invoked by the model")')
        report = self.verify("model", 2)
        self.assertEqual(report["software"], "not_run")
        self.assertEqual(report["issues"], ["Unresolved: Who monitors payments?"])
        self.assertEqual(report["policies"]["session"]["modeled"], ["failed"])
        self.inventory["pending"].clear()
        self.inventory["policies"]["monitor"] = "Only the designated monitor can access the payment log."
        self.assertIn("monitor", str(self.verify("model", 2)["issues"]))
        self.inventory["cases"].append({"id": "cashier", "policies": ["monitor"],
                                        "inputs": {"role": "cashier", "designated": False}})
        self.rules.write_text("""
def predict(inputs):
    if "role" in inputs:
        return {"monitor": {"can_monitor": inputs["designated"]}}
    return {"session": {"active": False}}
""")
        report = self.verify("model")
        self.assertIs(report["cases"][-1]["expected"]["monitor"]["can_monitor"], False)
        self.assertEqual(report["software"], "not_run")
        self.assertEqual(self.verify("check", 2)["model"], "verified")

    def test_fixture_observes_a_false_rejection_with_a_persisted_effect(self):
        service = self.project / "orders.py"
        shutil.copy(SERVICE, service)
        self.inventory = {
            "policies": {"shipping": "Reject unpaid shipment without changing the order."},
            "pending": [],
            "cases": [{"id": "unpaid", "inputs": {"payment": "unpaid", "state": "open"},
                       "policies": ["shipping"]}],
        }
        self.rules.write_text("""
def predict(inputs):
    assert inputs["payment"] == "unpaid"
    return {"shipping": {"decision": "deny", "state": inputs["state"]}}
""")
        self.adapter.write_text("""
from pathlib import Path
import runpy

OrderService = runpy.run_path(str(Path(__file__).resolve().parents[2] / "orders.py"))["OrderService"]

def observe(inputs):
    service = OrderService()
    service.create("test", inputs)
    result = service.perform("test", "ship")
    return {"decision": result, "state": service.read("test")["state"]}
""")
        report = self.verify("check")
        self.assertEqual(report["policies"]["shipping"]["matched"], ["unpaid"])
        guard = 'if order["payment"] == "unpaid":'
        service.write_text(service.read_text().replace(guard, guard + '\n                order["state"] = "shipped"'))
        report = self.verify("check", 1)
        self.assertEqual(report["model"], "verified")
        self.assertEqual(report["policies"]["shipping"]["violations"], ["unpaid"])
        self.assertEqual(report["cases"][0]["violations"], {"shipping": ["state"]})
        self.assertEqual(report["cases"][0]["observed"], {"decision": "deny", "state": "shipped"})
        summary = (self.workspace / "reports/report.md").read_text()
        self.assertIn('state expected "open", observed "shipped"', summary)

    def test_conflicting_or_incomplete_predictions_do_not_invoke_observation(self):
        self.inventory["policies"]["other"] = "Another policy constrains the session."
        self.inventory["cases"][0]["policies"].append("other")
        self.adapter.write_text("from pathlib import Path\nPath(__file__).with_name('ran').touch()")
        for expected in [
            {"session": {"active": False}},
            {"session": {"active": False}, "other": {}},
            {"session": {"active": False}, "other": {"active": True}},
            {"session": {"active": False}, "other": {"active": 0}},
            {"session": {"active": False}, "other": {"active": None}},
        ]:
            with self.subTest(expected=expected):
                self.rules.write_text(f"def predict(inputs): return {expected!r}")
                report = self.verify("check", 2)
                self.assertEqual(report["cases"], [])
                self.assertEqual(report["model"], "inconclusive")
                self.assertFalse(self.adapter.with_name("ran").exists())

    def test_missing_invalid_and_extra_measurements_are_inconclusive(self):
        self.assertEqual(self.verify("check", 2)["model"], "verified")
        for value in ("None", "{}", '{"active": None}', '{"active": float("nan")}',
                      '{"active": False, "extra": 1}'):
            with self.subTest(value=value):
                self.adapter.write_text("def observe(inputs): return " + value)
                case = self.verify("check", 2)["cases"][0]
                self.assertEqual(case["status"], "inconclusive")
                self.assertNotIn("extra", case.get("observed", {}))
        self.adapter.write_text('def observe(inputs): return {"active": 0}')
        self.assertEqual(self.verify("check", 1)["cases"][0]["violations"], {"session": ["active"]})

    def test_partial_and_failed_reads_cannot_hide_independent_violations(self):
        self.inventory["pending"] = ["Unresolved exception"]
        self.inventory["cases"].append({"id": "lost", "inputs": {"identity": "lost"}, "policies": ["session"]})
        self.rules.write_text('def predict(inputs): return {"session": {"active": False, "changed": False}}')
        self.adapter.write_text("""
def observe(inputs):
    if inputs["identity"] == "lost":
        raise RuntimeError("unrelated diagnostic")
    return {"active": True}
""")
        report = self.verify("check", 1)
        self.assertEqual([c["status"] for c in report["cases"]], ["violation", "inconclusive"])
        self.assertEqual(report["expected_cases"], 2)
        self.assertEqual(report["policies"]["session"]["violations"], ["failed"])
        self.assertIn("changed", str(report["issues"]))
        self.assertNotIn("unrelated diagnostic", str(report))

    def test_duplicate_cases_and_bad_inputs_cannot_claim_coverage(self):
        original = self.inventory["cases"][0]
        for invalid in ([], [original, original], [dict(original, inputs={"facts": [None]})],
                        [dict(original, inputs={"amount": float("inf")})],
                        [dict(original, policies=["session", "session"])]):
            with self.subTest(invalid=invalid):
                self.inventory["cases"] = invalid
                self.assertFalse(self.verify("model", 2)["cases"])
        self.assertIn("Duplicate JSON key", self.verify("model", 2, '{"cases":[],"cases":[]}')["issues"])

    def test_callbacks_receive_independent_inputs_and_frozen_predictions(self):
        self.inventory["cases"].append({"id": "accepted", "inputs": {"identity": "accepted"},
                                        "policies": ["session"]})
        self.rules.write_text("""
values = {}
def predict(inputs):
    values["active"] = inputs.pop("identity") == "accepted"
    return {"session": values}
""")
        self.adapter.write_text('def observe(inputs): return {"active": inputs.pop("identity") == "accepted"}')
        report = self.verify("check")
        self.assertEqual([c["inputs"]["identity"] for c in report["cases"]], ["failed", "accepted"])
        self.assertEqual(report["policies"]["session"]["matched"], ["failed", "accepted"])
