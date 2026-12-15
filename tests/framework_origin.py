"""Check recursive position rules on both Origin targets by interleaving streams."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import engine


def frame(series, states, future=(0,) * 12):
    fields = [len(series), len(states), *series]
    for label, children in states:
        fields.extend((label, len(children), *children))
    fields.extend(future)
    return "".join(f"{value}\n" for value in fields).encode("ascii")


def interleave(states, count):
    # Grow each state's stream from its children in parallel, without
    # looking up a state for any particular input position.
    words = [[label] for label, _ in states]
    while min(map(len, words)) < count:
        words = [[value for row in zip(*(words[c] for c in children)) for value in row]
                 for _, children in states]
    return words[0][:count]


MIXED = ((8080, (1, 2)), (8080, (0, 3, 4)), (6, (2, 0, 4, 3)),
         (0, (3, 2, 1)), (9999, (4, 1)))
# State four is reachable only after taking branch three four times.
DEEP = tuple((5000 + i, (i, 0, 0, min(i + 1, 4))) for i in range(5))


class FrameworkOrigin(unittest.TestCase):
    def check(self, states, series, future=(0,) * 12):
        predictions = interleave(states, len(series) + 12)
        observations = [*series, *(v - 1 for v in future)]
        miss = next((i for i, v in enumerate(observations)
                     if v >= 0 and v != predictions[i]), -1)
        expected = ",".join(map(str, predictions)) + f"|{miss}\n"
        actual = engine._both(["--framework"], frame(series, states, future), False)
        self.assertEqual(actual, expected.encode("ascii"))
        return miss

    def test_single_state_and_binary_digit_parity(self):
        self.assertEqual(self.check(((0, (0, 0)),), [0] * 16), -1)
        parity = ((0, (0, 1)), (9999, (1, 0)))
        expected = [9999 * (bin(i).count("1") % 2) for i in range(268)]
        # Both zero and 9999 have a distinct nonzero encoding after the gap.
        future = [0] + [x + 1 for x in expected[257:]]
        self.assertEqual(self.check(parity, expected[:256], future), -1)

    def test_width_changes_along_a_path_and_zero_child_can_differ(self):
        series = interleave(MIXED, 123)
        self.assertEqual(series[:8], [8080, 6, 0, 8080, 9999, 9999, 6, 0])
        self.assertEqual(self.check(MIXED, series), -1)
        # Changing the order of non-root rows must not change the stream.
        order = [0, 4, 3, 1, 2]
        shuffled = [(MIXED[i][0], [order.index(c) for c in MIXED[i][1]]) for i in order]
        self.assertEqual(self.check(shuffled, series), -1)

    def test_first_disagreement_does_not_change_later_predictions(self):
        expected = interleave(MIXED, 60)
        series = expected[:48]
        future = [0] * 12
        future[2] = 1 + expected[50]
        future[11] = 1 + (expected[59] + 1) % 10000
        self.assertEqual(self.check(MIXED, series, future), 59)
        future[5] = 1 + (expected[53] + 1) % 10000
        self.assertEqual(self.check(MIXED, series, future), 53)
        series[-1] = 100
        self.assertEqual(self.check(MIXED, series, future), 47)
        series[0] = 100
        self.assertEqual(self.check(MIXED, series, future), 0)

    def test_reachability_is_checked_beyond_the_observation_window(self):
        series = interleave(DEEP, 256)
        self.assertEqual(series.index(5004), 255)
        self.assertEqual(self.check(DEEP, series[:16]), -1)
        self.assertEqual(len(frame(series, DEEP).splitlines()), 300)
        self.assertEqual(self.check(DEEP, series), -1)
        series[-1] = 5003
        self.assertEqual(self.check(DEEP, series), 255)

    def test_each_target_rejects_invalid_graphs_and_bad_frames(self):
        one = ((0, (0, 0)),)
        series = [0] * 16
        valid = frame(series, one)
        malformed = [
            b"", b"1\n", valid[:-1], valid[:-2], valid + b"0\n", b"0" + valid,
            valid.replace(b"\n", b"\r\n", 1), b"-" + valid, valid + b"\n", b"x" * 1801,
            frame(series[:-1], one), frame([0] * 257, one), frame(series, ()),
            frame(series, one * 6), frame([10000] + series[1:], one),
            frame(series, ((10000, (0, 0)),)), frame(series, ((0, (0,)),)),
            frame(series, ((0, (0,) * 5),)), frame(series, ((0, (0, 1)),)),
            frame(series, one, [1] + [0] * 11), frame(series, one, [0] * 11 + [10001]),
            # Unreachable state, disagreement at zero, invalid child in the
            # deepest state, and disagreement in that same late branch.
            frame(series, ((0, (0, 0)), (1, (1, 1)))),
            frame(series, ((0, (1, 0)), (1, (1, 1)))),
            frame(series, DEEP[:-1] + ((5004, (4, 0, 0, 5)),)),
            frame(series, DEEP[:-1] + ((5004, (3, 0, 0, 4)),)),
        ]
        for command in ([engine._DRIVER, "run-fabric", engine._SOURCE], [engine._native()]):
            for i, payload in enumerate(malformed):
                with self.subTest(runtime=command[0], case=i), self.assertRaisesRegex(
                        ValueError, "Invalid|Missing|Expected|Oversized|Inconsistent"):
                    engine._execute([*command, "--framework"], payload)


if __name__ == "__main__":
    unittest.main()
