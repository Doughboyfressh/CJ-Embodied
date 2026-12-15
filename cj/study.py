"""Provisional sequence hypotheses rebuilt from a single verified journal."""

from . import engine, study_experiment
from .study_primitives import predict
from .study_search import design


def _trial(series, model, end):
    lag = max(range(1, 13), key=lambda k: sum(series[t-k] == series[t] for t in range(12, end)))
    rows = []
    for t in range(end, len(series)):
        y = predict(model["program"], model["order"], series[:t])
        rows.append(dict(input=t, predicted=y, actual=series[t],
                         copy=series[t-lag], last=series[t-1]))
    following = predict(model["program"], model["order"], series)
    status = "supported"
    for window in (rows[:6], rows[6:12]):
        if (any(r["predicted"] != r["actual"] for r in window)
                or any(all(r[k] == r["actual"] for r in window) for k in ("last", "copy"))):
            status = "rejected"
            break
    if status == "supported":
        if any(r["predicted"] != r["actual"] for r in rows[12:]):
            status = "retired"
        elif following is None:
            status = "unknown"
    return dict(status=status, copy_lag=lag, trials=rows,
                forecast=following if status == "supported" else None)


def _measure(series, models, observed):
    test = study_experiment.experiment(series, models)
    if test and test["input"] in observed:
        y = observed[test["input"]]
        test["outcome"] = dict(actual=y, **study_experiment.evaluate(test, y))
    return test


def _conflict(model, series, observed):
    """Return the first known contradiction to a model's forward rollout."""
    path = list(series)
    for x in range(len(series), len(series) + 12):
        y = predict(model["program"], model["order"], path)
        if y is None:
            break
        if x in observed and observed[x] != y:
            return dict(input=x, actual=observed[x], predicted=y)
        path.append(y)
    return None


def analyze(series, *, observed=None, use_criterion=True, use_edits=True, guard=True):
    """Separate the tested proposal from alternative hypotheses for experiments."""
    n = len(series)
    if n < 48 or n > 256:
        raise ValueError("Expected 48 through 256 consecutive inputs")
    end = 36 + 12 * ((n - 48) // 12)
    data = design(series[:end], use_criterion=use_criterion, use_edits=use_edits, guard=guard)
    models = data.pop("models")
    report = dict(length=n, end=end, model=None, status="none", forecast=None,
                  next_input=n, **data)
    if not models:
        return report
    model = models[0]
    report.update(_trial(series, model, end), model=model,
                  orders=[m["order"] for m in models])
    # The first experiment is chosen without any of the next twelve answers.
    test = _measure(series[:end], models, dict(enumerate(series)))
    # Restrict future challenges to rivals that explained every revealed case.
    # A surviving rival can never replace a rejected winner in this review.
    viable = [m for m in models if all(predict(m["program"], m["order"], series[:t]) == series[t]
                                     for t in range(end, n))]
    experiment = _measure(series, viable, observed or {})
    # Preserve the original receipt if its requested measurement arrived.
    # Otherwise discard rivals already contradicted by other sparse evidence
    # before recommending a measurement. Never fill a gap with a forecast.
    if observed and any(n <= x < n+12 for x in observed):
        if experiment and "outcome" not in experiment:
            viable = [m for m in viable if not _conflict(m, series, observed)]
            experiment = _measure(series, viable, observed)
        if report["status"] == "supported":
            conflict = _conflict(model, series, observed)
            if conflict:
                report.update(status="challenged", forecast=None, challenge=conflict)
    report.update(test=test, survivors=[m["order"] for m in viable], experiment=experiment)
    if experiment and "outcome" not in experiment and report["status"] != "challenged":
        report["next_input"] = experiment["input"]
    return report


def _verify(series, report, values, native):
    """Origin synthesizes the selected operations again from just the lag order."""
    model = report["model"]
    order = model["order"]
    n = len(series)
    future = [1 + values.get(x, -1) for x in range(n, n + 12)]
    payload = "".join(f"{v}\n" for v in (n, len(order), *series, *order, *future)).encode("ascii")
    result = engine._both(["--examine"], payload, native)
    fields = []
    for table in model["program"]:
        fields.append(len(table))
        for cell in table:
            fields.extend(cell)
    predictions = [r["predicted"] if r["predicted"] is not None else -1 for r in report["trials"]]
    expected = "|".join([",".join(map(str, fields)), str(report["copy_lag"]),
                         ",".join(map(str, predictions)), report["status"],
                         str(report["forecast"] if report["forecast"] is not None else -1),
                         str(report.get("challenge", {}).get("input", -1))])
    if result != (expected + "\n").encode("ascii"):
        raise ValueError("Study operations or independent evaluation disagree")


def review(observations, *, native=False):
    """Numeric input is sequence position. Never close gaps or vote on conflicts."""
    values = {}
    for _, x, y in observations:
        if values.setdefault(x, y) != y:
            return dict(status="conflict", input=x, forecast=None)
    series = []
    while len(series) in values:
        series.append(values[len(series)])
    if len(series) < 48:
        return dict(status="insufficient", length=len(series), next_input=len(series), forecast=None)
    report = analyze(series, observed=values)
    if report["model"]:
        _verify(series, report, values, native)
    return report


def explain(name, report):
    state = report["status"]
    if state == "conflict":
        return f'Active measurements of {name}({report["input"]}) disagree. Resolve the conflict first.'
    n = report["length"]
    request = f'Measure {name}({report["next_input"]}) next.'
    if state == "insufficient":
        return f'CJ has {n} consecutive inputs from zero and needs at least 48. {request}'
    if state == "none":
        return f'No separating representation qualified within the search limits. {request}'
    model = report["model"]
    trials = report["trials"]
    correct = sum(r["actual"] == r["predicted"] for r in trials)
    lines = []
    if state == "supported":
        lines.append(f'The provisional forecast for {name}({n}) is {report["forecast"]}.')
    else:
        lines.append("CJ withholds a forecast.")
    lines.append(f'The sequence rule uses earlier values at offsets {model["order"]}. '
                 f'It got {correct} of {len(trials)} later measurements right.')
    if report["accepted"]:
        revised = report["generations"][-1]["correct"]
        fixed = report["baseline"]["correct"]
        lines.append(f'On six earlier cases, revising the search raised correct predictions '
                     f'from {fixed} to {revised}.')
    if state == "challenged":
        c = report["challenge"]
        lines.append(f'Continuing the rule predicts {c["predicted"]} at input {c["input"]}, '
                     f'where the recorded value is {c["actual"]}.')
    if state == "retired":
        lines.append("A later observation retired the rule.")
    if state == "unknown":
        lines.append("The next step requires an operation entry that CJ has never observed.")
    if state == "rejected" and correct == len(trials):
        lines.append("The rule failed to beat both simpler predictions in each test window.")
    test = report["experiment"]
    if test and "outcome" in test:
        excluded = len(test["outcome"]["contradicted"])
        lines.append(f'The result at {name}({test["input"]}) contradicts {excluded} '
                     f'{"rule" if excluded == 1 else "rules"}.')
    elif test and state != "challenged":
        outcomes = ", ".join(f'{len(group)} for {y}' for y, group in test["groups"])
        request = f'Measure {name}({test["input"]}) next. The competing forecasts split {outcomes}.'
    lines.extend([request, "This study cannot authorize an answer, action or lesson."])
    return " ".join(lines)
