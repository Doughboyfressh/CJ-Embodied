"""Compare two equally compatible explanations on matched continuations."""

import argparse
import itertools
import random
from collections import Counter

from replay_boundary import RULES, audit, check_plan, forecast, number, paths, prepare
from boundary_trials import hypotheses, old, polynomial, separations
from cj import engine


def streams(lags, recovered):
    """Enumerate six starting bits and one bias for a four-input parity rule."""
    for seed in itertools.product(range(2), repeat=7):
        bits = list(seed[:6])
        while len(bits) < 18:
            bits.append((seed[6] + sum(bits[-j] for j in lags)) % 2)
        points = {number(bits[t - j] for j in lags): bits[t] for t in range(6, 18)}
        if len(points) != 7 or not any(js == lags for js, _ in separations(bits)):
            continue
        fit = polynomial(points, len(lags))
        if fit and fit[2] == recovered:
            yield bits


def ambiguous_prefixes():
    # Each of the four schedules encodes two independent bits. Include
    # all label permutations to balance their different search costs.
    pairs = itertools.product(streams((1, 3, 4, 6), 7), streams((1, 2, 3, 6), 6),
                              itertools.permutations(range(4)))
    prefixes = {tuple(order[2 * u + v] for u, v in zip(left, right)) for left, right, order in pairs}
    for prefix in sorted(prefixes):
        if next(old.hypotheses(prefix, 4), None):
            continue
        choices = list(hypotheses(prefix, range(18)))
        if choices:
            ranked = min(choices)
            earlier = min(choices, key=lambda pair: pair[0][:2] + pair[0][3:])
            if ranked != earlier:
                yield prefix, ranked[1], earlier[1]


def next_members(model, labels):
    classes = model["classes"]
    context = number(classes[labels[-j]] for j in model["lags"])
    state = sum(context & t == t for t in model["terms"]) % 2
    return [i for i, code in enumerate(classes) if code == state]


def compare(current, prefix, teacher, draws):
    labels = list(prefix)
    for bit in draws:
        labels.append(next_members(teacher, labels)[bit])
    past = "".join(RULES[i] for i in labels)
    log, _, _, examples = prepare(past)
    ranked, _, utility = forecast(past, examples)
    earlier, _, _ = forecast(past, examples, score_recovery=False)
    allowed, wire = audit(current, log, len(log))
    if allowed or ranked["program"] == earlier["program"]:
        raise ValueError("Expected a disputed prediction with competing fits")
    override = utility["input"] if utility["status"] == "active" else None
    costs = check_plan(wire, ranked, override)
    possible = next_members(teacher, labels)
    totals = Counter(histories=1)
    for label, ref in (("with", ranked), ("without", earlier)):
        totals[label + "_active"] = int(ref["status"] == "active")
        totals[label + "_hits"] = sum(i + 1 in ref["members"] for i in possible)
        plan = costs if label == "with" or override is not None else list(map(len, paths(tuple(ref["weights"]))))
        totals[label + "_questions"] = sum(plan[i] for i in possible)
    return totals


def select_by_evidence(models, observed):
    """Research comparison only. Do not expose later checks to this selector."""
    if len(observed) != 20:
        raise ValueError("Expected eighteen design cases and two new observations")
    survivors = [m for m in models if all(observed[t] in next_members(m, observed[:t])
                                         for t in (18, 19))]
    return survivors[0] if len(survivors) == 1 else None


def pilot():
    # For every ambiguous prefix, let each of the two fitted processes
    # generate the first two observations in turn. Use fresh alias draws.
    # The last case stays hidden even from the eight prediction checks.
    results = {k: Counter() for k in ("steady", "switch_after_two", "switch_after_ten", "independent")}
    for prefix, a, b in ambiguous_prefixes():
        for seed in range(16):
            draws = random.Random(16200 + seed).choices(range(4), k=11)
            for initial, other in ((a, b), (b, a)):
                for family, counts in results.items():
                    # Independent draws have no teacher, so count each once.
                    if family == "independent" and initial is b:
                        continue
                    series = list(prefix)
                    for t, draw in enumerate(draws):
                        if family == "independent":
                            series.append(draw)
                        else:
                            changed = ((family == "switch_after_two" and t >= 2)
                                       or (family == "switch_after_ten" and t >= 10))
                            model = other if changed else initial
                            series.append(next_members(model, series)[draw % 2])
                    counts["histories"] += 1
                    selected = select_by_evidence((a, b), series[:20])
                    for name, choice in (("recovery", a), ("pilot", selected)):
                        if choice is None:
                            continue
                        counts[name + "_selected"] += 1
                        correct = sum(series[t] in next_members(choice, series[:t]) for t in range(20, 28))
                        counts[name + "_correct"] += correct
                        if correct == 8:
                            counts[name + "_passed"] += 1
                            counts[name + "_last"] += int(series[28] in next_members(choice, series[:28]))
    for family, counts in results.items():
        print(family, dict(counts))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot", action="store_true", help="test two-observation selection offline")
    if parser.parse_args().pilot:
        return pilot()
    current = engine._native()
    totals = [Counter(), Counter()]
    count = 0
    for prefix, ranked, earlier in ambiguous_prefixes():
        count += 1
        for seed in range(4):
            draws = random.Random(14810 + seed).choices((0, 1), k=10)
            for scores, teacher in zip(totals, (ranked, earlier)):
                scores.update(compare(current, prefix, teacher, draws))
    print("Distinct tied histories", count)
    for name, scores in zip(("Higher recovery continues", "Lower recovery continues"), totals):
        print(name, dict(scores))
    print("Both continuations", dict(sum(totals, Counter())))


if __name__ == "__main__":
    main()
