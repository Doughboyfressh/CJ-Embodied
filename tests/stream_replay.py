"""Run the same evidence journals through native and Fabric Origin programs."""

import itertools
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DRIVER = ROOT / "origin.sh"
SOURCE = ROOT / "examples/stream.ori"

# An independent truth table from the sample descriptions in examples/README.md.
# The held-out cube satisfies only the density rule.
RULES = {"red", "round", "light", "density"}
FLOAT_RULES = {
    "ball": RULES,
    "marble": {"round", "light"},
    "wood": {"red", "light", "density"},
    "metal": {"red"},
}


class StreamReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        native = Path(tmp.name) / "stream"
        image = Path(tmp.name) / "stream.fab"
        subprocess.run([DRIVER, "compile", SOURCE, native], check=True, timeout=60)
        image.write_bytes(subprocess.check_output([DRIVER, "emit-fabric", SOURCE], timeout=60))
        cls.targets = {"native": [native], "fabric": [ROOT / "build/fabric", image]}
        cls.env = os.environ.copy()
        cls.env.pop("FABRIC_STATS", None)
        cls.env.pop("FABRIC_FUEL", None)

    def check(self, journal, expected=None):
        for name, command in self.targets.items():
            with self.subTest(target=name, journal=journal[:120]):
                run = subprocess.run([*command, "--replay"], input=journal, env=self.env,
                                     capture_output=True, timeout=10)
                if expected is None:
                    self.assertEqual(run.returncode, 1)
                    self.assertTrue(run.stderr)
                else:
                    self.assertEqual(run.returncode, 0, run.stderr)
                    self.assertEqual(run.stderr, b"")
                    self.assertEqual(run.stdout, expected)

    def test_correction_preserves_original_prediction(self):
        journal = (b"ball floats\nmarble sinks\nmetal sinks\npredict\nmetal floats\n"
                   b"predict\nrecall 4\nwithdraw 5\npredict\nrecall 4\nrecall 9\n"
                   b"withdraw 3\npredict\nrecall 9\n")
        expected = (b"4 predict | floats | rules=1\n"
                    b"6 predict | conflict | rules=0\n"
                    b"7 recall 4 | then=floats | now=conflict | stale\n"
                    b"9 predict | floats | rules=1\n"
                    b"10 recall 4 | then=floats | now=floats | stale\n"
                    b"11 recall 9 | then=floats | now=floats | current\n"
                    b"13 predict | disputed | rules=2\n"
                    b"14 recall 9 | then=floats | now=disputed | stale\n")
        self.assertEqual((ROOT / "examples/stream.log").read_bytes(), journal)
        for data in (journal, journal.replace(b"\n", b"\r\n"), journal[:-1]):
            self.check(data, expected)

    def test_decision_reuse_and_invalidations(self):
        # Reading a decision leaves it current. Even a redundant observation
        # invalidates it, and withdrawing the observation cannot revive it.
        self.check(b"predict\npredict\nrecall 1\nball floats\nrecall 1\n"
                   b"withdraw 4\nrecall 1\nball sinks\npredict\nrecall 9\n"
                   b"withdraw 8\nrecall 9\n",
                   b"1 predict | disputed | rules=4\n"
                   b"2 predict | disputed | rules=4\n"
                   b"3 recall 1 | then=disputed | now=disputed | current\n"
                   b"5 recall 1 | then=disputed | now=disputed | stale\n"
                   b"7 recall 1 | then=disputed | now=disputed | stale\n"
                   b"9 predict | conflict | rules=0\n"
                   b"10 recall 9 | then=conflict | now=conflict | current\n"
                   b"12 recall 9 | then=conflict | now=disputed | stale\n")

    def test_withdrawal_is_by_event(self):
        self.check(b"marble floats\nmarble floats\nwithdraw 2\npredict\n"
                   b"withdraw 1\nrecall 4\n",
                   b"4 predict | sinks | rules=2\n"
                   b"6 recall 4 | then=sinks | now=disputed | stale\n")

    def test_all_observation_combinations(self):
        # Three states per object give 81 distinct evidence sets, including
        # counterfactual observations that differ from the built-in fixtures.
        for states in itertools.product((None, "floats", "sinks"), repeat=len(FLOAT_RULES)):
            surviving = RULES.copy()
            lines = []
            for (obj, predicted), outcome in zip(FLOAT_RULES.items(), states):
                if outcome:
                    lines.append(f"{obj} {outcome}")
                    surviving &= predicted if outcome == "floats" else RULES - predicted
            if not surviving:
                result = "conflict"
            elif "density" not in surviving:
                result = "sinks"
            else:
                result = "floats" if len(surviving) == 1 else "disputed"
            lines.append("predict")
            expected = f"{len(lines)} predict | {result} | rules={len(surviving)}\n"
            self.check("\n".join(lines).encode(), expected.encode())

    def test_order_independence(self):
        for observations in itertools.permutations([b"ball floats", b"metal sinks", b"marble sinks"]):
            self.check(b"\n".join(observations) + b"\npredict", b"4 predict | floats | rules=1\n")

    def test_journal_limit(self):
        events = b"ball floats\n" * 254 + b"predict\nrecall 255"
        self.check(events, b"255 predict | disputed | rules=4\n"
                           b"256 recall 255 | then=disputed | now=disputed | current\n")
        self.check(events + b"\npredict\n")

    def test_bad_commands_and_references(self):
        for data in [
            b"cube floats", b"cube sinks", b"plain wooden cube floats", b"predict floats",
            b"ball floats\ncube sinks\npredict", b"rock sinks", b"metal unknown", b"Ball floats",
            b"\n", b"predict\n\npredict", b" predict", b"predict ", b"ball  floats",
            b"ball\tfloats", b"predict\x00", b"predict\r", b"predict\rrecall 1",
            b"withdraw 1", b"recall 2\npredict", b"predict\nwithdraw 1",
            b"wood floats\nrecall 1", b"predict\nrecall 1\nrecall 2",
            b"ball floats\nwithdraw 1\nwithdraw 1", b"ball floats\nwithdraw 1\nwithdraw 2",
        ]:
            self.check(data)
        for prefix in (b"predict\nrecall ", b"ball floats\nwithdraw "):
            for ref in (b"", b"0", b"01", b"-1", b"+1", b" 1", b"1 ", b"1x", b"9" * 80):
                self.check(prefix + ref + b"\n")


if __name__ == "__main__":
    unittest.main(verbosity=2)
