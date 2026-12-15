"""One search over measured values or the outcomes of earlier searches."""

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
    if name == "composition" and end == 72:
        tests = 24
    # Lag fitting starts at 12. Every later value, including the first
    # withheld one, must follow from earlier values alone.
    seed = series[:12] if name in ("report", "composition") else []
    expr = program.compile_candidate(name, candidate)
    path = seed + program.rollout(expr, seed, n + 12 - len(seed))
    if (not len(seed) <= end <= n - tests or path[:n] != series
            or len(path) <= n or (not seed and len(path) != n + 12)):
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


def _combine(data, donors):
    """Select an input expression on a design prefix and freeze its cells.

    Reuse transfers only the choice of inputs. Every output cell comes
    from the recipient. Never search the full vocabulary on a short trace.
    """
    series = data.prefix
    n = len(series)
    if n >= 96:
        end = 72
        pool = program.induce(series[:end])
    elif n >= 48:
        end = 36
        schemes = {}
        for source, donor in sorted(donors.items()):
            if "scheme" in donor:
                key = tuple(map(tuple, donor["scheme"]["inputs"]))
                schemes.setdefault(key, source)
        pool = []
        for inputs, source in schemes.items():
            cells = program.fit_inputs(series[:end], [program.feature(key) for key in inputs])
            if cells:
                pool.append(dict(inputs=list(map(list, inputs)), cells=cells,
                                 source=source, cost=len(inputs) + len(cells)))
    else:
        return None

    # Charge each distinct cell and operand once. A tie is never settled
    # by a good validation result or by the order of enumeration.
    leaders = evaluation.select(pool, lambda item: item["cost"])
    if not leaders:
        return None
    if len(leaders) > 1:
        return dict(status="ambiguous", end=end, forecast=None, validation=[],
                    remaining=len(leaders), cost=leaders[0]["cost"])
    candidate, = leaders
    expr = program.compile_candidate("composition", candidate)
    path = series[:end] + program.rollout(expr, series[:end], n + 12 - end)
    if len(path) <= n:
        # Until a missing cell is measured there is no continuation.
        path.extend([None] * (n + 1 - len(path)))
    check = evaluation.judge(series, path, end, 96 if end == 72 else 48, data.values)
    return dict(candidate, end=end, **check)


def _confirm(series, candidate, native):
    """Independent Origin reconstruction receives no fitted cells or claims."""
    from . import engine

    inputs = candidate["inputs"]
    fields = [len(series), candidate["end"], len(inputs),
              *(v for pair in inputs for v in pair), *series]
    wire = "".join(f"{v}\n" for v in fields).encode("ascii")
    answer = engine._both(["--combine"], wire, native)
    if answer != f'{candidate["forecast"]}\n'.encode("ascii"):
        raise ValueError("Combined program and Origin disagree")


def checked_source(history, *, native=False, legacy=False):
    """Only a witnessed recurrence or a frozen input expression can transfer."""
    if history.conflict is not None or len(history.prefix) < 60:
        return None
    if not legacy and len(history.prefix) >= 96:
        record = discover(history, donors={}, native=native)
        if record["decision"]["status"] != "supported":
            return None
        source = record["framework"] if "framework" in record["programs"] else None
        if "composition" in record["programs"]:
            return dict(source or {}, scheme=record["composition"])
        return source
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


def discover(data, *, donors, histories=None, native=False, legacy=False):
    """A lesson role and a measured symbol use exactly the same search.

    Generators supply constrained hypotheses. The shared execution,
    validation and disagreement rules alone can admit their programs.
    """
    data = evaluation.read(data)
    histories = histories or {}
    record = dict(report=study.review(data, native=native))
    n = len(data.prefix)
    if data.conflict is None:
        record.update(transfer.review(data, histories if len(histories) >= 2 else {}, native=native))
        _check_donors(record, histories)
        if n >= 48:
            local = inquiry.analyze(data.prefix, sparse=data.values, native=native)
            if local["status"] != "none":
                record["framework"] = local
        if donors and n >= 16:
            cross = analogy.analyze(data.prefix, donors, sparse=data.values, native=native)
            if cross["status"] != "no_fit":
                record.update(analogy=cross, donors=donors)
        if not legacy:
            candidate = _combine(data, donors)
            if candidate is not None:
                record["composition"] = candidate
                if "source" in candidate:
                    record["donors"] = donors
    record["programs"], paths = {}, {}
    for name in evaluation.FAMILIES:
        if name in record and record[name]["status"] == "supported":
            record["programs"][name], paths[name] = _checked(name, record[name], data)
            if name == "composition":
                _confirm(data.prefix, record[name], native)
    record["decision"] = evaluation.decide(record)
    test = _disagreement(paths, data)
    if test:
        record["experiment"] = test
    return record


def review(evidence, events, *, native=False, legacy=False):
    """Project a verified journal into the same evidence used by search."""
    def references(rows):
        return [[events[i - 1]["id"], x, y] for i, x, y in rows]

    rows = evidence["observations"]
    data = evaluation.read(rows)
    sources = evidence.get("sources", {}) if data.conflict is None else {}
    histories = {name: evaluation.read(items) for name, items in sources.items()}
    donors = {name: source for name, history in histories.items()
              if (source := checked_source(history, native=native, legacy=legacy))}
    record = discover(data, donors=donors, histories=histories, native=native, legacy=legacy)
    record.update(subject=evidence["subject"], observations=references(rows))
    if "transfer" in record or "donors" in record:
        record["sources"] = {name: references(items) for name, items in sources.items()}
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
    item = record.get("composition", {})
    if item.get("status") == "supported":
        features = [("the value {0} steps back", "the value at the index divided by {0} and rounded down",
                     "the index modulo {0}", "the second base-{0} digit from the right")[op].format(k)
                    for op, k in item["inputs"]]
        if "source" in item:
            lines.append(f'CJ reused the inputs from {item["source"]} and learned new outputs here.')
        lines.append(f'CJ used {", ".join(features)}. The rule passed '
                     f'{len(item["validation"])} fresh checks.')
    elif item.get("challenge"):
        lines.append(f'The combined rule failed at input {item["challenge"]["input"]}.')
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
