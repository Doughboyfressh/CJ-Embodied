"""Check continuity and minimal evidence by enumerating rules and subsets."""

import itertools
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import engine

if __package__:
    from .decision_parity import FLOATS
else:
    from decision_parity import FLOATS


def evaluate(rule, x):
    return rule.get("square", 0) * x * x + rule["slope"] * x + rule["intercept"]


def solve(facts, versions, subject, x):
    """Derive a decision from the selected observations alone."""
    if subject == "cube":
        version = versions[subject]
        rules = [name for name, objects in FLOATS.items()
                 if (version == "v2" or name != "light-red-v1")
                 and all((obj in objects) == y for _, obj, y in facts.values())]
        floating = [name for name in rules if "cube" in FLOATS[name]]
        outcomes = {"floats" if name in floating else "sinks" for name in rules}
        verdict = "disputed" if len(outcomes) > 1 else next(iter(outcomes), "conflict")
        return dict(catalog=version, verdict=verdict, rules=rules, floating=floating,
                    answer=len(outcomes) == 1, learn=len(rules) == 1)

    stages = []
    value = x
    verdict = "value"
    for name in reversed(subject.split("/")):
        if not 0 <= value <= 999:
            verdict = "range"
            break
        rows = [(a, b) for key, a, b in facts.values() if name == key]
        rules = []
        for square in range(2 if versions[name] == "v2" else 1):
            for slope in range(10):
                offsets = {b - slope * a - square * a * a for a, b in rows}
                if len(offsets) == 1:
                    rule = dict(slope=slope, intercept=offsets.pop())
                    if square:
                        rule["square"] = square
                    rules.append(rule)
        stages.append(dict(name=name, input=value, rules=rules))
        outputs = {evaluate(rule, value) for rule in rules}
        if len(outputs) != 1:
            verdict = "disputed" if outputs else "conflict" if rows else "missing"
            break
        value = outputs.pop()
    modes = ["curve-v1" if versions[name] == "v2" else "affine-v1" for name in subject.split("/")]
    ok = verdict == "value"
    return dict(catalog="/".join(modes) if "curve-v1" in modes else "affine-v1",
                verdict=verdict, subject=subject, input=x, stages=stages,
                value=value if ok else None, answer=ok,
                learn=ok and all(len(stage["rules"]) == 1 for stage in stages))


def challenge(state):
    for stage in state.get("stages", []):
        if len(stage["rules"]) > 1:
            for x in range(1000):
                values = dict.fromkeys(evaluate(rule, x) for rule in stage["rules"])
                outputs = [v for v in values if 0 <= v <= 9999]
                if len(outputs) >= 2:
                    return dict(name=stage["name"], input=x, outputs=outputs[:2])
    return None


def claims(state):
    # Include every intermediate value, even if the final function is constant.
    if "stages" in state:
        point = [s["input"] for s in state["stages"]] + [state["value"]]
        lesson = state["stages"]
    else:
        point, lesson = state["verdict"], state["rules"]
    return dict(answer=point if state["answer"] else None,
                lesson=lesson if state["learn"] else None)


class ReasoningOracle(unittest.TestCase):
    def reject(self, commands, **options):
        # A failing replay stops engine.run before the second backend.
        for native in (False, True):
            with self.subTest(native=native), self.assertRaises(ValueError):
                engine.run(commands, native=native, **options)

    def check(self, before, subject="cube", x=None, after=(), probe=None):
        pred = len(before) + 1
        query = "predict" if x is None else f"predict {subject} {x}"
        commands = [*before, query, *after]
        proofs = engine.run(commands, view=pred, audit=True)
        current, audit = proofs[-2:]
        versions = dict.fromkeys(subject.split("/"), "v1")
        facts = {}
        changes = []
        generation = epoch = 0

        def proof(rows):
            result = solve(rows, versions, subject, x)
            return dict(result, generation=generation, epoch=epoch, active=list(rows),
                        act=result["answer"], ticks=0, score=0)

        for n, command in enumerate(commands, 1):
            op, *args = command.split()
            if op == "catalog":
                key = "cube" if len(args) == 1 else args[0]
                if key not in versions:
                    continue
                versions[key] = args[-1]
            elif op == "recover":
                epoch += 1
            elif op == "teach" and args[0] in versions:
                facts[n] = (args[0], int(args[1]), int(args[2]))
            elif op in ("wood", "ball", "marble", "metal") and subject == "cube":
                facts[n] = ("cube", op, args[0] == "floats")
            elif op in ("withdraw", "correct") and int(args[0]) in facts:
                key, a, _ = facts.pop(int(args[0]))
                if op == "correct":
                    facts[n] = (key, a, args[1] == "floats" if key == "cube" else int(args[1]))
            elif n != pred:
                continue

            if n != pred:
                generation = n
            if n < pred:
                continue
            state = proof(facts)
            now = claims(state)
            if n == pred:
                self.assertEqual(proofs[pred], state)
                original = now
                lost = {key: n if value is None else None for key, value in now.items()}
            else:
                changes.append(n)
                for key, value in original.items():
                    if lost[key] is None and (op in ("catalog", "recover") or value != now[key]):
                        lost[key] = n

        self.assertEqual(current, state)
        self.assertEqual(audit["changes"], changes)
        self.assertEqual(audit["lost"], lost)
        self.assertEqual(audit["challenge"], challenge(current))
        self.assertEqual(audit["permissions"], dict(answer=lost["answer"] is None,
                         lesson=lost["lesson"] is None, act=not changes and current["answer"]))

        # Test sufficiency and minimum cardinality without choosing a tie-break.
        def subset(ids):
            selected = {i: facts[i] for i in ids}
            return claims(solve(selected, versions, subject, x))

        for key, value in now.items():
            witness = audit["support"][key]
            if value is None:
                self.assertEqual(witness, [])
                continue
            self.assertEqual(subset(witness)[key], value)
            for size in range(len(witness)):
                for ids in itertools.combinations(facts, size):
                    self.assertNotEqual(subset(ids)[key], value, (key, ids, witness))

        if probe is not None:
            branch = engine.run(commands, probe=(pred, probe))
            self.assertEqual(branch[:-1], proofs[:-1])
            self.assertEqual(branch[-1], proof({i: row for i, row in facts.items() if i != probe}))
        if after:
            renewed = commands + [f"renew {pred}"]
            if lost["answer"] is None:
                self.assertEqual(engine.run(renewed), proofs[:-1])
            else:
                self.reject(renewed)

    def test_stream_observation_grid(self):
        objects = ("ball", "wood", "marble", "metal")
        for catalog in ([], ["catalog v2"]):
            for reports in itertools.product(("", "floats", "sinks"), repeat=len(objects)):
                rows = [f"{obj} {y}" for obj, y in zip(objects, reports) if y]
                with self.subTest(catalog=catalog, rows=rows):
                    self.check(catalog + rows)

    def test_all_curve_catalog_rules_and_sizes_of_witness(self):
        # At small x, two points can admit both a line and a curve. A later
        # pair may be sufficient even if the first pair admits both.
        for q, m in itertools.product(range(2), range(10)):
            for xs in ((0, 1), (0, 1, 2), (0, 0, 1, 2, 9)):
                with self.subTest(q=q, m=m, xs=xs):
                    rows = [f"teach a {x} {q*x*x + m*x + 7}" for x in xs]
                    self.check(["catalog a v2", *rows], "a", 999)

    def test_composition_both_catalogs_and_alternative_proofs(self):
        rows = ["teach b 1 1", "teach a 1 4", "teach b 2 2", "teach a 2 7",
                "teach b 0 0", "teach a 0 1"]
        for a, b, x in itertools.product((False, True), (False, True), (1, 5)):
            catalogs = ["catalog a v2"] * a + ["catalog b v2"] * b
            with self.subTest(catalogs=catalogs, x=x):
                self.check(rows + catalogs, "a/b", x, probe=4)
                self.check(rows + catalogs, "a/b", x,
                           ["withdraw 6", "teach a 0 1", "withdraw 5", "teach b 0 0"])

    def test_discriminating_inputs_and_bounds(self):
        for sample, x in (("999 0", 0), ("0 9999", 0), ("21 0", 21), ("0 0", 1)):
            self.check(["catalog a v2", f"teach a {sample}"], "a", x)
        self.check(["catalog a v2", "teach a 999 0", "teach a 999 1"], "a", 999, probe=3)
        self.check(["catalog a v2", "teach a 999 9999", "teach a 998 7993"], "a", 0)
        self.check(["catalog a v2", "teach a 0 0", "teach a 1 10"], "b/a", 999)
        self.check(["catalog a v2", "teach a 0 0", "teach a 1 10"], "b/a", 0)
        # At x=999 the outputs coincide. Below it only one candidate is teachable.
        self.check(["catalog a v2", "teach a 999 0", "teach b 0 0"], "b/a", 999)

    def test_continuity_including_restorations_and_hard_barriers(self):
        rows = ["teach a 0 0", "teach a 1 1", "teach b 0 7", "teach b 1 7"]
        for x in (0, 2):
            for changes in (["correct 2 2", "correct 6 1"], ["catalog a v2", "catalog a v1"],
                            ["catalog v2", "catalog ab v2"], ["recover"],
                            ["teach a 0 1", "withdraw 6"], ["withdraw 2", "teach a 1 1"]):
                with self.subTest(x=x, changes=changes):
                    self.check(rows, "b/a", x, changes)
        self.check(["marble floats", "wood sinks"], after=["correct 2 floats"], probe=4)
        self.check(["marble sinks", "metal sinks"], after=["catalog v2", "catalog v1"])
        self.check(["ball sinks"], after=["withdraw 1", "metal floats"], probe=4)

    def test_repeated_renewals_remember_distinct_first_losses(self):
        # The last unique rule disappears at 9. The answer is interrupted
        # at 13. At 14 both can be proved again, using a different rule.
        self.check(["teach fare 0 1", "teach fare 1 2"], "fare", 0, [
            "renew 3", "teach fare 2 3", "renew 3", "withdraw 2", "renew 3",
            "withdraw 5", "renew 3", "teach fare 1 4", "renew 3",
            "teach fare 0 7", "withdraw 13",
        ], probe=11)

    def test_repeated_withdrawals_then_probe_each_stage(self):
        # Removing x=2 admits a line for a and a curve for b. Both still
        # agree at 0. The query at 3 requires both rules to be unique.
        rows = ["catalog a v2", "catalog b v2",
                "teach a 0 0", "teach a 1 1", "teach a 2 4",
                "teach b 0 7", "teach b 1 10", "teach b 2 13"]
        changes = ["withdraw 5", "withdraw 8", "teach a 2 4", "teach b 2 13",
                   "withdraw 12", "withdraw 13", "teach a 2 4", "teach b 2 13"]
        for x, omitted in itertools.product((0, 3), (16, 17)):
            with self.subTest(x=x, omitted=omitted):
                self.check(rows, "b/a", x, changes, probe=omitted)

    def test_probe_at_capacity_and_invalid_requests(self):
        # Only the last two reports together rule out the rival curve.
        before = ["catalog a v2"] + ["teach a 0 3"] * 252 + ["teach a 1 12", "teach a 9 84"]
        self.check(before, "a", 7, probe=255)
        history = ["teach a 0 3", "predict a 0", "withdraw 1", "ball floats"]
        for options in (dict(audit=True), dict(audit=True, view=0), dict(audit=True, view=1),
                        dict(probe=(2, 1)), dict(probe=(2, 4)), dict(probe=(1, 1)),
                        dict(probe=(2, 0)), dict(probe=(2, 5)), dict(probe=(2, 4), view=2),
                        dict(probe=(False, 1)), dict(probe=(2,)), dict(probe=(2, 1), audit=True)):
            with self.subTest(options=options):
                self.reject(history, **options)

    def test_many_composed_renewals_at_capacity_on_default_fuel(self):
        # Each of 63 predictions crosses the same 126 evidence revisions.
        # Both stages keep 20 candidates throughout. A valid journal must
        # still replay under Fabric's normal instruction budget.
        inner, outer = "abcdefgh", "bcdefghi"
        report = f"teach {outer} 999 9999"
        base = [f"catalog {inner} v2", f"catalog {outer} v2", f"teach {inner} 999 999", report]
        predictions = [f"predict {outer}/{inner} 999"] * 63
        commands = base + predictions + [report] * 126 + [f"renew {n}" for n in range(5, 68)]
        self.assertEqual(len(commands), 256)
        proofs = engine.run(commands, view=5, audit=True)
        current, audit = proofs[-2:]
        self.assertEqual(current["value"], 9999)
        self.assertEqual([len(s["rules"]) for s in current["stages"]], [20, 20])
        self.assertEqual(proofs[194:257], [current] * 63)
        self.assertEqual(audit["changes"], list(range(68, 194)))
        self.assertEqual(audit["permissions"], dict(answer=True, lesson=False, act=False))
        self.assertEqual(audit["lost"], dict(answer=None, lesson=5))
        self.assertEqual(audit["challenge"], dict(name=inner, input=0, outputs=[999, 0]))

    def test_matching_false_continuity_claims(self):
        # Each final change breaks one claim. Supply both backends with
        # identical, otherwise valid receipts that falsely preserve it.
        line = ["teach a 0 0", "teach a 1 1"]
        flat = line + ["teach b 0 7", "teach b 1 7"]
        cube = ["marble sinks", "metal sinks", "predict"]
        cases = [
            ("answer", line + ["predict a 2", "correct 2 2"]),
            ("answer", flat + ["predict b/a 2", "correct 2 2"]),
            ("answer", line + ["predict a 0", "catalog a v2"]),
            ("answer", cube + ["recover"]),
            ("answer", cube + ["correct 2 floats"]),
            ("lesson", flat + ["predict b/a 0", "correct 2 2"]),
            ("lesson", ["marble floats", "wood sinks", "predict", "correct 2 floats"]),
        ]
        binary = engine._native()
        for claim, commands in cases:
            with self.subTest(claim=claim, commands=commands):
                number = len(commands) - 1
                payload = ("\n".join(commands) + "\n").encode()
                rows = engine._execute([binary, "--engine", "--view", str(number), "--audit"],
                                       payload).splitlines()
                fields = rows[-1].split(b"|")
                index = 0 if claim == "answer" else 1
                self.assertEqual(fields[index], b"0")
                fields[index], fields[index + 3] = b"1", b"0"
                rows[-1] = b"|".join(fields)
                with patch.object(engine, "_native", return_value=binary), \
                        patch.object(engine, "_execute", return_value=b"\n".join(rows) + b"\n"), \
                        self.assertRaisesRegex(ValueError, claim + " continuity"):
                    engine.run(commands, view=number, audit=True)

                # A renewal receipt has the same shape as the current
                # proof. Losing only the old lesson must still allow it.
                renewal = commands + [f"renew {number}"]
                if claim == "lesson":
                    self.assertTrue(engine.run(renewal)[-1]["learn"])
                else:
                    raw = b"\n".join(rows[:-2]) + b"\n"
                    with patch.object(engine, "_native", return_value=binary), \
                            patch.object(engine, "_execute", return_value=raw), \
                            self.assertRaisesRegex(ValueError, "answer continuity"):
                        engine.run(renewal)

    @patch.object(engine, "_native", return_value=Path("mock"))
    def test_malformed_audit_and_probe_even_when_backends_agree(self, _native):
        commands = ["catalog a v2", "teach a 0 3", "predict a 0", "renew 3"]
        initial = "v1|0|0|disputed|red-v1,round-v1,light-v1,density-v1|density-v1||0|0|0|0|0"
        empty = "curve-v1|1|0|missing|a|0|||0|0|0|0|0|a:0:"
        point = "curve-v1|2|0|value|a|0|3|2|1|1|0|0|0|a:0:" + "/".join(f"{k},3" for k in range(20))
        omitted = "curve-v1|2|0|missing|a|0|||0|0|0|0|0|a:0:"
        history = [initial, empty, point, point, point]
        audit = "1|0|1|0|3|2||a:1:3:4"

        def receive(rows, **options):
            payload = ("\n".join(history + rows) + "\n").encode()
            with patch.object(engine, "_execute", return_value=payload):
                return engine.run(commands, **options)[-1]

        view = dict(view=3, audit=True)
        self.assertEqual(receive([point, "current|1|", audit], **view)["support"]["answer"], [2])
        self.assertEqual(receive([point, omitted], probe=(3, 2))["active"], [])
        for bad in ("1|0|1|0|1|2||", "1|0|0|0|3|2||", "1|0|1|0|3|1||",
                    "1|0|1|0|3|2||a:1:3:3", "1|0|1|0|3|2||b:1:3:4"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                receive([point, "current|1|", bad], **view)
        for bad in (point, omitted.replace("curve", "affine"), omitted.replace("a:0:", "b:0:"),
                    omitted.replace("|0|0|a:", "|1|0|a:"), omitted.replace("|2|", "|1|")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                receive([point, bad], probe=(3, 2))


if __name__ == "__main__":
    unittest.main(verbosity=2)
