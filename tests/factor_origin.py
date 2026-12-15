"""Verify rectangular lookups on two independently generated position streams."""

import sys
import unittest
from pathlib import Path

if __package__:
    from .framework_origin import interleave
else:
    from framework_origin import interleave

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import engine


# The seed is at (1, 2). Column states 0 and 2 emit the same label but
# use different divisors. The six output labels are in no numeric order.
ROWS = ((1, (0, 1)), (0, (1, 0)))
COLUMNS = ((2, (2, 1, 3)), (0, (1, 3)), (2, (0, 2, 1, 3)), (1, (3, 0)))
GRID = ((735, 0, 9999), (100, 9273, 23))


def frame(series, grid=GRID, rows=ROWS, columns=COLUMNS, future=(0,) * 12):
    values = [len(series), *series, len(grid), len(grid[0])]
    for row in grid:
        values.extend(row)
    for graph in (rows, columns):
        values.append(len(graph))
        for label, children in graph:
            values.extend((label, len(children), *children))
    values.extend(future)
    return "".join(f"{v}\n" for v in values).encode("ascii")


def lookup(count, grid=GRID, rows=ROWS, columns=COLUMNS):
    return [grid[i][j] for i, j in zip(interleave(rows, count), interleave(columns, count))]


class FactorOrigin(unittest.TestCase):
    def check(self, series, grid=GRID, rows=ROWS, columns=COLUMNS, future=(0,) * 12):
        path = lookup(len(series) + 12, grid, rows, columns)
        evidence = [*series, *(encoded - 1 for encoded in future)]
        miss = next((t for t, y in enumerate(evidence) if y >= 0 and path[t] != y), -1)
        expected = ",".join(map(str, path)) + f"|{miss}\n"
        payload = frame(series, grid, rows, columns, future)
        self.assertEqual(engine._both(["--product"], payload, False), expected.encode("ascii"))
        return miss

    def test_rectangular_product_is_invariant_under_joint_transposition(self):
        series = lookup(48)
        self.assertEqual(series[:10], [23, 735, 0, 23, 0, 23, 100, 0, 9999, 9273])
        self.assertEqual(len(set(series)), 6)
        self.assertEqual(self.check(series), -1)
        self.assertEqual(self.check(series, tuple(zip(*GRID)), COLUMNS, ROWS), -1)
        # Changing only the lookup labels leaves the coordinate paths fixed.
        changed = ((735, 0, 9999), (9273, 100, 23))
        self.assertEqual(self.check(series, changed), 6)

    def test_sparse_disagreement_and_measurements_outside_the_grid(self):
        path = lookup(60)
        series = path[:48]
        future = [0] + [value + 1 for value in path[49:]]
        self.assertEqual(future[:3], [0, 1, 10000])
        self.assertEqual(self.check(series, future=future), -1)
        future[-1] = 10000
        self.assertEqual(self.check(series, future=future), 59)
        future[2] = 1
        self.assertEqual(self.check(series, future=future), 50)
        series[17] = 42
        self.assertEqual(self.check(series, future=future), 17)

    def test_maximum_frame_with_an_axis_label_first_reached_at_255(self):
        grid = ((0, 1, 2), (3, 4, 5), (6, 7, 8))
        rows = tuple((x, (i, 0, 0, min(i + 1, 4))) for i, x in enumerate((0, 1, 0, 1, 2)))
        columns = tuple((x, (i, 0, 0, min(i + 1, 4))) for i, x in enumerate((1, 0, 1, 0, 2)))
        series = lookup(256, grid, rows, columns)
        self.assertEqual(series.index(8), 255)
        self.assertEqual(len(frame(series, grid, rows, columns).splitlines()), 342)
        self.assertEqual(self.check(series[:16], grid, rows, columns), -1)
        self.assertEqual(self.check(series, grid, rows, columns), -1)

    def test_malformed_dimensions_duplicate_labels_and_missing_axes(self):
        series = lookup(16)
        valid = frame(series)
        invalid = [
            b"", b"1\n", valid[:-1], valid[:-2], b"0" + valid, valid + b"0\n",
            valid.replace(b"\n", b"\r\n", 1), b"x" * 2053,
            frame(series[:-1]), frame([0] * 257), frame([10000] + series[1:]),
            frame(series, (GRID[0],)), frame(series, ((1,), (2,))),
            frame(series, ((1, 2, 3, 4), (5, 6, 7, 8))),
            frame(series, (GRID[0], (100, 9273, 735))),
            frame(series, (GRID[0], (100, 9273, 10000))),
            frame(series, future=[1] + [0] * 11), frame(series, future=[0] * 11 + [10001]),
            # Both graphs must account for every coordinate on their own axis.
            frame(series, rows=((1, (0, 1)), (1, (1, 0)))),
            frame(series, columns=ROWS),
            frame(series, rows=COLUMNS),
            frame(series, columns=((3, (0, 1)), (0, (1, 0)))),
        ]
        square = ((7, 9), (4, 0))
        for bad in ((), ROWS * 3, ((0, (0, 0)), (1, (1, 1))),
                    ((0, (1, 0)), (1, (1, 0))), ((0, (0, 1)), (1, (1, 2))),
                    ((0, (0, 1)), (1, (1,))), ((0, (0, 1)), (1, (1,) * 5))):
            invalid.append(frame(series, square, ROWS, bad))
            invalid.append(frame(series, square, bad, ROWS))
        for command in ([engine._DRIVER, "run-fabric", engine._SOURCE], [engine._native()]):
            for i, payload in enumerate(invalid):
                with self.subTest(runtime=command[0], case=i), self.assertRaisesRegex(
                        ValueError, "Invalid|Missing|Expected|Oversized|Inconsistent|Duplicate|Extra"):
                    engine._execute([*command, "--product"], payload)


if __name__ == "__main__":
    unittest.main()
