"""Check gap selection and shared agreement on native Origin and Fabric."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import engine


def frame(*fields):
    return "".join(f"{x}\n" for x in fields).encode("ascii")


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
                self.check(value, mask, [9999] * 6)
                self.check(value, mask, [], blocked=True)

    def test_zero_dissent_and_provisional_consensus(self):
        self.check(None, 0, [])
        self.check(None, 0, [], blocked=True)
        for n in range(1, 7):
            self.check(None, 0, [0] * n)
            self.check(None, 0, [9999] * n, blocked=True)
        for i in range(6):
            rivals = [9999] * 6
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
            frame(0, 0, 0, 0, 7, *([0] * 7)), frame(0, 0, 0, 0, 1, 10000),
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
