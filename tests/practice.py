"""Audit the price of transferring a measured framework to search decisions."""

import unittest
from copy import deepcopy
from unittest.mock import patch

if __package__:
    from .analogy import expand
    from .assessment_trials import RULES, reference, route, trees
else:
    from analogy import expand
    from assessment_trials import RULES, reference, route, trees
from cj import analogy, inquiry, practice, program


CUTS = dict(zip(RULES, range(1, 5)))


def value(rule, x):
    return 20 if x < CUTS[rule] else 10


BANK = {x: [value(rule, x) for rule in RULES] for x in (1, 2, 3)}


def plan(history):
    examples = [(101 + 3 * i, r) for i, r in enumerate(history)]
    return reference(RULES, CUTS, value, examples)[0]


class Practice(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        labels = expand([17, 31], [[0, 1], [1, 0]])
        cls.history = "".join("p" if x == 17 else "s" for x in labels)
        cls.sources = dict(pulse=inquiry.analyze(labels))

    def test_complete_tree_prices_and_chronological_controls(self):
        strategy = plan(self.history[:22])
        before = deepcopy((strategy, BANK, self.sources))
        result = practice.improve(strategy, BANK, self.sources)
        self.assertEqual(before, (strategy, BANK, self.sources))
        self.assertEqual(set(result), {"tree", "challenge", "practice", "cost", "depth"})
        self.assertEqual(result["challenge"], dict(name="w", input=3, outputs=[10, 20]))
        detail = result["practice"]
        self.assertEqual((detail["source"], detail["root"], detail["predicted"]), ("pulse", 0, 4))
        self.assertNotIn("axis", detail)
        expected = [RULES.index(r) + 1 for r in self.history[:34]]
        self.assertEqual(program.rollout(detail["program"], [], len(expected)), expected)
        self.assertEqual((detail["prior_cost"], detail["predicted_cost"]), (2, 1))
        rank, tree = min(trees([1, 2, 3, 4], BANK, detail["weights"]), key=lambda item: item[0])
        self.assertEqual(result["tree"], tree)
        self.assertEqual((result["cost"], result["depth"]), rank[:2])
        self.assertEqual((detail["rival"], detail["cost"], detail["baseline"]), ("history", 12, 20))
        self.assertEqual(detail["controls"], dict(uniform=24, history=20, recent=26, context=21, rolling=21))

        # Rebuild each earlier plan independently, with no access to the
        # current role, then charge the actual path on that episode.
        self.assertEqual(len(detail["validation"]), 12)
        for i, row in enumerate(detail["validation"], 10):
            earlier = plan(self.history[:i])
            actual = RULES.index(self.history[i]) + 1
            self.assertEqual((row["lesson"], row["predicted"], row["actual"]), (101 + 3 * i, actual, actual))
            self.assertEqual(row["policy"], earlier["evaluation"]["policy"])
            trial = plan(self.history[:i + 1])["evaluation"]["trials"][-1]
            prices = {name: len(path) for name, path in trial["paths"].items()}
            prices["rolling"] = len(route(earlier["tree"], actual))
            self.assertEqual(row["prices"], prices)
            self.assertEqual(row["baseline"], prices[detail["rival"]])
            self.assertEqual(row["cost"], 1)

    def test_tie_breakers_spend_two_cases_and_later_miss_revokes(self):
        a = expand([0, 0, 1, 0], [[0, 1], [1, 2, 3], [2, 1], [3, 2]])
        b = expand([0, 1], [[0, 1], [1, 0]])
        grid = [[18, 4], [75, 19]]
        donors = dict(both=inquiry.analyze([grid[x][y] for x, y in zip(a, b)]))
        history = "".join("sp"[v] for v in b)
        for n in (22, 23):
            self.assertIsNone(practice.improve(plan(history[:n]), BANK, donors))
        result = practice.improve(plan(history[:24]), BANK, donors, native=True)
        detail = result["practice"]
        self.assertEqual((detail["end"], detail["axis"]), (12, 1))
        self.assertEqual([r["lesson"] for r in detail["validation"]], list(range(137, 173, 3)))
        self.assertIsNone(practice.improve(plan(history[:24] + "p"), BANK, donors))

    def test_perfect_forecast_cannot_replace_an_equally_cheap_control(self):
        # Through input 21 a simple policy already identifies each of the
        # twelve fresh roles in one question. Input 22 would benefit, but
        # there is no demonstrated saving to justify the change.
        rows = [[0, 1, 2], [1, 2, 2, 0], [2, 2, 1, 0]]
        values = expand([0, 1, 0], rows, 72)
        donors = dict(cells=inquiry.analyze(values))
        prior = plan("".join("ps"[i] for i in values[:22]))
        self.assertEqual(prior["tree"]["input"], 1)
        report = analogy.analyze([1 + 3 * i for i in values[:22]], donors)
        self.assertEqual((report["status"], report["forecast"]), ("supported", 4))
        self.assertIsNone(practice.improve(prior, BANK, donors))

    def test_abstain_and_fail_closed(self):
        strategy = plan(self.history[:22])
        donor = self.sources["pulse"]
        for sources in ({}, dict(w=donor), dict(pulse=dict(donor, status="retired"))):
            self.assertIsNone(practice.improve(strategy, BANK, sources))
        for prior in (plan(self.history[:21]), plan(self.history[:24]), dict(strategy, truncated=True),
                      dict(strategy, revision=dict(status="active"))):
            self.assertIsNone(practice.improve(prior, BANK, self.sources))
        with patch.object(program, "evaluate", return_value=1), self.assertRaisesRegex(ValueError, "disagree"):
            practice.improve(strategy, BANK, self.sources)
        strategy["evaluation"]["trials"][0]["paths"]["history"] = []
        with self.assertRaisesRegex(ValueError, "paths disagree"):
            practice.improve(strategy, BANK, self.sources)
        strategy["evaluation"]["episodes"].reverse()
        with self.assertRaisesRegex(ValueError, "chronological"):
            practice.improve(strategy, BANK, self.sources)


if __name__ == "__main__":
    unittest.main(verbosity=2)
