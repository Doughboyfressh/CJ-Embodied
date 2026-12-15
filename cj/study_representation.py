"""Find minimal sets of past observations that distinguish different targets."""

from itertools import combinations


def _pairs(series):
    """Bit t*n+u represents the pair of observation positions (t, u)."""
    n = len(series)
    if n <= 13:
        return 0, {}
    occurrences = {}
    for t, symbol in enumerate(series):
        occurrences[symbol] = occurrences.get(symbol, 0) | (1 << t)
    equal = sum(occurrences[symbol] << (n * t) for t, symbol in enumerate(series))
    # Compare only targets with a full history. Moving both indices by
    # the same lag shifts the equality matrix by lag * (n + 1). No row
    # wraps into an eligible column, since u >= 12 and lag <= 12.
    targets = (1 << n) - (1 << 12)
    conflicts = sum(targets << (n * t) for t in range(12, n)) & ~equal
    same = {lag: conflicts & (equal << (lag * (n + 1))) for lag in range(1, 13)}
    return conflicts, same


def search(series):
    """Return every inclusion-minimal lag set of width at most five.

    A set works if equal observations at those lags always precede
    equal targets. No particular arithmetic or ordering of labels is assumed.
    """
    conflicts, same = _pairs(series)
    if not conflicts:
        return []
    irreducible = conflicts
    for pairs in same.values():
        irreducible &= pairs
    if irreducible:
        return []

    # Each entry retains the pairs still indistinguishable on a projection.
    # A minimal cover has all its proper subsets in earlier unresolved
    # layers. Checking the immediate subsets suffices by monotonicity.
    result = []
    unresolved = {(): conflicts}
    for width in range(1, 6):
        following = {}
        for lags in combinations(same, width):
            before = unresolved.get(lags[:-1])
            if before is None:
                continue
            after = before & same[lags[-1]]
            if after:
                if width < 5:
                    following[lags] = after
            elif all(lags[:i] + lags[i + 1:] in unresolved for i in range(width - 1)):
                result.append(lags)
        if not following:
            break
        unresolved = following
    return result


def evidence(series, lags):
    """Witness necessity of each lag by the earliest conflicting pair it alone separates."""
    lags = tuple(lags)
    if not 1 <= len(lags) <= 5 or len(set(lags)) != len(lags) or any(
            type(lag) is not int or lag not in range(1, 13) for lag in lags):
        raise ValueError("Expected one to five distinct lags from 1 to 12")
    conflicts, same = _pairs(series)
    witnesses = []
    for lag in lags:
        pairs = conflicts
        for other in lags:
            if other != lag:
                pairs &= same.get(other, 0)
        if not pairs or pairs & same[lag]:
            raise ValueError("Expected an inclusion-minimal representation")
        t, u = divmod((pairs & -pairs).bit_length() - 1, len(series))
        witnesses.append([lag, t, u])
    return witnesses
