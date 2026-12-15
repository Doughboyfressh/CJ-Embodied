"""Compare the six-part study with simpler learners, keeping future values sealed."""

import argparse
import random
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cj import engine, study

FAMILIES = ("parity", "arbitrary", "ternary", "memory", "noise")


def stream(family, seed):
    """Unconditioned samples. The learner sees only ordinary scalar outputs."""
    rng = random.Random(f"{family}:{seed}")
    modulus = 3 if family == "ternary" else 2
    labels = rng.sample(range(100, 10000), modulus)
    bits = rng.choices(range(modulus), k=12)
    width = rng.randint(2, 5) if modulus == 2 else rng.randint(2, 3)
    lags = rng.sample(range(1, 13), width)
    table = rng.choices(range(modulus), k=modulus**width)
    state = rng.randrange(2)
    while len(bits) < 60:
        key = 0
        for k in lags:
            key = key * modulus + bits[-k]
        if family == "parity":
            y = bin(key).count("1") % 2
        elif family == "noise":
            y = rng.randrange(modulus)
        elif family == "memory":
            # A hidden switch with history beyond the permitted lag window.
            state ^= bits[-2] & bits[-7]
            y = table[key] ^ state
        else:
            y = table[key]
        bits.append(y)
    return [labels[x] for x in bits]


def score(case):
    family, seed, check = case
    seq = stream(family, seed)
    prefix = seq[:48]
    if check:
        commands = [f"teach pulse {i} {y}" for i, y in enumerate(prefix)]
        rows = engine.run(commands, study="pulse")[-1]["observations"]
        full = study.review(rows)
        if full != study.analyze(prefix):
            raise ValueError("Study changed on journal replay")
    else:
        full = study.analyze(prefix)
    reports = {"full": full, "unguarded": study.analyze(prefix, guard=False)}
    for label, criterion, edits in (("fixed", False, False), ("rank", True, False), ("edit", False, True)):
        reports[label] = study.analyze(prefix, use_criterion=criterion, use_edits=edits)

    # The fit, ranking, search edits, proposal and question are now frozen.
    target = seq[48]
    counts = Counter(histories=1, replayed=int(check))
    if not full["model"]:
        return family, counts
    counts["model"] = 1
    counts["accepted"] = int(full["accepted"])
    counts["criterion"] = int(bool(full["criterion"]["tree"]))
    counts["edits"] = int(len(full["generations"]) > 1)
    counts["recursive"] = int(len(full["generations"]) > 2)
    for key, report in reports.items():
        if report["forecast"] is not None:
            counts[key] = 1
            counts[key+"_right"] = int(report["forecast"] == target)
        counts[key+"_score"] = sum(1 if r["predicted"] == r["actual"]
                                   else 0 if r["predicted"] is None else -1 for r in report["trials"])
        counts[key+"_diff"] = int(report["model"]["order"] != full["model"]["order"])

    if full["forecast"] is not None:
        order = full["model"]["order"]
        counts["persistence"] = int(seq[47] == target)
        counts["copy"] = int(seq[48-full["copy_lag"]] == target)
        prior = {tuple(seq[t-k] for k in order) for t in range(12, 36)}
        if tuple(seq[48-k] for k in order) not in prior:
            counts["novel"] = 1
            counts["novel_right"] = counts["full_right"]
        if full["accepted"] and len(full["generations"]) > 2:
            counts["recursive_active"] = 1
        if full["accepted"] and len(full["generations"]) > 1 and counts["criterion"]:
            counts["joint_active"] = 1
            counts["joint_right"] = counts["full_right"]

    if full["forecast"] == target:
        counts["gain"] = int(reports["fixed"]["forecast"] != target)
        counts["needs_both"] = int(all(reports[k]["forecast"] != target for k in ("fixed", "edit", "rank")))
    counts["loss"] = int(reports["fixed"]["forecast"] == target and full["forecast"] != target)
    for key in ("test", "experiment"):
        query = full[key]
        if query:
            actual = seq[query["input"]]
            origin = 36 if key == "test" else 48
            first = [path[0] for path in query["paths"] if path]
            guesses = [y for y in query["predictions"] if y is not None]
            counts[key] = 1
            counts[key+"_delayed"] = int(query["input"] > origin)
            counts[key+"_hits"] = int(actual in guesses)
            # Count only contradicted, defined predictions. No credit for silence.
            counts[key+"_excluded"] = sum(y != actual for y in guesses)
            counts[key+"_now"] = sum(y != seq[origin] for y in first)
    return family, counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=128)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--start", type=int, default=720000)
    parser.add_argument("--journal", type=int, default=0, help="also check first N per family on both backends")
    args = parser.parse_args()
    if min(args.jobs, args.count) < 1 or not 0 <= args.journal <= args.count:
        parser.error("Expected positive jobs, count and a valid replay size")
    total = Counter()
    with ProcessPoolExecutor(args.jobs) as pool:
        for family in FAMILIES:
            cases = ((family, args.start + i, i < args.journal) for i in range(args.count))
            scores = Counter()
            for _, result in pool.map(score, cases, chunksize=4):
                scores.update(result)
            print(family, dict(scores), flush=True)
            total.update(scores)
    print("total", dict(total))


if __name__ == "__main__":
    main()
