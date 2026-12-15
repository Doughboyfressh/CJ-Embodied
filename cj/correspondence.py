"""Map substitution roles between alphabets while preserving every rewrite."""

from collections.abc import Sequence
from functools import lru_cache
from itertools import product


def _valid(grammar):
    return (isinstance(grammar, Sequence) and 2 <= len(grammar) <= 5
            and all(isinstance(word, Sequence) and 1 <= len(word) <= 6 for word in grammar)
            and len(grammar[0]) >= 2 and grammar[0][0] == 0
            and all(type(x) is int and 0 <= x < len(grammar) for word in grammar for x in word))


def _project(grammar, mapping, m):
    rows = [None] * m
    for role, word in enumerate(grammar):
        j = mapping[role]
        image = tuple(mapping[x] for x in word)
        if rows[j] is not None and rows[j] != image:
            return None
        rows[j] = image
    return tuple(rows)


def project(grammar, mapping):
    """Return the induced grammar, or None if the mapping cannot preserve it.

    The image of each rule must be exactly the rule for its mapped role.
    This local equality extends to every word by concatenation and to every
    generation by induction, since role zero remains the initial symbol.
    """
    if (not _valid(grammar) or not isinstance(mapping, Sequence)
            or len(mapping) != len(grammar) or mapping[0] != 0
            or any(type(x) is not int for x in mapping)):
        return None
    targets = set(mapping)
    m = len(targets)
    if m < 2 or targets != set(range(m)):
        return None
    return _project(grammar, mapping, m)


@lru_cache(maxsize=10)
def _mappings(k, m):
    # Every target role must occur, but its first occurrence need not
    # follow numeric order. Other roles may also map to the initial role.
    return tuple((0, *tail) for tail in product(range(m), repeat=k - 1)
                 if len({0, *tail}) == m)


def projections(grammar, m):
    """All onto maps fixing zero, in lexicographic order, with their grammars."""
    if not _valid(grammar) or type(m) is not int or not 2 <= m <= len(grammar):
        return ()
    result = []
    for mapping in _mappings(len(grammar), m):
        induced = _project(grammar, mapping, m)
        if induced is not None:
            result.append((mapping, induced))
    return tuple(result)
