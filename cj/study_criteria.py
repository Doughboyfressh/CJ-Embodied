"""Learn how to rank competing forecasts from earlier disagreements."""

from fractions import Fraction
from math import lcm

FEATURES = ("lag_count", "max_lag", "total_table_entries", "max_hidden_states",
            "min_support_along_current_path")


def _vector(values):
    if len(values) != len(FEATURES) or any(type(v) is not int or v < 0 for v in values):
        raise ValueError("Expected five nonnegative forecast features")
    return tuple(values)


def _contrasts(rows):
    """Give each mixed row one unit of winning and one unit of losing mass."""
    groups = []
    for row in rows:
        winners, losers = [], []
        for candidate in row:
            if type(candidate["correct"]) is not bool:
                raise ValueError("Expected a resolved forecast")
            side = winners if candidate["correct"] else losers
            side.append(_vector(candidate["features"]))
        if winners and losers:
            groups.extend((winners, losers))

    # Clear denominators once so that even exact ties are order-independent.
    scale = lcm(*(len(group) for group in groups))
    counts = {}
    for i, group in enumerate(groups):
        weight = scale // len(group)
        for features in group:
            counts.setdefault(features, [0, 0])[i % 2] += weight
    points = [(features, w + l, w - l) for features, (w, l) in counts.items()]
    return len(groups) // 2, points


def _fit(points, mass, net, depth):
    """Minimize weighted squared error for outcomes +1 and -1.

    A leaf predicts net/mass. A split gains the between-group sum of
    squares, plus any gain in its children. Evaluate even a zero-gain
    root because its children can reveal a conditional preference.
    """
    best = Fraction(0), 0, Fraction(net, mass)
    if abs(net) == mass:
        return best
    for feature in range(len(FEATURES)):
        ordered = sorted(points, key=lambda row: row[0][feature])
        size = balance = 0
        for i, (values, weight, diff) in enumerate(ordered[:-1], 1):
            size += weight
            balance += diff
            threshold = values[feature]
            if threshold == ordered[i][0][feature]:
                continue
            num = (balance * mass - net * size) ** 2
            den = mass * size * (mass - size)
            if depth == 1:
                if num * best[0].denominator <= den * best[0].numerator:
                    continue
                gain, splits = Fraction(num, den), 1
                le, gt = Fraction(balance, size), Fraction(net - balance, mass - size)
            else:
                a, m, le = _fit(ordered[:i], size, balance, depth - 1)
                b, n, gt = _fit(ordered[i:], mass - size, net - balance, depth - 1)
                gain, splits = Fraction(num, den) + a + b, 1 + m + n
                # Prefer fewer splits, then the first feature and cut in order.
                if (gain, -splits) <= (best[0], -best[1]):
                    continue
            best = gain, splits, (feature, threshold, le, gt)
    return best


def _scores(tree):
    if isinstance(tree, Fraction):
        yield tree
    else:
        yield from _scores(tree[2])
        yield from _scores(tree[3])


def learn(rows):
    """Freeze a depth-two criterion using only resolved calibration guesses."""
    count, points = _contrasts(rows)
    if not count:
        return dict(rows=0, tree=0)
    _, _, tree = _fit(points, sum(p[1] for p in points), 0, 2)
    # Preserve all comparisons, including ties, with small ordinal scores.
    values = sorted(set(_scores(tree)) | {0})

    def encode(node):
        if isinstance(node, Fraction):
            return values.index(node) - values.index(0)
        feature, threshold, le, gt = node
        return dict(feature=feature, threshold=threshold, le=encode(le), gt=encode(gt))

    return dict(rows=count, tree=encode(tree))


def rank(criterion, features):
    """Score a pre-reveal feature vector. Higher ranks are preferred."""
    values = _vector(features)
    tree = criterion["tree"]
    while isinstance(tree, dict):
        tree = tree["le" if values[tree["feature"]] <= tree["threshold"] else "gt"]
    return tree
