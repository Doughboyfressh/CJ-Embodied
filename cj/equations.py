"""Derive an equivalent rule on the visible labels by finite closure.

This operation sees only the learned equations, never the test generator
or measurements. Failure to close simply leaves the original graph in use.
"""

MAX_STRIDE = 16
MAX_VECTORS = 256


def _wiring(parts, stride):
    """Express every state at stride*n+r as a state at n, for each r."""
    columns = []
    for r in range(stride):
        indices = []
        offset = 0
        for graph in parts:
            rows = graph["rows"]
            for state in range(len(rows)):
                scale, residue = stride, r
                while scale > 1:
                    row = rows[state]
                    if scale % len(row):
                        return None
                    scale //= len(row)
                    residue, j = divmod(residue, len(row))
                    state = row[j]
                indices.append(offset + state)
            offset += len(rows)
        columns.append(indices)
    return columns


def _cycle(rows, initial):
    """Look for a single operation whose powers realize every column."""
    for column in range(len(rows[initial])):
        orbit = [initial]
        y = rows[initial][column]
        while y not in orbit:
            orbit.append(y)
            y = rows[y][column]
        if y != initial or len(orbit) != len(rows):
            continue
        steps = [orbit.index(y) for y in rows[initial]]
        if all(rows[x] == [orbit[(j + step) % len(orbit)] for step in steps]
               for j, x in enumerate(orbit)):
            return dict(cycle=orbit, steps=steps)
    return {}


def derive(model):
    """Close all reachable vectors and check that equal readings have equal futures."""
    parts = model.get("factors", [model])
    for stride in range(2, MAX_STRIDE + 1):
        columns = _wiring(parts, stride)
        if columns:
            break
    else:
        return None

    def read(vector):
        if len(parts) == 1:
            return vector[0]
        return model["grid"][vector[0]][vector[len(parts[0]["rows"])]]

    initial = tuple(y for g in parts for y in g["outputs"])
    queue, seen, rows = [initial], {initial}, {}
    for vector in queue:
        row = []
        for column in columns:
            successor = tuple(vector[i] for i in column)
            row.append(read(successor))
            if successor not in seen:
                if len(seen) >= MAX_VECTORS:
                    return None
                seen.add(successor)
                queue.append(successor)
        if rows.setdefault(read(vector), row) != row:
            return None
    labels = list(rows)
    return dict(stride=stride, vectors=len(queue), labels=labels, rows=list(rows.values()),
                **_cycle(rows, labels[0]))


def predict(law, n):
    """Execute the derived law without walking the original states or grid."""
    if type(n) is not int or n < 0:
        raise ValueError("Expected a nonnegative integer index")
    if "cycle" in law:
        total = 0
        while n:
            n, r = divmod(n, law["stride"])
            total += law["steps"][r]
        return law["cycle"][total % len(law["cycle"])]
    digits = []
    while n:
        n, r = divmod(n, law["stride"])
        digits.append(r)
    y = law["labels"][0]
    for r in reversed(digits):
        y = law["rows"][law["labels"].index(y)][r]
    return y
