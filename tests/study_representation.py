"""Check lag discovery against explicit observation tables."""

import random
import sys
import unittest
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj.study_representation import evidence, search


def consistent(series, lags):
    """Can one target be entered in each row of a table on these columns?"""
    table = {}
    for t in range(12, len(series)):
        row = tuple(series[t - lag] for lag in lags)
        if table.setdefault(row, series[t]) != series[t]:
            return False
    return True


def brute(series):
    for width in range(1, 6):
        for lags in combinations(range(1, 13), width):
            if consistent(series, lags) and all(
                    not consistent(series, smaller) for smaller in combinations(lags, width - 1)):
                yield lags


class StudyRepresentation(unittest.TestCase):
    def test_all_minimal_explanations_survive_a_shorter_fit(self):
        # This period-three stream admits copies three steps apart.
        # Two different nonzero residue classes also suffice together.
        series = [0, 1, 1] * 12
        singles = [(3,), (6,), (9,), (12,)]
        pairs = [(a, b) for a, b in combinations(range(1, 13), 2)
                 if {a % 3, b % 3} == {1, 2}]
        self.assertEqual(search(series), singles + pairs)
        self.assertEqual(evidence(series, (1, 2)), [[1, 12, 13], [2, 12, 14]])
        with self.assertRaises(ValueError):
            evidence(series, (1,))  # insufficient
        with self.assertRaises(ValueError):
            evidence(series, (1, 3))  # redundant

    def test_first_available_target_can_force_the_oldest_lag(self):
        series = [9] + [2] * 12 + [7]
        self.assertEqual(search(series), [(12,)])
        self.assertEqual(evidence(series, (12,)), [[12, 12, 13]])
        for empty in ([], series[:-1], list(range(12)) + [0] * 20, [0] * 13 + [1]):
            self.assertEqual(search(empty), [])

    def test_five_columns_have_private_witnesses_but_six_exceed_the_bound(self):
        def parity(lags):
            series = [1, 1, 0, 1, 0, 0, 0, 0, 1, 0, 1, 0]
            for t in range(12, 180):
                series.append(sum(series[t - lag] for lag in lags) % 2)
            return series

        five = (1, 4, 6, 8, 12)
        series = parity(five)
        self.assertEqual(search(series), [five])
        self.assertEqual(evidence(series, five),
                         [[1, 12, 75], [4, 12, 13], [6, 12, 36], [8, 12, 22], [12, 12, 17]])
        six = (1, 4, 6, 8, 9, 12)
        series = parity(six)
        self.assertTrue(consistent(series, six))
        self.assertEqual(list(brute(series)), [])
        self.assertEqual(search(series), [])

    def test_renaming_preserves_the_entire_search_and_its_evidence(self):
        rng = random.Random(347)
        series = [rng.randrange(4) for _ in range(37)]
        renamed = [(-413, 0, 99993, 5)[s] for s in series]
        explanations = search(series)
        self.assertGreater(len(explanations), 100)
        self.assertEqual(search(renamed), explanations)
        for lags in explanations:
            proof = evidence(series, lags)
            self.assertEqual(evidence(renamed, lags), proof)
            self.assertEqual([lag for lag, _, _ in proof], list(lags))
            for lag, t, u in proof:
                self.assertTrue(12 <= t < u < len(series))
                self.assertNotEqual(series[t], series[u])
                self.assertEqual([j for j in lags if series[t - j] != series[u - j]], [lag])

    def test_every_width_against_literal_tables(self):
        rng = random.Random(9234)
        for size in (2, 3, 5):
            for length in (13, 17, 27, 41, 65):
                series = [rng.randrange(size) for _ in range(length)]
                with self.subTest(size=size, length=length):
                    self.assertEqual(search(series), list(brute(series)))


if __name__ == "__main__":
    unittest.main()
