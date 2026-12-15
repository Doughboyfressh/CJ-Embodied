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
from cj import analogy, evaluation, inquiry, learning, practice, program
from tools.challenges.second import binary_partitions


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
        self.assertEqual(detail["support"], ["analogy"])
        self.assertEqual(detail["programs"], {"analogy": detail["program"]})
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

    def test_discover_role_predictions_with_and_without_an_earlier_example(self):
        # Independent synthetic roles exercise longer histories than fit
        # alongside teaching all four schedules in a 256-command journal.
        values = list(binary_partitions())
        measured = evaluation.read((i + 1, i, y) for i, y in enumerate(values[:96]))
        donor = learning.checked_source(measured)
        roles = [(1, 2, 4)[y] for y in values]
        for n, end, donors, savings in ((96, 72, {}, (32, 40)), (48, 36, dict(parts=donor), (16, 21))):
            with self.subTest(episodes=n):
                examples = [(101 + i, RULES[r - 1]) for i, r in enumerate(roles[:n])]
                strategy = reference(RULES, CUTS, value, examples)[0]
                original = deepcopy(strategy)
                with patch.object(learning, "discover", wraps=learning.discover) as discover:
                    result = practice.improve(strategy, BANK, donors)
                discover.assert_called_once()
                self.assertEqual(discover.call_args.args[0].prefix, roles[:n])
                self.assertEqual(discover.call_args.kwargs["donors"], donors)
                self.assertEqual(strategy, original)
                detail = result["practice"]
                self.assertIn("composition", detail["support"])
                self.assertEqual(detail.get("source"), "parts" if donors else None)
                self.assertEqual(detail["end"], end)
                self.assertEqual(detail["composition"]["inputs"], [[0, 1], [1, 2], [2, 2]])
                self.assertEqual(detail["composition"]["cost"], 19)
                self.assertEqual((detail["cost"], detail["baseline"]), savings)
                self.assertEqual([r["lesson"] for r in detail["validation"]],
                                 [ref for ref, _ in examples[end:]])
                self.assertEqual(detail["predicted"], roles[n])
                self.assertEqual((detail["prior_cost"], detail["predicted_cost"]), (2, 1))
                self.assertEqual(route(result["tree"], roles[n]), [result["challenge"]["input"]])
                # A later continuation is checked independently of the
                # price window and the receipt's recorded next role.
                expr = detail["programs"]["composition"]
                self.assertEqual(program.rollout(expr, roles[:end], len(roles) - end), roles[end:])

    def test_agreeing_rules_share_one_unspent_price_window(self):
        roles = expand([1, 4], [[0, 1], [1, 0]], 65)
        examples = [(100 + i, RULES[r - 1]) for i, r in enumerate(roles[:64])]
        strategy = reference(RULES, CUTS, value, examples)[0]
        result = practice.improve(strategy, BANK, self.sources)
        detail = result["practice"]
        self.assertEqual(set(detail["support"]), {"analogy", "framework", "replacement"})
        self.assertEqual((detail["end"], detail["cost"], detail["baseline"]), (48, 16, 19))
        self.assertEqual([r["lesson"] for r in detail["validation"]], list(range(148, 164)))
        for expr in detail["programs"].values():
            self.assertEqual(program.rollout(expr, roles[:48], 17), roles[48:])

    def test_shared_disagreement_can_withhold_a_cheap_question(self):
        strategy = plan(self.history[:22])
        blocked = dict(decision=dict(status="conflict", value=None))
        with patch.object(learning, "discover", return_value=blocked) as discover:
            self.assertIsNone(practice.improve(strategy, BANK, self.sources))
        discover.assert_called_once()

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
