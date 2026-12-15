"""Compare first-encounter alignment with inferred maps between vocabularies.

Each seed supplies every family. Design uses the first ten target symbols.
At 16, 24 and 40 observations grade a complete 32-symbol continuation
without fitting on any part of that future.
The root4 and two merge families use the same target per seed. The broken
control changes only the last rule of late4, first visible at position 16.
"""

import argparse
import json
import random
from collections import Counter

if __package__:
    from .replay_rewrite import expand
else:
    from replay_rewrite import expand
from cj import engine, relation, transfer


FAMILIES = ("root4", "branch5", "merge54", "merge55", "late4")
CONTROLS = ("identity", "unrelated", "noise", "broken", "glitch")
CUTOFFS = (16, 24, 40)


def grammars(family, seed):
    """Return teachers in common latent roles, before first-encounter numbering."""
    rng = random.Random(seed)
    if family == "branch5":
        # The second rule changes the order of roles 2, 3 and 4.
        a, b, c, d, e = rng.choices(range(5), k=5)
        return [((0, 1), (v, 2, 3, 4), (a, b), (c, d), (e, v))
                for v in rng.sample((2, 3, 4), 3)]
    first, second, third = rng.sample((1, 2, 3), 3)
    a, b, c, d, e, f = rng.choices(range(4), k=6)
    if family == "identity":
        # A positive control where first-encounter numbering is sufficient.
        return [((0, 1, 2, 3), (v, a, b), (c, d), (3, v)) for v in (first, second, third)]
    if family == "late4":
        # Keep role 3 out of the target's second slot. Its expansion
        # then contributes its last symbol at position 16 for the first time.
        if third == 3:
            first, third = third, first
        return [((0, v, 1, 2, 3), (a, b, c), (a, b, d), (e, f, v))
                for v in (first, second, third)]
    if family not in ("root4", "merge54", "merge55"):
        raise ValueError(f"Unknown family {family}")
    split = {"root4": 0, "merge54": 1, "merge55": 2}[family]
    teachers = []
    for i, v in enumerate((first, second, third)):
        common = ((0, v, 1, 2, 3), (a, b), (c, d))
        # Roles 3 and 4 exchange places on expansion. Their literal rules
        # differ, yet after identifying them both expand to (3, v).
        tail = ((4, v), (3, v)) if i < split else ((3, v),)
        teachers.append(common + tail)
    return teachers


def sample(family, seed):
    """Generate disjointly named sequences and the true maps between roles."""
    base = {"unrelated": "root4", "noise": "root4", "broken": "late4", "glitch": "late4"}.get(family, family)
    left, right, target = grammars(base, seed)
    if family == "unrelated":
        left, right, _ = grammars(base, f"unrelated:{seed}")
    if family == "broken":
        target = (*target[:-1], (*target[-1][:-1], (target[-1][-1] + 1) % 4))
    names = random.Random(f"relation-names:{seed}").sample(range(10000), 15)
    roles = expand(target, max(CUTOFFS) + 32)
    order = list(dict.fromkeys(roles))
    grammar = [[order.index(x) for x in target[i]] for i in order]
    series = [names[10 + x] for x in roles]
    if family == "noise":
        series[10:] = random.Random(f"noise:{seed}").choices(series[:1] + series[2:5], k=len(series) - 10)
    if family == "glitch":
        # The very same first surprise as broken, then the old law resumes.
        series[16] = names[10 + (roles[16] + 1) % 4]
    sources, maps = {}, {}
    for i, (name, donor) in enumerate((("a", left), ("b", right))):
        word = expand(donor, 60)
        sources[name] = [names[5 * i + x] for x in word]
        maps[name] = [order.index(3 if len(donor) > len(target) and x == 4 else x)
                      for x in dict.fromkeys(word)]
    return sources, series, dict(grammar=grammar, maps=maps)


def checked_path(report, past):
    """Independently execute the learned grammar, including the revealed prefix."""
    if report["status"] != "supported":
        if report.get("path") or report["forecast"] is not None:
            raise ValueError("Unsupported rule emitted a forecast")
        return []
    n = len(past)
    labels = list(dict.fromkeys(past[:10]))
    prediction = [labels[x] for x in expand(report["grammar"], n + 32)]
    if prediction != past + report["path"] or prediction[n] != report["forecast"]:
        raise ValueError("Forecast disagrees with literal parallel substitution")
    return report["path"]


def check_journal(sources, past, expected):
    commands = [f"teach {name} {i} {y}" for name, values in {**sources, "target": past}.items()
                for i, y in enumerate(values)]
    evidence = engine.run(commands, study="target")[-1]
    observations, donors = evidence["observations"], evidence["sources"]
    prior = transfer.review(observations, donors)["transfer"]
    actual = relation.review(observations, donors, prior)
    if actual != {k: v for k, v in expected.items() if k != "path"}:
        raise ValueError("The verified journal gave a different relation")


def measure(family, seed, journal=False):
    sources, series, truth = sample(family, seed)
    results = {}
    missed = False
    for n in CUTOFFS:
        past = series[:n]
        prior = transfer.analyze(past, sources)
        aligned = relation.analyze(past, sources, prior=prior)
        paths = dict(old=checked_path(prior, past), new=checked_path(aligned, past))
        if family in ("broken", "glitch") and n > 16:
            # A different alignment may already suffice without splitting
            # a failed equality. Test that explanation on the same data.
            intact = relation.analyze(past, sources, prior=prior, repair=False)
            paths["no_repair"] = checked_path(intact, past)
            unchecked = relation.analyze(past, sources, prior=prior, require_contrast=False)
            paths["no_contrast"] = checked_path(unchecked, past)
        if journal:
            check_journal(sources, past, aligned)
        # Reveal exactly the same 32 unseen targets to both scorers.
        future = series[n:n + 32]
        counts = Counter(histories=1, replayed=int(journal))
        counts["status_" + aligned["status"]] += 1
        for name, path in paths.items():
            counts[name + "_live"] += int(bool(path))
            counts[name + "_next"] += int(bool(path) and path[0] == future[0])
            counts[name + "_all32"] += int(path == future)
            counts[name + "_symbols"] += sum(x == y for x, y in zip(path, future))
        counts["gained"] += int(paths["new"] == future and paths["old"] != future)
        counts["lost"] += int(paths["new"] != future and paths["old"] == future)
        if paths["new"] and family not in ("noise", "unrelated"):
            counts["exact_grammar"] += int(aligned["grammar"] == truth["grammar"])
            if aligned.get("maps"):
                actual = [truth["maps"][key] for key in aligned["pair"]]
                correct = aligned["maps"] == actual
                unique = aligned["interpretations"] == 1
                counts["mapped"] += 1
                counts["exact_maps"] += int(correct)
                counts["unique"] += int(unique)
                counts["exact_unique_maps"] += int(unique and correct)
        if n == 16:
            missed = bool(paths["new"]) and paths["new"][0] != future[0]
        else:
            repaired = bool(aligned.get("edit")) and bool(paths["new"])
            counts["repairs"] += int(repaired)
            counts["exact_repairs"] += int(repaired and paths["new"] == future)
            counts["wrong_at_16"] += int(missed)
            counts["rescued"] += int(missed and repaired and paths["new"] == future)
            if family in ("broken", "glitch"):
                # These paired teachers give identical evidence until the
                # altered slot (or its effect) appears a second time.
                other = "broken" if family == "glitch" else "glitch"
                distinguishable = sample(other, seed)[1][:n] != past
                counts["distinguishable"] += int(distinguishable)
                counts["live_before_difference"] += int(bool(paths["new"]) and not distinguishable)
        results[n] = counts
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=32, help="seeds in each family")
    parser.add_argument("--start", type=int, default=420000)
    parser.add_argument("--journals", type=int, default=0,
                        help="also verify the first N seeds per family through every journal cutoff")
    args = parser.parse_args()
    if args.count < 1 or not 0 <= args.journals <= args.count:
        parser.error("expected a positive count and zero through count journals")
    totals = {n: Counter() for n in CUTOFFS}
    for family in FAMILIES + CONTROLS:
        summary = {n: Counter() for n in totals}
        for seed in range(args.start, args.start + args.count):
            for n, row in measure(family, seed, seed < args.start + args.journals).items():
                summary[n].update(row)
        for n, row in summary.items():
            if family in FAMILIES:
                totals[n].update(row)
            print(json.dumps(dict(family=family, cutoff=n, **row), sort_keys=True), flush=True)
    for n, row in totals.items():
        print(json.dumps(dict(family="structured", cutoff=n, **row), sort_keys=True))


if __name__ == "__main__":
    main()
