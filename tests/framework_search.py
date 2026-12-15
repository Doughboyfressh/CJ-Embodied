"""Check decimation search by enumerating small machines independently."""

import sys
import unittest
from itertools import product
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import framework


def stream(outputs, rows, n=48):
    """Fill every state at a position before advancing to the next position."""
    traces = [[y] for y in outputs]
    for i in range(1, n):
        for state, row in enumerate(rows):
            j, residue = divmod(i, len(row))
            traces[state].append(traces[row[residue]][j])
    return traces[0]


def tiny_machines():
    """Try all labeled graphs, without inspecting any input sequence."""
    for size in (1, 2, 3):
        for widths in product((2, 3, 4), repeat=size):
            # Include the entire two-state frontier, since even eight
            # edges on two states beat a three-state machine with six.
            if size == 3 and sum(widths) > 7:
                continue
            for cells in product(range(size), repeat=sum(widths)):
                if tuple(dict.fromkeys((0, *cells))) != tuple(range(size)):
                    continue
                rows, origins = [], [[0, 1]]
                for state, width in enumerate(widths):
                    if state >= len(origins):
                        break
                    start = sum(widths[:state])
                    row = list(cells[start:start + width])
                    rows.append(row)
                    offset, stride = origins[state]
                    for residue, child in enumerate(row):
                        if child == len(origins):
                            origins.append([offset + stride * residue, width * stride])
                if len(rows) != size:
                    continue
                for tail in product((0, 1), repeat=size - 1):
                    outputs = [0, *tail]
                    if all(outputs[row[0]] == y for row, y in zip(rows, outputs)):
                        yield (size, sum(widths)), dict(outputs=outputs, rows=rows, origins=origins)


class FrameworkSearch(unittest.TestCase):
    def test_all_minimum_graphs_on_small_binary_machines(self):
        cases = {}
        for rank, model in tiny_machines():
            observations = tuple(stream(model["outputs"], model["rows"]))
            if observations not in cases or rank < cases[observations][0]:
                cases[observations] = rank, []
            if rank == cases[observations][0]:
                cases[observations][1].append(model)
        self.assertEqual(len(cases), 728)
        for observations, (_, models) in cases.items():
            result = framework.synthesize(observations)
            self.assertEqual(result["status"], "fit")
            self.assertEqual(result["models"], sorted(models, key=lambda m: m["rows"]), observations)

    def test_hidden_states_and_three_different_widths_are_both_needed(self):
        rows = [[2, 1], [1, 2, 1], [0, 1, 0, 2]]
        values = stream([9999, 0, 9999], rows, 268)
        for n in (48, 256):
            prefix = values[:n]
            model, = framework.synthesize(prefix)["models"]
            self.assertEqual(model, dict(outputs=[9999, 9999, 0], rows=[[1, 2], [0, 2, 0, 1], [2, 1, 2]],
                                         origins=[[0, 1], [0, 2], [1, 2]]))
            self.assertEqual([framework.predict(model, i) for i in range(268)], values)
            self.assertEqual(framework.synthesize(prefix, visible=True)["status"], "none")
            self.assertEqual(framework.synthesize(prefix, uniform=True)["status"], "none")
        parity = stream([9999, 0], [[0, 1], [1, 0]])
        simple, = framework.synthesize(parity, uniform=True, visible=True)["models"]
        self.assertEqual(framework.predict(simple, 2**1000), 0)

    def test_last_edge_requires_a_second_actual_observation(self):
        rows = [[0, 0, 0, 1], [1, 2], [2, 0, 1, 0]]
        values = stream([0, 1, 2], rows, 64)
        # The last state's fourth branch occurs only at 31 and 63.
        self.assertEqual(framework.synthesize(values[:-1], visible=True)["status"], "none")
        before, = framework.synthesize(values[:-1])["models"]
        self.assertEqual(len(before["rows"]), 4)
        model, = framework.synthesize(values)["models"]
        self.assertEqual(model["rows"], rows)
        self.assertEqual(model["origins"], [[0, 1], [3, 4], [7, 8]])

    def test_tied_folds_disagree_before_a_new_symbol_separates_them(self):
        values = stream([0, 1, 1, 0, 0], [[3, 1, 1, 3], [2, 3, 4, 3], [1, 1], [4, 4], [3, 0, 0]], 96)
        rivals = framework.synthesize(values)["models"]
        self.assertEqual([m["rows"][3] for m in rivals], [[1, 0, 0], [3, 0, 0]])
        self.assertEqual([framework.predict(m, 96) for m in rivals], [0, 1])
        for symbol, winner in enumerate(rivals):
            self.assertEqual(framework.synthesize([*values, symbol])["models"], [winner])
        # A partial answer cannot present a tied candidate as unique.
        with patch.object(framework, "MAX_MODELS", 1):
            limited = framework.synthesize(values)
        self.assertEqual((limited["status"], limited["models"]), ("budget", []))

    def test_longer_prefixes_check_existing_edges(self):
        values = list(map(int, "01110011111101101111111111110011110001111110001110"))
        model, = framework.synthesize(values)["models"]
        self.assertEqual(model["origins"][3], [2, 6])
        self.assertEqual(model["rows"][2][0], 3)
        self.assertEqual(values[2::6], values[1::6][:8])
        self.assertEqual(len(values[1::6]), 9)
        self.assertEqual(stream(model["outputs"], model["rows"], len(values)), values)
        # A new suffix forces a child extension across a cycle. A
        # disagreement two edges away must invalidate the whole branch.
        rows = ((0, 1), (1, 0))
        prefixes = ((0, 1), (1, 0))
        extension = tuple(stream([0, 1], rows, 12))
        extended = framework._extend(prefixes, rows, 0, extension)
        self.assertEqual(extended, (extension, extension[1::2]))
        self.assertIsNone(framework._extend(prefixes, rows, 0, (*extension[:-1], 1 - extension[-1])))

    def test_range_and_search_limits(self):
        constant = [4] * 48
        self.assertEqual(framework.synthesize(constant)["models"],
                         [dict(outputs=[4], rows=[[0, 0]], origins=[[0, 1]])])
        self.assertEqual(framework.synthesize(list(range(48)))["status"], "none")
        with patch.object(framework, "MAX_WORK", 4):
            result = framework.synthesize(constant)
        self.assertEqual(result, dict(status="budget", models=[], work=4))
        for invalid in (constant[:-1], [1] * 257, [*constant, True], [*constant, -1], [*constant, 10000]):
            with self.assertRaises(ValueError):
                framework.synthesize(invalid)
        for invalid in (-1, False, 1.0):
            with self.assertRaises(ValueError):
                framework.predict({}, invalid)


if __name__ == "__main__":
    unittest.main()
