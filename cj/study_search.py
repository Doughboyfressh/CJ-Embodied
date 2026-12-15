"""Learn how to factor a recurrence using only measurements before the test."""

from . import evaluation, study_criteria as criteria
from . import study_primitives as operations
from .study_representation import search, evidence


def _reorder(lags, moves):
    """An edit acts on positions, so it transfers to new lag sets."""
    order = list(lags)
    for position in moves:
        if position < len(order):
            order.insert(0, order.pop(position))
    return tuple(order)


class _Problem:
    """Memoize within one prefix. No fitted table crosses a time boundary."""

    def __init__(self, series):
        self.series = series
        sets = search(series)
        self.count = len(sets)
        self.roots = sorted(sets, key=lambda s: (len(s), max(s), sum(s), s))[:6]
        self.cache = {}

    def fit(self, order):
        if order not in self.cache:
            program = operations.fit(self.series, order)
            if not program:
                raise ValueError("A separating lag set failed reconstruction")
            features = [len(order), max(order), sum(map(len, program)),
                        max((len({y for _, _, y in t}) for t in program[:-1]), default=0),
                        operations.support(program, order, self.series)]
            self.cache[order] = dict(order=list(order), program=program, features=features,
                                     prediction=operations.predict(program, order, self.series))
        return self.cache[order]

    def candidates(self, moves):
        return [self.fit(_reorder(lags, moves)) for lags in self.roots]

    def choose(self, moves, criterion):
        def preference(model):
            f = model["features"]
            return (model["prediction"] is None, -criteria.rank(criterion, f),
                    f[0], f[2], -f[4], f[1], model["order"])
        return evaluation.choose(self.candidates(moves), preference) if self.roots else None

    def alternatives(self, moves=()):
        orders = dict.fromkeys(_reorder(lags, (*moves, position))
                               for position in range(5) for lags in self.roots)
        return [self.fit(order) for order in orders]


def _calibrate(series, begin, end):
    """Derive ranking criteria from forecasts made before seeing each value."""
    rows = []
    for t in range(begin, end):
        candidates = _Problem(series[:t]).alternatives()
        rows.append([dict(features=m["features"], correct=m["prediction"] == series[t])
                     for m in candidates if m["prediction"] is not None])
    return criteria.learn(rows)


def _improves(proposal, baseline):
    return proposal["correct"] > baseline["correct"] and proposal["score"] > baseline["score"]


def _redesign(series, begin, end, criterion, use_edits):
    """Improve a program for ordering the inputs, then edit that program again.

    Each proposed move reorders *every* lag set at every prefix. Count a
    missing forecast as zero, an error as -1 and a correct forecast as +1.
    Stop at a local optimum. Replacing an error with silence is insufficient.
    """
    cases = [_Problem(series[:t]) for t in range(begin, end)]

    def replay(moves, criterion=criterion):
        proposals = [case.choose(moves, criterion) for case in cases]
        predictions = [m["prediction"] if m else None for m in proposals]
        hits = sum(y == series[begin + i] for i, y in enumerate(predictions))
        misses = len(predictions) - hits - predictions.count(None)
        return dict(moves=list(moves), predictions=predictions,
                    correct=hits, errors=misses, score=hits - misses)

    baseline = replay([], criteria.learn([]))
    current = replay([])
    history = [current]
    for _ in range(3 if use_edits else 0):
        edits = (replay(current["moves"] + [position]) for position in range(1, 5))
        improvements = [e for e in edits if _improves(e, current)]
        if not improvements:
            break
        current = evaluation.choose(improvements, lambda e: (-e["score"], -e["correct"]))
        history.append(current)
    return baseline, history


def design(series, *, use_criterion=True, use_edits=True, guard=True):
    """Freeze the search, its chosen program and rivals before validation."""
    end = len(series)
    if end < 36:
        raise ValueError("Design requires 36 inputs")
    problem = _Problem(series)
    if not problem.roots:
        return dict(available=0, criterion=None, generations=[], models=[], accepted=False)
    criterion = _calibrate(series, end - 12, end - 6) if use_criterion else criteria.learn([])
    baseline, generations = _redesign(series, end - 6, end, criterion, use_edits)
    proposed = generations[-1]
    accepted = _improves(proposed, baseline) or not guard
    moves = proposed["moves"]
    selected = (problem.choose(moves, criterion) if accepted
                else problem.choose([], criteria.learn([])))
    # Compare the original and edited ways of combining the same observations.
    rivals = [selected, *problem.alternatives(), *problem.candidates(moves)]
    models = {tuple(m["order"]): m for m in rivals}
    winner = dict(selected, witnesses=evidence(series, selected["order"]))
    models[tuple(selected["order"])] = winner
    return dict(available=problem.count, criterion=criterion, baseline=baseline, accepted=accepted,
                generations=generations, models=list(models.values()))
