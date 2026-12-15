"""One journal revision, one study, one provisional decision."""

from . import analogy, evaluation, inquiry, program, study, transfer


def rollout(name, candidate, series, horizon=12):
    """Compare consequences, even if the two proposals have different languages."""
    n = len(series)
    if not 1 <= horizon <= 268 - n or candidate["status"] != "supported":
        raise ValueError("Expected a supported rule and bounded horizon")
    return program.rollout(program.compile_candidate(name, candidate), series, horizon)


def _checked(name, candidate, data):
    """Reconstruct the design, every test, the monitored tail and the sparse horizon."""
    series = data.prefix
    n, end = len(series), candidate["end"]
    tests = 6 if name in ("transfer", "relation") else 12
    # Lag fitting starts at 12. Every later value, including the first
    # withheld one, must follow from earlier values alone.
    seed = series[:12] if name == "report" else []
    expr = program.compile_candidate(name, candidate)
    path = seed + program.rollout(expr, seed, n + 12 - len(seed))
    if (not len(seed) <= end <= n - tests or path[:n] != series
            or len(path) <= n or (name != "report" and len(path) != n + 12)):
        raise ValueError("Executable proposal disagrees with its measured history")
    if "law" in candidate:
        graph = program.compile_candidate(name, dict(model=candidate["model"]))
        if program.rollout(graph, [], n + 12) != path:
            raise ValueError("Visible law and graph disagree")
    check = evaluation.judge(series, path, end, end + tests, data.values)
    if name == "report":
        rows = candidate["trials"]
        checks = [(r["input"], r["predicted"], r["actual"]) for r in rows]
        valid = checks == [(i, path[i], series[i]) for i in range(end, n)]
    else:
        valid = candidate["validation"] == check["validation"]
    if not valid or check["status"] != "supported" or candidate["forecast"] != check["forecast"]:
        raise ValueError("Executable proposal disagrees with its validation or forecast")
    return expr, path[n:]


def checked_source(history, *, native=False):
    """Lend only an independently replayed recurrence from the current evidence."""
    if history.conflict is None and len(history.prefix) >= 60:
        source = inquiry.analyze(history.prefix, sparse=history.values, native=native)
        if source["status"] == "supported":
            _checked("framework", source, history)
            return source
    return None


def _check_donors(record, histories):
    """Check the exact grammar versions that contributed to a transfer."""
    used = set()
    for key in ("transfer", "relation"):
        cross = record.get(key)
        if cross and cross["status"] == "supported":
            used.update(zip(cross["pair"], cross["versions"]))
    for name, version in sorted(used):
        source = record["transfer"]["sources"][name]
        if source["status"] != "supported":
            raise ValueError("Unsupported rewrite donor")
        if version:
            source = dict(source, grammar=source["alternatives"][version - 1])
        _checked("replacement", source, histories[name])


def _disagreement(paths, data):
    """Ask for the first missing measurement on which supported families disagree."""
    if len(paths) < 2:
        return None
    for j in range(12):
        x = len(data.prefix) + j
        predictions = {key: path[j] for key, path in paths.items() if j < len(path)}
        if x not in data.values and len(set(predictions.values())) > 1:
            return dict(input=x, forecasts=predictions)
    return None


def review(evidence, events, *, native=False):
    """Build every proposal from the same current observations, never from advice."""
    def references(rows):
        return [[events[i - 1]["id"], x, y] for i, x, y in rows]

    rows = evidence["observations"]
    data = evaluation.read(rows)
    record = dict(subject=evidence["subject"], observations=references(rows),
                  report=study.review(data, native=native))
    if data.conflict is None:
        sources = evidence.get("sources", {})
        histories = {name: evaluation.read(rows) for name, rows in sources.items()}
        # Matching variable-length rewrite rules requires a pair. A validated
        # recurrence can instead contribute a single reachable subsystem.
        record.update(transfer.review(data, histories if len(histories) >= 2 else {}, native=native))
        _check_donors(record, histories)
        if len(data.prefix) >= 48:
            local = inquiry.analyze(data.prefix, sparse=data.values, native=native)
            if local["status"] != "none":
                record["framework"] = local
        donors = {name: source for name, history in histories.items()
                  if (source := checked_source(history, native=native))}
        if donors:
            cross = analogy.analyze(data.prefix, donors, sparse=data.values, native=native)
            if cross["status"] != "no_fit":
                record.update(analogy=cross, donors=donors)
        if "transfer" in record or "analogy" in record:
            record["sources"] = {name: references(items) for name, items in sources.items()}
    record["programs"], paths = {}, {}
    for name in evaluation.FAMILIES:
        if name in record and record[name]["status"] == "supported":
            record["programs"][name], paths[name] = _checked(name, record[name], data)
    record["decision"] = evaluation.decide(record)
    test = _disagreement(paths, data)
    if test:
        record["experiment"] = test
    return record


def _describe(item):
    status = item["status"]
    if status == "budget":
        return "CJ reached the search limit before comparing every candidate."
    if status == "ambiguous":
        return "Several systems of equations still fit the measurements."
    if "challenge" in item:
        c = item["challenge"]
        return (f'The recurrence predicted {c["predicted"]} at input {c["input"]}. '
                f'The measured value was {c["actual"]}.')
    if not item.get("model"):
        return "No proposed system of equations survived the measurements."
    if "source" in item:
        donor = item["source"]
        if "axis" in item:
            donor = f'coordinate {item["axis"]} of {donor}'
        detail = (f'CJ reused the part of {donor} reachable from state {item["root"]} '
                  'and learned which values the states produce here.')
    else:
        model = item["model"]
        if "factors" in model:
            grid = model["grid"]
            detail = (f'CJ separated {len(grid) * len(grid[0])} readings into two coordinates '
                      f'with {len(grid)} and {len(grid[0])} possible values. '
                      'Each coordinate follows its own equations.')
        else:
            widths = sorted(set(map(len, model["rows"])))
            scales = f'a divisor of {widths[0]}' if len(widths) == 1 else f'divisors {widths}'
            detail = f'CJ found {len(model["rows"])} hidden states using {scales}.'
            if item["distinctions"]:
                witness = item["distinctions"][0]
                a, b = witness["states"]
                x, y = witness["inputs"]
                detail += (f' States {a} and {b} both start at {witness["label"]}. '
                           f'Inputs {x} and {y} show why they behave differently.')
        if item["failures"]:
            i = item["failures"][-1]["challenge"]["input"]
            detail += f' CJ revised the equations after an error at input {i}.'
    if status == "supported":
        law = item.get("law", {})
        if "cycle" in law:
            detail += (f' CJ found a cycle of {len(law["cycle"])} values. '
                       f'Dividing the input by {law["stride"]} gives a remainder '
                       f'that selects a step from {law["steps"]}.')
        return detail + " The equations passed twelve fresh checks."
    if status == "untested":
        return detail + " A competing explanation still needs a distinguishing test."
    return detail + f' CJ needs {12 - len(item["validation"])} more measurements to finish this test.'


def explain(subject, record, original):
    """Combine the different explanations without allowing one to override another."""
    lines, next_input = transfer.describe(record)
    for name in ("framework", "analogy"):
        if name in record:
            candidate = record[name]
            lines.append(_describe(candidate))
            if candidate.get("experiment"):
                next_input = candidate["experiment"]["input"]
    if not lines:
        if "transfer" in record and record["report"]["status"] == "insufficient":
            return "No shared rewrite pattern qualified for this subject. " + original
        return original
    n = record["report"]["length"]
    decision = record.get("decision") or evaluation.decide(record)
    if decision["status"] == "conflict":
        lines.append("The surviving rules disagree. CJ withholds a forecast.")
    elif decision["status"] == "supported":
        lines.append(f'The provisional forecast for {subject}({n}) is {decision["value"]}.')
    else:
        lines.append("CJ withholds a forecast.")
    if "experiment" in record:
        next_input = record["experiment"]["input"]
        if next_input != n:
            lines.append(f"The surviving rules disagree at input {next_input}.")
    lines.append(f"Measure {subject}({next_input}) next. This study cannot authorize an answer, action or lesson.")
    return " ".join(lines)
