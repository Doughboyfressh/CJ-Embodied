"""Independent enumeration and transfer checks for the shared induction primitive."""

import json
import sys
from dataclasses import replace
from itertools import combinations, product
from pathlib import Path
from random import Random
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import transform


def oracle(rows, width):
    """Enumerate every projection without masks, cost pruning or shortcuts."""
    names = sorted(rows[0][1])
    solutions = {}
    for size in range(width + 1):
        for terms in combinations(names, size):
            cells = {}
            for _, inputs, y in rows:
                key = tuple(inputs[k] for k in terms)
                cells.setdefault(key, set()).add(y)
            if all(len(labels) == 1 for labels in cells.values()):
                rank = len(cells) + size, size
                table = {key: next(iter(labels)) for key, labels in cells.items()}
                solutions.setdefault(rank, []).append((terms, table))
    return tuple(solutions[min(solutions)]) if solutions else ()


class TransformTests(unittest.TestCase):
    def test_oracle_on_sparse_and_inconsistent_experience(self):
        random = Random(72919)
        for n in range(1, 23):
            for width in range(4):
                for noise in (True, False):
                    rows = []
                    for i in range(n):
                        a, b, c = (random.randint(-1, 1) for _ in range(3))
                        values = dict(z=c, x=a, y=b, copy=a, extra=random.randrange(2))
                        y = random.randrange(2) if noise else int(a == b) - c
                        rows.append((i, values, y))
                    expected = oracle(rows, width)
                    actual = transform.fit(iter(rows), width=width)
                    self.assertEqual(actual.alternatives, expected)
                    self.assertEqual(actual.status == "supported", bool(expected))
                    if expected:
                        for _, inputs, target in rows:
                            self.assertEqual(actual.predict(inputs), target)

    def test_cheapest_program_depends_on_cells_and_arity(self):
        examples = list(product(range(2), repeat=2)) + [(1, 0), (0, 1)]
        rows = [(i, dict(id=i, p=p, q=q), p ^ q) for i, (p, q) in enumerate(examples)]
        smaller = transform.fit(rows)
        self.assertEqual((smaller.cost, smaller.terms), (6, ("p", "q")))
        self.assertEqual(smaller.predict(dict(p=0, q=1)), 1)
        # Using a single unique ID now has the same cost as the two inputs.
        tie = transform.fit(rows[:-1])
        self.assertEqual((tie.cost, tie.terms), (6, ("id",)))
        self.assertIsNone(tie.predict(dict(id=5, p=0, q=1)))

    def test_all_ties_must_vote(self):
        rows = [(6, dict(b=8, a=-1), 0), (12, dict(b=6, a=1), -200)]
        rule = transform.fit(rows)
        self.assertEqual(len(rule.alternatives), 2)
        self.assertEqual(rule.predict(dict(b=8, a=-1)), 0)
        self.assertIsNone(rule.predict(dict(b=8, a=1)))
        self.assertIsNone(rule.predict(dict(b=9, a=1)))
        self.assertIsNone(rule.predict(dict(a=-1)))
        self.assertEqual(transform.fit(rows[::-1]).alternatives, rule.alternatives)
        self.assertEqual(rule.evidence, (6, 12))

    def test_frozen_tests_cannot_settle_ties_or_add_new_cells(self):
        rows = [(1, dict(a=1, b=1), 0), (2, dict(a=2, b=2), 1),
                (3, dict(a=2, b=1), 0)]
        rejected = transform.fit(rows, validation=1)
        self.assertEqual(rejected.status, "rejected")
        self.assertEqual(rejected.alternatives, transform.fit(rows[:-1]).alternatives)
        self.assertIsNone(rejected.predict(rows[0][1]))
        self.assertEqual(transform.fit(rows).terms, ("b",))
        unchanged = rows[:2] + [(3, dict(a=1, b=1), 0)]
        self.assertEqual(transform.fit(unchanged, validation=1).status, "supported")
        unknown = rows[:2] + [(3, dict(a=3, b=3), 1)]
        self.assertEqual(transform.fit(unknown, validation=1).status, "rejected")

    def test_transfer_relearns_output_cells(self):
        first = [(1, dict(x=1, y=7), -1), (2, dict(x=2, y=7), 1)]
        prior = transform.fit(first)
        second = [(5, dict(x=1, y=3), 9), (6, dict(x=2, y=4), 3),
                  (7, dict(x=2, y=3), 3)]
        self.assertEqual(transform.fit(second, validation=1).status, "rejected")
        after = transform.fit(second, projection=prior.terms, validation=1)
        self.assertEqual(after.evidence, (5, 6, 7))
        self.assertEqual(after.predict(dict(x=2, y=4)), 3)
        self.assertEqual(prior.predict(dict(x=2, y=4)), 1)
        self.assertIsNone(transform.fit(second, projection=("y",), validation=1).predict(dict(y=4)))

    def test_conflict_withdrawal_and_constant(self):
        rows = [(1, {}, 0), (2, {}, 0), (3, {}, 1)]
        self.assertEqual(transform.fit(rows).status, "conflict")
        self.assertIsNone(transform.fit(rows).predict({}))
        rule = transform.fit(rows[:2], width=0)
        self.assertEqual(rule.cost, 1)
        self.assertEqual(rule.terms, ())
        self.assertEqual(rule.predict({}), 0)
        self.assertEqual(transform.fit([]).status, "insufficient")
        self.assertEqual(transform.fit(rows, validation=3).status, "insufficient")

    def test_detached_portable_description_and_stable_order(self):
        rows = [(4, dict(b=7, a=5), -1), (5, dict(b=7, a=-2), 4)]
        rule = transform.fit(rows)
        rows[0][1]["a"] = 0
        before = rule.describe()
        expected = dict(status="supported", validation=0, cost=3, evidence=[4, 5],
                        alternatives=[dict(terms=["a"], cells=[[-2, 4], [5, -1]])])
        self.assertEqual(json.loads(json.dumps(before)), expected)
        before["alternatives"][0]["cells"][0][1] = 55
        self.assertEqual(rule.describe(), expected)
        with self.assertRaises(TypeError):
            rule.cells[(-2,)] = 0

    def test_streaming_sensor_buffer_is_frozen_on_each_read(self):
        def readings():
            frame = {}
            for i in range(3):
                frame["x"] = i - 1
                yield i + 1, frame, i * 2

        rule = transform.fit(readings())
        self.assertEqual([rule.predict(dict(x=i)) for i in (-1, 0, 1)], [0, 2, 4])

    def test_independent_cases_retain_ties_and_separate_held_out_readings(self):
        rows = [(1, dict(a=0, b=8), 0), (2, dict(a=1, b=6), -5),
                (3, dict(a=0, b=8), 0), (4, dict(a=1, b=6), -5)]
        rule = transform.fit(rows, validation=1)
        a = (((0,), 0), ((1,), -5))
        b = (((8,), 0), ((6,), -5))
        self.assertEqual(transform.witnesses(rule, rows, dict(a=0, b=6)), [
            (a, (1,), -5), (a, (0,), 0), (b, (6,), -5), (b, (6,), -5)])
        unseen = transform.witnesses(rule, rows, dict(a=3, b=8))
        self.assertEqual(unseen[1], (a, (3,), None))
        self.assertIsNone(rule.predict(dict(a=3, b=8)))
        constant = [(4, {}, -7)]
        self.assertEqual(transform.witnesses(transform.fit(constant), constant, {}),
                         [((((), -7),), (), -7)])

    def test_witnesses_fail_closed_on_disagreement(self):
        rows = [(1, dict(x=0), 1), (2, dict(x=1), 0), (3, dict(x=1), 0)]
        rule = transform.fit(rows, validation=1)
        query = dict(x=1)
        bad = (3, query, 1)
        for evidence in [rows[::-1], rows[:-1], rows[:-1] + [bad],
                         [rows[0], (2, dict(x=0), 0), rows[2]]]:
            with self.assertRaises(ValueError):
                transform.witnesses(rule, evidence, query)
        extra = dict(rule.cells)
        extra[(9,)] = 0
        for altered in [replace(rule, alternatives=((("x",), extra),)),
                        replace(rule, status="rejected")]:
            with self.assertRaises(ValueError):
                transform.witnesses(altered, rows, query)
        with self.assertRaises(ValueError):
            transform.witnesses(rule, rows, {})
        with patch.object(transform.Rule, "predict", return_value=9), self.assertRaises(ValueError):
            transform.witnesses(rule, rows, query)

    def test_wrong_types_do_not_alias_integer_observations(self):
        for row in [(True, {}, 3), (1, dict(x=True), 3), (1, {}, 1.0), (1, {1: 1}, 3)]:
            with self.assertRaises(ValueError):
                transform.fit([row])
        rows = [(1, dict(x=-4), 7)]
        for options in (dict(width=True), dict(width=4), dict(validation=-1),
                        dict(projection="x"), dict(projection=("x", "x")),
                        dict(projection=("absent",)), dict(projection=["x"], width=0)):
            with self.assertRaises(ValueError):
                transform.fit(rows, **options)
        with self.assertRaises(ValueError):
            transform.fit(rows + [(2, dict(y=0), 2)])
        with self.assertRaises(ValueError):
            transform.fit(rows).predict(dict(x=True))


if __name__ == "__main__":
    unittest.main()
