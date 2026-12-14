"""Check saved discoveries against independently composed integer functions."""

import unittest

if __package__:
    from .discovery_oracle import Formula, lessons
else:
    from discovery_oracle import Formula, lessons
from cj import engine


SQUARE = Formula(0, 0, 1)
PLUS = Formula(0, 1, 1)


def tower(depth):
    """Learn x**(2**k) + 1 by prepending a square at each depth k."""
    log = lessons({"s": SQUARE, "t": PLUS})
    ids = [n for n, cmd in enumerate(log, 1) if cmd.startswith("learn ")]
    for name in "abcdefg"[:depth - 1]:
        log += [f"catalog {name} v3", f"scope {name} {ids[0]} {ids[-1]}",
                f"teach {name} 1 2", f"trace {name} 1 1", f"predict {name} 1"]
        log.append(f"learn {len(log)}")
        ids.append(len(log))
    return log, ids


def pair(programs, first, second, x):
    left, right = programs[first], programs[second]
    path = []
    for rule in left + right:
        if not 0 <= x <= 999:
            break
        x = rule(x)
        path.append(x)
    mid = path[len(left) - 1] if len(path) >= len(left) else None
    result = x if len(path) == len(left) + len(right) else None
    record = dict(first=first, second=second, intermediate=mid, value=result)
    if len(left) + len(right) > 2:
        record["path"] = path
    return record


class RecursiveOracle(unittest.TestCase):
    def check(self, proof, pairs):
        self.assertEqual(proof["stages"][0]["pairs"], pairs)
        values = {p["value"] for p in pairs}
        verdict = "range" if None in values else "disputed" if len(values) > 1 else "value"
        agreed = verdict == "value"
        self.assertEqual(proof["verdict"], verdict)
        self.assertEqual(proof["value"], next(iter(values)) if agreed else None)
        self.assertEqual(proof["answer"], agreed)
        self.assertEqual(proof["act"], agreed and len(pairs) == 1)
        self.assertEqual(proof["learn"], agreed and len(pairs) == 1)

    def reject(self, log):
        for native in (False, True):
            with self.assertRaises(ValueError):
                engine.run(log, native=native)

    def test_repeated_squaring_until_eight_steps(self):
        log, ids = tower(8)
        programs = {ids[0]: [SQUARE], ids[1]: [PLUS]}
        cases = {}
        for k, name in enumerate("abcdefg", 2):
            programs[ids[k]] = [SQUARE] * (k - 1) + [PLUS]
            for x in (0, 1, 2, 3, 5, 6, 31, 32, 999):
                log.append(f"predict {name} {x}")
                cases[len(log)] = pair(programs, ids[0], ids[k - 1], x)
        proofs = engine.run(log)
        for n, expected in cases.items():
            with self.subTest(command=log[n - 1]):
                self.check(proofs[n], [expected])
        self.reject(log + ["catalog z v3", f"scope z {ids[0]} {ids[8]}"])
        # The longest two fit (4 + 3). Five saved sources still exceed the limit.
        short, _ = tower(4)
        self.reject(short + ["catalog z v3", "scope z saved"])

    def test_both_lessons_nested(self):
        # Both orders yield 2 at zero. Only some can be distinguished by
        # an experiment with reportable endpoints and valid internal inputs.
        for i, j in ((2, 3), (3, 4), (3, 5)):
            with self.subTest(depths=(i, j)):
                log, ids = tower(j)
                a, b = ids[i], ids[j]
                programs = {ids[k]: [SQUARE] * (k - 1) + [PLUS] for k in (i, j)}
                log += ["catalog z v3", f"scope z {a} {b}", "teach z 0 2", "trace z 0 1"]
                xs = (0, 1, 2, 3, 6, 32)
                log.extend(f"predict z {x}" for x in xs)
                proofs = engine.run(log, view=len(log), audit=True)
                for n, x in enumerate(xs, len(log) - len(xs) + 1):
                    self.check(proofs[n], [pair(programs, a, b, x), pair(programs, b, a, x)])
                challenge = dict(name="z", input=1, outputs=[257, 17]) if j == 3 else None
                self.assertEqual(proofs[-1]["challenge"], challenge)

    def test_trace_addresses_the_lesson_boundary(self):
        # 2x then 6x and 6x then 2x start with the same primitive. The
        # top-level boundary is the only place to distinguish them.
        log = lessons({"a": Formula(2), "b": Formula(3)}) + [
            "catalog c v3", "scope c 4 8", "teach c 1 6", "trace c 1 2",
            "predict c 1", "learn 13", "catalog z v3", "scope z 4 14",
            "teach z 0 0", "teach z 1 12", "teach z 2 24", "predict z 167"]
        programs = {4: [Formula(2)], 14: [Formula(2), Formula(3)]}
        proof, audit = engine.run(log, view=len(log), audit=True)[-2:]
        self.check(proof, [pair(programs, 4, 14, 167), pair(programs, 14, 4, 167)])
        self.assertEqual(audit["challenge"], dict(name="z", input=1, outputs=[2, 6], kind="first"))
        # A trace can observe the first lesson even when the second fails.
        for trace, order in (("1 6", (14, 4)), ("250 500", (4, 14))):
            proof = engine.run(log + [f"trace z {trace}"], query="z 1")[-1]
            self.check(proof, [pair(programs, *order, 1)])

    def test_probe_marks_only_directly_bound_dependents(self):
        log, ids = tower(8)
        log.append("predict g 1")
        # Square feeds both final operands, while the other base formula
        # and every later observation feed only the second.
        for omitted in [2, 8] + [n - 2 for n in ids[2:8]]:
            with self.subTest(omitted=omitted):
                actual, without = engine.run(log, probe=(len(log), omitted))[-2:]
                self.assertEqual(actual["value"], 2)
                expired = [ids[0], ids[7]] if omitted == 2 else [ids[7]]
                stage = dict(actual["stages"][0], expired=expired, pairs=[])
                self.assertEqual(without, dict(actual, verdict="expired", stages=[stage],
                                               value=None, answer=False, act=False, learn=False))

    def test_negative_final_is_legal_but_cannot_feed_another_step(self):
        dec, identity = Formula(1, -1), Formula(1)
        log = lessons({"a": dec, "b": identity}) + [
            "catalog c v3", "scope c 4 8", "teach c 1 0", "trace c 1 0",
            "predict c 1", "learn 13", "catalog z v3", "scope z 4 14",
            "teach z 2 0", "trace z 2 1"]
        programs = {4: [dec], 14: [dec, identity]}
        proofs = engine.run(log + [f"predict z {x}" for x in range(3)])
        for x, proof in enumerate(proofs[-3:]):
            self.check(proof, [pair(programs, 4, 14, x), pair(programs, 14, 4, x)])

    def identities(self):
        # Four separate identities each add 3 then subtract 1 three times.
        log = lessons({"a": Formula(1, -1), "b": Formula(1, 3)})
        for name, source, mid in [("c", 8, 3), ("d", 14, 2)] + [(n, 20, 1) for n in "efgh"]:
            log += [f"catalog {name} v3", f"scope {name} 4 {source}", f"teach {name} 0 {mid-1}",
                    f"trace {name} 0 {mid}", f"predict {name} 0"]
            log.append(f"learn {len(log)}")
        return log

    def test_repeated_corrections_under_the_default_budget(self):
        # Retire and replace the last report in a long history. A correction
        # can restore every rival, so it has to replay the remaining evidence.
        log = self.identities() + ["catalog z v3", "scope z 26 32 38 44"]
        log.extend(f"teach z {x} {x}" for x in range(105))
        for i in range(104):
            log.append(f"correct {len(log)} {105 - i % 2}")
        log.append("predict z 2")
        self.assertEqual(len(log), 256)
        proofs = engine.run(log, view=256, audit=True)
        self.assertTrue(all(p["verdict"] == "conflict" for p in proofs[152:256:2]))
        self.assertTrue(all(p["value"] == 104 for p in proofs[153:256:2]))
        self.assertEqual(proofs[-2]["value"], 2)
        self.assertEqual(len(proofs[-2]["stages"][0]["pairs"]), 12)
        self.assertFalse(proofs[-2]["act"])

    def test_full_journal_with_two_indistinguishable_searches(self):
        log = self.identities()
        for name in "yz":
            log += [f"catalog {name} v3", f"scope {name} 26 32 38 44",
                    f"teach {name} 0 0", f"trace {name} 0 0"]
        log += ["predict y/z 0"] * 32 + ["teach y 0 0"] * 140
        log += [f"renew {n}" for n in range(53, 85)]
        self.assertEqual(len(log), 256)
        proofs = engine.run(log, view=53, audit=True)
        current, audit = proofs[-2:]
        self.assertEqual(proofs[225:257], [current] * 32)
        self.assertEqual(audit["permissions"], dict(answer=True, lesson=False, act=False))
        self.assertIsNone(audit["challenge"])
        self.assertEqual([[p["path"] for p in stage["pairs"]] for stage in current["stages"]],
                         [[[3, 2, 1, 0] * 2] * 12] * 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
