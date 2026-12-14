"""Compare cycle learning with complete regrouping by residue class."""

import itertools
import unittest

if __package__:
    from .discovery_oracle import Formula, challenge, formulas, lessons
else:
    from discovery_oracle import Formula, challenge, formulas, lessons
from cj import engine


class Cycle(tuple):
    def __call__(self, x):
        return self[x % len(self)]


def rivals(points):
    if not points:
        return []
    rules = list(formulas(points))
    for period in range(2, 5):
        groups = [{y for x, y in points if x % period == k} for k in range(period)]
        if any(len(group) > 1 for group in groups):
            continue
        values = Cycle(next(iter(group), None) for group in groups)
        # A shorter repeating block already represents a complete cycle.
        repeated = any(values == values[:n] * (period // n) for n in range(1, period))
        if None in values or not repeated:
            rules.append(values)
    return rules


def expected(points, x):
    rules = rivals(points)
    records = [dict(cycle=list(r)) if isinstance(r, Cycle) else
               {k: v for k, v in r._asdict().items() if k != "square" or v} for r in rules]
    missing = next((i for i in range(4) if any(r(i) is None for r in rules)), None)
    outputs = {r(x) for r in rules}
    if missing is not None:
        verdict = "partial"
        trial = dict(name="z", input=missing, kind="fill")
    else:
        if rules:
            verdict = "value" if len(outputs) == 1 else "disputed"
        else:
            verdict = "conflict" if points else "missing"
        trial = challenge({}, rules, [])
    ok = verdict == "value"
    return dict(catalog="cycle-v1", input=x, subject="z", verdict=verdict,
                value=outputs.pop() if ok else None, answer=ok, act=ok,
                learn=ok and len(rules) == 1,
                stages=[dict(name="z", input=x, rules=records)]), trial


def teach(points):
    return ["catalog z v4"] + [f"teach z {x} {y}" for x, y in points]


class CycleOracle(unittest.TestCase):
    def check(self, points):
        log = teach(points)
        active = list(range(2, len(log) + 1))
        xs = (0, 1, 2, 3, 4, 5, 11, 998, 999)
        log.extend(f"predict z {x}" for x in xs)
        proofs = engine.run(log, view=len(log), audit=True)
        for x, proof in zip(xs, proofs[-2 - len(xs):-2]):
            state, trial = expected(points, x)
            self.assertEqual(proof, dict(state, generation=len(points) + 1, epoch=0,
                                         active=active, ticks=0, score=0))
        audit = proofs[-1]
        self.assertEqual(audit["challenge"], trial)
        self.assertEqual(audit["support"], dict(answer=active if state["answer"] else [],
                                                lesson=active if state["learn"] else []))
        return audit["challenge"]

    def test_all_binary_prefixes_and_conflicts(self):
        for size in range(5):
            for pattern in itertools.product((0, 9999), repeat=size):
                with self.subTest(pattern=pattern):
                    self.check(list(enumerate(pattern)))
        self.check([(999, 0), (998, 9999), (997, 2)])
        self.check([(1, 1), (1, 1), (1, 2)])
        self.check([(4, 1), (16, 9)])

    def test_follow_each_suggested_experiment_to_identification(self):
        for source in (Cycle([5, 1]), Cycle([8, 3, 5]), Cycle([4, 0, 2, 7]),
                       Formula(0, 6), Formula(3, 1), Formula(9, 0, 1)):
            with self.subTest(source=source):
                points = [(3, source(3))]
                for _ in range(8):
                    trial = self.check(points)
                    if not trial:
                        break
                    x = trial["input"]
                    self.assertNotIn(x, dict(points))
                    points.append((x, source(x)))
                self.assertEqual(rivals(points), [source])

    def test_resolve_inner_ambiguity_before_filling_outer_slots(self):
        log = teach(list(enumerate((8, 3, 5, 8)))) + [
            "catalog w v4", "teach w 8 6", "predict w/z 0"]
        for additions, trial in (([], dict(name="z", input=4, outputs=[3, 8])),
                                 (["teach z 4 3"], dict(name="w", input=0, kind="fill"))):
            current, audit = engine.run(log + additions, view=8, audit=True)[-2:]
            self.assertEqual(current["verdict"], "partial")
            self.assertEqual(audit["challenge"], trial)

    def test_corrected_slot_can_retire_a_lesson_before_its_answer(self):
        points = list(enumerate((8, 3, 5, 4)))
        log = teach(points) + ["predict z 0", "correct 3 7", "correct 7 3"]
        current, audit = engine.run(log, view=6, audit=True)[-2:]
        self.assertEqual(audit["lost"], dict(answer=None, lesson=7))
        for n, omitted in zip(current["active"], (0, 2, 3, 1)):
            real, without = engine.run(log, probe=(6, n))[-2:]
            state, _ = expected(points[:omitted] + points[omitted + 1:], 0)
            self.assertEqual(real, current)
            active = [i for i in real["active"] if i != n]
            self.assertEqual(without, dict(current, **state, active=active))
        log += ["withdraw 8", "teach z 1 3"]
        proofs = engine.run(log, view=6, audit=True)
        self.assertEqual(proofs[9]["verdict"], "partial")
        self.assertEqual(proofs[-2]["stages"], current["stages"])
        self.assertEqual(proofs[-1]["lost"], dict(answer=9, lesson=7))

    def test_discovery_can_reenter_the_legal_domain(self):
        # At zero, the cycle cannot feed a second lesson. At one both
        # orders agree. At two a previously invalid order can compete.
        log = lessons({"a": Formula(2)}) + teach(list(enumerate((9999, 2, 4, 5)))) + [
            "predict z 1", "learn 10", "catalog b v3", "teach b 1 4", "trace b 1 2",
            "predict b 0", "predict b 2"]
        proofs = engine.run(log, view=16, audit=True)
        self.assertEqual([p["verdict"] for p in proofs[15:17]], ["range", "disputed"])
        self.assertEqual(proofs[-1]["challenge"], dict(name="b", input=2, outputs=[9999, 8]))
        log += ["teach b 2 9999", "predict b 3", "learn 18", "catalog c v3", "scope c 4 19",
                "teach c 1 9999", "trace c 1 2", "predict c 3"]
        real, without = engine.run(log, probe=(24, 6))[-2:]
        self.assertEqual(real["stages"][0]["pairs"][0]["path"], [6, 12, 9999])
        self.assertEqual(without["verdict"], "expired")
        self.assertEqual(without["stages"][0]["expired"], [19])


if __name__ == "__main__":
    unittest.main(verbosity=2)
