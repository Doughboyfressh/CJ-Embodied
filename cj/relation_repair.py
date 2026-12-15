"""Split a transferred equality at the first observed counterexample."""

from itertools import combinations

from . import rewrite


def _links(grammar, template, bindings):
    """Index concrete slots by variable and offset, checking the expansion."""
    if len(grammar) != len(template["words"]):
        return {}
    links = {}
    for rule, word in enumerate(template["words"]):
        actual = []
        for v in word:
            if v >= 0:
                actual.append(v)
                continue
            if -v > len(bindings):
                return {}
            binding = bindings[-v - 1]
            if v not in template["elastic"] and len(binding) != 1:
                return {}
            for offset, role in enumerate(binding):
                links[rule, len(actual)] = v, offset
                actual.append(role)
        if tuple(actual) != tuple(grammar[rule]):
            return {}
    return links


def repairs(grammar, template, bindings, series):
    """Propose splits using only measurements through the first failed prediction.

    Locations are zero-based (rule, slot) in the instantiated grammar. Evidence
    adds the first input at which each retained occurrence emitted its role.
    """
    n = len(series)
    if not 11 <= n <= 256 or not grammar or not template or not bindings:
        return ()
    roles, labels = rewrite.canonical(series)
    if len(labels) != len(grammar) or len(set(series[:10])) != len(labels):
        return ()  # A split cannot introduce a new symbol.
    predicted = rewrite.generate(grammar, n)
    if predicted[:-1] != roles[:-1] or predicted[-1] == roles[-1]:
        return ()

    # In a fixed point, reading the queue from its first symbol and
    # concatenating the images reproduces the queue. Track the origin of
    # each emission, including the initial image of role zero.
    emitters = ((source, rule, slot) for source, rule in enumerate(predicted)
                for slot in range(len(grammar[rule])))
    seen = {}
    for t in range(n - 1):
        _, rule, slot = next(emitters)
        seen.setdefault((rule, slot), t)
    source, rule, slot = next(emitters)
    missed = rule, slot
    links = _links(grammar, template, bindings)
    if missed not in links or missed in seen:
        return ()  # A constant or a previously verified slot cannot move.
    variable, offset = links[missed]
    linked = [p for p, key in links.items() if key == (variable, offset)]
    retained = [p for p in linked if p in seen]
    if not retained:
        return ()  # No witnessed equality to split.

    # Unseen copies can remain with either side. Try every partition with
    # the failed occurrence on the new side, smallest changes first. Above
    # six movable slots limit the proposal to that occurrence and say so.
    optional = [p for p in linked if p not in seen and p != missed]
    limited = len(optional) + 1 > 6
    result = []
    for size in range(1 if limited else len(optional) + 1):
        for others in combinations(optional, size):
            locations = sorted((missed, *others))
            rows = [list(word) for word in grammar]
            for r, j in locations:
                rows[r][j] = roles[-1]
            candidate = tuple(map(tuple, rows))
            if rewrite.generate(candidate, n) != roles:
                continue
            edit = dict(variable=variable, offset=offset, rule=rule, slot=slot, source=source,
                        input=n - 1, predicted=labels[predicted[-1]], actual=series[-1],
                        original=predicted[-1], replacement=roles[-1],
                        locations=list(map(list, locations)), linked=len(linked), limited=limited,
                        evidence=[[*p, seen[p]] for p in retained])
            result.append((candidate, edit))
    return tuple(result)
