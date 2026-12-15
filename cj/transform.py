"""Learn a finite transformation from chronological integer observations.

A rule is executable data. Each alternative projects the current inputs
onto a few coordinates, then reads a cell witnessed in the design prefix.
All equally cheap explanations retain veto power, including on new inputs.
"""

from dataclasses import dataclass
from itertools import combinations
from types import MappingProxyType


def _check(inputs):
    if not isinstance(inputs, dict) or any(
            type(k) is not str or not k or type(v) is not int for k, v in inputs.items()):
        raise ValueError("Expected named integer inputs")


def _predict(alternatives, inputs):
    value = None
    for terms, cells in alternatives:
        key = tuple(inputs.get(k) for k in terms)
        vote = cells.get(key)
        if vote is None or (value is not None and vote != value):
            return None
        value = vote
    return value


@dataclass(frozen=True)
class Rule:
    status: str
    evidence: tuple
    validation: int
    alternatives: tuple = ()

    @property
    def terms(self):
        """Terms of the first cheapest program, for inspection or refitting."""
        return self.alternatives[0][0] if self.alternatives else ()

    @property
    def cells(self):
        return self.alternatives[0][1] if self.alternatives else MappingProxyType({})

    @property
    def cost(self):
        return len(self.cells) + len(self.terms) if self.alternatives else None

    def predict(self, inputs):
        _check(inputs)
        if self.status != "supported":
            return None
        return _predict(self.alternatives, inputs)

    def describe(self):
        """Return detached canonical JSON data, including every tied program."""
        return dict(status=self.status, evidence=list(self.evidence),
                    validation=self.validation, cost=self.cost,
                    alternatives=[dict(terms=list(terms), cells=[
                        [*key, value] for key, value in sorted(cells.items())])
                        for terms, cells in self.alternatives])


def _search(design, names, width, projection):
    """Every pair with different targets must differ on a chosen input.

    A counterexample gives a bit mask of *all* terms which distinguish
    that pair. Every subsequent candidate must intersect each mask. Learn
    those constraints on demand rather than allocating a quadratic matrix.
    """
    records = [(tuple(inputs[k] for k in names), y) for _, inputs, y in design]
    if len(dict(records)) != len(set(records)):
        return "conflict", ()
    if projection is None:
        options = (subset for size in range(min(width, len(names)) + 1)
                   for subset in combinations(range(len(names)), size))
    else:
        options = [tuple(names.index(k) for k in projection)]

    best, winners, conflicts = None, [], set()
    target_count = len({y for _, y in records})
    for indices in options:
        # A deterministic table needs at least one cell per output.
        size = len(indices)
        if best is not None and (target_count + size, size) > best:
            break
        mask = sum(1 << i for i in indices)
        if any(not mask & needed for needed in conflicts):
            continue
        examples = {}
        for row, y in records:
            key = tuple(row[i] for i in indices)
            previous, expected = examples.setdefault(key, (row, y))
            if expected != y:
                conflicts.add(sum(1 << i for i, (a, b) in enumerate(zip(previous, row)) if a != b))
                break
            if best is not None and (len(examples) + size, size) > best:
                break
        else:
            rank = (len(examples) + size, size)
            if best is None or rank < best:
                best = rank
                winners.clear()
            terms = tuple(names[i] for i in indices)
            cells = {key: y for key, (_, y) in examples.items()}
            winners.append((terms, MappingProxyType(cells)))
    return ("supported" if winners else "insufficient"), tuple(winners)


def _samples(rows):
    # A sensor iterator may reuse a mutable frame for successive readings.
    samples, names = [], None
    for ref, inputs, target in rows:
        _check(inputs)
        if type(ref) is not int or type(target) is not int:
            raise ValueError("Expected integer evidence references and targets")
        if names is None:
            names = set(inputs)
        elif names != inputs.keys():
            raise ValueError("Inconsistent input columns")
        samples.append((ref, inputs.copy(), target))
    return samples, names


def fit(rows, *, width=3, validation=0, projection=None):
    """Fit (reference, inputs, target) rows in supplied order.

    The final validation rows can only veto a frozen choice. Transferring
    a projection fixes the input names alone. No output cells transfer.
    """
    if type(width) is not int or not 0 <= width <= 3:
        raise ValueError("Expected a width from zero through three")
    if type(validation) is not int or validation < 0:
        raise ValueError("Expected a nonnegative validation length")
    rows, names = _samples(rows)
    if projection is not None:
        if (not isinstance(projection, (tuple, list)) or len(projection) > width
                or any(type(k) is not str or not k for k in projection)
                or len(set(projection)) != len(projection)
                or (rows and not set(projection) <= names)):
            raise ValueError("Invalid projection")
        projection = tuple(sorted(projection))
    refs = tuple(ref for ref, _, _ in rows)
    end = len(rows) - validation
    if end <= 0:
        return Rule("insufficient", refs, validation)
    status, alternatives = _search(rows[:end], sorted(names), width, projection)
    if alternatives and any(_predict(alternatives, inputs) != y for _, inputs, y in rows[end:]):
        status = "rejected"
    return Rule(status, refs, validation, alternatives)


def witnesses(rule, rows, inputs):
    """Project original evidence for independent execution of each tied rule.

    Only design readings become examples. Each held-out reading is a
    separate query, just like today's input. A tie can legitimately
    abstain even though individual alternatives return concrete values.
    """
    rows, names = _samples(rows)
    _check(inputs)
    if (rule.status != "supported" or not rule.alternatives
            or tuple(ref for ref, _, _ in rows) != rule.evidence
            or not 0 <= rule.validation < len(rows)):
        raise ValueError("Expected a supported rule and its complete evidence")
    split = len(rows) - rule.validation
    cases, votes = [], set()
    for terms, cells in rule.alternatives:
        if not set(terms) <= names or not set(terms) <= inputs.keys():
            raise ValueError("Missing projection input")
        examples = {}
        for _, frame, actual in rows[:split]:
            key = tuple(frame[k] for k in terms)
            if examples.setdefault(key, actual) != actual:
                raise ValueError("Contradictory observations in projection")
        if examples != cells:
            raise ValueError("Learned cells disagree with recorded observations")
        training = tuple(examples.items())
        for _, frame, actual in rows[split:]:
            key = tuple(frame[k] for k in terms)
            if examples.get(key) != actual:
                raise ValueError("Projection failed validation")
            cases.append((training, key, actual))
        query = tuple(inputs[k] for k in terms)
        vote = examples.get(query)
        votes.add(vote)
        cases.append((training, query, vote))
    outcome = votes.pop() if len(votes) == 1 else None
    if outcome != rule.predict(inputs):
        raise ValueError("Projection witnesses disagree with the prediction")
    return cases
