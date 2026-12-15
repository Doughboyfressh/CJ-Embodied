"""Check that a proposed role map preserves every substitution, from every seed."""

import sys
import unittest
from itertools import permutations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import engine


def frame(source, mapping, size):
    values = [len(source), size, *mapping]
    for word in source:
        values.extend((len(word), *word))
    return "".join(f"{value}\n" for value in values).encode("ascii")


def expand(rules, word):
    return tuple(x for role in word for x in rules[role])


class AlignOrigin(unittest.TestCase):
    def aligned(self, source, mapping, size):
        result = engine._both(["--align"], frame(source, mapping, size), False)
        fields = iter(map(int, result.split(b",")))
        target = []
        for _ in range(size):
            length = next(fields)
            self.assertIn(length, range(1, 7))
            target.append(tuple(next(fields) for _ in range(length)))
        expected = ",".join(str(x) for word in target for x in (len(word), *word))
        self.assertEqual(result, (expected + "\n").encode("ascii"))
        # Compare both routes for every source role, including those that
        # a run from zero would never visit.
        for role, image in enumerate(mapping):
            left, right = (role,), (image,)
            for _ in range(4):
                left = expand(source, left)
                right = expand(target, right)
                self.assertEqual(tuple(mapping[x] for x in left), right)
        return tuple(target)

    def reject(self, payloads, reason):
        # _both exits on the first failure. Run each backend separately
        # so an accidental acceptance on either one fails the test.
        for command in ([engine._DRIVER, "run-fabric", engine._SOURCE], [engine._native()]):
            for index, payload in enumerate(payloads):
                with self.subTest(runtime=command[0], case=index), self.assertRaisesRegex(ValueError, reason):
                    engine._execute([*command, "--align"], payload)

    def test_equal_only_after_projection(self):
        source = ((0, 1), (2, 0), (1, 0))
        self.assertNotEqual(source[1], source[2])
        self.assertEqual(self.aligned(source, (0, 1, 1), 2), ((0, 1), (1, 0)))
        # A role may also become indistinguishable from the seed.
        other = ((0, 1), (1, 2), (2, 1))
        self.assertEqual(self.aligned(other, (0, 1, 0), 2), ((0, 1), (1, 0)))

    def test_two_successive_merges_agree_with_the_composed_map(self):
        source = ((0, 1), (2, 0), (3, 0), (4, 0), (1, 0))
        first, second = (0, 1, 2, 1, 2), (0, 1, 1)
        middle = self.aligned(source, first, 3)
        final = self.aligned(middle, second, 2)
        composed = tuple(second[x] for x in first)
        self.assertEqual(final, self.aligned(source, composed, 2))
        self.assertEqual(final, ((0, 1), (1, 0)))

    def test_permutations_change_output_rows_and_symbols_together(self):
        source = ((0, 1, 2, 3), (2,), (3, 1), (1, 0, 2))
        for suffix in permutations((1, 2, 3)):
            mapping = (0, *suffix)
            with self.subTest(mapping=mapping):
                target = self.aligned(source, mapping, 4)
                self.assertEqual(target[0], mapping)
                self.assertEqual(target[mapping[1]], (mapping[2],))

    def test_maximum_frame_and_a_conflict_at_its_last_symbol(self):
        source = ((0, 1, 2, 3, 4, 0), (2, 4, 3, 2, 1, 0), (1, 2, 3, 4, 0, 1),
                  (2, 0, 1, 2, 3, 4), (4, 3, 2, 1, 0, 4))
        mapping = (0, 2, 1, 2, 0)
        payload = frame(source, mapping, 3)
        self.assertEqual(len(payload), 84)
        self.assertEqual(self.aligned(source, mapping, 3),
                         ((0, 2, 1, 2, 0, 0), (2, 1, 2, 0, 0, 2), (1, 0, 2, 1, 2, 0)))
        self.reject([payload[:-2] + b"3\n"], "Conflicting mapped symbols")
        self.reject([payload + b"0\n"], "Invalid alignment input")

    def test_a_shared_prefix_or_shared_symbol_counts_cannot_justify_a_merge(self):
        mapping = (0, 1, 1)
        self.reject([frame(((0, 1), (2, 0), (1,)), mapping, 2)], "Conflicting mapped lengths")
        self.reject([
            frame(((0, 1), (2, 0), (0, 1)), mapping, 2),
            # Role 2 is unreachable from zero. Its conflicting image still matters.
            frame(((0, 1), (1, 0), (2, 2)), mapping, 2),
        ], "Conflicting mapped symbols")

    def test_invalid_dimensions_maps_rules_and_framing(self):
        pair = ((0, 1), (1, 0))
        valid = frame(pair, (0, 1), 2)
        self.reject([
            b"", b"2\n", valid[:-1], valid[:-2], valid + b"0\n",
            b"00" + valid, b"x" + valid[1:], valid.replace(b"\n", b" ", 1),
            frame(((0, 0),), (0,), 1),
            frame(pair + ((1,),) * 4, tuple(range(6)), 6),
            frame(pair, (0, 0), 1), frame(pair, (0, 1), 3),
            frame(pair, (1, 0), 2), frame(pair, (0, 2), 2),
            frame(((0, 1), (1,), (2,)), (0, 2, 2), 3),
            frame(((0,), (1,)), (0, 1), 2), frame(((1, 0), (1,)), (0, 1), 2),
            frame(((0, 1), ()), (0, 1), 2), frame(((0, 1), (1,) * 7), (0, 1), 2),
            frame(((0, 1), (2,)), (0, 1), 2),
        ], "Invalid|Extra alignment|Missing target|Alignment must")


if __name__ == "__main__":
    unittest.main()
