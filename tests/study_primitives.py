"""Independent checks of sparse operations learned from ordinary symbols."""

import itertools
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj.study_primitives import fit, predict, support


class StudyPrimitives(unittest.TestCase):
    def test_six_observed_combinations_transfer_to_two_missing_ones(self):
        order = (1, 2, 4)
        series = list(map(int, "0010111001"))
        seen = {tuple(series[t - k] for k in order) for t in range(4, len(series))}
        all_inputs = set(itertools.product((0, 1), repeat=3))
        self.assertEqual(all_inputs - seen, {(0, 0, 0), (1, 0, 1)})
        program = fit(series, order, start=4)
        self.assertEqual(program, [
            [[0, 0, 0], [0, 1, 1]],
            [[0, 1, 0], [1, 0, 0], [1, 1, 1], [0, 0, 1]],
            [[0, 0, 1], [1, 1, 1], [1, 0, 0], [0, 1, 0]],
        ])
        for a, b, c in all_inputs:
            self.assertEqual(predict(program, order, [c, 99, b, a]), a ^ b ^ c)
        self.assertEqual(support(program, order, series, start=4), 1)

    def test_binary_observations_force_four_distinct_intermediate_states(self):
        order = (1, 2, 3, 4)
        series = list(map(int, "0000100111010"))
        # Every pair of two-bit prefixes has a witnessed common suffix
        # requiring different answers. No pair can share a state.
        continuations = {}
        for t in range(4, len(series)):
            a, b, c, d = series[t - 4:t][::-1]
            continuations.setdefault((a, b), {})[c, d] = series[t]
        self.assertEqual(len(continuations), 4)
        for left, right in itertools.combinations(continuations.values(), 2):
            self.assertTrue(any(left[k] != right[k] for k in left.keys() & right.keys()))
        program = fit(series, order, start=4)
        self.assertEqual([{y for _, _, y in table} for table in program],
                         [{0, 1}, {0, 1, 2, 3}, {0, 1}, {0, 1}])

        # Relabeling even in reverse order changes no latent state.
        symbols = (127, -11)
        renamed = [symbols[x] for x in series]
        transformed = fit(renamed, order, start=4)
        for i, table in enumerate(program):
            self.assertEqual(transformed[i],
                             [[s, symbols[x], symbols[y] if i == 3 else y] for s, x, y in table])

    def test_common_suffix_can_require_many_colors(self):
        # Every distinct a in (a, -1) has a distinct observed successor.
        series = [-1]
        for i in range(71):
            series.extend([1000 + i, -1])
        program = fit(series, (2, 1), start=2)
        self.assertEqual({y for _, _, y in program[0]}, set(range(70)))
        self.assertEqual(predict(program, (2, 1), [1069, -1]), 1070)
        self.assertIsNone(predict(program, (2, 1), [1070, -1]))

    def test_missing_cells_abstain_and_contradictions_prevent_fitting(self):
        order = (2, 1)
        series = [0, 0, 1, 0, 0]
        program = fit(series, order, start=2)
        self.assertEqual(predict(program, order, series), 1)
        self.assertIsNone(predict(program, order, [2, 0]))
        self.assertIsNone(predict(program, order, [1, 1]))
        self.assertIsNone(predict(program, order, [0]))
        self.assertEqual(support(program, order, series + [1, 1], start=2), 0)
        self.assertIsNone(fit(series + [0], order, start=2))
        self.assertIsNone(fit(series, order))
        self.assertIsNone(fit(series, order, start=1))
        for invalid in ((), (0,), (-1,), (13,), (True,)):
            self.assertIsNone(fit([0] * 24, invalid))
            self.assertIsNone(predict([[[0, 0, 0]]], invalid, [0] * 24))

    def test_support_uses_the_weakest_cell_and_counts_repeated_visits(self):
        # Only observations from t=12 onward count, including duplicates.
        series = [51] * 8 + list(map(int, "00101110010111001011100"))
        order = (1, 2, 4)
        program = fit(series, order)
        # The three cells needed next have 8, 2 and 5 training visits.
        self.assertEqual(support(program, order, series), 2)
        self.assertEqual(support(fit([7] * 22, (12,)), (12,), [7] * 22), 10)

    def test_exhaustive_binary_histories_fit_exactly_when_consistent(self):
        for series in itertools.product((0, 1), repeat=8):
            for order in ((1,), (2, 1), (1, 3, 2), (4, 1, 2)):
                cells = {}
                for t in range(4, len(series)):
                    key = tuple(series[t - lag] for lag in order)
                    cells.setdefault(key, set()).add(series[t])
                program = fit(series, order, start=4)
                self.assertEqual(program is None, any(len(ys) > 1 for ys in cells.values()))
                if program:
                    for t in range(4, len(series)):
                        self.assertEqual(predict(program, order, series[:t]), series[t])


if __name__ == "__main__":
    unittest.main()
