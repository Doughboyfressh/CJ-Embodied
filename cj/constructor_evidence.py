"""Prove a state lower bound directly from observed events and outputs."""

from itertools import combinations


def evidence(events, outputs):
    """Find the largest set of pairwise distinguishable observed positions.

    Both sequences start at local position 17. Output t is observed before
    event t. The last event has no observed successor, so cannot split a pair.
    """
    if len(events) != len(outputs):
        raise ValueError("Each observed output needs its corresponding event")

    # A deterministic machine in the same state must give the same outputs
    # while the input words agree. Work backwards to find the first violation.
    split = {}
    for b in range(len(events) - 1, 0, -1):
        for a in range(b):
            if outputs[a] != outputs[b]:
                split[a, b] = 0
            elif events[a] == events[b] and (a + 1, b + 1) in split:
                split[a, b] = 1 + split[a + 1, b + 1]

    # At most 26 positions in a review. Visit cliques in increasing order
    # so equal-sized ties keep the lexicographically earliest witness.
    best = ()

    def extend(chosen, candidates):
        nonlocal best
        if len(chosen) > len(best):
            best = chosen
        for i, a in enumerate(candidates):
            if len(chosen) + len(candidates) - i <= len(best):
                break
            extend((*chosen, a), [b for b in candidates[i + 1:] if (a, b) in split])

    extend((), range(len(events)))
    return dict(positions=[17 + a for a in best],
                splits=[[17 + a, 17 + b, split[a, b]] for a, b in combinations(best, 2)])
