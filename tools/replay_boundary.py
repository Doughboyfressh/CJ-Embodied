"""Test a learner that changes the number of past solutions its rule can use."""

import argparse
import random
import subprocess
import tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from replay_utility import ROOT, STATES, audit, check_grouped_tree, follow
from boundary_trials import BoundaryTrials, RULES, forecast, number
from cj import engine
from evolution_trials import paths, prepare
from utility_trials import DEPTHS

PREVIOUS = "22eaab6cb9938de80084d5a03a93dd0b8f4dfa8e"


def teacher(family, seed):
    """Generate a whole process before any attempt to fit or score it."""
    rng = random.Random(seed)
    if family == "independent":
        return "".join(rng.choices(RULES, k=29)), None
    group = rng.randrange(1, 8)
    classes = [(group >> (3 - i)) & 1 for i in range(4)]
    members = ["".join(k for k, c in zip(RULES, classes) if c == bit) for bit in (0, 1)]
    width = rng.randint(3, 4 if family == "quadratic" else 5)
    lags = sorted(rng.sample(range(1, 7), width))
    if family == "random_table":
        table = rng.choices((0, 1), k=1 << width)
    else:
        # In the quadratic family every selected delay has an effect
        # and at least one term couples two different delays.
        if family == "quadratic":
            while True:
                terms = [i for i in range(1 << width) if bin(i).count("1") <= 2 and rng.randrange(2)]
                if (any(i & (i - 1) for i in terms)
                        and all(any(i & (1 << j) for i in terms) for j in range(width))):
                    break
        else:
            terms = [1 << j for j in range(width)]
            if rng.randrange(2):
                terms.append(0)
        table = [sum(x & t == t for t in terms) % 2 for x in range(1 << width)]
    trace = [rng.randrange(2) for _ in range(6)]
    while len(trace) < 29:
        trace.append(table[number(trace[-lag] for lag in lags)])
    return "".join(rng.choice(members[bit]) for bit in trace), (classes, lags, table)


def check_plan(wire, report, override, *, past=None, examples=None):
    """Compare the native model and every path with the independent enumeration."""
    header, claims = wire.split(":boundary:")
    status, weights, encoded = claims.split(":representation:")[0].split(":")
    model = "-"
    program = report["program"]
    if program:
        terms = program["terms"]
        mask = sum(1 << (lag - 1) for lag in program["lags"])
        distinct = sum(n > 0 for n in program["counts"])
        fields = [mask, program["degree"], program["recoverable"], distinct,
                  *program["classes"], len(terms), *terms, report["predicted"]]
        model = ",".join(map(str, fields))
    if (status != str(STATES.index(report["status"])) or encoded != model
            or weights != ",".join(map(str, report["weights"]))):
        raise ValueError("Incorrect boundary program or deployment")
    routes = paths(tuple(report["weights"]))
    if ":language:4:" in header:
        # Preserve the isolated boundary costs even when a later machine
        # actually controls the tree. Verify that deployment independently.
        if past is None or examples is None or override is not None or program:
            raise ValueError("Cannot justify a language intervention")
        check_grouped_tree(header, past, examples)
        return list(map(len, routes))
    nodes = [node.split(",") for node in header.split(":")[10].split("/")]
    actual = [[int(node[1]) for node in nodes if len(node) > 1 and int(node[0]) & (1 << i)]
              for i in range(4)]
    if override is None:
        if routes != actual or int(header.split(":")[1]) != routes[0][0]:
            raise ValueError("Incorrect question tree")
    elif int(header.split(":")[1]) != override or list(map(len, actual)) != DEPTHS[override]:
        raise ValueError("Incorrect utility intervention")
    return [len(route) for route in actual]


def measure(case):
    current, previous, family, seed = case
    seq, target = teacher(family, seed)
    past, key = seq[:28], seq[28]
    log, _, value, examples = prepare(past)
    # One more solution is hidden until each tree has been built.
    ref, prior, utility = forecast(past, examples)
    override = utility["input"] if utility["status"] == "active" else None
    learn, wire = audit(current, log, len(log))
    if learn:
        raise ValueError("Premature permission to save")
    costs = check_plan(wire, ref, override, past=past, examples=examples)
    old_tree = paths(tuple(prior["weights"]))
    before = DEPTHS[override] if override is not None else list(map(len, old_tree))
    index = RULES.index(key)
    active = ref["status"] == "active"
    old, new = before[index], costs[index]
    counts = Counter(histories=1, fitted=int(bool(ref["program"])), active=int(active),
                     old=old, new=new, cheaper=int(new < old), dearer=int(new > old))
    # Drop only the recovery preference. This alternative never changes
    # which program runs on the actual journal.
    other = ref
    if ref["program"]:
        other, _, _ = forecast(past, examples, score_recovery=False)
    counts["reranked"] = int(other["program"] != ref["program"])
    counts["unranked"] = (len(paths(tuple(other["weights"]))[index])
                           if other["status"] == "active" else old)
    if active:
        program = ref["program"]
        terms = program["terms"]
        table = [sum(x & t == t for t in terms) % 2 for x in range(len(program["counts"]))]
        hit = index + 1 in ref["members"]
        novel = (not program["counts"][number(ref["operands"])]
                 and all(r["operands"] != ref["operands"] for r in ref["trials"]))
        counts["exact"] = int((program["classes"], program["lags"], table) == target)
        counts["correct"] = int(hit)
        counts["novel"] = int(novel)
        counts["novel_hit"] = int(novel and hit)
        if novel:
            # Explain the already frozen plan using the journal alone. Also
            # check the proof and the competing rule on both runtimes.
            verified = engine.run(log, view=len(log), audit=True)[-1]
            result = BoundaryTrials().check(past, examples, value, verified)
            degree = result["extrapolation"]["degree"]
            counts[f"first_disagreement_{degree}"] += 1
        counts[f'arity_{len(program["lags"])}'] += 1
        counts[f'degree_{program["degree"]}'] += 1
        if previous is not None:
            allowed, old_wire = audit(previous, log, len(log))
            old_root, new_root = int(old_wire.split(":")[1]), int(wire.split(":")[1])
            if allowed or old_root != old_tree[0][0]:
                raise ValueError("Earlier release disagrees with the fixed-boundary comparison")
            for k in RULES:
                for label, binary, root in (("old", previous, old_root), ("new", current, new_root)):
                    found, saved = follow(binary, log, value, k, root)
                    counts[f"all_found_{label}"] += found
                    counts[f"all_saved_{label}"] += saved
                    if k == key:
                        counts[f"found_{label}"] += found
                        counts[f"saved_{label}"] += saved
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=107500)
    parser.add_argument("--count", type=int, default=512, help="histories per family")
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--frozen", action="store_true", help="skip live follow-up questions")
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
            for family in ("linear", "quadratic", "random_table", "independent"):
                cases = ((current, previous, family, seed) for seed in range(args.start, args.start + args.count))
                scores = Counter()
                for row in pool.map(measure, cases, chunksize=8):
                    scores.update(row)
                print(family, dict(scores), flush=True)
                totals.update(scores)
        print("total", dict(totals))


if __name__ == "__main__":
    main()
