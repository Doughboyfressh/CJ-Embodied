"""Compare latent coordinate discovery against direct vocabulary arrangements."""

import sys
import unittest
from itertools import permutations, product
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import factor, framework


def digit_sum(n, base):
    value = 0
    while n:
        n, digit = divmod(n, base)
        value += digit
    return value


def mixed(n):
    """Interleave the three generating streams in parallel, using widths 2, 3, 4."""
    a, b, c = [0], [1], [0]
    while min(map(len, (a, b, c))) < n:
        a, b, c = ([v for row in zip(c, b) for v in row],
                   [v for row in zip(b, c, b) for v in row],
                   [v for row in zip(a, b, a, c) for v in row])
    return a[:n]


def brute(series, h, w):
    """Place the raw labels in every grid, then read its two coordinate streams."""
    best, options = None, []
    for names in permutations(set(series)):
        x, y = zip(*(divmod(names.index(label), w) for label in series))
        if tuple(dict.fromkeys(x)) != tuple(range(h)) or tuple(dict.fromkeys(y)) != tuple(range(w)):
            continue
        if h == w and x > y:
            continue
        grid = [list(names[i:i + w]) for i in range(0, len(names), w)]
        for first, second in product(framework.synthesize(x)["models"], framework.synthesize(y)["models"]):
            rows = first["rows"] + second["rows"]
            rank = len(rows), sum(map(len, rows))
            if best is None or rank < best:
                best, options = rank, []
            if rank == best:
                key = x, y, first["rows"], second["rows"]
                options.append((key, dict(factors=[first, second], grid=grid)))
    return [model for _, model in sorted(options)]


class Factor(unittest.TestCase):
    def test_two_different_radices_with_more_labels_than_one_graph(self):
        labels = (9999, 0, 32, 31, 1, 88, 702, 5, 73)
        for h in (2, 3):
            # Count ones in binary independently of the ternary digit sum.
            series = [labels[3 * (digit_sum(i, 2) % h) + digit_sum(i, 3) % 3] for i in range(300)]
            self.assertEqual(framework.synthesize(series[:48])["status"], "none")
            for n in (48, 256):
                model, = factor.synthesize(series[:n])["models"]
                first, second = model["factors"]
                self.assertEqual(model["grid"], [list(labels[3*j:3*j+3]) for j in range(h)])
                self.assertEqual(set(map(len, first["rows"])), {2})
                self.assertEqual(set(map(len, second["rows"])), {3})
                self.assertEqual([factor.predict(model, i) for i in range(n, 300)], series[n:])
                self.assertEqual([framework.predict(model, i) for i in range(n)], series[:n])
            # Uniformity constrains each individual graph independently.
            self.assertEqual(factor.synthesize(series[:48], uniform=True, visible=True)["models"], [model])

    def test_hidden_and_changing_widths_survive_a_vocabulary_permutation(self):
        series = [3 * a + digit_sum(i, 3) % 3 for i, a in enumerate(mixed(268))]
        labels = [73, 0, 889, 2, 9999, 528]
        renamed = [labels[x] for x in series]
        original = factor.synthesize(series[:48])
        result = factor.synthesize(renamed[:48])
        self.assertEqual(original["work"], result["work"])
        model, = result["models"]
        self.assertEqual(original["models"][0]["factors"], model["factors"])
        self.assertEqual(model["grid"], [labels[:3], labels[3:]])
        self.assertEqual([factor.predict(model, i) for i in range(48, 268)], renamed[48:])
        for learner in (framework.synthesize, factor.synthesize):
            for flags in (dict(uniform=True), dict(visible=True)):
                self.assertEqual(learner(renamed[:48], **flags)["status"], "none")

    def test_complete_grid_enumeration_and_minimum_ties(self):
        for size in (4, 6):
            series = [i % size for i in range(48)]
            models = factor.synthesize(series)["models"]
            self.assertEqual(models, brute(series, 2, size // 2))
            if size == 4:
                self.assertEqual(len(models), 4)
                self.assertEqual(len({tuple(map(tuple, m["grid"])) for m in models}), 2)

    def test_predictable_projections_may_still_lose_label_information(self):
        series = list(map(int, "123412351234023402351234123502340234023512350235"))
        x, y = (0, 0, 0, 1, 1, 1), (0, 0, 1, 1, 2, 2)
        for axis in (x, y):
            self.assertEqual(framework.synthesize([axis[v] for v in series])["status"], "fit")
        self.assertEqual(len(set(zip(x, y))), 4)
        self.assertEqual(brute(series, 2, 3), [])
        self.assertEqual(factor.synthesize(series)["status"], "none")

    def test_only_one_fit_per_balanced_partition(self):
        series = [i % 9 for i in range(48)]
        with patch.object(framework, "synthesize", wraps=framework.synthesize) as fit:
            result = factor.synthesize(series)
        self.assertEqual(result["status"], "fit")
        # 9! / ((3!)^3 * 3!) partitions, each usable along either axis.
        streams = [call.args[0] for call in fit.call_args_list]
        self.assertEqual(len(streams), 280)
        self.assertEqual(len(set(streams)), 280)
        self.assertTrue(all(call.kwargs["_limit"] > 0 for call in fit.call_args_list))

    def test_bounds_do_not_admit_partial_results(self):
        series = [0, 1, 2, 3] * 12
        result = factor.synthesize(series)
        self.assertEqual(len(result["models"]), 4)
        with patch.object(factor, "MAX_MODELS", 3):
            tied = factor.synthesize(series)
        self.assertEqual((tied["status"], tied["models"]), ("budget", []))
        for cap in (1, 2, result["work"] - 1):
            with patch.object(factor, "MAX_WORK", cap):
                self.assertEqual(factor.synthesize(series), dict(status="budget", models=[], work=cap))
        with patch.object(factor, "MAX_WORK", 1), patch.object(framework, "synthesize") as fit:
            factor.synthesize(series)
            fit.assert_not_called()
        for bad in (series[:-1], [1] * 257, [*series, -1], [*series, 10000], [*series, False]):
            with self.assertRaises(ValueError):
                factor.synthesize(bad)
        for size in (1, 2, 3, 5, 7, 8, 10):
            self.assertEqual(factor.synthesize([i % size for i in range(48)])["status"], "none")


if __name__ == "__main__":
    unittest.main()
