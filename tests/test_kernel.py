"""Compare both compiled kernels with exhaustive voting on public samples."""

from itertools import product
from pathlib import Path
from random import Random
import sys
import unittest

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cj import runtime


MODELS = tuple(product(range(-1, 3), range(-1, 3), range(-2, 17), range(2)))


def onset(model, x, y, idle):
    a, b, c, d = model
    return min(15, max(1, a*x + b*y + c - d*idle))


def oracle(query, samples):
    x, y, idle, tick = query
    survivors = [m for m in MODELS if all(
        (t >= onset(m, u, v, i)) == observed for u, v, i, t, observed in samples)]
    times = [onset(m, x, y, idle) for m in survivors]
    if not times:
        return (0, tick, -1, 0, 0, 0, 0, 0, 0, 0)
    low, high = min(times), max(times)
    votes = {t: sum(time <= t for time in times) for t in range(1, 15)}
    if not tick:
        # Maximizing the smaller group is equivalent to minimizing imbalance.
        tick = min(14, low) if low == high else min(
            votes, key=lambda t: abs(2 * votes[t] - len(times)))
    answers = {int(tick >= time) for time in times}
    prediction = answers.pop() if len(answers) == 1 else -1
    rule = survivors[0] if len(survivors) == 1 else (0, 0, 0, 0)
    return len(times), tick, prediction, low, high, votes[tick], *rule


class KernelTests(unittest.TestCase):
    def check(self, query, samples=()):
        payload = bytes(query) + b"".join(map(bytes, samples))
        result = runtime.run("kernel", payload, backend="check")
        expected = oracle(query, samples)
        self.assertEqual(result, (" ".join(map(str, expected)) + "\n").encode("ascii"))
        return expected

    def test_earliest_split_and_fixed_tick_consensus(self):
        # No evidence. Ticks 7 and 8 are equally informative.
        self.assertEqual(self.check((1, 1, 0, 0))[:6], (608, 7, -1, 1, 15, 288))
        samples = [(2, 1, 4, 6, 0), (2, 1, 4, 8, 1)]
        for tick, prediction in [(6, 0), (7, -1), (8, 1)]:
            self.assertEqual(self.check((2, 1, 4, tick), samples)[2], prediction)

    def test_clamped_consensus_and_contradiction(self):
        for tick, bit, low in ((1, 1, 1), (14, 0, 15)):
            sample = (3, 3, 2, tick, bit)
            result = self.check((3, 3, 2, 0), [sample] * 256)
            self.assertGreater(result[0], 1)
            self.assertEqual(result[1:5], (tick, bit, low, low))
            for query_tick in (0, 9):
                bad = [sample, (*sample[:4], 1 - bit)]
                self.assertEqual(self.check((1, 1, 0, query_tick), bad)[:3],
                                 (0, query_tick, -1))

    def test_one_rule_predicts_new_inputs_then_loses_support(self):
        samples = []
        for x, y, idle, first in ((1, 1, 0, 5), (2, 1, 0, 7),
                                  (1, 2, 0, 6), (1, 1, 1, 4)):
            samples.extend([(x, y, idle, first - 1, 0), (x, y, idle, first, 1)])
        query = (4, 4, 4, 10)
        unique = self.check(query, samples)
        self.assertEqual(unique, (1, 10, 1, 10, 10, 1, 2, 1, 2, 1))
        self.assertEqual(self.check(query, samples[::-1]), unique)
        self.assertEqual(self.check(query, samples[:-2])[2], -1)

    def test_varied_histories(self):
        rng = Random(97)
        for _ in range(24):
            model = rng.choice(MODELS)
            samples = []
            for _ in range(rng.randrange(1, 18)):
                x, y, idle = rng.randint(1, 4), rng.randint(1, 4), rng.randrange(5)
                t = rng.randint(1, 14)
                samples.append((x, y, idle, t, int(t >= onset(model, x, y, idle))))
            self.check((rng.randint(1, 4), rng.randint(1, 4), rng.randrange(5),
                        rng.choice((0, rng.randint(1, 14)))), samples)

    def test_probe_respects_horizon_and_never_changes_an_observation(self):
        query = bytes((1, 2, 0, 255))
        for rows, tick, answer in [
            ([], 8, -1),
            ([(1, 2, 0, 1, 1)], 1, 1),
            ([(1, 2, 0, 14, 0)], 14, 0),
            ([(1, 2, 0, 1, 0), (1, 2, 0, 2, 1)], 1, 0),
            ([(1, 2, 0, 2, 0), (1, 2, 0, 2, 1)], 0, -1),
        ]:
            packet = query + b"".join(map(bytes, rows))
            out = runtime.run("kernel", packet, backend="check")
            self.assertEqual(list(map(int, out.split()))[1:3], [tick, answer])
        with self.assertRaisesRegex(RuntimeError, "Invalid kernel"):
            runtime.run("kernel", query + bytes((1, 2, 0, 255, 1)))

    def test_malformed_requests_fail_on_both_targets(self):
        query = bytes((1, 1, 0, 0))
        row = bytes((1, 1, 0, 1, 0))
        valid = query + row
        invalid = [b"", query[:3], valid[:-1], query + row * 257]
        for pos, val in ((0, 0), (1, 5), (2, 5), (3, 15), (4, 5), (5, 0),
                         (6, 5), (7, 0), (7, 15), (8, 2)):
            invalid.append(valid[:pos] + bytes([val]) + valid[pos + 1:])
        for payload in invalid:
            for backend in ("native", "fabric"):
                with self.subTest(size=len(payload), data=payload[:9], backend=backend):
                    with self.assertRaises(RuntimeError):
                        runtime.run("kernel", payload, backend=backend)


if __name__ == "__main__":
    unittest.main()
