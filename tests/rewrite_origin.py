"""Cross-check Origin's substitutions by expanding whole words in parallel."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import engine, rewrite


def frame(series, rules, future=None):
    fields = [len(series), len(rules), *series]
    for word in rules:
        fields.extend((len(word), *word))
    fields.extend([0] * 12 if future is None else future)
    return "".join(f"{value}\n" for value in fields).encode("ascii")


def expand(rules, count):
    """Apply the entire substitution once per round starting from its seed."""
    word = (0,)
    while len(word) < count:
        word = tuple(x for role in word for x in rules[role])
    return word[:count]


class RewriteOrigin(unittest.TestCase):
    binary = ((0, 1), (1, 0))

    def check(self, series, rules, observed=None):
        n = len(series)
        observed = observed or {}
        future = [observed.get(x, -1) + 1 for x in range(n, n + 12)]
        payload = frame(series, rules, future)
        actual = engine._both(["--rewrite"], payload, False)

        labels = list(dict.fromkeys(series))
        roles = expand(rules, n + 12)
        values = [labels[role] for role in roles]
        known = dict(enumerate(series))
        known.update(observed)
        miss = min((x for x, y in known.items() if values[x] != y), default=-1)
        pair = next(((t, u) for u in range(13, n) for t in range(12, u)
                     if series[t] != series[u] and series[t - 12:t] == series[u - 12:u]), None)
        a, b = pair or (-1, -1)
        expected = f"{','.join(map(str, values))}|{miss}|{a},{b}\n"
        self.assertEqual(actual, expected.encode("ascii"))
        self.assertEqual(rewrite.generate(rules, n + 12), roles)
        self.assertEqual(rewrite.canonical(series), (tuple(labels.index(x) for x in series), tuple(labels)))
        self.assertEqual(rewrite.collision(series), pair)
        return miss, pair

    def test_two_through_five_roles_and_delayed_first_appearances(self):
        for rules in (self.binary, ((0, 1), (0,)), ((0, 1), (2,), (0, 1, 2)),
                      ((0, 1), (2,), (3, 0), (0, 1)), ((0, 1), (2,), (3,), (4,), (1,))):
            labels = [9999, 0, 125, 1, 9]
            series = [labels[x] for x in expand(rules, 67)]
            with self.subTest(rules=rules):
                self.assertEqual(self.check(series, rules)[0], -1)
        self.assertEqual(self.check([7, 4], self.binary), (-1, None))

    def test_sparse_receipts_and_the_first_collision(self):
        series = [9999 if x == 0 else 0 for x in expand(self.binary, 48)]
        self.assertEqual(self.check(series[:40], self.binary), (-1, None))
        self.assertEqual(self.check(series[:41], self.binary), (-1, (16, 40)))
        # Zero is a real observation. The gap at 48 stays open.
        self.assertEqual(self.check(series, self.binary, {49: 0, 51: 9999}), (-1, (16, 40)))
        self.assertEqual(self.check(series, self.binary, {59: 9999}), (59, (16, 40)))
        self.assertEqual(self.check(series, self.binary, {59: 9999, 51: 0, 49: 0}), (51, (16, 40)))

    def test_collision_selection_uses_the_earliest_revealed_conflict(self):
        # Both 13 and 14 disagree with 15. A conflict starting at 12
        # becomes visible only at input 28.
        series = [1] + [0] * 14 + [2, 1] + [0] * 11 + [3]
        rules = ((0, 1, 2, 3), (1,), (2,), (3,))
        self.assertEqual(self.check(series, rules), (2, (13, 15)))
        self.assertEqual(self.check([9] * 13 + [2], self.binary), (1, (12, 13)))

    def test_full_payload_and_a_witness_in_the_measurements_alone(self):
        rules = ((0, 1, 2, 3, 4, 4),) + ((4,) * 6,) * 4
        series = [23, 0, 41, 1] + [9999] * 252
        self.assertEqual(len(frame(series, rules).splitlines()), 305)
        self.assertEqual(self.check(series, rules, {267: 0}), (267, None))
        # The final measurement conflicts with many earlier positions.
        # All twelve preceding roles are 4, the largest base-five context.
        series[-1] = 0
        self.assertEqual(self.check(series, rules, {257: 0}), (255, (16, 255)))

    def test_each_runtime_rejects_invalid_framing_and_rules(self):
        series = [7, 4, 4, 7]
        valid = frame(series, self.binary)
        malformed = [
            b"", b"4\n", valid[:-1], b"0" + valid, b"\n" + valid, b"-" + valid,
            valid + b"0\n", valid + b"\n", valid.replace(b"7\n", b"7 \n", 1),
            frame([], self.binary), frame([7, 4] + [4] * 255, self.binary),
            frame([7, 10000], self.binary), frame([7, 7], self.binary),
            frame([7, 4, 9], self.binary), frame(series, ((0, 1),)),
            frame(list(range(6)), (tuple(range(6)),) + ((0,),) * 5),
            frame(series, ((0,), (1,))), frame(series, ((1, 0), (1,))),
            frame(series, ((0, 1), ())), frame(series, ((0, 1), (1,) * 7)),
            frame(series, ((0, 1), (2,))), frame(series, ((0, 0), (1,))),
            frame([7, 4, 9], ((0, 2, 1), (1,), (2,))),
            frame([7, 4, 9], ((0, 1, 1), (2,), (0,))),
            frame(series, self.binary, [0] * 11), frame(series, self.binary, [1] + [0] * 11),
            frame(series, self.binary, [0] * 11 + [10001]),
        ]
        # _both stops at the first failure. Check rejection separately so
        # an accepting backend cannot hide behind a rejecting one.
        for command in ([engine._DRIVER, "run-fabric", engine._SOURCE], [engine._native()]):
            for i, payload in enumerate(malformed):
                with self.subTest(runtime=command[0], case=i), self.assertRaisesRegex(
                        ValueError, "Invalid|Missing|Too many|Expected|Unused|Noncanonical"):
                    engine._execute([*command, "--rewrite"], payload)


if __name__ == "__main__":
    unittest.main()
