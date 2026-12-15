"""When a measured value hides two mathematical roles, learn how to separate them."""

from itertools import combinations

from . import engine, equations, evaluation, framework


def _states(graph):
    return [v for y, row in zip(graph["outputs"], graph["rows"]) for v in (y, len(row), *row)]


def _wire(series, model, future):
    if "factors" not in model:
        return "--framework", (len(series), len(model["rows"]), *series, *_states(model), *future)
    a, b = model["factors"]
    grid = model["grid"]
    cells = [x for row in grid for x in row]
    return "--product", (len(series), *series, len(grid), len(grid[0]), *cells,
                        len(a["rows"]), *_states(a), len(b["rows"]), *_states(b), *future)


def assess(series, model, end, sparse, *, native=False, verify=True):
    """Test a fixed graph. Live studies always check the independent Origin execution."""
    n = len(series)
    word = [framework.predict(model, i) for i in range(n + 12)]
    if word[:end] != list(series[:end]):
        raise ValueError("Framework does not reconstruct its design prefix")
    outcome = evaluation.judge(series, word, end, end + 12, sparse)
    if verify:
        future = [1 + sparse.get(i, -1) for i in range(n, n + 12)]
        mode, fields = _wire(series, model, future)
        payload = "".join(f"{v}\n" for v in fields).encode("ascii")
        mismatch = outcome.get("challenge", {}).get("input", -1)
        expected = ",".join(map(str, word)) + f"|{mismatch}\n"
        if engine._both([mode], payload, native) != expected.encode("ascii"):
            raise ValueError("Framework and independent execution disagree")
    if outcome["status"] == "supported":
        law = equations.derive(model)
        if law:
            if any(equations.predict(law, i) != y for i, y in enumerate(word)):
                raise ValueError("Derived equations and framework disagree")
            outcome["law"] = law
    return outcome


def _search(prefix, uniform, visible, factored, attempts):
    """Relax just one assumption at a time. Never use later scores to choose a branch."""
    for cost in (0, 1, 2):
        candidates = []
        for same_width, same_label in ((True, True), (True, False), (False, True), (False, False)):
            if (uniform and not same_width) or (visible and not same_label):
                continue
            if 2 - same_width - same_label != cost:
                continue
            result = framework.synthesize(prefix, uniform=same_width, visible=same_label)
            attempts.append(dict(design=len(prefix), uniform=same_width, visible=same_label,
                                 status=result["status"], work=result["work"], fits=len(result["models"])))
            if result["status"] == "budget":
                return None
            candidates.extend(result["models"])
        if candidates:
            def size(m):
                return len(m["rows"]), sum(map(len, m["rows"]))

            minimum = min(map(size, candidates))
            return [m for m in candidates if size(m) == minimum]
    if factored and len(set(prefix)) in (4, 6, 9):
        from . import factor

        result = factor.synthesize(prefix, uniform=uniform, visible=visible)
        attempts.append(dict(design=len(prefix), product=True, uniform=uniform, visible=visible,
                             status=result["status"], work=result["work"], fits=len(result["models"])))
        return None if result["status"] == "budget" else result["models"]
    return []


def distinctions(prefix, model):
    """Give actual input pairs proving why states with a common label were split.

    Follow every observation through the proposed equations. Each visited
    (state, quotient) now has a witness in the original journal, even when
    several paths reach that state at different scales.
    """
    if "factors" in model:
        inverse = {label: (i, j) for i, row in enumerate(model["grid"]) for j, label in enumerate(row)}
        return [dict(axis=k, **witness) for k, graph in enumerate(model["factors"])
                for witness in distinctions([inverse[x][k] for x in prefix], graph)]
    rows, outputs = model["rows"], model["outputs"]
    evidence = [{} for _ in rows]
    for x in range(len(prefix)):
        state, n = 0, x
        while True:
            evidence[state].setdefault(n, x)
            if not n:
                break
            row = rows[state]
            n, r = divmod(n, len(row))
            state = row[r]
    pairs = []
    for a, b in combinations(range(len(rows)), 2):
        if outputs[a] != outputs[b]:
            continue
        for i in sorted(evidence[a].keys() & evidence[b].keys()):
            x, y = evidence[a][i], evidence[b][i]
            if prefix[x] != prefix[y]:
                pairs.append(dict(states=[a, b], label=outputs[a], quotient=i,
                                  inputs=[x, y], values=[prefix[x], prefix[y]]))
                break
        else:
            raise ValueError("State split lacks a distinguishing observation")
    return pairs


def _contrast(report, series, rivals, sparse):
    """A correction needs a new success against each previously failed proposal."""
    model, end, n = report["model"], report["end"], len(series)
    lag = max(range(1, 13), key=lambda k: sum(series[t-k] == series[t] for t in range(12, end)))
    report.update(copy_lag=lag, contrasts=[], unresolved=[])
    # A periodic copy baseline is fixed using only design measurements.
    def copy(i):
        return series[i - lag] if i < n else series[n - lag + (i - n) % lag]

    alternatives = [("copy", copy)]
    for rival in rivals:
        alternatives.append((rival["end"], lambda i, m=rival["model"]: framework.predict(m, i)))
    for version, predict in alternatives:
        win = next((i for i in range(end, n) if predict(i) != series[i]), None)
        if win is not None:
            report["contrasts"].append(dict(against=version, input=win, rival=predict(win), actual=series[win]))
            continue
        report["unresolved"].append(version)
        for i in range(n, n + 12):
            y = framework.predict(model, i)
            if i not in sparse and y != predict(i):
                if "experiment" not in report or i < report["experiment"]["input"]:
                    report["experiment"] = dict(against=version, input=i, predicted=y, rival=predict(i))
                break
    if report["unresolved"] and report["status"] == "supported":
        report.update(status="untested", forecast=None)


def analyze(series, *, uniform=False, visible=False, factored=True, native=False, verify=True, sparse=None):
    """Replay discovery in chronological order, without persisting any derived state.

    A failed design can be replaced at the next multiple of twelve. A
    survivor never sees any test case during design. If a tie is resolved
    by a later measurement, the test clock starts *after* that measurement.
    """
    series, sparse = list(series), sparse or {}
    n = len(series)
    if not 48 <= n <= 256 or any(type(x) is not int or not 0 <= x <= 9999 for x in series):
        raise ValueError("Expected 48 to 256 integer measurements")
    attempts, failures = [], []
    design = 48
    report = dict(status="none", forecast=None, model=None)
    while design <= n:
        prefix = series[:design]
        if len(set(prefix)) == 1:
            design += 12
            continue
        choices = _search(prefix, uniform, visible, factored, attempts)
        if choices is None:
            report = dict(status="budget", forecast=None, model=None)
            break
        if not choices:
            design += 12
            continue
        model, end, details = evaluation.separate(series, choices, design, sparse, framework.predict)
        report = dict(design=design, end=end, candidates=len(choices), **details,
                      model=None, forecast=None, validation=[])
        if not report["remaining"]:
            report.update(status="rejected")
            design = ((end + 11) // 12) * 12
            continue
        if model is None:
            report.update(status="ambiguous" if report["viable"] else "challenged")
            break
        report.update(model=model, distinctions=distinctions(prefix, model),
                      **assess(series, model, end, sparse, native=native, verify=verify))
        if report["status"] not in ("rejected", "retired"):
            if report["status"] != "challenged":
                _contrast(report, series, failures, sparse)
            break
        # No design can use a sparse veto. Only a consecutive observation
        # can reopen the search, and only after it has actually arrived.
        miss = report["challenge"]
        failures.append(dict(design=design, end=end, model=model, challenge=miss))
        design = (miss["input"] // 12 + 1) * 12
    report.update(attempts=attempts, failures=failures)
    return report
