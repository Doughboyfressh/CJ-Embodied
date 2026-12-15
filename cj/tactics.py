"""Execute checked search decisions in the common expression language.

Inputs are prior lesson roles and the measurement counts of the checked
paths. The expressions never receive a trigger, selected lag or trial score.
Origin still decides which (if any) of these proposals can be used.
"""

from . import program


def _check(ok):
    if not ok:
        raise ValueError("Executable search tactic disagrees with checked decision")


def _sum(terms):
    total = 0
    for term in terms:
        total = ["add", total, term]
    return total


def _earlier(delay):
    return ["add", ["input"], ["mul", -1, delay]]


def _read(delay, field=0):
    return ["at", ["history", _earlier(delay)], field]


def compare(trials):
    """Count questions on identical trials, keeping the earliest column on ties."""
    keys = tuple(trials[0])
    rows = [[row[k] for k in keys] for row in trials]
    # Both folds see only completed trials. The second one returns the
    # index of the cheapest column in the original policy order.
    pos, state = ["pos"], ["state"]

    def fold(series, start, step):
        expr = ["loop", start, 0, ["lt", pos, ["input"]], ["add", pos, 1], step, state]
        return program.evaluate(expr, len(series), series)

    costs = [fold(rows, 0, ["add", state, ["at", ["history", pos], i]])
             for i in range(len(keys))]
    better = ["lt", ["history", pos], ["history", state]]
    winner = fold(costs, 1, ["if", better, pos, state])
    _check(type(winner) is int and 0 <= winner < len(keys))
    return dict(zip(keys, costs)), keys[winner]


def prices(paths, end):
    """Only the eight trials preceding this decision are eligible."""
    return compare([{k: len(v) for k, v in paths[i].items()} for i in range(max(2, end - 8), end)])


def assessment(paths, report):
    """Check the live policy and every comparator against the same frozen paths."""
    scores, winner = prices(paths, len(report["episodes"]))
    _check(report["scores"] == scores and report["policy"] == winner)


def _history(episodes, paths, *, rolling_from=None):
    # Each solved case has a one-based role followed by four prices and
    # their minimum. Only a revision consults the rolling policy's price.
    series = [[role] for _, role in episodes]
    keys = tuple(next(iter(paths.values()))) if rolling_from is not None else range(1, 5)
    for i, row in paths.items():
        counts = [len(row[k]) for k in keys]
        series[i].extend([*counts, min(counts)])
        if rolling_from is not None and i >= rolling_from:
            _, winner = prices(paths, i)
            series[i].append(len(row[winner]))
    return series


def _weights(report, previous, series, votes):
    expected = previous
    if report["status"] == "active":
        expected = []
        for i in range(1, len(previous) + 1):
            count = _sum(["eq", i, vote] for vote in votes)
            weight = ["add", 1, ["mul", 2, count]]
            expected.append(program.evaluate(weight, len(series), series))
    _check(report["weights"] == expected)


def revision(report, episodes, paths, previous):
    """Run the learned cost comparison or repeat at each historical prefix."""
    rule = report["program"]
    if not rule:
        _check(report["status"] == "none" and report["weights"] == previous)
        return
    n = len(episodes)
    first = n - len(report["trials"])
    if "period" in rule:
        series = [[role] for _, role in episodes]
        votes = [_read(rule["period"])]
        for i, trial in enumerate(report["trials"], first):
            predicted = program.evaluate(votes[0], i, series)
            _check(trial["triggered"] and trial["margin"] is None)
            if predicted != episodes[i][1]:
                _check(trial["phase"] != "fit" and report["status"] in ("rejected", "retired"))
        _check(report["margin"] is None and report["status"] != "ready")
    else:
        series = _history(episodes, paths, rolling_from=first - 4)
        controls = (*next(iter(paths.values())), "best")
        ref = controls.index(rule["reference"]) + 1
        gap = _sum(["add", _read(lag, len(controls) + 1), ["mul", -1, _read(lag, ref)]]
                   for lag in range(1, rule["span"] + 1))
        fire = ["lt", rule["threshold"] - 1, gap]
        for i, trial in enumerate(report["trials"], first):
            _check(program.evaluate(gap, i, series) == trial["margin"])
            _check(program.evaluate(fire, i, series) == trial["triggered"])
        _check(program.evaluate(gap, n, series) == report["margin"])
        if report["status"] in ("active", "ready"):
            _check(program.evaluate(fire, n, series) == (report["status"] == "active"))
        votes = [_read(lag) for lag in rule["lags"] if lag]
    _weights(report, previous, series, votes)


def _lineage(rule, signal):
    """Each child calls its frozen parent at an earlier input, even for nested edits."""
    choices = [rule[0]]
    for j in range(1, len(rule), 2):
        delay, alternate = rule[j:j + 2]
        prior = ["apply", choices[-1], _earlier(delay)]
        if signal == "miss":
            same = ["eq", _read(delay), _read(["add", delay, prior])]
            condition = ["eq", 0, same]
        else:
            _check(signal == "slow")
            condition = ["lt", _read(delay, 5), _read(delay, prior)]
        choices.append(["if", condition, alternate, choices[-1]])
    return choices


def evolution(report, episodes, paths, previous):
    """Execute the pilot programs, the refitted parent and every successive edit."""
    series = _history(episodes, paths)
    n = len(series)
    first = n - len(report["trials"])
    pilots = report["pilots"]
    held = [{} for _ in range(4)]
    for j, pilot in enumerate(pilots):
        rule = _lineage(pilot["program"], pilot["signal"])[-1]
        for trial, i in zip(held, range(first - 4, first)):
            lag = program.evaluate(rule, i, series)
            _check(lag in paths[i])
            trial[j] = len(paths[i][lag])
        _check([trial[j] for trial in held] == pilot["costs"])
    _, selected = compare(held)
    _check(selected == report["chosen"])
    choices = _lineage(report["program"], pilots[selected]["signal"])
    for i, trial in enumerate(report["trials"], first):
        lags = [program.evaluate(choice, i, series) for choice in choices]
        _check(lags == trial["lags"] and [len(paths[i][lag]) for lag in lags] == trial["costs"])
    _check(program.evaluate(choices[-1], n, series) == report["lag"])
    _weights(report, previous, series, [_read(choices[-1])])


def utility(report, sequence, bank, previous):
    """Project prior roles through the admitted columns and run the learned polynomial."""
    rule = report["program"]
    if not rule:
        _check(report["status"] == "none" and report["weights"] == previous)
        return
    bits = []
    for probe in rule["probes"]:
        column = bank[probe["input"]]
        index = ["add", ["history", _earlier(probe["lag"])], -1]
        bits.append(["eq", ["at", ["data", column], index], column[0]])
    terms = (1, *bits, ["mul", *bits])
    score = _sum(["mul", a, x] for a, x in zip(rule["coefficients"], terms))
    question = ["if", ["lt", 0, score], rule["alternative"], report["uniform"]]
    n = len(sequence)
    for i, row in enumerate([*report["trials"], report], n - len(report["trials"])):
        _check([program.evaluate(b, i, sequence) for b in bits] == row["context"])
        _check(program.evaluate(score, i, sequence) == row["score"])
        x = program.evaluate(question, i, sequence)
        if i == n:
            _check(x == report["input"])
        else:
            saving = row["gain"] if x == rule["alternative"] else 0
            _check(row["cost"] == row["uniform"] - saving)
    _weights(report, previous, sequence, [])
