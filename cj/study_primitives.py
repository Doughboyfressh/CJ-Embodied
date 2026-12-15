"""Synthesize sparse operations from the observed continuations of lag tuples."""


def _colors(groups, size):
    """Color pairs that disagree on the output for a common suffix.

    A suffix groups its vertices by target. Bit sets let us connect each
    group to all the others without enumerating every conflicting pair.
    """
    edges = [0] * size
    for targets in groups.values():
        if len(targets) == 1:
            continue
        total = 0
        for mask in targets.values():
            total |= mask
        for mask in targets.values():
            others = total ^ mask
            while mask:
                bit = mask & -mask
                edges[bit.bit_length() - 1] |= others
                mask ^= bit

    # Highest degree first, stable on the order of first occurrence.
    # Neither a symbol's integer value nor a fixed palette enters the fit.
    classes, labels = [], [0] * size
    for v in sorted(range(size), key=lambda i: -bin(edges[i]).count("1")):
        for color, members in enumerate(classes):
            if not edges[v] & members:
                break
        else:
            color = len(classes)
            classes.append(0)
        classes[color] |= 1 << v
        labels[v] = color
    canonical = {}
    return [canonical.setdefault(c, len(canonical)) for c in labels]


def _valid(order):
    return (1 <= len(order) <= 5 and all(type(lag) is int and 1 <= lag <= 12 for lag in order)
            and len(set(order)) == len(order))


def fit(series, order, start=12):
    """Factor a partial deterministic map from ordered lags to the next symbol.

    Each intermediate operation maps (previous state, lagged symbol) to
    a latent state. Only the final operation emits an actual symbol.
    """
    if not _valid(order) or not max(order) <= start < len(series):
        return None
    columns = [series[start - lag:len(series) - lag] for lag in order]
    examples = {}
    for row, target in zip(zip(*columns), series[start:]):
        if examples.setdefault(row, target) != target:
            return None

    states = [0] * len(examples)
    program = []
    for i in range(len(order) - 1):
        pairs, groups, vertices = {}, {}, []
        for state, (row, target) in zip(states, examples.items()):
            vertex = pairs.setdefault((state, row[i]), len(pairs))
            vertices.append(vertex)
            targets = groups.setdefault(row[i + 1:], {})
            targets[target] = targets.get(target, 0) | (1 << vertex)
        labels = _colors(groups, len(pairs))
        program.append([[s, x, labels[v]] for (s, x), v in pairs.items()])
        states = [labels[v] for v in vertices]

    last = {}
    for state, (row, target) in zip(states, examples.items()):
        if last.setdefault((state, row[-1]), target) != target:
            return None
    program.append([[s, x, y] for (s, x), y in last.items()])

    # Replay the serialized operations on every distinct training tuple.
    tables = [{(s, x): y for s, x, y in table} for table in program]
    for row, target in examples.items():
        state = 0
        for table, x in zip(tables, row):
            state = table.get((state, x))
            if state is None:
                return None
        if state != target:
            return None
    return program


def predict(program, order, series):
    """Run a fitted program once, abstaining at any missing operation cell."""
    if not program or len(program) != len(order) or not _valid(order) or len(series) < max(order):
        return None
    state = 0
    for lag, table in zip(order, program):
        symbol = series[-lag]
        for s, x, y in table:
            if s == state and x == symbol:
                state = y
                break
        else:
            return None
    return state


def support(program, order, series, start=12):
    """Return the fewest training visits to any cell used by the next forecast."""
    if (not program or len(program) != len(order) or not _valid(order)
            or not max(order) <= start < len(series)):
        return 0
    states = [0] * (len(series) - start)
    next_state, least = 0, len(states)
    for lag, table in zip(order, program):
        lookup = {(s, x): y for s, x, y in table}
        wanted = (next_state, series[-lag])
        if wanted not in lookup:
            return 0
        visits = 0
        for i, state in enumerate(states):
            cell = (state, series[start + i - lag])
            if cell not in lookup:
                return 0
            visits += cell == wanted
            states[i] = lookup[cell]
        next_state = lookup[wanted]
        least = min(least, visits)
    return least
