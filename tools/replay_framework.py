"""Synthetic, paired trials of recurrence discovery from 96 measurements.

Each seed generates a matched two-by-two set of teachers, a corrupted
record and independent noise. A separate trial combines two streams through
a hidden six-label grid. Every method sees the same prefix within a case.
The next 32 symbols are scored only after freezing all proposals.
"""

import argparse
import json
import random
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import framework


FAMILIES = ("mixed_hidden", "mixed_visible", "uniform_hidden", "uniform_visible")
CONTROLS = ("corrupted", "noise")
COMPOUND = ("compound", "compound_corrupted", "compound_shuffled")
METHODS = {"full": {}, "uniform": {"uniform": True}, "visible": {"visible": True},
           "both": {"uniform": True, "visible": True}}
CUTOFF = 96
HORIZON = 32


def teacher(seed, *, uniform=False, visible=False):
    """Draw the graph once, coupling all four variants by seed.

    Residue one forms a cycle through every state. In hidden variants two
    states emit the same label at index zero. Their successors have distinct
    labels because a cycle of length at least three cannot swap just that
    pair. Every teacher therefore has a nonconstant observable sequence.
    """
    rng = random.Random(seed)
    n = rng.randint(3, 5)
    labels = rng.sample(range(10000), n)
    a, b = rng.sample(range(n), 2)
    cycle = rng.sample(range(n), n)
    successor = dict(zip(cycle, cycle[1:] + cycle[:1]))
    widths = rng.choices((2, 3, 4), k=n)
    while len(set(widths)) == 1:
        widths = rng.choices((2, 3, 4), k=n)
    if uniform:
        widths = [widths[0]] * n
    zeros = list(range(n))
    if not visible:
        labels[b] = labels[a]
        zeros[a], zeros[b] = rng.choices((a, b), k=2)
    edges = random.Random(f"residues:{seed}")
    rows = [[zeros[s], successor[s], edges.randrange(n), edges.randrange(n)][:width]
            for s, width in enumerate(widths)]
    return dict(outputs=labels, rows=rows)


def generate(model, length):
    """Tabulate every state's stream in increasing index order."""
    if "factors" in model:
        left, right = (generate(part, length) for part in model["factors"])
        return [model["grid"][a][b] for a, b in zip(left, right)]
    table = [model["outputs"]]
    for t in range(1, length):
        table.append([table[t // len(row)][row[t % len(row)]] for row in model["rows"]])
    return [row[0] for row in table[:length]]


def sample(family, seed):
    if family not in FAMILIES + CONTROLS:
        raise ValueError(f"Unknown family {family}")
    model = teacher(seed, uniform=family.startswith("uniform"), visible=family.endswith("visible"))
    symbols = list(dict.fromkeys(model["outputs"]))
    series = generate(model, CUTOFF + HORIZON)
    rng = random.Random(f"control:{seed}")
    if family == "corrupted":
        # One bad measurement in the final review window. Keep the true
        # continuation so an incorrect repair is visible to the scorer.
        t = rng.randrange(CUTOFF - 12, CUTOFF)
        series[t] = rng.choice([y for y in symbols if y != series[t]])
    elif family == "noise":
        series = rng.choices(symbols, k=CUTOFF + HORIZON)
    return series


def compound_teacher(seed):
    """Draw independent axes. A random positive residue on each row
    connects a cycle, ensuring every state of each axis is reachable.
    Jointly observed pairs may still cover only part of the grid.
    """
    widths = random.Random(f"widths:{seed}").sample((2, 3, 4), 2)
    factors = []
    for size, width in zip((2, 3), widths):
        rng = random.Random(f"axis:{size}:{seed}")
        outputs = rng.sample(range(size), size)
        cycle = rng.sample(range(size), size)
        successor = dict(zip(cycle, cycle[1:] + cycle[:1]))
        rows = []
        for q in range(size):
            row = [q, *rng.choices(range(size), k=width - 1)]
            row[rng.randrange(1, width)] = successor[q]
            rows.append(row)
        factors.append(dict(outputs=outputs, rows=rows))
    labels = random.Random(f"grid:{seed}").sample(range(10000), 6)
    return dict(factors=factors, grid=[labels[:3], labels[3:]])


def compound_sample(family, seed):
    model = compound_teacher(seed)
    series = generate(model, CUTOFF + HORIZON)
    rng = random.Random(f"disruption:{seed}")
    if family == "compound_corrupted":
        t = rng.randrange(CUTOFF - 12, CUTOFF)
        series[t] = rng.choice([x for x in dict.fromkeys(series[:t]) if x != series[t]])
    elif family == "compound_shuffled":
        # Preserve the histogram at every design cutoff. Shuffle the future
        # separately so none of its values can enter the observations.
        cuts = [0, 48, 60, 72, 84, CUTOFF, CUTOFF + HORIZON]
        for start, end in zip(cuts, cuts[1:]):
            block = series[start:end]
            rng.shuffle(block)
            series[start:end] = block
    elif family != "compound":
        raise ValueError(f"Unknown family {family}")
    return series, model["grid"]


def partitions(grid):
    """Ignore row and column numbering, including a swap of the two axes."""
    return frozenset(frozenset(map(frozenset, groups)) for groups in (grid, zip(*grid)))


def _freeze(past, *, factored=False, **options):
    """Use the same review policy, changing only the permitted model class."""
    from cj import inquiry

    report = inquiry.analyze(past, verify=False, factored=factored, **options)
    if report["status"] != "supported":
        if report["forecast"] is not None:
            raise ValueError("An unsupported framework issued a forecast")
        return report, []
    model = report["model"]
    sequence = generate(model, len(past) + HORIZON)
    if sequence[:len(past)] != past:
        raise ValueError("Accepted framework contradicts its observed prefix")
    path = [framework.predict(model, n) for n in range(len(past), len(past) + HORIZON)]
    if sequence[len(past):] != path or report["forecast"] != path[0]:
        raise ValueError("Prediction disagrees with forward tabulation")
    return report, path


def forecast(past, **options):
    report, path = _freeze(past, **options)
    return report["status"], path


def _score(status, path, future):
    row = Counter(covered=int(bool(path)), withheld=int(not path), exact32=int(path == future),
                  wrong32=int(bool(path) and path != future),
                  wrong_next=int(bool(path) and path[0] != future[0]),
                  symbol_errors=sum(x != y for x, y in zip(path, future)))
    if not path:
        row["withheld_" + status] += 1
    return row


def trial(series):
    """Count silence separately from a wrong forecast, keeping every trial."""
    past = series[:CUTOFF]
    forecasts = {name: forecast(past, **options) for name, options in METHODS.items()}
    future = series[CUTOFF:CUTOFF + HORIZON]
    return {name: _score(status, path, future) for name, (status, path) in forecasts.items()}


def benchmark(family, start, count):
    results = {name: Counter() for name in METHODS}
    constant = full_only = 0
    for seed in range(start, start + count):
        series = sample(family, seed)
        constant += len(set(series[:CUTOFF])) == 1
        scores = trial(series)
        full_only += scores["full"]["exact32"] and sum(r["exact32"] for r in scores.values()) == 1
        for name, row in scores.items():
            results[name].update(row)
    return dict(synthetic=True, family=family, start=start, cases=count, constant=constant,
                full_only=full_only, methods=results)


def compound_benchmark(family, start, count):
    results = dict(single=Counter(), factored=Counter())
    stats = Counter()
    for seed in range(start, start + count):
        series, grid = compound_sample(family, seed)
        past = series[:CUTOFF]
        single, direct = _freeze(past)
        full, proposed = _freeze(past, factored=True)
        future = series[CUTOFF:]
        results["single"].update(_score(single["status"], direct, future))
        results["factored"].update(_score(full["status"], proposed, future))
        for cutoff in (48, CUTOFF):
            incomplete = len(set(past[:cutoff])) < 6
            stats[f"missing{cutoff}"] += incomplete
            stats[f"covered_missing{cutoff}"] += incomplete and bool(proposed)
        stats["factored_only"] += proposed == future and direct != future
        stats["single_only"] += direct == future and proposed != future
        model = full["model"] if proposed else {}
        stats["used_factors"] += "factors" in model
        stats["recovered_grid"] += "factors" in model and partitions(model["grid"]) == partitions(grid)
    return dict(synthetic=True, family=family, start=start, cases=count, methods=results, **stats)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=521000)
    parser.add_argument("--count", type=int, default=100, help="seeds per synthetic family")
    args = parser.parse_args()
    if args.count < 1:
        parser.error("count must be positive")
    for family in FAMILIES + CONTROLS:
        print(json.dumps(benchmark(family, args.start, args.count), sort_keys=True), flush=True)
    for family in COMPOUND:
        print(json.dumps(compound_benchmark(family, args.start, args.count), sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
