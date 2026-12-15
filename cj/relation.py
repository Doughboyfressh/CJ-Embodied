"""Discover and revise correspondences between independently learned grammars."""

from itertools import combinations, islice

from . import correspondence, evaluation, rewrite, transfer
from .relation_repair import repairs


# No answer from an incomplete enumeration. Search costs are per study.
COMPARISONS = 16384
DERIVATIONS = 1024
COMPARATORS = 16


def _images(source, size):
    """Index the possible views of one source by the lengths of its words."""
    groups = {}
    for version, rules in enumerate([source["grammar"], *source["alternatives"]]):
        for mapping, image in correspondence.projections(rules, size):
            groups.setdefault(tuple(map(len, image)), []).append((version, mapping, image))
    return groups


def _forms(left, right, roles):
    # A difference appearing once could be an arbitrary new constant.
    # Require at least one pair of changing roles shared across positions.
    if left == right:
        return
    differences = [(a, b) for x, y in zip(left, right) for a, b in zip(x, y) if a != b]
    count = len(set(differences))
    if count == len(differences):
        return
    template = transfer.generalize(left, right)
    for grammar, bindings in transfer.instantiate(template, roles):
        # Prefer more shared cells and then fewer independent bindings.
        yield grammar, dict(template=template, bindings=bindings, edits=[],
                            cost=[len(differences), count])


def _design(prior, roles, stats):
    size = len(set(roles))
    sources = prior["sources"]
    images = {name: _images(r, size) for name, r in sorted(sources.items())
              if r["status"] == "supported"}
    forms = {}
    for a, b in combinations(images, 2):
        if not (sources[a]["collision"] or sources[b]["collision"]):
            continue
        for shape, first in images[a].items():
            second = images[b].get(shape, ())
            stats["comparisons"] += len(first) * len(second)
            if stats["comparisons"] > COMPARISONS:
                return None
            for i, p, left in first:
                for j, q, right in second:
                    for grammar, form in _forms(left, right, roles):
                        form.update(pair=[a, b], versions=[i, j], maps=[list(p), list(q)])
                        forms.setdefault(grammar, []).append(form)
                        stats["derivations"] += 1
                        if stats["derivations"] > DERIVATIONS:
                            return None
    return forms


def _leaders(pool):
    derivations = ((g, f) for g, forms in pool.items() for f in forms)
    leaders = {}
    for grammar, form in evaluation.select(derivations, lambda pair: pair[1]["cost"]):
        leaders.setdefault(grammar, []).append(form)
    return leaders


def _revise(form, edit):
    """Give the separated occurrences a new variable so another split can follow."""
    template = form["template"]
    words = [row[:] for row in template["words"]]
    bindings = form["bindings"] + [[edit["replacement"]]]
    for row, column in edit["locations"]:
        words[row][column] = -len(bindings)
    return dict(form, template=dict(template, words=words), bindings=bindings,
                cost=[form["cost"][0], len(bindings)], edits=[*form["edits"], edit])


def analyze(series, sources, *, prior=None, observed=None, extra=None, repair=True,
            require_contrast=True):
    """Compare frozen maps in chronological order. Selection never counts as testing."""
    if not 16 <= len(series) <= 256:
        raise ValueError("Expected 16 to 256 measurements")
    observed = observed or {}
    if prior is None:
        prior = transfer.analyze(series, sources, observed=observed, extra=extra)
    roles, labels = rewrite.canonical(series[:10])
    stats = dict(comparisons=0, derivations=0)
    result = dict(transfer._empty("no_fit"), search=stats, revisions=[])
    pool = _design(prior, roles, stats)
    if pool is None:
        return dict(result, status="budget")
    if not pool:
        return result
    stats["grammars"] = len(pool)
    n = len(series)
    paths = {}

    def predict(g, i):
        if g not in paths:
            paths[g] = rewrite.generate(g, n)
        return labels[paths[g][i]]

    best = _leaders(pool)
    end = 10
    for t in range(10, n):
        missed = [g for g in pool if predict(g, t) != series[t]]
        if not missed:
            continue
        for g in missed:
            del pool[g]
        survivors = {g: forms for g, forms in best.items() if g in pool}
        if survivors:
            if len(survivors) < len(best):
                end = t + 1
            best = survivors
            continue

        # Every leading explanation failed. Test another alignment, or
        # create a new relation by separating a disproved equality.
        if len(best) + sum(e["failed"] for e in result["revisions"]) > COMPARATORS:
            return dict(result, status="budget")
        event = dict(input=t, actual=series[t], predictions=sorted({predict(g, t) for g in best}),
                     failed=len(best), alternatives=len(pool), splits=0,
                     previous=[dict(grammar=transfer._list(g), maps=f[0]["maps"], pair=f[0]["pair"])
                               for g, f in best.items()])
        result["revisions"].append(event)
        if repair:
            for g, forms in best.items():
                for form in forms:
                    if len(form["edits"]) >= 2:
                        continue
                    for candidate, edit in repairs(g, form["template"], form["bindings"], series[:t+1]):
                        if edit["limited"]:
                            return dict(result, status="budget")
                        pool.setdefault(candidate, []).append(_revise(form, edit))
                        event["splits"] += 1
                        stats["derivations"] += 1
                        if stats["derivations"] > DERIVATIONS:
                            return dict(result, status="budget")
        if not pool:
            offered = len(best) == 1 and t >= end + 6
            if offered and require_contrast and len(result["revisions"]) > 1:
                before = dict(grammar=next(iter(best)), revisions=result["revisions"][:-1],
                              status="supported", labels=labels, end=end,
                              interventions=_interventions(next(iter(best.values()))))
                offered = not _contrast(series[:t], {}, before)["unresolved"]
            return dict(result, status="retired" if offered else "rejected")
        best = _leaders(pool)
        end = t + 1

    result.update(remaining=len(best))
    if len(best) > 1:
        _, _, details = transfer._separate(series, labels, best, observed)
        result.update(details)
        return dict(result, status="ambiguous" if details["viable"] else "challenged")
    grammar, forms = next(iter(best.items()))
    # One forecast can have several explanations. Report a representative
    # together with their count, never count identical forecasts as votes.
    selected = forms[0]
    result.update(_report(series, grammar, selected, end, observed), interpretations=len(forms))
    result["merges"] = _merges(prior, result)
    result["interventions"] = _interventions(forms)
    if len(result["interventions"]) > COMPARATORS:
        return dict(transfer._empty("budget"), search=stats, revisions=result["revisions"])
    if require_contrast:
        result.update(_contrast(series, observed, result))
    if result["status"] == "supported":
        rival = _rival(series, observed, grammar, pool, labels)
        if rival:
            result["experiment"] = rival
    return result


def _merges(prior, report):
    """Return a witness for each group of interchangeable source roles."""
    merges = []
    for name, version, mapping in zip(report["pair"], report["versions"], report["maps"]):
        donor = prior["sources"][name]
        grammar = [donor["grammar"], *donor["alternatives"]][version]
        for role in range(len(report["grammar"])):
            group = [i for i, v in enumerate(mapping) if v == role]
            if len(group) > 1:
                merges.append(dict(subject=name, roles=group, target=role,
                                   expansion=[mapping[i] for i in grammar[group[0]]]))
    return merges


def _rival(series, observed, grammar, pool, labels):
    """A less economical correspondence can still be right. Try to refute the leader."""
    n = len(series)
    path = rewrite.generate(grammar, n + 12)
    test = None
    for g, forms in pool.items():
        if g == grammar:
            continue
        other = rewrite.generate(g, n + 12)
        if any(i in observed and observed[i] != labels[other[i]] for i in range(n, n + 12)):
            continue
        i = next((i for i in range(n, n + 12) if other[i] != path[i]), None)
        if i is not None and (not test or i < test["input"]):
            test = dict(input=i, predicted=labels[path[i]], rival=labels[other[i]],
                        maps=forms[0]["maps"], pair=forms[0]["pair"], grammar=transfer._list(g))
    return test


def _interventions(forms):
    """Undo one split at a time, across all equally ranked derivations.

    Later splits can move an occurrence again. Leave those later edits
    intact when undoing the earlier assignment.
    """
    tests = {}
    for form in forms:
        later = set()
        for edit in reversed(form["edits"]):
            positions = set(map(tuple, edit["locations"]))
            active = tuple(sorted(positions - later))
            key = edit["input"], edit["original"], active
            tests[key] = dict(failure=edit["input"], restore=edit["original"],
                              locations=list(map(list, active)))
            later.update(positions)
    return [tests[k] for k in sorted(tests)]


def _contrast(series, observed, report, verify=None):
    """Check the competing rules on identical inputs after the last selection.

    A failed prediction can change later inputs. Feeding the old rule its
    own errors would make a single mistake count as many independent wins.
    Each symbol is expanded to at least one, and the seed to at least two,
    so the parent of each output after zero lies strictly in its past.
    """
    if not report["revisions"] or report["status"] == "challenged":
        return {}
    n = len(series)
    roles = rewrite.generate(report["grammar"], n + 12)
    labels, end = report["labels"], report["end"]
    wins, split_checks, missing, test = [], [], 0, None
    comparisons = {}

    def compare(rule, failure, version, records):
        nonlocal missing, test
        key = tuple(map(tuple, rule))
        if key not in comparisons:
            old = tuple(islice((v for r in roles for v in rule[r]), len(roles)))
            if verify:
                verify(rule, roles, old)
            comparisons[key] = old
        old = comparisons[key]
        if old[:failure] != roles[:failure] or old[failure] == roles[failure]:
            raise ValueError("Earlier correspondence does not explain its recorded failure")
        i = next((i for i in range(end, n) if old[i] != roles[i]), None)
        if i is not None:
            records.append(dict(failure=failure, version=version, input=i, old=labels[old[i]],
                                predicted=labels[roles[i]], actual=series[i]))
            return
        missing += 1
        j = next((i for i in range(n, n + 12) if old[i] != roles[i] and i not in observed), None)
        if j is not None and (test is None or j < test["input"]):
            test = dict(failure=failure, version=version, input=j, rival=labels[old[j]],
                        predicted=labels[roles[j]])

    for event in report["revisions"]:
        for index, previous in enumerate(event["previous"]):
            compare(previous["grammar"], event["input"], index, wins)
    for index, change in enumerate(report["interventions"]):
        rule = transfer._list(report["grammar"])
        for row, column in change["locations"]:
            rule[row][column] = change["restore"]
        compare(rule, change["failure"], index, split_checks)
    result = dict(contrasts=wins, split_checks=split_checks, unresolved=missing)
    if missing and report["status"] == "supported":
        result.update(status="untested", forecast=None, path=[])
    if test:
        result["experiment"] = test
    return result


def _report(series, grammar, form, end, observed):
    report = transfer._check(series, grammar, end, end + 6, observed)
    report.update(form)
    if form["edits"]:
        report["edit"] = form["edits"][-1]
    report["merged"] = any(len(p) > len(grammar) for p in form["maps"])
    report["reordered"] = any(p != list(range(len(p))) for p in form["maps"])
    roles, labels = rewrite.canonical(series[:10])
    links = transfer._test_links(grammar, form["template"], form["bindings"], roles, labels)
    report["probe"] = next((p for p in links if len(series) <= p["input"] < len(series)+12
                            and p["input"] not in observed), None)
    return report


def _project(source, mapping, m, native):
    """Check every expansion in both Origin targets, including non-seed rules."""
    from . import engine

    projected = correspondence.project(source, mapping)
    if projected is None or len(projected) != m:
        raise ValueError("Inconsistent role correspondence")
    cells = [x for word in source for x in (len(word), *word)]
    data = "".join(f"{x}\n" for x in (len(source), m, *mapping, *cells))
    result = engine._both(["--align"], data.encode("ascii"), native)
    expected = ",".join(str(x) for word in projected for x in (len(word), *word))
    if result != (expected + "\n").encode("ascii"):
        raise ValueError("Independent role projection disagrees")
    return projected


def _verify_contrast(rule, roles, old, native):
    from . import engine

    cells = [x for word in rule for x in (len(word), *word)]
    data = "".join(f"{x}\n" for x in (len(roles), len(rule), *roles, *cells))
    result = engine._both(["--contrast"], data.encode("ascii"), native)
    if result != (",".join(map(str, old)) + "\n").encode("ascii"):
        raise ValueError("Independent comparison of the earlier rule disagrees")


def _verify(report, series, observed, sources, prior, native):
    """Verify the two source images, the derivation and the target independently."""
    # Reconstruct the search with the live gates. In particular, neither
    # a benchmark ablation nor a truncated failure history can be accepted
    # as a checked decision, even when the new rule fits every observation.
    expected = analyze(series, {}, prior=prior, observed=observed)
    if report != expected:
        raise ValueError("Relation history disagrees with the journal replay")
    if report["grammar"] is None:
        return
    rows = prior["sources"]
    images = []
    for name, version, mapping in zip(report["pair"], report["versions"], report["maps"]):
        donor = rows[name]
        if donor["status"] != "supported":
            raise ValueError("Unsupported source for relation")
        source = [donor["grammar"], *donor["alternatives"]][version]
        if version:
            prefix, values = transfer._series(sources[name])
            check = transfer._check(prefix, source, 48, 60, values)
            check.update(collision=donor["collision"])
            if check["status"] != "supported":
                raise ValueError("Unverified alternative source")
            transfer._verify(prefix, values, check, native)
        images.append(_project(source, mapping, len(report["grammar"]), native))
    if report["merges"] != _merges(prior, report):
        raise ValueError("Inconsistent role merge witness")
    roles = rewrite.canonical(series[:10])[0]
    # Start again from the projected source rules. A successful forecast
    # is insufficient if a reported edit cannot be traced to its evidence.
    candidates = list(_forms(*images, roles))
    for edit in report["edits"]:
        following = []
        for g, form in candidates:
            for changed, change in repairs(g, form["template"], form["bindings"], series[:edit["input"]+1]):
                if edit == change and edit["input"] < report["end"]:
                    following.append((changed, _revise(form, change)))
        candidates = following
    if not any(transfer._list(g) == report["grammar"] and all(report[k] == v for k, v in form.items())
               for g, form in candidates):
        raise ValueError("Selected grammar does not follow from the role maps")
    checked = transfer._check(series, report["grammar"], report["end"], report["end"] + 6, observed)
    transfer._verify(series, observed, checked, native)
    checked.update(revisions=report["revisions"], interventions=report["interventions"])
    checked.update(_contrast(series, observed, checked,
                             lambda g, roles, old: _verify_contrast(g, roles, old, native)))
    if any(checked.get(key) != report.get(key) for key in
           ("status", "forecast", "validation", "labels", "contrasts", "split_checks", "unresolved", "challenge")):
        raise ValueError("Correspondence evaluation disagrees with measured evidence")


def review(observations, sources, prior, *, native=False):
    """Reconstruct from the very same journal revision used for ordinary transfer."""
    series, observed = transfer._series(observations)
    report = analyze(series, {}, prior=prior, observed=observed)
    _verify(report, series, observed, sources, prior, native)
    report.pop("path")
    return report


def describe(report):
    """Explain the proposed correspondence without changing question authority."""
    status = report["status"]
    if status == "ambiguous":
        if report.get("viable") == 1:
            return "One mapping survives the later measurements. CJ still needs the missing inputs."
        return "Several ways of matching the roles still fit. CJ needs another measurement."
    if status == "budget":
        return "The role search exceeded its limit. No mapping was selected."
    if not report["grammar"]:
        if report["status"] == "challenged":
            return "Later measurements contradict every proposed mapping."
        return "The measured values rule out the proposed correspondences."
    a, b = report["pair"]
    lines = [f"CJ matched the roles in {a} and {b} by comparing how each rule expands."]
    if report["merged"]:
        witness = report["merges"][0]
        lines.append(f'For {witness["subject"]}, roles {witness["roles"]} all expand to '
                     f'{witness["expansion"]} after translation, so they share target role {witness["target"]}.')
    elif report["reordered"]:
        lines.append("The roles correspond in a different order than their first appearances.")
    if report["revisions"] and not report["edits"]:
        lines.append(f'An earlier mapping failed at input {report["revisions"][-1]["input"]}.')
    if report["interpretations"] > 1:
        lines.append(f'{report["interpretations"]} explanations lead to this rule.')
    for edit in report["edits"]:
        lines.append(f'At input {edit["input"]} the shared rule predicted {edit["predicted"]}, '
                     f'but CJ observed {edit["actual"]}. CJ separated the positions that disagreed.')
    if status == "pending":
        lines.append(f'CJ needs {6 - len(report["validation"])} more measurements to test this mapping.')
    elif status == "untested":
        lines.append("Six checks passed. CJ still needs an observation that tests the remaining changes.")
    elif status == "supported":
        lines.append("It passed six fresh checks.")
        if report.get("contrasts"):
            win = report["contrasts"][0]
            lines.append(f'At input {win["input"]} the earlier rule predicted {win["old"]}. '
                         f'The revised rule correctly predicted {win["actual"]}.')
    elif "challenge" in report:
        lines.append(f'The mapping conflicts with input {report["challenge"]["input"]}.')
    test = report.get("experiment")
    if test and "rival" in test:
        lines.append(f'At input {test["input"]} the proposed rule predicts {test["predicted"]} '
                     f'and a competing rule predicts {test["rival"]}.')
    return " ".join(lines)
