"""Test grammar transfer between two 60-symbol sources and a new vocabulary.

Each seed contributes every family, including three controls paired with
linked4 and a broken equality paired with late4. No outcome of discovery or validation selects a teacher.
For each method, live counts forecasts, next counts correct first symbols,
all32 counts exact continuations, and symbols counts individual hits.
"""

import argparse
import json
import random
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import engine, rewrite, transfer


FAMILIES = ("linked4", "coupled5", "delayed4", "elastic4", "late4")
CONTROLS = ("unrelated", "noise", "switch", "broken")


def expand(grammar, size):
    """Apply all substitutions simultaneously, one whole generation at a time."""
    generation = (0,)
    while len(generation) < size:
        generation = tuple(x for role in generation for x in grammar[role])
    return generation[:size]


def grammars(family, seed):
    """Draw one hidden template and three different instantiations."""
    rng = random.Random(seed)
    k = 5 if family == "coupled5" else 4

    def block():
        return tuple(rng.choices(range(k), k=rng.randint(1, 4)))

    x = rng.sample(range(k), 3)
    root = tuple(range(k))
    if family == "linked4":
        # The first variable occurrence always precedes the design cutoff.
        a, b, c = block(), block(), block()
        return [(root, (v, *a[1:]), b, (*c[:-1], v)) for v in x]
    if family == "coupled5":
        # Two different pairs of source bindings, copied into later rules.
        y = rng.sample([i for i in range(k) if i != x[0]], 3)
        a, b, c, d = block(), block(), block(), block()
        return [(root, (p, *a[1:]), (q, *b[1:]), (*c[:-1], p), (*d[:-1], q))
                for p, q in zip(x, y)]
    if family == "delayed4":
        # The vocabulary emerges over two rounds of expansion.
        b, c = block(), block()
        return [((0, 1), (2, 3, v), b, (*c[:-1], v)) for v in x]
    if family == "elastic4":
        # The same segment occurs twice. Its target width was never shown.
        a, b = rng.sample(range(k), 2)
        c, d = rng.choices(range(k), k=2)
        segments = [(x[0],), (x[1], x[2]), tuple(rng.choices(range(k), k=3))]
        return [(root, (*s, a, b), (c, d), (a, *s)) for s in segments]
    if family == "late4":
        # Two rules share a four-symbol stem. The repeated occurrence
        # of v first affects position 16, after all six validation cases.
        a, b, c, d, e = rng.choices(range(k), k=5)
        return [(root, (v, a, b), (a, b, c, d, e), (a, b, c, d, v)) for v in x]
    raise ValueError(f"Unknown family {family}")


def sample(family, seed):
    base = "linked4" if family in CONTROLS else family
    if family == "broken":
        base = "late4"
    left, right, target = grammars(base, seed)
    k = len(target)
    names = random.Random(f"names:{seed}").sample(range(10000), 3 * k)
    if family == "unrelated":
        # Keep both source grammars related to one another and replace
        # their shared template independently of the target's template.
        left, right, _ = grammars(base, f"unrelated:{seed}")
    sources = {name: [names[i * k + r] for r in expand(g, 60)]
               for i, (name, g) in enumerate((("a", left), ("b", right)))}
    if family == "broken":
        # A stationary grammar also can disprove transfer. Change just
        # the second occurrence of the linked symbol, first read at 16.
        target = (*target[:3], (*target[3][:-1], (target[3][-1] + 1) % k))
    roles = list(expand(target, 48))
    if family == "noise":
        # Give noise the same first ten design observations as linked4.
        roles[10:] = random.Random(f"noise:{seed}").choices(range(k), k=38)
    if family == "switch":
        # A sudden relabeling is invisible through the last validation.
        roles[16:] = [(r + 1) % k for r in roles[16:]]
    return sources, [names[2 * k + r] for r in roles], target


def copy_path(sources, past):
    """Try copying the first 48 source symbols under a vocabulary renaming."""
    labels = list(dict.fromkeys(past[:10]))
    paths = set()
    for source in sources.values():
        mapping = dict(zip(dict.fromkeys(source), labels))
        if len(mapping) != len(set(source)):
            continue
        copy = [mapping[x] for x in source[:48]]
        if copy[:10] == past[:10]:
            paths.add(tuple(copy[10:]))
    if len(paths) != 1:
        return []
    suffix = list(paths.pop())
    return suffix[6:] if suffix[:6] == past[10:] else []


def local_path(past):
    """Give a shortest target-only grammar all 16 observations for fitting."""
    labels = list(dict.fromkeys(past))
    candidates = rewrite.synthesize(tuple(labels.index(x) for x in past))
    if not candidates:
        return []
    sequence = [labels[r] for r in expand(candidates[0], 48)]
    if sequence[:16] != past:
        raise ValueError("Target-only grammar failed to reconstruct its observations")
    return sequence[16:]


def checked_path(report, past):
    """Verify each live forecast independently by parallel expansion."""
    path = report["path"]
    if report["status"] == "supported":
        if report["end"] != 10 or len(report["validation"]) != 6:
            raise ValueError("Forecast lacks six held-out validation observations")
        labels = list(dict.fromkeys(past[:10]))
        sequence = [labels[r] for r in expand(report["grammar"], 48)]
        if sequence != past + path or report["forecast"] != sequence[16]:
            raise ValueError("Predictions disagree with the selected grammar")
    elif path or report["forecast"] is not None:
        raise ValueError("Unsupported grammar supplied a forecast")
    return path


def check_journal(sources, past, report):
    commands = [f"teach {name} {i} {y}" for name, series in {**sources, "target": past}.items()
                for i, y in enumerate(series)]
    evidence = engine.run(commands, study="target")[-1]
    result = transfer.review(evidence["observations"], evidence["sources"])["transfer"]

    def public(data):
        if isinstance(data, dict):
            return {key: public(value) for key, value in data.items() if key != "path"}
        return data

    if result != public(report):
        raise ValueError("Transfer changed on journal replay")


def measure(family, seed, journal=False):
    sources, series, truth = sample(family, seed)
    past = series[:16]
    report = transfer.analyze(past, sources)
    if journal:
        check_journal(sources, past, report)
    single = transfer.analyze(past, sources, single=True)
    paths = dict(transfer=checked_path(report, past), single=checked_path(single, past),
                 local=checked_path(report["baseline"], past), all16=local_path(past),
                 copy=copy_path(sources, past))
    if paths["transfer"]:
        # Compare against using all 16 target observations on the very
        # same cases for which transfer offered a forecast.
        paths["all16_matched"] = paths["all16"]

    # Only the first 16 target measurements were available to any method.
    future = series[16:48]
    counts = Counter(histories=1, replayed=int(journal))
    counts["status_" + report["status"]] += 1
    counts["valid_sources"] += sum(s["status"] == "supported" for s in report["sources"].values())
    clashes = sum(bool(s["collision"]) for s in report["sources"].values())
    counts["collision_any"] += int(clashes > 0)
    counts["collision_both"] += int(clashes == 2)
    counts["template"] += int(report["template"] is not None)
    for name, path in paths.items():
        counts[name + "_live"] += int(bool(path))
        counts[name + "_next"] += int(bool(path) and path[0] == future[0])
        counts[name + "_all32"] += int(path == future)
        counts[name + "_symbols"] += sum(x == y for x, y in zip(path, future))

    if report["status"] == "supported":
        counts["distinct"] += int(report["distinct"])
        counts["probe"] += int(report["probe"] is not None)
        miss = next((i for i, y in enumerate(report["path"], 16) if y != series[i]), None)
        if miss is not None:
            updated = transfer.analyze(series[:miss+1], sources)
            if (updated["status"] != "retired" or updated["forecast"] is not None
                    or updated["grammar"] != report["grammar"] or updated["challenge"]["input"] != miss):
                raise ValueError("A missed forecast failed to retire at its first contradiction")
            counts["retired"] += 1
        counts["linked"] += int(bool(report["links"]))
        counts["future_link"] += int(any(p["input"] >= 16 for p in report["links"]))
        counts["elastic"] += int(bool(report["template"]["elastic"]))
        if family not in ("noise", "switch"):
            counts["exact_grammar"] += int(report["grammar"] == list(map(list, truth)))
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=128, help="seeds in each family")
    parser.add_argument("--start", type=int, default=318000)
    parser.add_argument("--journal", type=int, default=0, help="replay this many seeds per family in Origin")
    args = parser.parse_args()
    if not 0 <= args.journal <= args.count:
        parser.error("journal must be between zero and count")
    if args.count < 1:
        parser.error("count must be positive")
    totals = Counter()
    for family in FAMILIES + CONTROLS:
        summary = Counter()
        for seed in range(args.start, args.start + args.count):
            summary.update(measure(family, seed, seed - args.start < args.journal))
        print(json.dumps(dict(family=family, **summary), sort_keys=True), flush=True)
        if family in FAMILIES:
            totals.update(summary)
    print(json.dumps(dict(family="structured", **totals), sort_keys=True))


if __name__ == "__main__":
    main()
