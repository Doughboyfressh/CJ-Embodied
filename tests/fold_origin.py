"""Check gap selection, feature tables and agreement on native Origin and Fabric."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import engine


def frame(*fields):
    return "".join(f"{x}\n" for x in fields).encode("ascii")


def combination(series, *features, end=72):
    return frame(len(series), end, len(features), *(x for pair in features for x in pair), *series)


class FoldOrigin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Translate once for the many valid and invalid frames below.
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        image = Path(folder.name) / "fold.fab"
        image.write_bytes(engine._execute([engine._DRIVER, "emit-fabric", engine._SOURCE]))
        cls.targets = ([engine._native()], [engine._BUILD / "fabric", image])

    def test_focus_matches_an_ordinary_query_and_live_observations(self):
        histories = [
            ([], 0),
            (["teach a 999 9", "teach b 0 7"], 0),
            (["teach a 2 2", "teach a 0 0", "teach a 0 1", "teach a 4 4", "teach a 1 1"], 3),
            (["teach a 0 2", "teach a 1 3", "teach a 2 4", "correct 1 1", "withdraw 2"], 1),
            (["catalog a v3", "trace a 0 1", "correct 2 4", "teach a 1 2"], 0),
            (["teach a 1 4", "teach a 0 3", "recover", "predict b 2"], 2),
            ([f"teach a {i} {i}" for i in range(256)], 256),
        ]
        for history, gap in histories:
            wire = "".join(f"{line}\n" for line in history).encode("ascii")
            # Independent requests establish the exact expected receipt, proof
            # and observation bytes, including their order and line endings.
            native = [*self.targets[0], "--engine"]
            query = engine._execute([*native, "--query", f"a {gap}"], wire)
            study = engine._execute([*native, "--study", "a"], wire)
            expected = query + study.splitlines(keepends=True)[-1]
            for command in self.targets:
                with self.subTest(gap=gap, count=len(history), target=command[0]):
                    actual = engine._execute([*command, "--engine", "--focus", "a"], wire)
                    self.assertEqual(actual, expected)

    def test_focus_requires_one_numeric_subject(self):
        for command in self.targets:
            for args in ([], [""], ["cube"], ["a/b"], ["A"], ["a 0"], ["a", "--current"]):
                with self.subTest(args=args, target=command[0]), self.assertRaisesRegex(
                        ValueError, "Usage|Invalid relation|lowercase letters"):
                    engine._execute([*command, "--engine", "--focus", *args])

    def test_combine_recursively_checks_the_full_unseen_suffix(self):
        # Every feature is required. All eight training tuples reoccur after
        # the fit, including quotient references to the generated suffix.
        bits = [0] * 12
        for t in range(12, 257):
            bits.append(bits[t - 3] ^ bits[t // 2] ^ (t % 2))
        cases = [
            (combination(bits[:-1], (0, 3), (1, 2), (2, 2)), bits[-1]),
            (combination([9999] * 256, (0, 10), (0, 11), (0, 12)), 9999),
            (combination([t % 12 for t in range(97)], (0, 12)), 1),
            (combination([t // 4 % 4 for t in range(102)], (3, 4)), 1),
            (combination([t % 4 for t in range(36)], (2, 4), end=24), 0),
            (combination([t % 9 for t in range(46)], (2, 3), (3, 3), end=24), 1),
            (combination([t % 16 for t in range(48)], (2, 4), (3, 4), end=36), 0),
            (combination([0] * 256, (1, 4), end=24), 0),
        ]
        for command in self.targets:
            for wire, y in cases:
                with self.subTest(target=command[0], features=wire[:18]):
                    self.assertEqual(engine._execute([*command, "--combine"], wire), frame(y))

    def test_combine_rejects_conflicts_unknown_cells_and_failed_rollouts(self):
        # Levels 0..2 are keys in the training rows. Level 3 is an output
        # only, so it cannot supply the first unseen key at t=96.
        levels = [0] * 12 + [1] * 12 + [2] * 24 + [3] * 48
        cases = [
            (combination(levels, (1, 2)), "Unknown"),
            (combination(levels + [4], (1, 2)), "Unknown"),
            (combination(range(96), (0, 1)), "Unknown"),
            (combination([t % 16 for t in range(48)], (2, 4), (3, 4), end=24), "Unknown"),
        ]
        for end, n in ((24, 36), (36, 48), (72, 96)):
            for t in (12, end - 1, end, n - 1):
                series = [i % 2 for i in range(n)]
                series[t] ^= 1
                cases.append((combination(series, (2, 2), end=end),
                              "Conflicting" if t < end else "rollout failed"))
        for command in self.targets:
            for wire, reason in cases:
                with self.subTest(target=command[0], reason=reason), self.assertRaisesRegex(ValueError, reason):
                    engine._execute([*command, "--combine"], wire)

    def test_combine_rejects_noncanonical_features_or_measurements(self):
        series = [0] * 96
        valid = combination(series, (0, 1))
        malformed = [
            b"", b"96\n", valid[:-1], valid[:-2], valid + b"0\n", valid + b"\n", b"0" + valid,
            valid.replace(b"\n", b"\r\n"), valid[:-2] + b"-1\n", valid[:-2] + b"10000\n",
            combination(series), combination(series, (0, 1), (1, 2), (2, 2), (3, 3)),
            combination(series, (1, 3), (1, 3)), combination(series, (0, 4), (0, 3)),
            combination(series, (2, 3), (1, 4)), combination(series, (3, 2), (0, 12)),
            *(combination([0] * n, (0, 1), end=end)
              for end, n in ((24, 35), (36, 47), (72, 95), (23, 96), (48, 96), (73, 96), (72, 257))),
            *(combination(series, pair) for pair in ((4, 2), (0, 0), (0, 13))),
            *(combination(series, (op, p)) for op in (1, 2, 3) for p in (1, 5)),
        ]
        for command in self.targets:
            for payload in malformed:
                with self.subTest(target=command[0], frame=payload[:20]), self.assertRaisesRegex(
                        ValueError, "Invalid|Missing|Oversized"):
                    engine._execute([*command, "--combine"], payload)

    def check(self, value, mask, rivals, blocked=False):
        base = value is not None
        wire = frame(int(base), value + 2000000 if base else 0, mask, int(blocked), len(rivals), *rivals)
        unique = set(rivals)
        if base:
            unique.add(value)
        if blocked or len(unique) > 1:
            expected = "conflict||0"
        elif not unique:
            expected = "withheld||0"
        elif base:
            expected = f"accepted|{value}|{mask}"
        else:
            expected = f"provisional|{rivals[0]}|0"
        for command in self.targets:
            with self.subTest(frame=wire, target=command[0]):
                actual = engine._execute([*command, "--resolve"], wire)
                self.assertEqual(actual, (expected + "\n").encode("ascii"))

    def test_agreement_preserves_only_authorized_uses(self):
        for mask in (1, 3, 7):
            for value in (-1016991, -1, 0, 9999, 1016991):
                self.check(value, mask, [])
                self.check(value, mask, [0])
                self.check(value, mask, [9999] * 7)
                self.check(value, mask, [], blocked=True)

    def test_zero_dissent_and_provisional_consensus(self):
        self.check(None, 0, [])
        self.check(None, 0, [], blocked=True)
        for n in range(1, 8):
            self.check(None, 0, [0] * n)
            self.check(None, 0, [9999] * n, blocked=True)
        for i in range(7):
            rivals = [9999] * 7
            rivals[i] = 0
            self.check(None, 0, rivals)
            self.check(9999, 7, rivals)
            self.check(0, 1, rivals)

    def test_reject_truncated_noncanonical_and_inconsistent_frames(self):
        valid = frame(1, 2000000, 7, 0, 1, 0)
        malformed = [
            b"", b"1\n", valid[:-1], valid[:-2], b"0" + valid, valid + b"0\n", valid + b"\n",
            b"0\n" * 24, valid.replace(b"\n", b"\r\n"), valid.replace(b"2000000", b"-1"),
            frame(1, 983008, 7, 0, 0), frame(1, 3016992, 7, 0, 0), frame(2, 2000000, 1, 0, 0),
            frame(0, 1, 0, 0, 0), frame(0, 0, 1, 0, 0), frame(0, 0, 0, 2, 0),
            frame(0, 0, 0, 0, 8, *([0] * 8)), frame(0, 0, 0, 0, 1, 10000),
            # An earlier contradiction must never hide a malformed later vote.
            frame(0, 0, 0, 1, 3, 0, 1, 10000),
            *(frame(1, 2000000, mask, 0, 0) for mask in (0, 2, 4, 5, 6, 8)),
        ]
        for command in self.targets:
            for payload in malformed:
                with self.subTest(frame=payload, target=command[0]), self.assertRaisesRegex(
                        ValueError, "Invalid|Missing|Oversized|Unexpected"):
                    engine._execute([*command, "--resolve"], payload)


if __name__ == "__main__":
    unittest.main()
