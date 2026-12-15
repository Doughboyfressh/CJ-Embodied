"""Independent checks of finite recurrences and matched synthetic ablations."""

import itertools
import sys
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import framework, inquiry
from tools import replay_framework as replay


def exhaustive(prefix):
    """Try every labeled graph up to three states and eight edges.

    Two observed labels exclude a one-state explanation. Infer the required
    label at each destination by following the digits of every input.
    """
    for k in (2, 3):
        for widths in itertools.product((2, 3, 4), repeat=k):
            if sum(widths) > 8:
                continue
            for cells in itertools.product(range(k), repeat=sum(widths)):
                rows, start = [], 0
                for width in widths:
                    rows.append(cells[start:start + width])
                    start += width
                # Retain one numbering of each reachable graph.
                order = [0]
                for q in order:
                    for child in rows[q]:
                        if child not in order:
                            order.append(child)
                if order != list(range(k)):
                    continue
                outputs = [None] * k
                for t, actual in enumerate(prefix):
                    q = 0
                    while t:
                        t, residue = divmod(t, widths[q])
                        q = rows[q][residue]
                    if outputs[q] is not None and outputs[q] != actual:
                        break
                    outputs[q] = actual
                else:
                    if all(outputs[q] == outputs[row[0]] for q, row in enumerate(rows)):
                        yield tuple(rows), tuple(outputs)


class FrameworkTrials(unittest.TestCase):
    def test_both_minimum_graphs_survive_until_their_first_disagreement(self):
        series = replay.sample("mixed_hidden", 521112)
        prefix = series[:48]
        self.assertEqual(len(set(prefix)), 2)
        expected = set(exhaustive(prefix))
        self.assertEqual(len(expected), 2)
        result = framework.synthesize(prefix)
        self.assertEqual(result["status"], "fit")
        self.assertEqual({(tuple(map(tuple, m["rows"])), tuple(m["outputs"]))
                          for m in result["models"]}, expected)
        a, b = result["models"]
        first = next(t for t in range(48, 128) if framework.predict(a, t) != framework.predict(b, t))
        self.assertEqual(first, 51)
        self.assertEqual(len(framework.synthesize(series[:first])["models"]), 2)
        self.assertEqual(len(framework.synthesize(series[:first + 1])["models"]), 1)
        for key in ("MAX_MODELS", "MAX_WORK"):
            with patch.object(framework, key, 1):
                partial = framework.synthesize(prefix)
            self.assertEqual((partial["status"], partial["models"]), ("budget", []))

    def test_each_state_reconstructs_its_own_residue_stream(self):
        series = replay.sample("mixed_hidden", 521004)
        model, = framework.synthesize(series[:48])["models"]
        self.assertEqual(len(model["rows"]), 5)
        self.assertEqual(set(map(len, model["rows"])), {2, 3, 4})
        self.assertEqual(len(set(model["outputs"])), 4)
        truth = replay.generate(replay.teacher(521004), 2048)
        for q, (offset, stride) in enumerate(model["origins"]):
            row = model["rows"][q]
            self.assertLess(offset + stride * (2 * len(row) - 1), 48)
            self.assertEqual(truth[offset], model["outputs"][q])
            for t, value in enumerate(truth[offset::stride]):
                n, r = divmod(t, len(row))
                child_offset, child_stride = model["origins"][row[r]]
                self.assertEqual(value, framework.predict(model, child_offset + n * child_stride))
        renamed = dict(zip(dict.fromkeys(series), (9999, 0, 739, 1)))
        transformed, = framework.synthesize([renamed[x] for x in series[:48]])["models"]
        self.assertEqual(model["rows"], transformed["rows"])
        self.assertEqual(model["origins"], transformed["origins"])
        self.assertEqual(replay.generate(transformed, len(truth)), [renamed[x] for x in truth])

    def test_mixed_widths_and_hidden_roles_can_be_independently_necessary(self):
        for family, expected in (("mixed_hidden", {"full"}),
                                 ("mixed_visible", {"full", "visible"}),
                                 ("uniform_hidden", {"full", "uniform"}),
                                 ("uniform_visible", set(replay.METHODS))):
            series = replay.sample(family, 521004)
            scores = replay.trial(series)
            self.assertEqual({k for k, row in scores.items() if row["covered"]}, expected)
            self.assertEqual({k for k, row in scores.items() if row["exact32"]}, expected)
        series = replay.sample("mixed_hidden", 521004)
        report = inquiry.analyze(series[:96], factored=False, verify=False)
        self.assertEqual(report["distinctions"], [dict(states=[1, 2], label=1154, quotient=1,
                                                      inputs=[3, 9], values=[1154, 8491])])

    def test_a_correct_next_term_can_mask_a_wrong_long_range_forecast(self):
        series = replay.sample("mixed_hidden", 521097)
        status, path = replay.forecast(series[:96])
        self.assertEqual(status, "supported")
        self.assertEqual([t for t, y in enumerate(path, 96) if y != series[t]], [122, 123])
        full = replay.trial(series)["full"]
        self.assertEqual((full["wrong_next"], full["wrong32"], full["symbol_errors"]), (0, 1, 2))
        before = inquiry.analyze(series[:122], factored=False, verify=False)
        after = inquiry.analyze(series[:123], factored=False, verify=False)
        self.assertEqual(before["model"], after["model"])
        self.assertEqual((before["status"], after["status"]), ("supported", "retired"))
        self.assertEqual(after["challenge"]["input"], 122)
        self.assertIsNone(after["forecast"])

    def test_matched_teachers_and_controls_keep_every_case(self):
        for seed in range(20):
            models = [replay.teacher(seed, **options) for options in replay.METHODS.values()]
            for model in models:
                self.assertGreater(len(set(replay.generate(model, 48))), 1)
                for y, row in zip(model["outputs"], model["rows"]):
                    self.assertEqual(y, model["outputs"][row[0]])
            for rows in zip(*(m["rows"] for m in models)):
                # Changes in width or in the zero-residue alias leave all
                # shared positive slots identical across the four teachers.
                self.assertTrue(all(len(set(slot)) == 1 for slot in zip(*(r[1:] for r in rows))))
            actual = replay.sample("mixed_hidden", seed)
            damaged = replay.sample("corrupted", seed)
            differences = [i for i, (x, y) in enumerate(zip(actual, damaged)) if x != y]
            self.assertEqual(len(differences), 1)
            self.assertIn(differences[0], range(84, 96))
        for family in replay.FAMILIES + replay.CONTROLS:
            summary = replay.benchmark(family, 521000, 6)
            self.assertEqual(summary["cases"], 6)
            for row in summary["methods"].values():
                self.assertEqual(row["covered"] + row["withheld"], 6)
                self.assertEqual(row["exact32"] + row["wrong32"], row["covered"])

    def test_unresolved_models_are_counted_as_withheld(self):
        summary = replay.benchmark("mixed_hidden", 521077, 1)
        full = summary["methods"]["full"]
        self.assertEqual((full["covered"], full["withheld_ambiguous"], full["wrong32"]), (0, 1, 0))


class CompoundTrials(unittest.TestCase):
    def test_two_axes_can_be_recovered_from_six_opaque_labels(self):
        series, grid = replay.compound_sample("compound", 521000)
        self.assertEqual(len(set(series[:48])), 6)
        # One graph has at most five state labels. The larger alphabet
        # tests an increase in expressive capacity.
        self.assertEqual(replay.forecast(series[:96], factored=False), ("none", []))
        result = inquiry.analyze(series[:96], factored=True, verify=False)
        self.assertEqual(result["status"], "supported")
        self.assertEqual(result["end"], 48)
        model = result["model"]
        self.assertEqual(replay.partitions(model["grid"]), replay.partitions(grid))
        self.assertEqual(replay.partitions(model["grid"]), replay.partitions(list(zip(*grid))))
        self.assertEqual(replay.generate(model, 2048), replay.generate(replay.compound_teacher(521000), 2048))
        relabel = dict(zip(dict.fromkeys(series), (19, 6001, 9999, 13, 0, 772)))
        renamed = [relabel[y] for y in series]
        self.assertEqual(replay.forecast(renamed[:96], factored=True), ("supported", renamed[96:]))

    def test_late_and_missing_grid_cells_stay_in_the_denominator(self):
        for seed, covered in ((521018, 1), (521023, 0)):
            summary = replay.compound_benchmark("compound", seed, 1)
            self.assertEqual((summary["cases"], summary["missing48"]), (1, 1))
            self.assertEqual(summary["missing96"], 1 - covered)
            self.assertEqual(summary["covered_missing48"], covered)
            self.assertEqual(summary["recovered_grid"], covered)
            self.assertEqual(summary["methods"]["factored"]["exact32"], covered)
            self.assertEqual(summary["methods"]["single"]["withheld"], 1)

    def test_the_right_coordinates_do_not_guarantee_the_right_dynamics(self):
        series, grid = replay.compound_sample("compound", 521068)
        report = inquiry.analyze(series[:96], factored=True, verify=False)
        self.assertEqual(report["status"], "supported")
        self.assertEqual(replay.partitions(report["model"]["grid"]), replay.partitions(grid))
        summary = replay.compound_benchmark("compound", 521068, 1)
        result = summary["methods"]["factored"]
        self.assertEqual((result["wrong_next"], result["wrong32"], result["symbol_errors"]), (0, 1, 6))

    def test_disruptions_are_matched_without_moving_future_values_into_design(self):
        for seed in range(10):
            clean, grid = replay.compound_sample("compound", seed)
            corrupted, _ = replay.compound_sample("compound_corrupted", seed)
            shuffled, _ = replay.compound_sample("compound_shuffled", seed)
            self.assertEqual(len(set(itertools.chain(*grid))), 6)
            changes = [i for i, (x, y) in enumerate(zip(clean, corrupted)) if x != y]
            self.assertEqual(len(changes), 1)
            self.assertIn(changes[0], range(84, 96))
            for end in (48, 60, 72, 84, 96, 128):
                self.assertEqual(Counter(clean[:end]), Counter(shuffled[:end]))
        for family in ("compound_corrupted", "compound_shuffled"):
            summary = replay.compound_benchmark(family, 521000, 2)
            for row in summary["methods"].values():
                self.assertEqual((row["withheld"], row["wrong32"]), (2, 0))


if __name__ == "__main__":
    unittest.main()
