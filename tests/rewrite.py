"""Compare equation binding with exhaustive enumeration of small substitutions."""

import sys
import unittest
from collections import defaultdict
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj.rewrite import canonical, collision, generate, synthesize


def expand(grammar, n):
    """Replace every letter simultaneously, one whole generation at a time."""
    word = (0,)
    while len(word) < n:
        word = tuple(y for x in word for y in grammar[x])
    return word[:n]


def brute(size, end):
    """Enumerate possible right-hand sides independently of any measurements."""
    alphabet = tuple(range(size))
    answers = defaultdict(list)
    for widths in product(range(1, 7), repeat=size):
        # A witness for each rule uses disjoint positions in the output.
        if widths[0] < 2 or sum(widths) > end:
            continue
        for suffix in product(alphabet, repeat=sum(widths) - 1):
            letters = iter((0, *suffix))
            grammar = tuple(tuple(next(letters) for _ in range(w)) for w in widths)
            prefix = expand(grammar, end)
            if tuple(dict.fromkeys(prefix)) != alphabet:
                continue
            # First complete expansion of the last newly encountered role.
            stop = prefix.index(size - 1) + 1
            witnessed = sum(widths[x] for x in prefix[:stop])
            for length in range(witnessed, end + 1):
                answers[prefix[:length]].append(grammar)
    return answers


class Rewrite(unittest.TestCase):
    def test_every_small_prefix_against_literal_grammar_enumeration(self):
        for size, end in ((2, 12), (3, 7)):
            oracle = brute(size, end)
            alphabet = tuple(range(size))
            for n in range(size, end + 1):
                for suffix in product(alphabet, repeat=n - 1):
                    prefix = (0, *suffix)
                    if tuple(dict.fromkeys(prefix)) != alphabet:
                        continue
                    expected = sorted(oracle[prefix], key=lambda g: (sum(map(len, g)), g))
                    self.assertEqual(synthesize(prefix), tuple(expected), prefix)

    def test_only_repeated_applications_may_cross_the_boundary(self):
        grammar = ((0, 1), (0, 0))
        self.assertEqual(synthesize((0, 1, 0)), (((0, 1), (0,)),))
        self.assertIn(grammar, synthesize((0, 1, 0, 0)))
        self.assertIn(grammar, synthesize((0, 1, 0, 0, 0)))
        for roles in ((), (0,) * 50, (0, 1, 2), (0, 2, 1, 0), (0, 1, 2, 3, 4, 5)):
            self.assertEqual(synthesize(roles), ())

    def test_five_reachable_roles_with_different_word_lengths(self):
        grammar = ((0, 1, 2), (2, 3), (4,), (0, 4, 1, 2, 3, 1), (3, 2, 1, 0))
        prefix = expand(grammar, 268)
        for n in (0, 1, 2, 3, 13, 48, 256, 268):
            self.assertEqual(generate(grammar, n), prefix[:n])
        labels = (932, 0, 8765, 3, 24)
        series = [labels[x] for x in prefix[:256]]
        roles, inverse = canonical(series)
        self.assertEqual((roles, inverse), (prefix[:256], labels))
        self.assertEqual(synthesize(roles[:48]), (grammar,))
        self.assertEqual(synthesize(roles), (grammar,))
        self.assertEqual(collision(series), (52, 64))

    def test_different_spelling_can_give_the_same_continuation(self):
        fibonacci = ((0, 1), (0,))
        prefix = expand(fibonacci, 268)
        fits = synthesize(prefix[:256])
        self.assertEqual(fits, (fibonacci, ((0, 1, 0), (0, 1)), ((0, 1, 0, 0, 1), (0, 1, 0))))
        for grammar in fits:
            self.assertEqual(generate(grammar, 268), prefix)

    def test_collision_uses_earliest_observable_conflict(self):
        # Positions 13 and 14 both contradict 15. The competing pair
        # (12, 28) starts earlier but cannot be known at position 15.
        series = [1] + [0] * 14 + [2, 1] + [0] * 11 + [3]
        self.assertIsNone(collision(series[:15]))
        self.assertEqual(collision(series), (13, 15))
        self.assertEqual(collision(series[:16]), (13, 15))
        self.assertIsNone(collision([0, 1] * 100))

    def test_slow_growth_and_invalid_rules(self):
        grammar = ((0, 1), (1,))
        self.assertEqual(generate(grammar, 268), (0,) + (1,) * 267)
        for invalid in (((0,), (1,)), ((1, 0), (1,)), ((0, 1), ()),
                        ((0, 1), (2,)), ((0, 1), (0,) * 7)):
            with self.assertRaises(ValueError):
                generate(invalid, 48)
        for n in (-1, 269):
            with self.assertRaises(ValueError):
                generate(grammar, n)


if __name__ == "__main__":
    unittest.main()
