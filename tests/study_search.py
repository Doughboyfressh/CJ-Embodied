"""Replay the calibration, search edits and held-out forecasts of a study."""

import itertools
import random
import sys
from pathlib import Path
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import study, study_criteria, study_primitives, study_search
from cj.study_representation import search


def series(seed, next_bit):
    history = list(map(int, seed))
    while len(history) < 60:
        history.append(next_bit(history))
    return history


def coupled():
    return series("101010101110", lambda x: x[-7] ^ x[-8] ^ x[-2] ^ (x[-10] & x[-1]))


def roots(prefix):
    return sorted(search(prefix), key=lambda s: (len(s), max(s), sum(s), s))[:6]


def proposal(prefix, order):
    program = study_primitives.fit(prefix, order)
    y = study_primitives.predict(program, order, prefix)
    hidden = [len({row[2] for row in table}) for table in program[:-1]]
    features = [len(order), max(order), sum(map(len, program)), max(hidden, default=0),
                study_primitives.support(program, order, prefix)]
    return features, y


def calibration(history):
    """Rebuild each contest using only tables fit before its outcome."""
    rows = []
    for t in range(24, 30):
        prefix = history[:t]
        orders = {(lag,) + tuple(k for k in group if k != lag)
                  for group in roots(prefix) for lag in group}
        guesses = [proposal(prefix, order) for order in orders]
        rows.append([dict(features=f, correct=y == history[t]) for f, y in guesses if y is not None])
    return study_criteria.learn(rows)


def replay(history, criterion, moves):
    """Independently score a sequence of positional edits at all six prefixes."""
    guesses = []
    for t in range(30, 36):
        options = []
        prefix = history[:t]
        for order in roots(prefix):
            for i in moves:
                if i < len(order):
                    order = (order[i],) + order[:i] + order[i + 1:]
            f, y = proposal(prefix, order)
            score = study_criteria.rank(criterion, f)
            options.append((y is None, -score, f[0], f[2], -f[4], f[1], order, y))
        guesses.append(min(options)[-1] if options else None)
    correct = sum(y == v for y, v in zip(guesses, history[30:36]))
    errors = sum(y is not None and y != v for y, v in zip(guesses, history[30:36]))
    return dict(moves=moves, predictions=guesses, correct=correct, errors=errors, score=correct - errors)


class StudySearch(unittest.TestCase):
    def test_learned_criterion_changes_the_forecast_without_an_edit(self):
        history = series("001010100001", lambda x: x[-8] ^ (x[-1] if x[-11] else x[-10]))
        learned = study.analyze(history[:48], use_edits=False)
        fixed = study.analyze(history[:48], use_criterion=False, use_edits=False)
        criterion = calibration(history)
        self.assertEqual(learned["criterion"], criterion)
        self.assertEqual(learned["baseline"]["correct"], 4)
        self.assertEqual(learned["generations"], [replay(history, criterion, [])])
        self.assertEqual(learned["generations"][0]["correct"], 5)
        self.assertTrue(learned["accepted"])
        self.assertEqual(learned["model"]["order"], [1, 8, 10, 11])
        self.assertEqual(fixed["model"]["order"], [7, 8, 9, 10])
        self.assertGreater(study_criteria.rank(criterion, learned["model"]["features"]),
                           study_criteria.rank(criterion, fixed["model"]["features"]))
        self.assertEqual([r["model"]["prediction"] for r in (learned, fixed)], [0, 1])
        self.assertEqual((learned["status"], learned["forecast"]), ("supported", history[48]))
        self.assertEqual((fixed["status"], fixed["forecast"]), ("rejected", None))

    def test_second_edit_improves_the_first_and_transfers_to_unseen_inputs(self):
        history = coupled()
        design = study_search.design(history[:36])
        criterion = calibration(history)
        self.assertEqual(criterion, design["criterion"])
        self.assertEqual(criterion["rows"], 5)
        self.assertEqual(design["baseline"], replay(history, study_criteria.learn([]), []))
        generations = design["generations"]
        self.assertEqual([g["moves"] for g in generations], [[], [4], [4, 4]])
        self.assertEqual([(g["correct"], g["score"]) for g in generations], [(2, -2), (3, 0), (5, 4)])
        for i, parent in enumerate(generations):
            self.assertEqual(replay(history, criterion, parent["moves"]), parent)
            edits = [replay(history, criterion, parent["moves"] + [k]) for k in range(1, 5)]
            improving = [e for e in edits if e["score"] > parent["score"] and e["correct"] > parent["correct"]]
            if i + 1 == len(generations):
                self.assertFalse(improving)
            else:
                best = max(improving, key=lambda e: (e["score"], e["correct"]))
                self.assertEqual(best, generations[i + 1])

        result = study.analyze(history[:59])
        self.assertTrue(result["accepted"])
        self.assertEqual(result["model"], design["models"][0])
        self.assertEqual(result["model"]["order"], [8, 10, 1, 2, 7])
        self.assertEqual(result["status"], "supported")
        predictions = [r["predicted"] for r in result["trials"]] + [result["forecast"]]
        self.assertEqual(predictions, history[36:60])
        for criterion, edits in ((True, False), (False, True), (False, False)):
            control = study.analyze(history[:48], use_criterion=criterion, use_edits=edits)
            self.assertEqual(control["model"]["order"], [2, 4, 6, 7, 8])
            self.assertEqual(sum(r["predicted"] != r["actual"] for r in control["trials"]), 3)
            self.assertEqual((control["status"], control["forecast"]), ("rejected", None))
            self.assertTrue(control["survivors"])  # Never promote a rival on held-out data.

    def test_transfer_to_every_binary_starting_history_with_no_refitting(self):
        history = coupled()
        winner = study.analyze(history[:48])["model"]
        order = winner["order"]
        represented = {tuple(history[t-lag] for lag in order) for t in range(12, 36)}
        self.assertEqual(len(represented), 19)
        # Unknown starting conditions are used only by this external check.
        # Exhausting all binary 12-tuples covers every next step, forever.
        covered = set()
        for x in itertools.product(range(2), repeat=12):
            expected = x[-7] ^ x[-8] ^ x[-2] ^ (x[-10] & x[-1])
            actual = study_primitives.predict(winner["program"], order, x)
            self.assertEqual(actual, expected)
            covered.add(tuple(x[-lag] for lag in order))
        self.assertEqual(len(covered - represented), 13)

    def test_editing_to_a_tie_leaves_the_original_rule_in_place(self):
        history = series("110101001010", lambda x: x[-10] ^ x[-9] ^ (x[-8] & x[-5]))
        safe = study.analyze(history[:48])
        forced = study.analyze(history[:48], guard=False)
        self.assertEqual([g["correct"] for g in safe["generations"]], [3, 5, 6])
        self.assertEqual(safe["baseline"]["correct"], 6)
        self.assertEqual(forced["generations"], safe["generations"])
        self.assertFalse(safe["accepted"])
        self.assertEqual(safe["model"]["order"], [5, 8, 9, 10])
        self.assertEqual(forced["model"]["order"], [5, 6, 1, 2, 8])
        self.assertEqual((safe["status"], safe["forecast"]), ("supported", history[48]))
        self.assertEqual((forced["status"], forced["forecast"]), ("rejected", None))

    def test_validation_and_monitoring_can_disprove_but_never_refit(self):
        history = coupled()
        frozen = study.analyze(history[:48])
        for t, status in ((36, "rejected"), (47, "rejected"), (58, "retired")):
            changed = history[:59]
            changed[t] ^= 1
            with patch.object(study_primitives, "fit", wraps=study_primitives.fit) as calls:
                result = study.analyze(changed)
            lengths = {len(call.args[0]) for call in calls.call_args_list}
            self.assertEqual(lengths, set(range(24, 37)))
            for key in ("end", "criterion", "baseline", "generations", "accepted", "model", "orders", "copy_lag"):
                self.assertEqual(result[key], frozen[key])
            self.assertEqual((result["status"], result["forecast"]), (status, None))
            self.assertEqual(result["trials"][t - 36]["predicted"], history[t])
        # Only the next review may use those twelve additional observations.
        renewed = study.analyze(history)
        self.assertEqual(renewed["end"], 48)
        self.assertEqual(renewed["model"], study_search.design(history[:48])["models"][0])

    def test_short_term_improvement_on_noise_can_fail_immediately(self):
        history = random.Random(1).choices(range(2), k=48)
        result = study.analyze(history)
        self.assertEqual(result["baseline"]["correct"], 3)
        self.assertEqual([g["correct"] for g in result["generations"]], [5, 6])
        self.assertTrue(result["accepted"])
        self.assertNotEqual(result["trials"][0]["predicted"], history[36])
        self.assertEqual(sum(r["predicted"] == r["actual"] for r in result["trials"]), 5)
        self.assertEqual((result["status"], result["forecast"]), ("rejected", None))


if __name__ == "__main__":
    unittest.main()
