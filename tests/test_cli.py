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

    def test_embedded_tools_preserve_binary_output_and_arguments(self):
        def output(*args):
            return subprocess.check_output([CLI, *args], cwd=self.folder, timeout=120)

        path = Path(output("build").decode().strip())
        self.assertTrue(path.is_absolute() and path.is_file())
        verified = json.loads(output("verify"))
        for image in ("origin", "kernel", "terra"):
            self.assertIs(verified[image], True)
        source = self.folder / "my experiment.ori"
        source.write_text('''fn main() -> Int {
            write(chr(0));
            write(arg(0));
            write(arg(1));
            write(arg(2));
            write(chr(255));
            return 0;
        }''')
        self.assertEqual(output("run", source.name, "a b", "--", "--life"),
                         b"\x00a b----life\xff")
        self.assertEqual(list(self.folder.iterdir()), [source])

    def test_origin_program_status_is_distinct_from_a_trap(self):
        path = self.folder / "status.ori"
        for end, code, stdout in (("7", 7, b"done\n"), ("1 / 0", 1, b"")):
            path.write_text('fn main() -> Int { print("done"); return ' + end + '; }')
            result = subprocess.run([CLI, "run", path], capture_output=True, timeout=120)
            self.assertEqual((result.returncode, result.stdout), (code, stdout))
            self.assertEqual(bool(result.stderr), code == 1)

    def test_machine_commands_reject_life_settings(self):
        for args in (("build",), ("verify",), ("run", "missing.ori")):
            self.assertIn("--life", self.command(*args, reject=True))
            proc = subprocess.run([CLI, "--backend", "native", *args], cwd=self.folder,
                                  capture_output=True, timeout=120)
            self.assertEqual(proc.returncode, 2)
            self.assertIn(b"fabric", proc.stderr)
        self.assertFalse(self.path.exists())


if __name__ == "__main__":
    unittest.main()
