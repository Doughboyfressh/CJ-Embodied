"""Reuse reachable parts of a supported recurrence with a new observation map."""

from itertools import combinations

from . import evaluation, framework, inquiry, program


def _reroot(rows, root):
    """Number the reachable states in breadth-first order from a new origin."""
    states, index = [root], {root: 0}
    origins, graph = [[0, 1]], []
    for i, state in enumerate(states):
        offset, stride = origins[i]
        row = rows[state]
        for residue, child in enumerate(row):
            if child not in index:
                index[child] = len(states)
                states.append(child)
                origins.append([offset + stride * residue, stride * len(row)])
        graph.append([index[q] for q in row])
    return states, graph, origins


def _readout(source, root, design):
    states, rows, origins = _reroot(source["rows"], root)
    # At input zero, every state must emit the same label as its zero
    # child. These equalities are structural. Further equalities in the
    # donor's vocabulary need not survive a change of measurement.
    classes = list(range(len(states)))
    for i, row in enumerate(rows):
        old, new = classes[row[0]], classes[i]
        classes = [new if c == old else c for c in classes]
    model = dict(rows=rows, origins=origins, outputs=classes)
    groups = [framework.predict(model, t) for t in range(len(design))]
    cells = program.fit_columns([groups], design)
    if not cells or len(cells) != len(set(classes)):
        return None  # No later case can supply a missing output.

    witnesses = [groups.index(c) for c in classes]
    labels = dict(cells)
    outputs = [labels[c] for c in classes]
    model["outputs"] = outputs
    prior = [source["outputs"][i] for i in states]
    pairs = list(combinations(range(len(states)), 2))
    return dict(model=model, root=root, states=states, witnesses=witnesses,
                split=any(prior[a] == prior[b] and outputs[a] != outputs[b] for a, b in pairs),
                merged=any(prior[a] != prior[b] and outputs[a] == outputs[b] for a, b in pairs))


def _signature(model):
    """Fold states that emit alike and recurse alike, even after a label merge."""
    # Refine by every child until stable. Matching these rooted graphs
    # guarantees agreement at all inputs by induction on the quotient.
    labels = model["outputs"]
    classes = labels
    while True:
        keys = [(y, tuple(classes[q] for q in row)) for y, row in zip(labels, model["rows"])]
        unique = tuple(dict.fromkeys(keys))
        refined = [unique.index(key) for key in keys]
        if refined == classes:
            return unique
        classes = refined


def _parts(model, design):
    """A compound donor can lend either recurrence without its output grid."""
    for axis, graph in enumerate(model.get("factors", (model,))):
        for root in range(len(graph["rows"])):
            choice = _readout(graph, root, design)
            if choice:
                if "factors" in model:
                    choice["axis"] = axis
                yield choice


def analyze(series, sources, *, sparse=None, native=False, verify=True):
    """Fit outputs on ten values. Start testing only after the last tie is broken."""
    if not 16 <= len(series) <= 256:
        raise ValueError("Expected 16 to 256 measurements")
    sparse = sparse or {}
    design = series[:10]
    proposals = {}
    if len(set(design)) > 1:
        for name, report in sorted(sources.items()):
            if report.get("status") != "supported" or not report.get("model"):
                continue
            for choice in _parts(report["model"], design):
                key = _signature(choice["model"])
                proposals.setdefault(key, dict(source=name, **choice))

    chosen, end, details = evaluation.separate(
        series, proposals.values(), 10, sparse, lambda p, t: framework.predict(p["model"], t))
    result = dict(candidates=len(proposals), end=end, model=None, forecast=None, validation=[], **details)
    if not proposals:
        return dict(result, status="no_fit")
    if not result["remaining"]:
        return dict(result, status="rejected")
    if chosen is None:
        return dict(result, status="ambiguous" if result["viable"] else "challenged")
    result.update(chosen)
    result.update(inquiry.assess(series, result["model"], end, sparse, native=native, verify=verify))
    return result
