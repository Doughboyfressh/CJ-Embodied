"""Infer a finite system of recurrences on residue classes of one sequence."""

from . import evaluation


MAX_STATES = 5
MAX_WORK = 65536
MAX_MODELS = 256


def size(*graphs):
    """A product pays for each component's states and edges once."""
    rows = [row for graph in graphs for row in graph["rows"]]
    return len(rows), sum(map(len, rows))


def predict(model, n):
    """Evaluate a zero-based index by dividing by the current state's width."""
    if type(n) is not int or n < 0:
        raise ValueError("Expected a nonnegative integer index")
    if "factors" in model:
        from . import factor

        return factor.predict(model, n)
    state = 0
    while n:
        row = model["rows"][state]
        if not 2 <= len(row) <= 4:
            raise ValueError("Expected two through four residue classes")
        n, residue = divmod(n, len(row))
        state = row[residue]
    return model["outputs"][state]


def _agrees(a, b):
    """Only compare positions observed in both prefixes."""
    return a[:len(b)] == b[:len(a)]


def _extend(prefixes, rows, target, child):
    """Push a longer observation through every edge already committed.

    Each step divides a prefix into strictly shorter sequences, even
    if the edge leads back to a state on the same path.
    """
    updated = list(prefixes)
    pending = [(target, child)]
    while pending:
        state, word = pending.pop()
        old = updated[state]
        if not _agrees(old, word):
            return None
        if len(word) > len(old):
            updated[state] = word
            if state < len(rows):
                row = rows[state]
                for residue, successor in enumerate(row):
                    if successor >= 0:
                        pending.append((successor, word[residue::len(row)]))
    return tuple(updated)


class _Limit(Exception):
    pass


def synthesize(series, *, uniform=False, visible=False, _limit=None):
    """Keep every minimum (state count, edge count) explanation of a prefix.

    A state first seen along a path from zero has an origin (offset, stride)
    in the observations. Visit states breadth first and residues in order.
    Fold a child into any compatible state. Introduce a new state only if
    its observed prefix distinguishes it from every existing state.
    """
    series = tuple(series)
    if not 48 <= len(series) <= 256 or any(type(x) is not int or not 0 <= x <= 9999 for x in series):
        raise ValueError("Expected 48 to 256 integer observations in the range 0 through 9999")
    symbols = len(set(series))
    limit = MAX_WORK if _limit is None else min(MAX_WORK, _limit)
    work, ranking = 0, evaluation.Ranking(limit=MAX_MODELS)

    def visit(prefixes, origins, rows):
        nonlocal work
        if work >= limit:
            raise _Limit
        work += 1
        # Every measured label must be emitted by some reachable state.
        states = max(symbols, len(prefixes))
        if states > MAX_STATES:
            return
        minimum = len(rows[0]) if uniform and rows else 2
        edges = sum(map(len, rows)) + minimum * (states - len(rows))
        if ranking.cost is not None and (states, edges) > ranking.cost:
            return

        if not rows or rows[-1][-1] >= 0:
            if len(rows) < len(prefixes):
                offset, stride = origins[len(rows)]
                for width in ((minimum,) if uniform and rows else (2, 3, 4)):
                    # Two actual observations per edge at the first origin,
                    # including the zero residue, before any extrapolation.
                    if offset + stride * (2 * width - 1) < len(series):
                        visit(prefixes, origins, rows + ((-1,) * width,))
                return

            outputs = [word[0] for word in prefixes]
            model = dict(outputs=outputs, rows=list(map(list, rows)), origins=list(map(list, origins)))
            if any(outputs[i] != outputs[row[0]] for i, row in enumerate(rows)):
                return
            if any(predict(model, i) != y for i, y in enumerate(series)):
                return
            ranking.offer((states, edges), model)
            return

        state = len(rows) - 1
        row = rows[state]
        width, residue = len(row), row.index(-1)
        child = prefixes[state][residue::width]
        targets = [i for i, word in enumerate(prefixes) if _agrees(word, child)]
        if not targets:
            if len(prefixes) == MAX_STATES or (visible and any(word[0] == child[0] for word in prefixes)):
                return
            offset, stride = origins[state]
            targets = [len(prefixes)]
            prefixes += (child,)
            origins += ((offset + stride * residue, stride * width),)
        for target in targets:
            assigned = row[:residue] + (target,) + row[residue + 1:]
            graph = rows[:-1] + (assigned,)
            extended = prefixes
            if len(child) > len(prefixes[target]):
                extended = _extend(prefixes, graph, target, child)
            if extended is not None:
                visit(extended, origins, graph)

    try:
        visit((series,), ((0, 1),), ())
    except _Limit:
        return dict(status="budget", models=[], work=work)
    models = ranking.winners
    if len(models) > MAX_MODELS:
        return dict(status="budget", models=[], work=work)
    models.sort(key=lambda model: model["rows"])
    return dict(status="fit" if models else "none", models=models, work=work)
