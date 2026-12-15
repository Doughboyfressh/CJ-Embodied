"""Selected ambiguous histories for testing the timing of proposed measurements."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj.study import analyze


class StudyProbe(unittest.TestCase):
    # Found by extending a fitted 36-value prefix along a continuation
    # shared by rival models. These examples exercise ambiguity by design.
    series = list(map(int, "101011111001111101101111100100111100111111110110"))

    def test_order_and_first_probe_are_frozen_before_validation(self):
        initial = analyze(self.series)
        self.assertEqual((initial["end"], initial["status"]), (36, "supported"))
        self.assertTrue(initial["accepted"])
        self.assertEqual((initial["baseline"]["correct"], initial["baseline"]["score"]), (4, 3))
        self.assertEqual(initial["criterion"]["rows"], 6)
        self.assertEqual([(g["moves"], g["correct"], g["score"]) for g in initial["generations"]],
                         [([], 3, 1), ([2], 5, 4)])
        self.assertEqual(initial["model"]["order"], [10, 4, 6, 11, 12])
        test = initial["test"]
        self.assertEqual((test["input"], test["separated"], test["unresolved"]), (39, 100, 0))

        changed = self.series.copy()
        changed[39] = 0
        other = analyze(changed)
        self.assertEqual(other["status"], "rejected")
        for key in ("orders", "model", "criterion", "generations", "baseline", "accepted", "copy_lag"):
            self.assertEqual(initial[key], other[key])
        outcome = other["test"]["outcome"]
        self.assertEqual(other["test"], dict(test, outcome=outcome))
        self.assertEqual(outcome, dict(actual=0, matching=test["outcome"]["contradicted"],
                                       contradicted=test["outcome"]["matching"], unknown=[]))

    def test_a_tied_proposal_cannot_use_later_success_to_claim_priority(self):
        series = list(map(int, "100010000110011001110111111011010011010011001000"))
        report = analyze(series)
        for key in ("correct", "score"):
            self.assertEqual(report["generations"][-1][key], report["baseline"][key])
        self.assertFalse(report["accepted"])
        self.assertEqual((report["status"], report["model"]["order"]), ("rejected", [3, 5, 11, 12]))
        control = analyze(series, guard=False)
        self.assertEqual((control["status"], control["model"]["order"]), ("supported", [11, 3, 5, 12]))
        self.assertEqual(control["test"]["outcome"]["unknown"], [13])
        self.assertEqual(control["experiment"], report["experiment"])
        self.assertEqual(control["survivors"], report["survivors"])

    def test_receiving_a_later_value_preserves_the_gap_and_the_chosen_rule(self):
        initial = analyze(self.series)
        self.assertEqual(initial["survivors"][0], initial["model"]["order"])
        self.assertEqual((initial["forecast"], initial["next_input"]), (1, 50))
        test = initial["experiment"]
        zeros, ones = [0, 1, 2, 5], [3, 4]
        predictions = [0, 0, 0, 1, 1, 0]
        self.assertEqual(test, dict(input=50, predictions=predictions, groups=[[0, zeros], [1, ones]],
                                    paths=[[1, 1, y] for y in predictions], separated=8, unresolved=0))
        for y, matching, contradicted in ((0, zeros, ones), (1, ones, zeros), (9, [], list(range(6)))):
            receipt = analyze(self.series, observed={50: y})
            result = dict(actual=y, matching=matching, contradicted=contradicted, unknown=[])
            expected = dict(initial, next_input=48, experiment=dict(test, outcome=result))
            if y != 0:
                expected.update(status="challenged", forecast=None,
                                challenge=dict(input=50, predicted=0, actual=y))
            self.assertEqual(receipt, expected)

        # Once all gaps close, the contradictory measurement retires the
        # chosen rule. Surviving rivals wait for a scheduled review.
        filled = analyze(self.series + [1, 1, 1])
        self.assertEqual((filled["status"], filled["forecast"]), ("retired", None))
        self.assertEqual(filled["survivors"], [initial["survivors"][i] for i in ones])
        self.assertEqual(filled["model"], initial["model"])
        self.assertIsNone(filled["experiment"])
        self.assertEqual(analyze(self.series + [1, 1, 0])["status"], "supported")
        # The same value at 50 cannot rescue either path if 48 was wrong.
        self.assertEqual(analyze(self.series + [0, 1, 1])["survivors"], [])

    def test_earliest_conflict_counts_even_outside_the_proposed_input(self):
        initial = analyze(self.series)
        self.assertEqual(analyze(self.series, observed={49: 1}), initial)
        self.assertEqual(analyze(self.series, observed={59: 9})["challenge"],
                         dict(input=59, predicted=1, actual=9))
        self.assertEqual(analyze(self.series, observed={60: 9}), initial)
        for observations in ({49: 0}, {50: 1, 49: 0}, {50: 0, 49: 0}):
            result = analyze(self.series, observed=observations)
            self.assertEqual(result["challenge"], dict(input=49, predicted=1, actual=0))
            self.assertEqual((result["status"], result["forecast"], result["next_input"]),
                             ("challenged", None, 48))
            self.assertEqual(result["model"], initial["model"])

    def test_different_lag_sets_favor_a_later_more_even_split(self):
        series = list(map(int, "010110101101011001101001001100111111111011011000"))
        report = analyze(series)
        self.assertEqual(report["status"], "supported")
        self.assertEqual({tuple(sorted(order)) for order in report["survivors"]},
                         {(1, 2, 7, 9), (1, 3, 4, 7, 11)})
        test = report["experiment"]
        self.assertEqual((test["input"], test["separated"]), (56, 20))
        # At 48 the forecasts already differ, but split only 6 × 3 pairs.
        self.assertEqual(sum(path[0] for path in test["paths"]), 6)
        self.assertEqual(test["groups"], [[0, [0, 2, 4, 6, 7]], [1, [1, 3, 5, 8]]])

        # Four rivals are already excluded by two other recorded values.
        # The five that remain agree at 56. There is no experiment left.
        reduced = analyze(series, observed={49: 0, 51: 0})
        self.assertEqual(len(reduced["survivors"]), 5)
        self.assertIsNone(reduced["experiment"])
        self.assertEqual(reduced["next_input"], 48)

    def test_measurement_cannot_promote_rivals_after_a_failed_review(self):
        series = list(map(int, "100111101011000100101000010000001010100100010011"))
        report = analyze(series, observed={53: 1})
        self.assertEqual((report["status"], report["forecast"]), ("rejected", None))
        self.assertEqual(report["model"]["order"], [2, 7])
        self.assertNotIn(report["model"]["order"], report["survivors"])
        self.assertEqual(report["experiment"]["outcome"],
                         dict(actual=1, matching=[0, 1], contradicted=[2, 3], unknown=[]))


if __name__ == "__main__":
    unittest.main()
