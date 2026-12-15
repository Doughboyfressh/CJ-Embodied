"""Check which future measurement would separate fitted recursive rules."""

import sys
import unittest
from copy import deepcopy
from itertools import combinations, product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj.study_experiment import evaluate, experiment
from cj.study_primitives import fit


def unary(table):
    return dict(order=[1], program=[[[0, x, y] for x, y in enumerate(table) if y is not None]])


class StudyExperiment(unittest.TestCase):
    def test_delayed_disagreement_then_a_more_informative_measurement(self):
        series = list(map(int, "01100100110010011011"))
        models = [dict(order=order, program=fit(series, order))
                  for order in ([5], [12], [3, 7], [7, 10])]
        self.assertTrue(all(model["program"] for model in models))
        before = deepcopy((series, models))
        self.assertIsNone(experiment(series, models[:2], horizon=3))
        self.assertEqual(experiment(series, models[:2]), dict(
            input=23, predictions=[0, 1], groups=[[0, [0]], [1, [1]]],
            separated=1, unresolved=0, paths=[[0, 0, 1, 0], [0, 0, 1, 1]]))

        # The earliest 1 vs 3 split loses to a later 2 vs 2 split.
        early = experiment(series, models, horizon=10)
        self.assertEqual((early["input"], early["separated"]), (21, 3))
        self.assertEqual(early["paths"], [[0, 0], [0, 0], [0, 1], [0, 0]])
        test = experiment(series, models)
        self.assertEqual((test["input"], test["separated"]), (30, 4))
        self.assertEqual(test["groups"], [[0, [0, 1]], [1, [2, 3]]])
        self.assertEqual((series, models), before)

    def test_abstentions_and_later_observations_are_separate(self):
        # Two paths share the first forecast and diverge at the second.
        # The third stops after one step. The fourth has a known second
        # lookup, but its first step is missing and breaks the path.
        models = [unary(t) for t in ((1, 42), (1, 0), (1, None))]
        models.append(dict(order=[2], program=[[[0, 0, 1]]]))
        series = [2, 0]
        self.assertIsNone(experiment(series, models[1:]))
        test = experiment(series, models)
        self.assertEqual(test, dict(input=3, predictions=[42, 0, None, None],
                                    groups=[[0, [1]], [42, [0]]], separated=1, unresolved=2,
                                    paths=[[1, 42], [1, 0], [1], []]))
        frozen = deepcopy(test)
        for observation, matching, contradicted in ((0, [1], [0]), (42, [0], [1]), (9, [], [0, 1])):
            self.assertEqual(evaluate(test, observation),
                             dict(matching=matching, contradicted=contradicted, unknown=[2, 3]))
        self.assertEqual(test, frozen)
        self.assertEqual(test, experiment(series, models))
        for invalid in (None, False, 0.0, "0"):
            with self.assertRaises(ValueError):
                evaluate(test, invalid)

    def test_pair_counts_against_all_partial_binary_updates_in_groups_of_four(self):
        maps = list(product((None, 0, 1), repeat=2))
        for tables in combinations(maps, 4):
            for initial in (0, 1):
                values = [initial] * 4
                best, score = None, 0
                for x in range(1, 6):
                    values = [t[y] if y is not None else None for t, y in zip(tables, values)]
                    pairs = sum(a != b for a, b in combinations(values, 2) if None not in (a, b))
                    if pairs > score:
                        best, score = (x, pairs, values), pairs
                result = experiment([initial], [unary(t) for t in tables], horizon=5)
                actual = result and (result["input"], result["separated"], result["predictions"])
                self.assertEqual(actual, best, (initial, tables))

    def test_limits_of_reportable_inputs_and_empty_searches(self):
        models = [unary((0,)), unary((1,))]
        self.assertEqual(experiment([0] * 999, models)["input"], 999)
        self.assertIsNone(experiment([0] * 1000, models))
        self.assertIsNone(experiment([0] * 999, [unary((1, 0)), unary((1, 1))]))
        self.assertIsNone(experiment([0], models, horizon=0))
        for rival_set in ([], models[:1], models[:1] * 2):
            self.assertIsNone(experiment([0], rival_set))
        for invalid in (-1, True, 1.5):
            with self.assertRaises(ValueError):
                experiment([0], models, horizon=invalid)


if __name__ == "__main__":
    unittest.main()
