"""Compare invented selectors with exhaustive search on independent small problems."""

import itertools
import unittest
from typing import NamedTuple

if __package__:
    from .discovery_oracle import Formula, lessons
else:
    from discovery_oracle import Formula, lessons
from cj import engine


def start(skills):
    log = lessons(skills)
    refs = [i for i, cmd in enumerate(log, 1) if cmd.startswith("learn ")]
    return log, dict(zip(refs, skills.values()))


def reports(name, points):
    return [f"catalog {name} v3", f"scope {name} invent2",
            *(f"teach {name} {x} {y}" for x, y in points)]


class Operator(NamedTuple):
    branches: tuple
    tests: tuple = ()
    truth: tuple = ()
    exceptions: tuple = ()

    def select(self, signals, x):
        if self.tests:
            rows = list(itertools.product((False, True), repeat=len(self.tests)))
            state = tuple(signals[t](x) for t in self.tests)
            return self.branches[self.truth[rows.index(state)]]
        return self.branches[x in self.exceptions]

    def ready(self, xs):
        if self.tests:
            return len(xs) >= 3
        dense = max(xs) - min(xs) + 1 == len(xs)
        return dense and len(xs) - len(self.exceptions) >= 2

    def describe(self, pool, signals, xs, x):
        selected = self.select(signals, x)
        return dict(branches=list(self.branches), tests=list(self.tests),
                    table=sum(v << i for i, v in enumerate(self.truth)),
                    exceptions=list(self.exceptions), ready=self.ready(xs),
                    selected=selected, output=pool[selected](x))


def search(pool, signals, reports):
    """Enumerate all role assignments and all possible Boolean functions."""
    points = dict(reports)
    if not points:
        return "missing", []
    if len(points) != len(set(reports)):
        return "conflict", []

    def mismatches(ref):
        return tuple(sorted(x for x, y in points.items() if pool[ref](x) != y))

    candidates = [Operator((ref,)) for ref in pool if not mismatches(ref)]
    for k in (1, 2):
        if candidates:
            break
        for tests in itertools.combinations(signals, k):
            cells = {tuple(signals[t](x) for t in tests) for x in points}
            if len(cells) != 2**k:
                continue
            # A truth table and its complement swap branch roles. Reject
            # projections since they do not use both signals.
            for truth in itertools.product((0, 1), repeat=2**k):
                if truth[0] or len(set(truth)) == 1:
                    continue
                if k == 2 and (truth[:2] == truth[2:] or truth[::2] == truth[1::2]):
                    continue
                for pair in itertools.permutations(pool, 2):
                    op = Operator(pair, tests, truth)
                    if all(pool[op.select(signals, x)](x) == y for x, y in points.items()):
                        candidates.append(op)
    if not candidates:
        for base, alt in itertools.permutations(pool, 2):
            errors = mismatches(base)
            if len(errors) < len(points) and all(pool[alt](x) == points[x] for x in errors):
                candidates.append(Operator((base, alt), exceptions=errors))
    if not candidates:
        return "conflict", []
    size = min(len(op.exceptions) for op in candidates)
    best = [op for op in candidates if len(op.exceptions) == size]
    return ("limit", []) if size > 5 or len(best) > 8 else (None, best)


def learn(log, pool, signals, name, base, alt, group, xs):
    def value(x):
        return pool[alt if x in group else base](x)

    log.extend(reports(name, [(x, value(x)) for x in xs]))
    log.extend([f"predict {name} {xs[0]}", f"learn {len(log) + 1}"])
    pool[len(log)] = value
    signals[len(log)] = group.__contains__


SKILLS = dict(a=Formula(2, 1), b=Formula(3, 20), c=Formula(4, 100), d=Formula(5, 200))


def selectors():
    """Two overlapping exception sets with all four states repeated at 4..7."""
    log, pool = start(SKILLS)
    signals = {}
    learn(log, pool, signals, "p", 4, 8, {2, 3, 6, 7}, range(9))
    learn(log, pool, signals, "q", 4, 8, {1, 3, 5, 7}, range(9))
    return log, pool, signals


class InventionOracle(unittest.TestCase):
    def compare(self, proof, pool, signals, reports, result=None):
        status, candidates = result or search(pool, signals, reports)
        x = proof["input"]
        expected = [op.describe(pool, signals, set(dict(reports)), x) for op in candidates]
        stage, = proof["stages"]
        self.assertEqual(stage["scope"], list(pool))
        self.assertCountEqual(stage["operators"], expected)
        outputs = {op["output"] for op in expected}
        if not status:
            status = "range" if None in outputs else "disputed" if len(outputs) > 1 else "value"
        answered = status == "value"
        ready = answered and len(expected) == 1 and expected[0]["ready"]
        gates = dict(verdict=status, answer=answered, learn=ready, act=ready,
                     value=outputs.pop() if answered else None)
        self.assertEqual({k: proof[k] for k in gates}, gates)

    def check_trial(self, trial, pool, signals, points, programs):
        seen = set(dict(points))
        if len(programs) == 1:
            op, = programs
            if not op.ready(seen):
                lo, hi = min(seen), max(seen)
                for x in itertools.chain(range(lo, hi), (hi + 1, lo - 1), range(1000)):
                    if x in seen or not 0 <= x <= 999:
                        continue
                    y = pool[op.select(signals, x)](x)
                    if y is not None and 0 <= y <= 9999:
                        self.assertEqual(trial, dict(name="z", input=x, kind="fill"))
                        return
        elif programs:
            for x in range(1000):
                values = {pool[op.select(signals, x)](x) for op in programs}
                if None in values:
                    continue
                legal = {y for y in values if 0 <= y <= 9999}
                if len(legal) >= 2:
                    self.assertIsNotNone(trial)
                    self.assertEqual(trial["input"], x)
                    self.assertEqual(len(set(trial["outputs"])), 2)
                    self.assertLessEqual(set(trial["outputs"]), legal)
                    return
        self.assertIsNone(trial)

    def check(self, setup, points, xs=(0, 1, 2, 3, 4, 5, 6, 7, 8, 999)):
        prefix, pool, signals = setup
        result = search(pool, signals, points)
        log = prefix + reports("z", points)
        active = list(range(len(prefix) + 3, len(log) + 1))
        log.extend(f"predict z {x}" for x in xs)
        proofs = engine.run(log, view=len(log), audit=True)
        for x, proof in zip(xs, proofs[-2-len(xs):-2]):
            self.assertEqual(proof["input"], x)
            self.assertEqual(proof["active"], active)
            self.compare(proof, pool, signals, points, result)
        current, audit = proofs[-2:]
        self.assertEqual(current, proofs[-3])
        self.assertEqual(audit["support"], dict(answer=active if current["answer"] else [],
                                                lesson=active if current["learn"] else []))
        self.check_trial(audit["challenge"], pool, signals, points, result[1])
        return current, audit["challenge"]

    def test_all_small_exception_sets_and_overlapping_lessons(self):
        setup = (*start(dict(a=Formula(1), b=Formula(0, 3), c=Formula(2))), {})
        for bits in itertools.product((0, 1), repeat=5):
            rows = [(x, x if bit else 3) for x, bit in zip((2, 0, 5, 4, 1), bits)] + [(3, 3)]
            with self.subTest(rows=rows):
                self.check(setup, rows)
        for rows in ([], [(1, 1), (1, 3)], [(1, 1), (1, 1)], [(0, 7)],
                     [(1, 1), (2, 4), (5, 3)]):
            self.check(setup, rows)

    def test_hidden_singleton_requires_checking_the_span(self):
        log, pool = start(dict(a=Formula(2, 1), b=Formula(3, 20)))
        rows = [(x, pool[4](x)) for x in (0, 1, 10, 11, 1)]
        for x in range(2, 10):
            current, challenge = self.check((log, pool, {}), rows, xs=(3,))
            self.assertEqual(challenge, dict(name="z", input=x, kind="fill"))
            self.assertFalse(current["act"] or current["learn"])
            self.assertEqual(current["value"], 7 if x <= 3 else 29)
            rows.append((x, pool[8 if x == 3 else 4](x)))
        current, challenge = self.check((log, pool, {}), rows, xs=(12, 3))
        self.assertTrue(current["learn"])
        self.assertIsNone(challenge)
        self.assertEqual(current["stages"][0]["operators"][0]["exceptions"], [3])

    def test_all_sixteen_relations_and_their_unseen_repetitions(self):
        setup = selectors()
        pool = setup[1]
        for truth in itertools.product((12, 16), repeat=4):
            with self.subTest(truth=truth):
                current, trial = self.check(setup, [(x, pool[truth[x]](x)) for x in (3, 1, 0, 2)])
                self.assertTrue(current["learn"])
                self.assertIsNone(trial)
        # A missing cell cannot authorize an invented two-test relation.
        self.check(setup, [(0, pool[12](0)), (1, pool[16](1)), (2, pool[16](2))])

    def test_reuse_an_invented_relation_as_one_predicate(self):
        log, pool, signals = selectors()
        group = {1, 2, 5, 6}
        # The same four readings without the earlier discoveries only
        # support two rival lists of exceptions. They disagree at 5.
        rows = [(x, pool[16 if x in group else 12](x)) for x in range(4)]
        cold, _ = self.check((*start(SKILLS), {}), rows, xs=(5,))
        self.assertEqual(cold["verdict"], "disputed")
        warm, _ = self.check((log, pool, signals), rows, xs=(5,))
        self.assertEqual(warm["value"], pool[16](5))
        learn(log, pool, signals, "r", 12, 16, group, range(4))
        rows = [(x, pool[12 if x in group else 16](x)) for x in (0, 1, 3)]
        current, trial = self.check((log, pool, signals), rows, xs=(2, 4, 6, 7, 5))
        op, = current["stages"][0]["operators"]
        self.assertEqual(op["tests"], [len(log)])
        self.assertEqual(op["output"], pool[12](5))
        self.assertIsNone(trial)

    def test_exception_transfer_at_word_and_input_boundaries(self):
        for lo, group in ((0, {0, 1, 5}), (47, {49, 50, 52}), (992, {993, 999})):
            log, pool = start(SKILLS)
            signals = {}
            learn(log, pool, signals, "p", 4, 8, group, range(lo, lo + 8))
            rows = [(x, pool[16 if x in group else 12](x)) for x in range(lo, lo + 3)]
            current, _ = self.check((log, pool, signals), rows,
                                    xs=(0, 1, 5, 48, 49, 50, 51, 52, 993, 998, 999))
            self.assertTrue(current["learn"])

    def test_prior_induction_supplies_the_predicate_even_when_a_skill_returns(self):
        for last in (4, 12):
            log, pool = start(dict(SKILLS, e=Formula(6, 400)))

            def value(x):
                return pool[4 if x < 2 else 8 if x < 4 else last](x)

            def signal(x):
                return x >= 2 and (x < 4 or last != 4)

            log += ["catalog p v3", "scope p induce"]
            log += [f"teach p {x} {value(x)}" for x in range(6)]
            log += ["predict p 0", f"learn {len(log) + 1}"]
            pool[len(log)] = value
            setup = (log, pool, {len(log): signal})
            rows = [(x, pool[20 if signal(x) else 16](x)) for x in (0, 2, 4)]
            current, trial = self.check(setup, rows[:2])
            self.assertFalse(current["learn"])
            self.assertEqual(trial["kind"], "fill")
            current, trial = self.check(setup, rows)
            self.assertTrue(current["learn"])
            self.assertIsNone(trial)
            # A predicate can itself serve as an output branch. Its first
            # region coincides with a, so two indistinguishable fits remain.
            tied, _ = self.check(setup, [(0, 1), (1, 3), (2, pool[20](2))])
            self.assertEqual(len(tied["stages"][0]["operators"]), 2)
            self.assertFalse(tied["learn"])

    def test_tie_and_exception_limits(self):
        skills = dict(a=Formula(0, 1), b=Formula(0, 1), c=Formula(0, 8), d=Formula(0, 8))
        state, _ = self.check((*start(skills), {}), [(0, 1), (1, 8)])
        self.assertEqual(len(state["stages"][0]["operators"]), 8)
        state, _ = self.check((*start(dict(skills, e=skills["a"])), {}), [(0, 1), (1, 8)])
        self.assertEqual(state["verdict"], "limit")
        setup = (*start(dict(a=skills["a"], c=skills["c"])), {})
        rows = [(x, 1 if x % 2 else 8) for x in range(988, 1000)]
        for prefix in (rows[:11], rows, rows[1:]):
            self.check(setup, prefix, xs=(0, 988, 989, 998, 999))

    def test_restore_and_omit_an_exception(self):
        log, pool = start(dict(a=Formula(2, 1), b=Formula(3, 20)))
        rows = [(x, pool[8 if x == 3 else 4](x)) for x in range(6)]
        log += reports("z", rows)
        log += ["predict z 0", "correct 14 7", "correct 18 29", "teach z 3 29", "withdraw 20"]
        current, audit = engine.run(log, view=17, audit=True)[-2:]
        self.compare(current, pool, {}, rows)
        self.assertEqual(audit["lost"], dict(answer=18, lesson=18))
        for i, ref in enumerate((11, 12, 13, 19, 15, 16)):
            without = engine.run(log, probe=(17, ref))[-1]
            self.compare(without, pool, {}, rows[:i] + rows[i+1:])

    def test_selected_nested_lesson_fails_at_an_internal_step(self):
        log, pool = start(dict(a=Formula(2), s=Formula(0, 0, 1)))
        log += ["catalog t v3", "scope t 4 10", "teach t 2 16", "trace t 2 4",
                "predict t 2", "learn 15"]
        pool[16] = lambda x: (2*x)**2 if 2*x <= 999 else None
        rows = [(0, 0), (1, 4), (2, 16), (3, 6)]
        current, _ = self.check((log, pool, {}), rows, xs=(3, 4, 499, 500))
        self.assertEqual(current["verdict"], "range")


if __name__ == "__main__":
    unittest.main(verbosity=2)
