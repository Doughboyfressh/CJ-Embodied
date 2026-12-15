"""Measure recovery of hidden states, their composition law and actual question costs."""

import argparse
import itertools
import random
import subprocess
import tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from replay_utility import ROOT, STATES, audit, check_grouped_tree, follow
from representation_trials import CUTS, RULES, forecast, lineage, oracle, paths, prepare, utility
from utility_trials import DEPTHS

PREVIOUS = "1078e0552cb788fe0d2e69e6f9b77c3dbc31d274"


def teacher(seed, family):
    """The engine only receives the solved examples. No seed, groups or equation."""
    rng = random.Random(seed)
    if family == "independent":
        return "".join(rng.choices(RULES, k=29)), None
    size = 2 if family == "binary" else 3
    choices = [code for code in itertools.product(range(size), repeat=4)
               if list(dict.fromkeys(code)) == list(range(size))]
    code = rng.choice(choices)
    groups = ["".join(k for k, c in zip(RULES, code) if c == i) for i in range(size)]
    a, b = sorted(rng.sample(range(1, 7), 2))
    if family == "irregular":
        while True:
            table = [rng.choices(range(size), k=size) for _ in range(size)]
            if len(set(map(tuple, table))) < size or len(set(zip(*table))) < size:
                continue
            if any(len(set(row)) < size for row in [*table, *zip(*table)]):
                break
    else:
        u, v = rng.choices(range(1, size), k=2)
        w = rng.randrange(size)
        table = [[(u * x + v * y + w) % size for y in range(size)] for x in range(size)]
    states = [rng.randrange(size) for _ in range(6)]
    while len(states) < 29:
        states.append(table[states[-a]][states[-b]])
    return "".join(rng.choice(groups[s]) for s in states), (list(code), [a, b], table)


def measure(case):
    current, previous, family, seed = case
    seq, truth = teacher(seed, family)
    past, key = seq[:-1], seq[-1]
    log, _, value, examples = prepare(past)
    _, revision = forecast(RULES, past, CUTS, [ref for ref, _ in examples])
    evo, _ = lineage(RULES, past, revision)
    prior = "active" in (revision["status"], evo["status"])
    old = utility(past, evo["trials"], evo["weights"], prior)
    override = old["status"] == "active"
    ref = oracle(past, examples, RULES, evo["trials"], old["weights"], prior or override)
    active = ref["status"] == "active"
    program = ref["program"]
    allowed, wire = audit(current, log, len(log))
    prefix, info = wire.split(":representation:")
    status, weights, encoded = info.split(":utility:")[0].split(":")
    model = "-"
    recovered = False
    novel = False
    if program:
        code, lags, table = (program[k] for k in ("classes", "lags", "table"))
        recovered = (code, lags, table) == truth
        x, y = ref["operands"]
        novel = (not program["counts"][x][y]
                 and all(r["operands"] != [x, y] for r in ref["trials"]))
        fields = [len(table), *lags, *code, *itertools.chain(*table),
                  *itertools.chain(*program["counts"]), ref["predicted"]]
        model = ",".join(map(str, fields))
    if (allowed or status != str(STATES.index(ref["status"])) or encoded != model
            or weights != ",".join(map(str, ref["weights"]))):
        raise ValueError(f"Unexpected representation for {family} {seed}")
    before = paths(tuple(old["weights"]))
    after = paths(tuple(ref["weights"]))
    root = old["input"] if override else after[0][0]
    old_root = old["input"] if override else before[0][0]
    control = DEPTHS[old_root] if override else list(map(len, before))
    selected = DEPTHS[root] if override else list(map(len, after))
    nodes = [node.split(",") for node in prefix.split(":")[10].split("/")]
    depths = [sum(len(node) > 1 and bool(int(node[0]) & (1 << i)) for node in nodes) for i in range(4)]
    if ":boundary:4:" in prefix or ":language:4:" in prefix:
        # Score the two-input planner in isolation. Verify the current
        # deployment separately when it uses a wider rule or a machine.
        check_grouped_tree(prefix, past, examples, evo, prior or override)
    elif depths != selected or int(prefix.split(":")[1]) != root:
        raise ValueError(f"Unexpected tree for {family} {seed}")
    i = RULES.index(key)
    counts = Counter(histories=1, fitted=int(bool(program)), exact_fit=int(recovered),
                     active=int(active), exact_active=int(active and recovered),
                     correct=int(active and i + 1 in ref["members"]), changed=int(root != old_root),
                     novel=int(active and novel), novel_correct=int(active and novel and i + 1 in ref["members"]),
                     old=control[i], new=selected[i], cheaper=int(selected[i] < control[i]),
                     dearer=int(selected[i] > control[i]))
    if previous is not None and active:
        learn, earlier = audit(previous, log, len(log))
        if learn or old_root != int(earlier.split(":")[1]):
            raise ValueError("Previous planner disagrees with control")
        for k in RULES:
            for label, binary, x in (("old", previous, old_root), ("new", current, root)):
                found, saved = follow(binary, log, value, k, x)
                counts[f"all_found_{label}"] += found
                counts[f"all_saved_{label}"] += saved
                if k == key:
                    counts[f"found_{label}"] += found
                    counts[f"saved_{label}"] += saved
    return family, counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=93500)
    parser.add_argument("--count", type=int, default=1024, help="histories per family")
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--frozen", action="store_true", help="skip follow-up observations")
    args = parser.parse_args()
    if min(args.count, args.jobs) < 1:
        parser.error("count and jobs must be positive")
    with tempfile.TemporaryDirectory() as tmp:
        current = Path(tmp) / "current"
        subprocess.run([ROOT / "origin.sh", "compile", ROOT / "cj/axiom.ori", current], check=True)
        previous = None
        if not args.frozen:
            previous = Path(tmp) / "previous"
            source = Path(tmp) / "previous.ori"
            source.write_bytes(subprocess.check_output(["git", "show", f"{PREVIOUS}:cj/axiom.ori"], cwd=ROOT))
            subprocess.run([ROOT / "origin.sh", "compile", source, previous], check=True)
        totals = Counter()
        with ProcessPoolExecutor(args.jobs) as pool:
            for family in ("binary", "ternary", "irregular", "independent"):
                cases = ((current, previous, family, seed) for seed in range(args.start, args.start + args.count))
                scores = Counter()
                for _, row in pool.map(measure, cases, chunksize=8):
                    scores.update(row)
                print(family, dict(scores), flush=True)
                totals.update(scores)
        print("total", dict(totals))


if __name__ == "__main__":
    main()
