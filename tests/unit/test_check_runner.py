"""Exercise the runner's log and exit contracts without a desktop."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest

from scripts.check import TAIL_BYTES, run_checks


class CheckRunnerTests(unittest.TestCase):
    def test_pass_keeps_child_output_and_artifacts_off_console(self):
        with tempfile.TemporaryDirectory() as directory:
            run_dir = Path(directory)
            console = StringIO()
            child = (
                "import os; from pathlib import Path; "
                "print('verbose child detail'); "
                "target = Path(os.environ['PDF_LOVER_TEST_OUTPUT']); "
                "target.mkdir(); (target / 'result.txt').write_text('artifact')"
            )
            with redirect_stdout(console):
                self.assertEqual(run_checks([("example", ["-c", child])], run_dir), 0)
            self.assertNotIn("verbose child detail", console.getvalue())
            self.assertIn("PASS 1/1", console.getvalue())
            self.assertEqual((run_dir / "artifacts/result.txt").read_text(), "artifact")
            summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
            self.assertTrue(summary["passed"])
            self.assertIn("verbose child detail", (run_dir / summary["checks"][0]["log"]).read_text())

    def test_failure_keeps_full_log_prints_bounded_tail_and_stops(self):
        with tempfile.TemporaryDirectory() as directory:
            run_dir = Path(directory)
            console = StringIO()
            steps = [
                ("failure", ["-c", "print('early detail'); print('x' * 9000); raise SystemExit('last error')"]),
                ("unreached", ["-c", "print('should not run')"]),
            ]
            with redirect_stdout(console):
                self.assertEqual(run_checks(steps, run_dir), 1)
            summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
            self.assertFalse(summary["passed"])
            self.assertEqual(summary["planned_checks"], 2)
            self.assertEqual([(x["name"], x["exit_code"]) for x in summary["checks"]], [("failure", 1)])
            tail = console.getvalue()
            self.assertNotIn("\r", tail)
            self.assertNotIn("early detail", tail)
            self.assertIn("last error", tail)
            self.assertLess(len(tail), TAIL_BYTES + 256)
            self.assertIn("early detail", (run_dir / summary["checks"][0]["log"]).read_text())
            self.assertFalse((run_dir / "02-unreached.log").exists())
