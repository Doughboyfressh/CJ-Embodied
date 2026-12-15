"""Test exact role correspondences, including noncanonical target orders."""

import sys
import unittest
from itertools import permutations, product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj.correspondence import project, projections
from cj.rewrite import generate


def small_grammars(k):
    words = [w for width in (1, 2) for w in product(range(k), repeat=width)]
    return [((0, x), *tail) for x in range(k) for tail in product(words, repeat=k - 1)]


def brute(source, m, candidates):
    """Try every possible target grammar, including all wrong choices."""
    for p in product(range(m), repeat=len(source)):
        if p[0] or set(p) != set(range(m)):
            continue
        images = [tuple(p[x] for x in word) for word in source]
        for target in candidates:
            if [target[x] for x in p] == images:
                yield p, target


class Correspondence(unittest.TestCase):
    source = ((0, 1, 2, 3, 4), (1, 3, 4), (2, 4, 3), (1, 4), (2, 3))

    def test_exhaustive_small_grammars(self):
        for k in (2, 3):
            for m in range(2, k + 1):
                candidates = small_grammars(m)
                for grammar in small_grammars(k):
                    expected = tuple(brute(grammar, m, candidates))
                    self.assertEqual(projections(grammar, m), expected, grammar)
                    for mapping, projected in expected:
                        self.assertEqual(project(grammar, mapping), projected)

    def test_noncanonical_merge_and_permutation_commute_with_generation(self):
        p = (0, 2, 2, 1, 1)
        quotient = ((0, 2, 2, 1, 1), (2, 1), (2, 1, 1))
        self.assertEqual(project([list(w) for w in self.source], list(p)), quotient)
        self.assertIn((p, quotient), projections(self.source, 3))
        self.assertEqual(projections(self.source, 2), ())
        self.assertEqual(projections(self.source, 4), ())

        # Every permutation of the four noninitial roles can be undone.
        # Merging those renamed roles must still yield exactly the same rule.
        maps = projections(self.source, 5)
        self.assertEqual([p for p, _ in maps], [(0, *r) for r in permutations(range(1, 5))])
        for renaming, grammar in maps:
            inverse = tuple(renaming.index(i) for i in range(5))
            self.assertEqual(project(grammar, inverse), self.source)
            merge = tuple(p[i] for i in inverse)
            self.assertEqual(project(grammar, merge), quotient)
            self.assertIn((merge, quotient), projections(grammar, 3))
        original = generate(self.source, 268)
        for m in (3, 5):
            for mapping, grammar in projections(self.source, m):
                self.assertEqual(generate(grammar, 268), tuple(mapping[x] for x in original))

    def test_all_onto_maps_including_merges_into_zero(self):
        # All five source rules are identical. Every onto map fixing the
        # initial role is valid, including multiple orders for each partition.
        source = ((0, 1, 2, 3, 4),) * 5
        for m, count in ((2, 15), (3, 50), (4, 60), (5, 24)):
            result = projections(source, m)
            self.assertEqual(len(result), count)
            self.assertEqual(len(set(p for p, _ in result)), count)
            self.assertEqual(result, tuple(sorted(result)))
            for mapping, grammar in result:
                self.assertEqual(grammar, (mapping,) * m)
        self.assertEqual(project(((0, 1, 2), (1, 0, 2), (1, 2)), (0, 0, 1)),
                         ((0, 0, 1), (0, 1)))

    def test_equal_length_and_entire_image_are_required(self):
        p = (0, 2, 2, 1, 1)
        # The two source words for role 2 agree after mapping, until
        # the last position is changed or removed.
        for replacement in ((2, 4, 1), (2, 4)):
            altered = (*self.source[:2], replacement, *self.source[3:])
            self.assertIsNone(project(altered, p))
            self.assertNotIn(p, dict(projections(altered, 3)))
        # Agreement on a generated prefix cannot certify an unseen rule.
        self.assertIsNone(project(((0, 0), (1,), (0,)), (0, 1, 1)))

    def test_invalid_domains_do_not_supply_partial_grammars(self):
        for grammar in (None, (), ((0, 0),), ((0, 1),) * 6, ((1, 0), (1,)),
                        ((0,), (1,)), ((0, 1), ()), ((0, 1), (1,) * 7), ((0, 1), (False,)),
                        ((0, 1), (2,)), ((0, 1), (-1,)), ((0, 1), None)):
            self.assertIsNone(project(grammar, (0, 1)))
            self.assertEqual(projections(grammar, 2), ())
        for mapping in (None, (), (0, 1), (0, 0, 0, 0, 0), (1, 0, 1, 0, 1),
                        (0, 2, 2, 0, 2), (0, -1, 1, 0, 1), (0, 2, 2, 1, True),
                        (0, 2, 2, 1, 1.0)):
            self.assertIsNone(project(self.source, mapping))
        for m in (None, 1, 6, 3.0):
            self.assertEqual(projections(self.source, m), ())


if __name__ == "__main__":
    unittest.main()
