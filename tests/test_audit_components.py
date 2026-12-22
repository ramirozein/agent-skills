"""Exercise the audit pipeline without launching the CLI or scanning a real project."""

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/telemetry-audit/scripts"
sys.path.append(str(SCRIPTS))
try:
    from telemetry_audit import detection, files, reporting
    from telemetry_audit.models import Lead, Skipped, Source
    from telemetry_audit.scanner import collect
finally:
    sys.path.pop()


class PipelineTests(unittest.TestCase):
    def test_injected_detectors_share_deduplication_per_file(self):
        def first(source):
            yield Lead(1, "tool", "example")

        def second(source):
            yield Lead(2, "tool", "example")
            yield Lead(3, "setting", "example")

        sources = [Source(Path("a.py"), "private"), Skipped("binary"), Source(Path("b.py"), "")]
        report = collect(sources, (first, second), {"example": ("DISABLE_EXAMPLE", "1")})
        self.assertEqual(report.scanned, 2)
        self.assertEqual(report.skipped, {"binary": 1})
        self.assertEqual([h["line"] for h in report.findings], [1, 3, 1, 3])
        self.assertEqual(report.findings[-1]["opt_out"], "DISABLE_EXAMPLE=1")
        self.assertNotIn("private", reporting.as_json(report))
        self.assertEqual(json.loads(reporting.as_json(report)), reporting.as_dict(report))

    def test_consumer_stops_reading_at_the_result_limit(self):
        def sources():
            yield Source(Path("app.js"), "analytics.track('event')")
            self.fail("The reader should not be advanced after the limit")

        report = collect(sources(), (detection.inspect,), {}, max_results=1)
        self.assertTrue(report.incomplete)
        self.assertEqual(report.skipped, {"scan limit reached": 1})

    def test_shared_opt_out_respects_result_limit(self):
        def sources():
            yield Source(Path("build.sh"), "turbo run build\nnpx skills add demo")
            yield Source(Path(".env"), "DO_NOT_TRACK=1")
            self.fail("Expanding a shared opt-out must not advance the reader")

        report = collect(sources(), (detection.inspect,), {}, max_results=3)
        self.assertEqual(report.skipped, {"scan limit reached": 1})
        self.assertEqual(len(report.findings), 3)
        self.assertEqual(report.findings[-1]["kind"], "opt-out literal")
        self.assertEqual(report.findings[-1]["opt_out"], "DO_NOT_TRACK=1")

    def test_request_window_is_local_to_each_file_and_preserves_request_line(self):
        sources = [
            Source(Path("a.py"), "user_id"),
            Source(Path("b.py"), "requests.post(target)"),
            Source(Path("c.py"), "requests.post(target)\n\n\n\nuser_id"),
            Source(Path("d.py"), "requests.post(target)\n\n\n\n\nuser_id"),
        ]
        report = collect(sources, (detection.inspect,), {})
        self.assertEqual([(h["path"], h["line"]) for h in report.findings], [("c.py", 1)])

    def test_byte_budget_rejects_the_next_file_before_opening_it(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "a").write_bytes(b"abc")
            (root / "b").write_bytes(b"de")
            with patch.object(files, "MAX_TOTAL", 4):
                items = list(files.project_files(root))
            self.assertEqual(items, [Source(Path("a"), "abc"), Skipped("scan limit reached")])

    def test_unreadable_input_marks_the_report_incomplete(self):
        report = collect([Skipped("unreadable")], (), {})
        self.assertTrue(report.incomplete)
        self.assertEqual(report.scanned, 0)
        self.assertIn("unreadable", reporting.as_text(report))
