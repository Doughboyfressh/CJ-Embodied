"""Discover two residue systems by partitioning a single observed vocabulary."""

from functools import lru_cache
from itertools import combinations, product

from . import framework
from .rewrite import canonical


MAX_WORK = 131072
MAX_MODELS = 256
_SHAPES = {4: (2, 2), 6: (2, 3), 9: (3, 3)}


def predict(model, n):
    """Compute each coordinate independently, then recover the observed label."""
    first, second = model["factors"]
    return model["grid"][framework.predict(first, n)][framework.predict(second, n)]


@lru_cache(maxsize=4)
def _partitions(size, width):
    """Balanced partitions in first-appearance order, one per coordinate naming."""
    capacity = size // width

    def extend(prefix, seen):
        if len(prefix) == size:
            yield prefix
            return
        for symbol in range(min(seen + 1, width)):
            if prefix.count(symbol) < capacity:
                yield from extend((*prefix, symbol), max(seen, symbol + 1))

    return tuple(extend((), 0))


def _rank(model):
    rows = model["rows"]
    return len(rows), sum(map(len, rows))


def synthesize(series, *, uniform=False, visible=False):
    """Minimize total states, then edges, over complete two-coordinate grids."""
    series = tuple(series)
    if not 48 <= len(series) <= 256 or any(type(x) is not int or not 0 <= x <= 9999 for x in series):
        raise ValueError("Expected 48 to 256 integer observations in the range 0 through 9999")
    roles, labels = canonical(series)
    size = len(labels)
    if size not in _SHAPES:
        return dict(status="none", models=[], work=0)

    work, axes = 0, {}
    height, width = _SHAPES[size]
    # Fit each projection once, regardless of how many complements it has.
    # A nonminimum model for an axis can never lower the additive joint rank.
    for dimension in dict.fromkeys((height, width)):
        fits = []
        for partition in _partitions(size, dimension):
            if work + 1 >= MAX_WORK:
                return dict(status="budget", models=[], work=MAX_WORK)
            work += 1
            values = tuple(partition[i] for i in roles)
            result = framework.synthesize(values, uniform=uniform, visible=visible, _limit=MAX_WORK - work)
            work += result["work"]
            if result["status"] == "budget":
                return dict(status="budget", models=[], work=work)
            if result["models"]:
                fits.append((partition, result["models"]))
        if not fits:
            return dict(status="none", models=[], work=work)
        axes[dimension] = fits

    # Equal-sized axes may be swapped. Keep only the lexicographically
    # earlier partition first, without comparing the raw label values.
    pairs = (combinations(axes[height], 2) if height == width
             else product(axes[height], axes[width]))
    best, models, count = None, [], 0
    for (left, xs), (right, ys) in pairs:
        if work >= MAX_WORK:
            return dict(status="budget", models=[], work=work)
        work += 1
        if len(set(zip(left, right))) != size:
            continue
        rank = tuple(a + b for a, b in zip(_rank(xs[0]), _rank(ys[0])))
        if best is not None and rank > best:
            continue
        if best is None or rank < best:
            best, models, count = rank, [], 0
        joins = len(xs) * len(ys)
        if work + joins > MAX_WORK:
            return dict(status="budget", models=[], work=MAX_WORK)
        work += joins
        count += joins
        if count > MAX_MODELS:
            # A later, lower rank can still supersede this entire tie.
            continue
        grid = [[None] * width for _ in range(height)]
        for x, y, label in zip(left, right, labels):
            grid[x][y] = label
        models.extend(dict(factors=[x, y], grid=grid) for x, y in product(xs, ys))
    if count > MAX_MODELS:
        return dict(status="budget", models=[], work=work)
    return dict(status="fit" if models else "none", models=models, work=work)
