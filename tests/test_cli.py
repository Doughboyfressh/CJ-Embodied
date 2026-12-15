"""Check the public commands from a directory outside the repository."""

import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest


CLI = Path(__file__).resolve().parents[1] / "cj.sh"


class Commands(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.path = self.folder / "a life.json"

    def command(self, *args, reject=False):
        process = subprocess.run([CLI, "--life", self.path, *args], cwd=self.folder,
                                 text=True, capture_output=True, timeout=120)
        if reject:
            self.assertNotEqual(process.returncode, 0)
            self.assertEqual(process.stdout, "")
            self.assertNotIn("Traceback", process.stderr)
            return process.stderr
        self.assertEqual(process.returncode, 0, process.stderr)
        return json.loads(process.stdout)

    def test_challenge_a_false_positive_without_overwriting_the_past(self):
        demo = self.command("demo")
        self.assertEqual(demo["cold"]["models"], 608)
        self.assertEqual(demo["lamp"]["decision"], demo["trained"])
        self.assertIsNone(demo["without_trial_10"]["prediction"])
        self.assertEqual(demo["grip_comparison"], dict(
            all_readings=dict(remaining_before=415, tick=7, drive=4, cost=11, reading=1),
            without_trial_10=dict(remaining_before=415, tick=5, drive=2, cost=9, reading=0)))
        self.assertEqual(demo["replayed"]["revision"], 15)
        self.assertEqual(demo["replayed"]["spent"], 108)
        before = self.path.read_bytes()
        self.command("demo", reject=True)
        query = ["3", "2", "--idle", "2"]
        probe = self.command("ask", *query, "--probe")
        self.assertEqual((probe["tick"], probe["prediction"]), (6, 0))
        self.assertEqual(self.path.read_bytes(), before)
        # An instant lamp would agree with a sample at 7, but fails at 6.
        args = ["trial", "instant", *query, "--probe", "--at", "15", "--op", "challenge"]
        event = self.command(*args)
        self.assertEqual(event["result"]["decision"], probe)
        self.assertEqual(event["result"]["reading"], 1)
        self.assertEqual(event, self.command(*args))
        self.assertEqual(self.command("ask", *query)["models"], 0)
        self.assertIn("Contradictory", self.command("trial", "lamp", *query, reject=True))
        self.assertEqual(self.command("why", "15")["event"]["result"], demo["lamp"])
        self.command("forget", "16")
        self.assertEqual(self.command("ask", *query)["tick"], 7)
        self.command("restore", "16")
        self.assertEqual(self.command("status")["spent"], 118)

    def test_no_journal_on_invalid_input_or_preview(self):
        self.command("ask", "1", "4")
        self.command("trial", "grip", "1", "4", "--tick", "4", "--probe", reject=True)
        self.command("trial", "lamp", "4", "4", "--bias", "6", reject=True)
        self.command("why", "1", reject=True)
        self.assertFalse(self.path.exists())


if __name__ == "__main__":
    unittest.main()
