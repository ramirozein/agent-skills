import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


VERIFIER = Path(__file__).resolve().parents[1] / "skills/software-engineering/assets/business-logic/verifier"
spec = importlib.util.spec_from_file_location("business_adapter", VERIFIER / "adapter.py")
adapter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(adapter)

PREAMBLE = """
import json
import sys
batch = json.load(sys.stdin)
def response(case):
    return {"run": batch["run"], "id": case["id"], "entity": case["entity"], "steps": []}
first, second = map(response, batch["cases"])
"""


class AdapterTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.project = Path(tmp.name)
        self.root = self.project / "business-logic"
        self.script = self.root / "adapters" / "run.py"
        self.script.parent.mkdir(parents=True)
        self.cases = [
            {"id": key, "entity": entity, "initial": {"state": "open"}, "actions": ["ship"]}
            for key, entity in [("c1", "order1"), ("c2", "order2")]
        ]

    def run_adapter(self, script):
        self.script.write_text(PREAMBLE + script, encoding="utf-8")
        return adapter.collect(self.root, self.cases)

    def test_single_isolated_batch_correlates_out_of_order_responses_with_a_fresh_run(self):
        (self.project / "json.py").write_text("raise RuntimeError('unexpected import')")
        script = """
from pathlib import Path
assert sys.flags.isolated and sys.flags.no_site
assert Path.cwd() == Path(__file__).resolve().parents[2]
assert batch["cases"][0]["initial"] == {"state": "open"}
assert batch["cases"][0]["actions"] == ["ship"]
second["steps"] = [{"observation": "captured"}]
print(json.dumps(second))
print(json.dumps(first))
"""
        run, responses, issues = self.run_adapter(script)
        self.assertFalse(issues)
        self.assertEqual(set(responses), {"c1", "c2"})
        self.assertEqual(responses["c1"]["run"], run)
        self.assertEqual(responses["c2"]["steps"], [{"observation": "captured"}])
        self.assertNotEqual(run, adapter.collect(self.root, self.cases)[0])

    def test_missing_script_empty_batch_and_oversized_input_do_not_execute(self):
        _, results, issues = adapter.collect(self.root, self.cases)
        self.assertFalse(results)
        self.assertTrue(issues)
        self.script.write_text("open('executed', 'w').close()")
        with patch.object(adapter, "MAX_INPUT_BYTES", 1):
            for cases in ([], self.cases, [self.cases[0]] * 2):
                _, results, issues = adapter.collect(self.root, cases)
                self.assertFalse(results)
                self.assertTrue(issues)
        self.assertFalse((self.project / "executed").exists())

    def test_rejects_linked_adapter_and_adapter_directory(self):
        other = self.project / "other"
        other.mkdir()
        external = other / "run.py"
        external.write_text("open('executed', 'w').close()")
        try:
            self.script.symlink_to(external)
        except OSError:
            self.skipTest("Symlinks unavailable")
        self.assertTrue(adapter.collect(self.root, self.cases)[2])
        self.script.unlink()
        self.script.parent.rmdir()
        self.script.parent.symlink_to(other, target_is_directory=True)
        self.assertTrue(adapter.collect(self.root, self.cases)[2])
        self.assertFalse((self.project / "executed").exists())

    def test_malformed_or_mismatched_lines_never_replace_missing_evidence(self):
        _, responses, issues = self.run_adapter(r"""
print("sensitive_text")
print(json.dumps(dict(first, id=[])))
print(json.dumps(dict(first, id="unknown")))
print(json.dumps(dict(first, run="stale")))
sys.stdout.flush()
sys.stdout.buffer.write(b'\xff\n')
print(json.dumps(second))
""")
        self.assertEqual(set(responses), {"c2"})
        self.assertTrue(issues)
        self.assertNotIn("sensitive_text", str(issues))

    def test_ambiguous_or_invalid_envelope_with_same_id_discards_case(self):
        for output in (
            'print(json.dumps(dict(first, entity="order2")))',
            'print(json.dumps(dict(first, steps={})))',
            'print(json.dumps(dict(first, extra="unexpected")))',
            'print(json.dumps(first).replace("[]", \'[{"value":1,"value":2}]\'))',
            'print(json.dumps(first).replace("[]", "[NaN]"))',
            'print(json.dumps(first)); print(json.dumps(first))',
            'print(json.dumps(first)); print(json.dumps(dict(first, steps=[{}]))); print(json.dumps(first))',
        ):
            with self.subTest(output=output):
                _, responses, issues = self.run_adapter(output + "\nprint(json.dumps(second))")
                self.assertTrue(issues)
                self.assertEqual(set(responses), {"c2"})

    def test_partial_output_on_failure_keeps_valid_evidence_without_leaking_stderr(self):
        _, responses, issues = self.run_adapter("""
print(json.dumps(first))
sys.exit("sensitive_text")
""")
        self.assertEqual(set(responses), {"c1"})
        self.assertTrue(issues)
        self.assertNotIn("sensitive_text", str(issues))

    def test_extra_invalid_row_or_nonzero_exit_blocks_otherwise_complete_batch(self):
        for extra in ('print("not json")', "sys.exit(1)"):
            with self.subTest(extra=extra):
                _, responses, issues = self.run_adapter("print(json.dumps(first))\nprint(json.dumps(second))\n" + extra)
                self.assertEqual(set(responses), {"c1", "c2"})
                self.assertTrue(issues)

    def test_timeout_keeps_complete_lines(self):
        with patch.object(adapter, "TIMEOUT_SECONDS", 0.5):
            _, responses, issues = self.run_adapter("""
import time
print(json.dumps(first), flush=True)
time.sleep(10)
""")
        self.assertEqual(set(responses), {"c1"})
        self.assertTrue(issues)

    def test_output_limit_discards_truncated_record(self):
        with patch.object(adapter, "MAX_OUTPUT_BYTES", 150):
            _, responses, issues = self.run_adapter("""
print(json.dumps(first), flush=True)
print(json.dumps(dict(second, steps=["x" * 100000])))
""")
        self.assertEqual(set(responses), {"c1"})
        self.assertTrue(issues)
