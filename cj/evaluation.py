"""Evidence and decisions shared by the sequence learners.

Only consecutive measurements count towards a test. A later observation
across a gap can disprove a forecast, never supply a missing test case.
"""

from collections import Counter


class Evidence:
    """Keep event identities outside the learner. An input has at most one vote."""

    def __init__(self, rows):
        self.prefix, self.values, self.conflict = [], {}, None
        for _, x, y in rows:
            if self.values.setdefault(x, y) != y:
                self.conflict = x
                return
        while len(self.prefix) in self.values:
            self.prefix.append(self.values[len(self.prefix)])


def read(rows):
    return rows if isinstance(rows, Evidence) else Evidence(rows)


def judge(series, predicted, end, stop, observed):
    """Score a frozen proposal from 'end' onwards, checking the whole tail.

    'predicted' is indexed by absolute input. A lag rule may use earlier
    real measurements to forecast each trial. A recursive rule supplies an
    entire independently generated path, including the sparse horizon.
    """
    n = len(series)
    validation = [dict(input=i, predicted=predicted[i], actual=series[i])
                  for i in range(end, min(stop, n))]
    result = dict(validation=validation, forecast=None)
    for i in range(end, min(n + 12, len(predicted))):
        actual = series[i] if i < n else observed.get(i)
        if actual is not None and predicted[i] != actual:
            status = "challenged" if i >= n else "rejected" if i < stop else "retired"
            result.update(status=status, challenge=dict(input=i, predicted=predicted[i], actual=actual))
            return result
    if n < stop:
        result.update(status="pending")
    elif predicted[n] is None:
        result.update(status="unknown")
    else:
        result.update(status="supported", forecast=predicted[n])
    return result


def experiment(paths, start):
    """Find the earliest input separating the largest number of pairs."""
    best = None
    for i, column in enumerate(zip(*paths), start):
        votes = Counter(column)
        separated = (len(column) ** 2 - sum(c*c for c in votes.values())) // 2
        if separated and (best is None or separated > best["separated"]):
            best = dict(input=i, separated=separated, votes=[list(v) for v in sorted(votes.items())])
    return best


def separate(series, options, end, sparse, predict):
    """Use each tie-breaker exactly once. Return the first *unused* measurement.

    A sparse veto can suppress an experiment. It cannot select a winner,
    advance the validation clock or supply an observation used by a rival.
    """
    pool = list(options)
    n = len(series)
    while len(pool) > 1 and end < n:
        pool = [m for m in pool if predict(m, end) == series[end]]
        end += 1
    if len(pool) <= 1:
        return next(iter(pool), None), end, dict(remaining=len(pool))
    paths = [[predict(m, i) for i in range(n, n + 12)] for m in pool]
    live = [path for path in paths if all(sparse.get(i, y) == y for i, y in enumerate(path, n))]
    return None, end, dict(remaining=len(pool), viable=len(live), experiment=experiment(live, n))


FAMILIES = ("report", "replacement", "transfer", "relation", "framework", "analogy")


def agreement(values, *, blocked=False):
    """Return a single value or abstain. A duplicate can never outweigh dissent."""
    distinct = {v for v in values if v is not None}
    if blocked or len(distinct) > 1:
        return "conflict", None
    if distinct:
        return "supported", distinct.pop()
    return "withheld", None


def decide(record):
    """A single decision across families. Duplicate explanations get no extra weight."""
    votes = {}
    for name in FAMILIES:
        candidate = record.get(name)
        if candidate and candidate["status"] == "supported":
            value = candidate["forecast"]
            if type(value) is not int or not 0 <= value <= 9999:
                raise ValueError("Invalid supported forecast")
            votes[name] = value
    status, value = agreement(votes.values(), blocked=record["report"]["status"] == "conflict")
    return dict(status=status, value=value, support=list(votes), forecasts=votes)
