"""Compare both Origin targets with a finite, independent model of numeric evidence."""

import itertools
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import engine


def expected(history, subject, x, *, ticks=0, score=0):
    """Enumerate every allowed slope. All samples must imply the same intercept."""
    names = subject.split("/")
    points = {}
    generation = epoch = 0
    for n, command in enumerate(history, 1):
        op, *args = command.split()
        if op == "recover":
            epoch += 1
        elif op == "teach" and args[0] in names:
            points[n] = (args[0], int(args[1]), int(args[2]))
        elif op == "withdraw" and int(args[0]) in points:
            del points[int(args[0])]
        else:
            continue
        generation = n

    value = x
    stages = []
    verdict = "value"
    for name in reversed(names):
        if not 0 <= value <= 999:
            verdict = "range"
            break
        rows = [(a, b) for key, a, b in points.values() if key == name]
        rules = []
        outputs = set()
        for slope in range(10):
            offsets = {b - a * slope for a, b in rows}
            if len(offsets) == 1:
                intercept = offsets.pop()
                rules.append(dict(slope=slope, intercept=intercept))
                outputs.add(value * slope + intercept)
        stages.append(dict(name=name, input=value, rules=rules))
        if len(outputs) != 1:
            verdict = "disputed" if outputs else "conflict" if rows else "missing"
            break
        value = outputs.pop()

    ok = verdict == "value"
    return dict(catalog="affine-v1", subject=subject, input=x, generation=generation,
                epoch=epoch, verdict=verdict, value=value if ok else None,
                active=list(points), answer=ok, act=ok,
                learn=ok and all(len(s["rules"]) == 1 for s in stages),
                ticks=ticks, score=score, stages=stages)


class AffineParity(unittest.TestCase):
    def check_sequences(self, commands):
        proofs = engine.run(commands)
        self.assertEqual(len(proofs), len(commands) + 1)
        for n, command in enumerate(commands, 1):
            op, *args = command.split()
            if op in ("teach", "predict") and args:
                self.assertEqual(proofs[n], expected(commands[:n], args[0], int(args[1])),
                                 (n, command))

    def test_all_slopes_repeated_points_and_corrections(self):
        commands = []
        for m, name in enumerate("abcdefghij"):
            # Each family has one point of agreement, then a unique slope,
            # a contradiction, withdrawal and a test beyond its observations.
            commands += [f"predict {name} 0", f"teach {name} 9 7", f"teach {name} 9 7",
                         f"predict {name} 8", f"teach {name} 11 {7 + 2*m}",
                         f"predict {name} 0", f"teach {name} 9 8", f"predict {name} 9",
                         f"withdraw {len(commands) + 7}", f"predict {name} 999"]
        commands += ["teach zzzzzzzz 1 9999", "teach zzzzzzzz 0 9990", "predict zzzzzzzz 999",
                     "teach negative 999 9", "teach negative 998 0", "predict negative 0"]
        self.check_sequences(commands)

    def test_all_ordered_pairs_on_a_small_grid(self):
        # Includes equal inputs, fractional and negative slopes, and slopes
        # on both sides of the upper bound. Each pair gets its own name.
        rows = (0, 1, 9, 10)
        for x in range(3):
            commands = []
            for i, (y, u, v) in enumerate(itertools.product(rows, range(3), rows)):
                name = chr(97 + i // 26) + chr(97 + i % 26)
                commands.extend([f"teach {name} {x} {y}", f"teach {name} {u} {v}",
                                 f"predict {name} 3"])
            self.check_sequences(commands)

    def test_composition_and_intermediate_limits(self):
        # An outer constant must never disguise a disputed or unavailable input.
        self.check_sequences([
            "teach flat 0 7", "teach flat 1 7", "predict flat/scale 7",
            "teach scale 1 2", "predict flat/scale 7", "predict flat/scale 1",
            "teach scale 2 4", "predict flat/scale 499", "predict flat/scale 500",
            "predict scale/flat 7", "predict other/scale 7",
            "teach offset 1 0", "teach offset 2 1", "predict offset 0",
            "predict flat/offset 0", "predict flat/offset 1",
            "teach flat 0 8", "predict flat/scale 1", "predict scale/flat 1",
            "teach scale 2 7", "predict flat/scale 2", "withdraw 17", "predict flat/scale 2",
            "withdraw 20", "predict flat/scale 2",
        ])

    def test_scoped_revalidation_and_order(self):
        base = ["teach tax 0 3", "teach tax 1 5", "teach taxi 0 1", "teach taxi 1 4",
                "predict tax/taxi 7", "learn 5", "apply 6 9", "plan 7"]
        unrelated = ["catalog v2", "teach catalog 0 1", "withdraw 10"]
        # Current lookup of a prior ID must keep that event's own arguments.
        for change in ([], ["teach tax 0 3"], ["withdraw 3"], ["recover"]):
            journal = base + unrelated + change
            want = expected(journal, "tax/taxi", 9)
            self.assertEqual(engine.run(journal, query="@7", native=True)[-1], want)
            self.assertEqual(engine.run(journal, query="tax/taxi 9")[-1], want)
            view = engine.run(journal, view=7)
            self.assertEqual(view[-2], want)
            self.assertEqual(view[-1], dict(freshness="stale" if change else "current",
                                            usable=not change, changes=[12] if change else []))
            if change:
                with self.assertRaises(ValueError):
                    engine.run(journal + ["execute 8"])
        journal = base + unrelated + ["execute 8"]
        self.assertEqual(engine.run(journal, query="@8")[-1],
                         expected(journal, "tax/taxi", 9, ticks=1))

    def test_lesson_at_a_new_input_cannot_skip_a_stage(self):
        base = ["teach flat 0 7", "teach flat 1 7", "teach offset 0 1", "teach offset 1 2",
                "predict flat/offset 998", "learn 5", "apply 6 999"]
        # The new intermediate is 1000. The original entry remains usable.
        view = engine.run(base, view=7)
        self.assertEqual(view[-2], expected(base, "flat/offset", 999))
        self.assertEqual(view[-1], dict(freshness="current", usable=False, changes=[]))
        for op in ("act 7", "plan 7", "learn 7"):
            with self.assertRaises(ValueError):
                engine.run(base + [op])
        self.assertEqual(engine.run(base + ["apply 6 998"])[-1], expected(base, "flat/offset", 998))

    def test_full_profile(self):
        commands = ["teach a 2 4", "teach b 4 2"] * 127 + ["predict b/a 2", "plan 255"]
        want = expected(commands, "b/a", 2)
        self.assertEqual(engine.run(commands, query="b/a 2")[-1], want)
        self.assertEqual(engine.run(commands, preview=255)[-2:], [want, dict(want, ticks=1)])
        self.assertEqual(engine.run(commands, view=0)[-1], {"plans": [256], "lessons": []})
        with self.assertRaises(ValueError):
            engine.run(commands + ["execute 256"])

    def test_invalid_commands_and_queries(self):
        for command in ("teach a 01 2", "teach a 1 02", "teach a 0 10000", "teach a 1000 1",
                        "teach cube 0 4", "teach a/b 1 2", "teach a1 1 2", "teach  1 2",
                        "teach abcdefghi 1 2", "predict a/b/c 3", "predict a/a 4", "predict /a 4",
                        "predict a 00", "predict a 1000", "predict a 1 2", "apply 4 01"):
            for native in (False, True):
                with self.subTest(command=command, native=native), self.assertRaises(ValueError):
                    engine.run(["teach a 0 1", "teach a 1 2", "predict a 4", "learn 3", command],
                               native=native)
        for query in ("a 01", "a 1\npredict", "@0", "@1", "@01", "cube 1", "a/a 0"):
            with self.subTest(query=query), self.assertRaises(ValueError):
                engine.run([], query=query)

    def test_fault_and_malformed_numeric_outputs(self):
        commands = ["teach a 0 5", "teach a 1 7"]
        with patch.dict(os.environ, {"FABRIC_FUEL": "1"}), self.assertRaises(ValueError):
            engine.run(commands, native=True, query="a 3")
        prefix = "affine-v1|2|0|value|a|3|11|1,2|1|1|1|0|0|"
        self.assertEqual(engine._proof(prefix + "a:3:2,5", 2), expected(commands, "a", 3))
        for tail in ("a:3:0,-0", "a:3:0,+2", "a:3:10,0", "a:3:1,0/0,1",
                     "a:3:0,0/0,0", "a:03:2,5", "b:3:2,5", "a:3:;a:3:", "a:3:0,10000"):
            with self.subTest(tail=tail), self.assertRaises(ValueError):
                engine._proof(prefix + tail, 2)

    @patch.object(engine, "_native", return_value="unused")
    def test_identical_wrong_targets_are_rejected(self, _native):
        # Agreement between the two backends is insufficient if neither
        # returned a proof for the requested subject and input.
        header = b"v1|0|0|disputed|red-v1,round-v1,light-v1,density-v1|density-v1||0|0|0|0|0\n"
        for name, x in (("a", 3), ("a", 4), ("b", 3)):
            row = f"affine-v1|0|0|missing|{name}|{x}|||0|0|0|0|0|{name}:{x}:\n"
            with patch.object(engine, "_execute", return_value=header + row.encode()):
                if name == "a" and x == 3:
                    self.assertEqual(engine.run([], query="a 3")[-1], expected([], "a", 3))
                else:
                    with self.assertRaises(ValueError):
                        engine.run([], query="a 3")


if __name__ == "__main__":
    unittest.main(verbosity=2)
