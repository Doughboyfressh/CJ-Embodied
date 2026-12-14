"""Check every proof in the stream engine against an independent truth table."""

import itertools
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "examples/stream.ori"
sys.path.insert(0, str(ROOT))
from cj import engine

# Objects each rule would float, from the sample descriptions. The cube is
# withheld from inputs. Only the v2 catalog introduces the last hypothesis.
FLOATS = {
    "red-v1": {"ball", "wood", "metal"},
    "round-v1": {"ball", "marble"},
    "light-v1": {"ball", "wood", "marble"},
    "density-v1": {"ball", "wood", "cube"},
    "light-red-v1": {"ball", "wood"},
}


def expected(commands):
    active = {}
    predictions = {}
    catalog = "v1"
    generation = epoch = ticks = score = 0
    for index, cmd in enumerate(["", *commands]):
        op, _, arg = cmd.partition(" ")
        if op in ("act", "execute", "preview"):
            ticks += 1
            if op != "preview":
                score += predictions[int(arg)] == "floats"  # The held-out fixture floats.
        elif op not in ("", "predict", "plan", "learn", "apply"):
            generation = index
            if op == "recover":
                epoch += 1
            elif op == "catalog":
                catalog = arg
            elif op == "withdraw":
                del active[int(arg)]
            else:
                active[index] = (op, arg == "floats")

        rules = [name for name, objects in FLOATS.items()
                 if (catalog == "v2" or name != "light-red-v1")
                 and all((obj in objects) == yes for obj, yes in active.values())]
        votes = [name for name in rules if "cube" in FLOATS[name]]
        outcomes = {"floats" if name in votes else "sinks" for name in rules}
        verdict = "disputed" if len(outcomes) > 1 else next(iter(outcomes), "conflict")
        if op in ("predict", "apply", "plan"):
            predictions[index] = verdict
        allowed = int(verdict in ("floats", "sinks"))
        yield (f"{catalog}|{generation}|{epoch}|{verdict}|{','.join(rules)}|"
               f"{','.join(votes)}|{','.join(map(str, active))}|"
               f"{allowed}|{allowed}|{int(len(rules) == 1)}|{ticks}|{score}\n")


class DecisionParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        native = Path(tmp.name) / "stream"
        image = Path(tmp.name) / "stream.fab"
        fabric = ROOT / "build/fabric"
        cls.env = os.environ.copy()
        cls.env.pop("FABRIC_STATS", None)
        cls.env.pop("FABRIC_FUEL", None)
        subprocess.run([ROOT / "origin.sh", "compile", SOURCE, native], check=True, timeout=60)
        image.write_bytes(subprocess.check_output(
            [fabric, ROOT / "build/originc.fab", "--fabric"], input=SOURCE.read_bytes(),
            env=cls.env, timeout=60))
        cls.targets = {"native": [native], "guest": [fabric, image]}

    def check(self, data, want=None, mode="--engine", *args):
        for target, command in self.targets.items():
            with self.subTest(target=target, mode=mode, args=args, journal=data[-140:]):
                run = subprocess.run([*command, mode, *args], input=data.encode(), env=self.env,
                                     capture_output=True, timeout=10)
                if want is None:
                    self.assertEqual(run.returncode, 1)
                    self.assertTrue(run.stderr)
                else:
                    self.assertEqual(run.returncode, 0, run.stderr)
                    self.assertEqual(run.stderr, b"")
                    self.assertEqual(run.stdout, want.encode())

    def valid(self, commands):
        self.check("".join(c + "\n" for c in commands), "".join(expected(commands)))

    def test_all_evidence_sets_across_catalogs(self):
        # Every subset of the eight possible facts, including opposite reports.
        objects = ("ball", "wood", "marble", "metal")
        options = ((), ("floats",), ("sinks",), ("floats", "sinks"))
        for reports in itertools.product(options, repeat=4):
            base = [f"{obj} {result}" for obj, pair in zip(objects, reports) for result in pair]
            self.valid(base + ["predict", "catalog v2", "predict", "catalog v1", "predict"])
            lines = base + ["predict"]
            fields = list(expected(lines))[-1].split("|")
            count = len(fields[4].split(",")) if fields[4] else 0
            self.check("\n".join(lines), f"{len(lines)} predict | {fields[3]} | rules={count}\n",
                       "--replay")

    def test_withdrawals_recovery_and_scoring(self):
        self.valid([])
        self.valid(["marble floats", "predict", "plan 2", "act 2", "marble sinks",
                    "predict", "withdraw 1", "metal sinks", "predict", "learn 9", "act 9",
                    "catalog v2", "recover", "predict", "catalog v1", "predict", "act 16"])

    def test_forbidden_uses(self):
        for use in ("plan", "act", "learn"):
            self.check(f"predict\n{use} 1\n")
            self.check(f"ball sinks\npredict\n{use} 2\n")
            good = "marble sinks\nmetal sinks\npredict\n"
            for change in ("recover", "catalog v2", "catalog v2\ncatalog v1", "ball floats",
                           "ball floats\nwithdraw 4", "withdraw 2", "metal floats"):
                self.check(f"{good}{change}\n{use} 3\n")
            self.check(good + f"{use} 1\n")
        self.check("marble floats\npredict\nlearn 2\n")

    def test_reuse_of_lessons_and_plans(self):
        base = ["marble sinks", "metal sinks", "predict", "learn 3", "apply 4", "plan 5"]
        self.valid(base + ["execute 6", "apply 4", "act 8", "learn 8", "apply 10"])
        self.valid(["catalog v2", "marble floats", "predict", "plan 3", "plan 3",
                    "execute 5", "execute 4"])
        for bad in ("apply 3", "apply 5", "apply 6", "execute 3", "execute 4", "act 6",
                    "execute 6\nexecute 6", "execute 6\nexecute 7"):
            self.check("\n".join(base + [bad]) + "\n")
        for change in ("recover", "catalog v2", "catalog v2\ncatalog v1", "withdraw 2",
                       "ball floats", "metal floats", "ball floats\nwithdraw 7"):
            for use in ("apply 4", "execute 6", "act 5"):
                self.check("\n".join(base + [change, use]) + "\n")

    def test_preview_requires_current_authority_without_scoring(self):
        base = ["marble sinks", "metal sinks", "predict", "act 3"]
        for commands, ref in ((base, "3"), (base + ["predict"] * 252, "256")):
            want = "".join(expected(commands + ["preview " + ref]))
            self.check("\n".join(commands) + "\n", want, "--engine", "--preview", ref)
        for data, ref in (("predict", "1"), ("ball sinks\npredict", "2"),
                          ("\n".join(base), "03"), ("\n".join(base), "4"),
                          ("\n".join(base + ["recover"]), "3")):
            self.check(data + "\n", None, "--engine", "--preview", ref)

    def test_views_of_decisions_plans_and_lessons(self):
        def view(commands, ref, result=None):
            data = "".join(c + "\n" for c in commands)
            want = None if result is None else "".join(expected(commands)) + result + "\n"
            self.check(data, want, "--engine", "--view", str(ref))

        view([], 0, "|")
        view(["predict"], 1, "current|0")
        view(["ball sinks", "predict"], 2, "current|0")
        view(["marble floats", "predict"], 2, "current|1")
        base = ["marble sinks", "metal sinks", "predict", "plan 3", "learn 3",
                "apply 5", "plan 6", "learn 6", "act 3", "plan 3"]
        view(base, 0, "4,7,10|5,8")
        view(base + ["execute 7"], 0, "4,10|5,8")
        view(base + ["execute 7"], 6, "current|1")
        for changes in (["recover"], ["catalog v2", "catalog v1"], ["withdraw 2"],
                        ["metal floats"], ["ball floats", "withdraw 11"]):
            view(base + changes, 0, "|")
            view(base + changes, 3, "stale|0")
            view(base + changes, 6, "stale|0")
        view(base + ["recover", "predict", "plan 12"], 0, "13|")
        view(base + ["plan 3"] * 246, 0, "4,7,10," + ",".join(map(str, range(11, 257))) + "|5,8")
        for invalid in (1, 4, 5, 9, 11, "00", "03", "-1", ""):
            view(base, invalid)

    def test_canonical_lines_and_references(self):
        for bad in ("\n", "predict", "predict\r\n", "predict\x00\n", "predict \n",
                    "catalog v1\n", "catalog v2\ncatalog v2\n", "catalog v3\n",
                    "observe ball floats\n", "cube floats\n", "recover 1\n", "recall 3\n",
                    "withdraw 1\nwithdraw 1\n", "withdraw 3\n", "withdraw 4\n",
                    "act 03\n", "plan +3\n", "learn 4\n", "act 3\nact 4\n"):
            self.check("marble sinks\nmetal sinks\npredict\n" + bad)

    def test_event_limit(self):
        full = ["catalog v2"] + ["ball floats"] * 255
        self.valid(full)
        self.valid(full[:253] + ["withdraw 253", "predict", "recover"])
        self.check("\n".join(full + ["predict"]) + "\n")

    @patch.object(engine, "_native", return_value=Path("test-native"))
    def test_host_rejects_malformed_proofs(self, _native):
        first = next(expected([])).encode()
        for bad in (b"", first[:-1], first * 2, first + b"\n", b"\xff\n",
                    first.replace(b"v1|", b"v3|", 1), first.replace(b"disputed", b"unknown"),
                    first.replace(b"red-v1", b"round-v1"), first.replace(b"||", b"|1|"),
                    first.replace(b"|0|", b"|2|"), first.replace(b"|0\n", b"|1\n")):
            with self.subTest(proof=bad), patch.object(engine, "_execute", return_value=bad):
                with self.assertRaises(ValueError):
                    engine.run([])


if __name__ == "__main__":
    unittest.main(verbosity=2)
