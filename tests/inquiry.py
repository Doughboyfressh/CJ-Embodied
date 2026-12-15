"""Measure concept revision, finite closure and rejection of spurious evidence."""

from itertools import islice
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import engine, equations, evaluation, framework, inquiry, learning
from tools.challenges.second import coastal_headings
from tools.replay_framework import generate, sample


class Inquiry(unittest.TestCase):
    def test_a_counterexample_can_force_a_new_state_or_a_new_scale(self):
        for outputs, rows, miss, win in (
                ([0, 0, 1], [[1, 1], [0, 2], [2, 0, 1]], 62, 78),
                ([0, 1, 1], [[0, 0, 1], [2, 1, 0], [2, 0, 0, 0]], 65, 74)):
            y = generate(dict(outputs=outputs, rows=rows), 268)
            original = inquiry.analyze(y[:60])
            self.assertEqual(original["status"], "supported")
            if miss == 62:
                self.assertEqual(len(original["model"]["outputs"]), 2)
            else:
                self.assertEqual(set(map(len, original["model"]["rows"])), {3})
            failed = inquiry.analyze(y[:miss+1])
            self.assertEqual(failed["status"], "retired")
            self.assertEqual(failed["challenge"]["input"], miss)
            for n in (72, 83, 84):
                revision = inquiry.analyze(y[:n])
                self.assertEqual((revision["model"]["rows"], revision["end"]), (rows, 72))
                self.assertEqual(revision["failures"][0]["model"], original["model"])
                self.assertEqual([t["input"] for t in revision["validation"]], list(range(72, n)))
                self.assertEqual(revision["status"], "supported" if n == 84 else "pending")
            self.assertEqual(revision["contrasts"][-1]["input"], win)
            self.assertEqual(revision["contrasts"][-1]["against"], 48)
            self.assertEqual(generate(revision["model"], 268), y)

    def test_twelve_confirmations_can_leave_a_failed_model_untested(self):
        y = sample("mixed_hidden", 618066)
        candidate = inquiry.analyze(y[:96])
        self.assertEqual([step["challenge"]["input"] for step in candidate["failures"]], [57, 69])
        self.assertEqual(len(candidate["validation"]), 12)
        self.assertEqual((candidate["status"], candidate["forecast"]), ("untested", None))
        self.assertEqual(candidate["experiment"], dict(against=48, input=105, predicted=y[105], rival=584))
        self.assertEqual(inquiry.analyze(y[:96], sparse={105: y[105]})["status"], "untested")
        self.assertEqual(inquiry.analyze(y[:96], sparse={105: 584})["status"], "challenged")
        self.assertEqual(inquiry.analyze(y[:105])["unresolved"], [48])
        tested = inquiry.analyze(y[:106])
        self.assertEqual((tested["model"], tested["forecast"]), (candidate["model"], y[106]))

    def test_budget_and_missing_observations_never_become_evidence(self):
        values = sample("mixed_hidden", 521004)[:60]
        with patch.object(framework, "MAX_WORK", 1):
            limited = inquiry.analyze(values)
        self.assertEqual((limited["status"], limited["forecast"]), ("budget", None))
        self.assertEqual(inquiry.analyze([9] * 60)["status"], "none")
        with patch.object(engine, "_both", return_value=b"extra\n"), self.assertRaisesRegex(
                ValueError, "disagree"):
            inquiry.analyze(values)
        for data in (values[:47], [True] * 48, [-1] * 60, [10000] * 60, [0] * 257):
            with self.assertRaises(ValueError):
                inquiry.analyze(data)

    def test_competing_explanations_cannot_outvote_a_counterexample(self):
        record = {key: dict(status="supported", forecast=0) for key in evaluation.FAMILIES}
        record["framework"]["forecast"] = 1
        self.assertIsNone(evaluation.decide(record)["value"])
        record["framework"]["status"] = "pending"
        self.assertEqual(evaluation.decide(record)["value"], 0)
        record["report"].update(status="conflict", forecast=None)
        self.assertEqual(evaluation.decide(record)["status"], "conflict")


class Equations(unittest.TestCase):
    def test_unlabelled_coordinates_imply_the_complete_turning_rule(self):
        directions = list(islice(coastal_headings(), 128))
        for labels in (list(range(6)), [0, 9999, 1, 7356, 4, 889]):
            y = [labels[i] for i in directions]
            report = inquiry.analyze(y[:96])
            self.assertEqual(report["status"], "supported")
            self.assertEqual(learning.rollout("framework", report, y[:96], 32), y[96:])
            law = report["law"]
            self.assertEqual((law["stride"], law["vectors"]), (4, 6))
            self.assertEqual((law["cycle"], law["steps"]), (labels, [0, 1, 5, 0]))
            # All six headings, all four successors, and the initial value.
            # Induction on the quotient establishes agreement for every input.
            self.assertEqual(law["labels"][0], labels[0])
            for x, row in zip(law["labels"], law["rows"]):
                self.assertEqual(row, [labels[(labels.index(x) + d) % 6] for d in (0, 1, -1, 0)])
            for n in (4**200, 4**300 + 9, 4**400 - 1):
                self.assertEqual(equations.predict(law, n), framework.predict(report["model"], n))
            self.assertEqual(inquiry.analyze(y[:96], factored=False)["status"], "none")
        with patch.object(equations, "MAX_VECTORS", 1):
            self.assertIsNone(equations.derive(report["model"]))
        with patch.object(equations, "predict", return_value=41), self.assertRaisesRegex(
                ValueError, "disagree"):
            inquiry.analyze(y[:96])

    def test_noncyclic_law_and_obstructed_quotients(self):
        model = dict(outputs=[2, 4, 8], rows=[[0, 1], [1, 2], [2, 1]])
        law = equations.derive(model)
        self.assertNotIn("cycle", law)
        self.assertEqual([equations.predict(law, n) for n in range(256)], generate(model, 256))
        with self.assertRaises(ValueError):
            equations.predict(law, -1)
        # State 1 and 0 emit the same value but different successors.
        self.assertIsNone(equations.derive(dict(outputs=[0, 0, 1], rows=model["rows"])))
        mixed = dict(outputs=[1, 2], rows=[[0, 1], [1, 0, 1]])
        self.assertIsNone(equations.derive(mixed))


if __name__ == "__main__":
    unittest.main(verbosity=2)
