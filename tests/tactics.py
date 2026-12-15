"""Replay search programs against independently enumerated question trees."""

import unittest
from copy import deepcopy
from unittest.mock import patch

if __package__:
    from .evolution_trials import CUTS, RULES, SEQUENCE, lineage, votes
    from .revision_trials import controls, forecast, paths
    from .utility_trials import schedules, utility
else:
    from evolution_trials import CUTS, RULES, SEQUENCE, lineage, votes
    from revision_trials import controls, forecast, paths
    from utility_trials import schedules, utility
from cj import program, tactics


def history(past):
    lessons = list(range(100, 100 + len(past)))
    episodes = [(lesson, RULES.index(r) + 1) for lesson, r in zip(lessons, past)]
    plans, revision = forecast(RULES, past, CUTS, lessons)
    return episodes, list(plans["previous"]), revision


def trials(past, *, singles=False):
    result = {}
    for i in range(4 if singles else 2, len(past)):
        priors = ({lag: votes(RULES, past[:i], lag) for lag in range(1, 5)}
                  if singles else controls(RULES, past[:i]))
        result[i] = {k: paths(w)[RULES.index(past[i])] for k, w in priors.items()}
    return result


class Tactics(unittest.TestCase):
    def test_same_price_fold_on_short_and_rolling_windows(self):
        past = "q" * 16 + "pssqpsrsppspppppqsrs"
        paths = trials(past)
        episodes, previous, report = history(past)
        for end in range(3, len(past) + 1):
            # Neither future trials nor the dropped part of the window
            # get a vote. Ties go to the earliest policy in column order.
            window = range(max(2, end - 8), end)
            costs = {k: sum(len(paths[i][k]) for i in window) for k in paths[2]}
            winner = min(costs, key=costs.get)
            checked = dict(scores=costs, policy=winner, episodes=episodes[:end])
            tactics.assessment(paths, checked)
            with self.assertRaisesRegex(ValueError, "disagrees"):
                tactics.assessment(paths, dict(checked, policy="wrong"))
        # Only the twelve prices preceding the revision window are
        # supplied by the receipt. Its very first margin needs all twelve.
        self.assertEqual(report["program"]["span"], 4)
        recent = {t: v for t, v in paths.items() if t >= 14}
        tactics.revision(report, episodes, recent, previous)

    def test_repeat_and_failure_trigger(self):
        for past in (("sppsspsps" * 3)[:20], "pssqpsrsppspppppqsrs"):
            with self.subTest(past=past):
                episodes, previous, report = history(past)
                prices = trials(past)
                self.assertEqual(report["status"], "active")
                tactics.revision(report, episodes, prices, previous)
                wrong = deepcopy(report)
                wrong["weights"][1] += 2
                with self.assertRaisesRegex(ValueError, "disagrees"):
                    tactics.revision(wrong, episodes, prices, previous)
                report["trials"][3]["triggered"] ^= True
                with self.assertRaisesRegex(ValueError, "disagrees"):
                    tactics.revision(report, episodes, prices, previous)

    def test_frozen_parent_and_prior_costs_follow_each_edit(self):
        cases = (SEQUENCE[:28], SEQUENCE[:32], "qqqqqpsppqqpqspppsqpsspqssqp")
        signals = set()
        for past in cases:
            episodes, _, revision = history(past)
            report, _ = lineage(RULES, past, revision)
            signals.add(report["pilots"][report["chosen"]]["signal"])
            prices = trials(past, singles=True)
            tactics.evolution(report, episodes, prices, revision["weights"])
            for damage in ("lag", "child", "pilot"):
                wrong = deepcopy(report)
                if damage == "lag":
                    wrong["lag"] += 1
                if damage == "child":
                    wrong["trials"][4]["lags"][-1] += 1
                if damage == "pilot":
                    wrong["pilots"][1]["costs"][2] += 1
                with self.assertRaisesRegex(ValueError, "disagrees"):
                    tactics.evolution(wrong, episodes, prices, revision["weights"])
        self.assertEqual(signals, {"miss", "slow"})

    def test_utility_keeps_both_probes_and_their_interaction(self):
        past = schedules(16851)[:32]
        episodes, _, revision = history(past)
        seq = [role for _, role in episodes]
        evolution, _ = lineage(RULES, past, revision)
        previous = evolution["weights"]
        report = utility(past, evolution["trials"], previous, False)
        self.assertEqual(report["status"], "active")
        bank = {x: [int(j <= x) for j in range(1, 5)] for x in (1, 2, 3)}
        tactics.utility(report, seq, bank, previous)
        with patch.object(program, "evaluate", return_value=0), self.assertRaisesRegex(ValueError, "disagrees"):
            tactics.utility(report, seq, bank, previous)
        for field in ("score", "input"):
            with self.assertRaisesRegex(ValueError, "disagrees"):
                tactics.utility(dict(report, **{field: report[field] + 1}), seq, bank, previous)
        report["program"]["coefficients"][-1] = 0
        with self.assertRaisesRegex(ValueError, "disagrees"):
            tactics.utility(report, seq, bank, previous)


if __name__ == "__main__":
    unittest.main(verbosity=2)
