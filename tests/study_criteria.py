"""Check which conclusions calibration disagreements can and cannot support."""

import json
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj.study_criteria import learn, rank


def guess(support, correct, states=2):
    return dict(features=[2, 7, 14, states, support], correct=correct)


class StudyCriteria(unittest.TestCase):
    def test_same_candidates_can_teach_opposite_preferences(self):
        for prefer_high in (False, True):
            rows = [[guess(i, not prefer_high), guess(j, prefer_high)]
                    for i, j in ((3, 29), (17, 26), (11, 41))]
            criterion = learn(rows)
            sign = 1 if prefer_high else -1
            self.assertEqual(criterion, dict(rows=3, tree=dict(
                feature=4, threshold=17, le=-sign, gt=sign)))
            self.assertEqual(rank(criterion, [2, 7, 14, 2, 1]), -sign)
            self.assertEqual(rank(criterion, [2, 7, 14, 2, 90]), sign)

    def test_interaction_when_each_feature_alone_is_uninformative(self):
        # The better-supported model wins within one state count and
        # loses within the other. Each individual feature has a 50% hit rate.
        rows = [[guess(2, False, 2), guess(9, True, 2)],
                [guess(2, True, 5), guess(9, False, 5)]]
        criterion = learn(rows)
        tree = criterion["tree"]
        self.assertEqual(tree["feature"], 3)
        self.assertEqual((tree["le"]["feature"], tree["gt"]["feature"]), (4, 4))
        for row in rows:
            for candidate in row:
                score = rank(criterion, candidate["features"])
                self.assertEqual(score, 1 if candidate["correct"] else -1)

    def test_each_available_feature_can_supply_a_cut(self):
        for i, delta in enumerate((1, 3, 7, 2, 18)):
            a, b = guess(2, False), guess(2, True)
            b["features"][i] += delta
            tree = learn([[a, b]])["tree"]
            self.assertEqual(tree, dict(feature=i, threshold=a["features"][i], le=-1, gt=1))

    def test_no_contrast_and_unresolvable_ties(self):
        rows = [[], [guess(7, True)], [guess(5, False), guess(18, False)],
                [guess(12, True), guess(13, True)]]
        self.assertEqual(learn(rows), dict(rows=0, tree=0))
        rows.append([guess(5, False), guess(5, True)])
        frozen = learn(rows)
        self.assertEqual(frozen, dict(rows=1, tree=0))
        self.assertEqual(rank(frozen, [0, 0, 0, 0, 0]), 0)

        # One crowded forecast cannot overrule an equally informative
        # opposite observation merely by offering more losing candidates.
        crowded = [guess(11, True)] + [guess(2, False)] * 23
        opposite = [guess(11, False), guess(2, True)]
        self.assertEqual(learn([crowded, opposite]), dict(rows=2, tree=0))

    def test_permutation_invariance_and_exact_leaf_order(self):
        rows = [[guess(1, True), guess(5, False), guess(9, False)],
                [guess(1, True), guess(5, True), guess(9, False)],
                [guess(1, True), guess(5, True), guess(9, False)]]
        # Signed rates are 1, 1/3 and -1 respectively. Retain all three ranks.
        expected = learn(rows)
        self.assertEqual([rank(expected, [2, 7, 14, 2, v]) for v in (1, 5, 9)], [2, 1, -1])
        rng = random.Random(78105)
        for _ in range(16):
            rng.shuffle(rows)
            for row in rows:
                rng.shuffle(row)
            self.assertEqual(learn(rows), expected)

    def test_later_answers_cannot_revise_a_frozen_criterion(self):
        before = [[guess(3, True), guess(8, False)]]
        frozen = learn(before)
        wire = json.dumps(frozen)
        probe = [2, 7, 14, 2, 3]
        # Even after the original calibration buffers are reused and
        # subsequent outcomes reverse the fit, ranking uses features only.
        before[0][0]["features"][-1] = 300
        before[0][0]["correct"] = False
        before.extend([[guess(3, False), guess(8, True)]] * 8)
        self.assertEqual(rank(learn(before), probe), -1)
        self.assertEqual(rank(frozen, probe), 1)
        self.assertEqual(frozen, json.loads(wire))
        self.assertEqual(rank(json.loads(wire), probe), 1)

    def test_malformed_inputs_are_not_labels_or_features(self):
        for bad in (None, 0, "yes"):
            with self.assertRaises(ValueError):
                learn([[guess(1, bad)]])
        for bad in ([], [2, -7, 14, 2, 1], [2, 7, 14, 2, True], [2, 7, 14, 2, 1, 0]):
            with self.assertRaises(ValueError):
                rank(learn([]), bad)
            with self.assertRaises(ValueError):
                learn([[dict(features=bad, correct=False)]])


if __name__ == "__main__":
    unittest.main()
