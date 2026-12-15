"""Learn shared variables in fixed-point grammars from independent subjects."""

from collections import Counter
from itertools import combinations, product

from . import rewrite


def _list(grammar):
    return [list(word) for word in grammar]


def generalize(left, right):
    """Keep constants and give identical pairs of differences the same hole.

    For unequal lengths retain the common prefix and suffix. The middle
    becomes a word variable whose length can itself be new on the target.
    Negative numbers index holes. Nonnegative numbers are local roles.
    """
    if len(left) != len(right) or left == right:
        return None
    variables, elastic, words = {}, [], []

    def hole(a, b):
        return variables.setdefault((tuple(a), tuple(b)), -len(variables) - 1)

    for a, b in zip(left, right):
        if len(a) == len(b):
            words.append([x if x == y else hole([x], [y]) for x, y in zip(a, b)])
            continue
        start, end = 0, min(len(a), len(b))
        while start < end and a[start] == b[start]:
            start += 1
        tail = 0
        while tail < end - start and a[-tail - 1] == b[-tail - 1]:
            tail += 1
        v = hole(a[start:len(a)-tail], b[start:len(b)-tail])
        if v not in elastic:
            elastic.append(v)
        words.append([*a[:start], v, *a[len(a)-tail:]])
    if len(elastic) > 2:
        return None
    return dict(words=words, elastic=elastic, examples=[[list(a), list(b)] for a, b in variables])


def instantiate(template, roles):
    """Unify the target prefix with the expansion of that very same prefix.

    A variable read a second time checks its first binding, even in another
    production. Do not guess missing bindings or use test cases to choose.
    """
    words = template["words"]
    if len(words) != len(set(roles)):
        return []
    elastic = template["elastic"]
    answers = {}
    for widths in product(range(7), repeat=len(elastic)):
        sizes = dict(zip(elastic, widths))
        rows = [[(v, j) for v in word for j in range(sizes.get(v, 1))] for word in words]
        if len(rows[0]) < 2 or any(not 1 <= len(row) <= 6 for row in rows):
            continue
        bound = {}
        slots = (slot for symbol in roles for slot in rows[symbol])
        if any((v if v >= 0 else bound.setdefault((v, j), x)) != x
               for x, (v, j) in zip(roles, slots)):
            continue
        if any((v, j) not in bound for row in rows for v, j in row if v < 0):
            # This layout is still possible. In particular an unseen
            # variable cannot be inferred to be the empty word just
            # because all positive widths would require more evidence.
            return []
        grammar = tuple(tuple(v if v >= 0 else bound[v, j] for v, j in row) for row in rows)
        bindings = [[bound[v, i] for i in range(sizes.get(v, 1))]
                    for v in range(-1, -len(template["examples"]) - 1, -1)]
        answers.setdefault(grammar, bindings)
    return list(answers.items())


def _empty(status):
    return dict(status=status, grammar=None, forecast=None, path=[])


def _check(series, grammar, end, stop, observed):
    # Neither the vocabulary nor a single rule comes from the test portion.
    n = len(series)
    labels = rewrite.canonical(series[:end])[1]
    expected = [labels[r] for r in rewrite.generate(grammar, min(268, n + 32))]
    if expected[:end] != list(series[:end]):
        raise ValueError("Grammar does not reconstruct its design prefix")
    result = dict(grammar=_list(grammar), labels=list(labels), end=end,
                  validation=[dict(input=i, predicted=expected[i], actual=series[i])
                              for i in range(end, min(stop, n))], forecast=None, path=[])
    for i in range(end, n + 12):
        actual = series[i] if i < n else observed.get(i)
        if actual is not None and expected[i] != actual:
            status = "challenged" if i >= n else "rejected" if i < stop else "retired"
            result.update(status=status, challenge=dict(input=i, predicted=expected[i], actual=actual))
            return result
    if n < stop:
        result.update(status="pending")
    else:
        result.update(status="supported", forecast=expected[n], path=expected[n:])
    return result


def discover(series, observed=None):
    """Fix the shortest fully observed explanation before 12 further tests."""
    if not 48 <= len(series) <= 256:
        raise ValueError("Expected 48 to 256 measurements")
    roles, _ = rewrite.canonical(series[:48])
    witness = rewrite.collision(series)
    candidates = rewrite.synthesize(roles)
    report = _check(series, candidates[0], 48, 60, observed or {}) if candidates else _empty("none")
    # A lexical tie is harmless when reproducing the measurements, but
    # moving a rule boundary can change what transfers to another subject.
    alternatives = []
    if report["status"] == "supported":
        size = sum(map(len, candidates[0]))
        for g in candidates[1:]:
            if sum(map(len, g)) > size:
                break
            if _check(series, g, 48, 60, observed or {})["status"] == "supported":
                alternatives.append(_list(g))
                if len(alternatives) == 16:
                    break
    if len(alternatives) >= 16:
        report.update(status="budget", forecast=None, path=[])
    elif alternatives:
        n, labels = len(series), report["labels"]
        if any(labels[rewrite.generate(g, n + 1)[-1]] != report["forecast"] for g in alternatives):
            report.update(status="ambiguous", forecast=None, path=[])
    report.update(collision=list(witness) if witness else None, candidates=len(candidates),
                  alternatives=alternatives)
    return report


def _test_links(grammar, template, bindings, roles, labels):
    """Look for a later consequence of each learned equality across slots.

    Change only the later occurrence at a single symbol. Retain the first
    resulting disagreement if the alternative passes all ten design cases.
    """
    original = rewrite.generate(grammar, 48)
    seen, probes = set(), []
    for row, word in enumerate(template["words"]):
        offset = 0
        for v in word:
            width = len(bindings[-v-1]) if v < 0 else 1
            if v < 0 and v in seen:
                for column in range(offset, offset + width):
                    for alternative in range(len(grammar)):
                        if alternative == grammar[row][column]:
                            continue
                        other = _list(grammar)
                        other[row][column] = alternative
                        path = rewrite.generate(other, 48)
                        if path[:10] != roles:
                            continue
                        i = next((i for i in range(10, 48) if path[i] != original[i]), None)
                        if i is not None:
                            probes.append(dict(variable=v, rule=row, slot=column, input=i,
                                               predicted=labels[original[i]], rival=labels[path[i]]))
                            break
            seen.add(v)
            offset += width
    return sorted(probes, key=lambda p: p["input"])


def _separate(series, labels, proposals, observed):
    """Eliminate rivals in time order. Reserve six NEW cases after the last tie."""
    n = len(series)
    paths = {g: [labels[r] for r in rewrite.generate(g, n + 12)] for g in proposals}
    for t in range(10, n):
        paths = {g: path for g, path in paths.items() if path[t] == series[t]}
        if len(paths) <= 1:
            return next(iter(paths), None), t + 1, dict(remaining=len(paths))
    # Sparse evidence can veto an experiment, never select its winner.
    live = [path for path in paths.values()
            if all(i not in observed or path[i] == observed[i] for i in range(n, n + 12))]
    best = None
    for i in range(n, n + 12):
        votes = Counter(path[i] for path in live)
        separated = (len(live) ** 2 - sum(c*c for c in votes.values())) // 2
        if separated and (best is None or separated > best["separated"]):
            best = dict(input=i, separated=separated, votes=[list(v) for v in sorted(votes.items())])
    return None, n, dict(remaining=len(paths), viable=len(live), experiment=best)


def analyze(series, sources, *, observed=None, extra=None, single=False):
    """Two independently tested sources can teach a third subject a new grammar."""
    if not 16 <= len(series) <= 256:
        raise ValueError("Expected 16 to 256 measurements")
    observed, extra = observed or {}, extra or {}
    roles, labels = rewrite.canonical(series[:10])
    local = rewrite.synthesize(roles)
    baseline = _check(series, local[0], 10, 16, observed) if local else _empty("none")
    reports = {name: discover(history, extra.get(name)) for name, history in sorted(sources.items())}
    result = dict(_empty("no_pair"), sources=reports, baseline=baseline, template=None)
    proposals = {}
    eligible = [name for name, report in reports.items() if report["status"] == "supported"]
    for a, b in combinations(eligible, 2):
        first, second = reports[a], reports[b]
        if not (first["collision"] or second["collision"]):
            continue
        left = [first["grammar"]] + ([] if single else first["alternatives"])
        right = [second["grammar"]] + ([] if single else second["alternatives"])
        for i, j in product(range(len(left)), range(len(right))):
            template = generalize(left[i], right[j])
            if template is None:
                continue
            result["status"] = "no_fit"
            for grammar, bindings in instantiate(template, roles):
                proposals.setdefault(grammar, (a, b, i, j, template, bindings))
    result.update(proposals=len(proposals))
    if not proposals:
        return result
    grammar, end = next(iter(proposals)), 10
    if len(proposals) > 1:
        result.update(status="ambiguous")
        if single:
            return result
        grammar, end, details = _separate(series, labels, proposals, observed)
        result.update(details)
        if grammar is None:
            if not details["remaining"]:
                result.update(status="rejected")
            elif not details["viable"]:
                result.update(status="challenged")
            return result
    a, b, i, j, template, bindings = proposals[grammar]
    result.update(_check(series, grammar, end, end + 6, observed), pair=[a, b],
                  versions=[i, j], template=template, bindings=bindings,
                  links=_test_links(grammar, template, bindings, roles, labels),
                  distinct=all(_list(grammar) not in [r["grammar"], *r["alternatives"]]
                               for r in reports.values()))
    if result["status"] == "supported":
        # An equality may be testable only *after* validation. Surface
        # its first observable consequence alongside the prediction.
        result["probe"] = next((p for p in result["links"]
                                if len(series) <= p["input"] < len(series) + 12
                                and p["input"] not in observed), None)
    return result


def _verify(series, observed, report, native):
    """Require independent execution on native Origin and Fabric for live rules."""
    from . import engine

    grammar = report["grammar"]
    if grammar is None:
        return
    n, k = len(series), len(grammar)
    # A new label beyond the design vocabulary refutes the proposed rule.
    # The Origin wire requires exactly k labels. Never admit a forecast
    # or allow a donor if an outside label has appeared.
    if len(set(series)) != k:
        if report["forecast"] is not None or report["status"] not in ("rejected", "retired"):
            raise ValueError("Unknown symbol in supported grammar")
        return
    rules = [v for word in grammar for v in [len(word), *word]]
    future = [1 + observed.get(i, -1) for i in range(n, n + 12)]
    payload = "".join(f"{v}\n" for v in (n, k, *series, *rules, *future)).encode("ascii")
    response = engine._both(["--rewrite"], payload, native)
    pair = rewrite.collision(series) or (-1, -1)
    mismatch = report.get("challenge", {}).get("input", -1)
    labels = report["labels"]
    word = [labels[x] for x in rewrite.generate(grammar, n + 12)]
    expected = ",".join(map(str, word)) + f"|{mismatch}|{pair[0]},{pair[1]}\n"
    if "collision" in report:
        witness = list(pair) if 0 <= pair[1] else None
        if report["collision"] != witness:
            raise ValueError("Rewrite witness disagrees with observations")
    end = report["end"]
    stop = end + (12 if "collision" in report else 6)
    validation = [dict(input=i, predicted=word[i], actual=series[i]) for i in range(end, min(stop, n))]
    if validation != report["validation"] or word[:end] != list(series[:end]):
        raise ValueError("Rewrite validation disagrees with observations")
    supported = mismatch == -1 and n >= stop
    if report["status"] in ("budget", "ambiguous"):
        supported = False
    if (response != expected.encode("ascii") or supported != (report["status"] == "supported")
            or report["forecast"] != (word[n] if supported else None)):
        raise ValueError("Rewrite and independent execution disagree")


def _series(rows):
    values = {}
    for _, x, y in rows:
        if values.setdefault(x, y) != y:
            return None, {}
    prefix = []
    while len(prefix) in values:
        prefix.append(values[len(prefix)])
    return prefix, values


def review(observations, sources, *, native=False):
    """Inspect one revision. Keep failures local to the subject that failed."""
    series, observed = _series(observations)
    result = {}
    if series is None:
        return result
    if len(series) >= 48 and rewrite.collision(series):
        local = discover(series, observed)
        _verify(series, observed, local, native)
        local.pop("path")
        result["replacement"] = local
    if sources and len(series) >= 16:
        histories, extra, conflicts = {}, {}, []
        for name, rows in sources.items():
            prefix, values = _series(rows)
            if prefix is None:
                conflicts.append(name)
            elif len(prefix) >= 60:
                histories[name], extra[name] = prefix, values
        report = analyze(series, histories, observed=observed, extra=extra)
        for name, source in report["sources"].items():
            _verify(histories[name], extra[name], source, native)
            source.pop("path")
        for name, version in zip(report.get("pair", []), report.get("versions", [])):
            if version:
                rule = report["sources"][name]["alternatives"][version - 1]
                check = _check(histories[name], rule, 48, 60, extra[name])
                check.update(collision=report["sources"][name]["collision"])
                _verify(histories[name], extra[name], check, native)
        for name in conflicts:
            report["sources"][name] = dict(status="conflict", forecast=None, grammar=None)
        for candidate in (report, report["baseline"]):
            _verify(series, observed, candidate, native)
            candidate.pop("path")
        result["transfer"] = report
        from . import relation

        aligned = relation.review(observations, sources, report, native=native)
        if aligned["status"] != "no_fit":
            result["relation"] = aligned
    return result


def explain(subject, study, original):
    """Keep disagreement visible without presenting either rival as the answer."""
    local = study.get("replacement")
    cross = study.get("transfer")
    aligned = study.get("relation")
    if not local and not aligned and (not cross or cross["status"] in ("no_fit", "no_pair")):
        if cross and study["report"]["status"] == "insufficient":
            return "No shared rewrite pattern qualified for this subject. " + original
        return original
    n = study["report"]["length"]
    lines = []
    next_input = n
    if local:
        a, b = local["collision"]
        lines.append(f"Inputs {a} and {b} had identical twelve-value histories but different outcomes. "
                     "A rule using only those twelve values must fail.")
        if local["status"] == "pending":
            lines.append("CJ needs 60 measurements to finish testing the replacement.")
        elif local["status"] == "supported":
            lines.append("A recursive rewrite rule passed twelve further measurements.")
        else:
            lines.append("CJ cannot establish a reliable replacement yet.")
    if cross and (not aligned or cross["status"] not in ("no_fit", "no_pair")):
        if cross["status"] == "supported":
            a, b = cross["pair"]
            lines.append(f"CJ learned a shared rewrite pattern from {a} and {b}, "
                         f'fitted it using {cross["end"]} measurements and predicted the next six correctly.')
            if cross.get("probe"):
                probe = cross["probe"]
                next_input = probe["input"]
                lines.append(f'The shared pattern predicts {probe["predicted"]} at input {next_input}. '
                             f'Changing just one occurrence predicts {probe["rival"]} instead.')
        elif cross["status"] == "pending":
            lines.append(f'The last competing rule failed at input {cross["end"]-1}. '
                         f'CJ needs {cross["end"] + 6 - n} more measurements to test the survivor.')
        elif cross.get("viable") == 0:
            lines.append("Later measurements contradict every surviving transfer.")
        elif cross.get("viable") == 1:
            lines.append("One rule survives the later measurements. CJ needs the missing inputs to test it.")
        elif cross["status"] == "ambiguous":
            lines.append("Several transferred rules still fit the measured sequence.")
            if cross.get("experiment"):
                next_input = cross["experiment"]["input"]
                lines.append(f"Their predictions differ at input {next_input}.")
        elif "challenge" in cross:
            lines.append(f'The transferred rule failed at input {cross["challenge"]["input"]}.')
        else:
            lines.append("No shared rewrite pattern qualified for this subject.")
    if aligned:
        from . import relation

        if (aligned["grammar"] != cross["grammar"] or aligned.get("edits")
                or aligned.get("reordered") or aligned["grammar"] is None
                or aligned["status"] != cross["status"]):
            lines.append(relation.describe(aligned))
        experiment = aligned.get("experiment") or aligned.get("probe")
        if experiment:
            next_input = experiment["input"]
    votes = {r["forecast"] for r in (study["report"], local, cross, aligned)
             if r and r["status"] == "supported"}
    if len(votes) > 1:
        lines.append("The surviving rules disagree. CJ withholds a forecast.")
    elif votes:
        lines.append(f"The provisional forecast for {subject}({n}) is {next(iter(votes))}.")
    else:
        lines.append("CJ withholds a forecast.")
    lines.append(f"Measure {subject}({next_input}) next. This study cannot authorize an answer, action or lesson.")
    return " ".join(lines)
