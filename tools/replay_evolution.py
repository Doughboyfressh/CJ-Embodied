"""Compare generator selection and provisional deployment on hidden continuations."""

import argparse
import itertools
import random
import subprocess
import tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from replay_search import ROOT, run
from evolution_trials import CUTS, RULES, forecast, lineage, paths, prepare, votes


def histories(fresh):
    # Exhaust each binary family, including short cycles. The first
    # sample informed the provisional rule. Keep the second separate.
    width = 12 if fresh else 10
    first = 20261214 if fresh else 0
    for bits in itertools.product("ps", repeat=width):
        yield "repeating", ("".join(bits) * 3)[:29]
    for seed in range(first, first + 2**width):
        rng = random.Random(seed)
        yield "independent", "".join(rng.choice(RULES) for _ in range(29))
        for alphabet in ("ps", RULES):
            # A different noisy recurrence for each seed. Its lag and
            # response are fixed before generating any of its outcomes.
            primary, fallback = rng.sample(range(1, 5), 2)
            delay = rng.choice((1, 2))
            seq = "".join(rng.choice(alphabet) for _ in range(6))
            while len(seq) < 29:
                missed = seq[-delay] != seq[-delay - primary]
                guess = seq[-fallback if missed else -primary]
                seq += rng.choice(alphabet) if rng.randrange(4) == 0 else guess
            yield "noisy" + str(len(alphabet)), seq


def check_native(program, log, report, past, revision):
    # The hidden 29th outcome never enters this journal. Recover every
    # root-to-leaf path from the masks of the serialized preorder tree.
    row = run(program, log, "--view", str(len(log)), "--audit")[-1].split("|")[-1]
    header, body = row.split(":evolve:")
    chosen, status, weights, programs, _ = body.split(":", 4)
    states = ("none", "outscored", "rejected", "retired", "active", "provisional")
    expected = [p["program"] for p in report["pilots"]] + [report["program"]]
    if (int(chosen) != report["chosen"] or states[int(status)] != report["status"]
            or list(map(int, weights.split(","))) != report["weights"]
            or [list(map(int, p.split(","))) for p in programs.split("/")] != expected):
        raise ValueError("Generator or deployment differs from independent fit")
    tree = [list(map(int, node.split(","))) for node in header.split(":")[10].split("/")]
    routes = [[x[1] for x in tree if len(x) > 1 and x[0] & (1 << j)] for j in range(4)]
    # This benchmark isolates the lag planner. A later evaluator can
    # intervene at the root, so check its emitted tree separately and
    # score the earlier recommendation using the independent enumeration.
    if ":representation:4:" in header or ":boundary:4:" in header or ":language:4:" in header:
        from replay_utility import check_grouped_tree
        earlier = ("active" in (report["status"], revision["status"]) or ":utility:4:" in header)
        check_grouped_tree(header, past, prepare(past)[3], report, earlier)
        return paths(tuple(report["weights"]))
    if ":utility:4:" in header:
        from utility_trials import DEPTHS, utility
        active = "active" in (revision["status"], report["status"])
        proposal = utility(past, report["trials"], report["weights"], active)
        if (proposal["status"] != "active" or routes[0][0] != proposal["input"]
                or list(map(len, routes)) != DEPTHS[proposal["input"]]):
            raise ValueError("Unverified utility intervention")
        return paths(tuple(report["weights"]))
    if routes != paths(tuple(report["weights"])):
        raise ValueError("Tree differs from independent enumeration")
    return routes


def compare(case):
    program, family, seq = case
    past, hidden = seq[:-1], RULES.index(seq[-1])
    log, _, _, examples = prepare(past)
    _, revision = forecast(RULES, past, CUTS, [i for i, _ in examples])
    report, _ = lineage(RULES, past, revision)
    fixed, _ = lineage(RULES, past, revision, fixed=0)
    routes = check_native(program, log, report, past, revision)

    def held(proposal):
        return sum(t["costs"][-1] for t in proposal["trials"] if t["phase"] == "validation")

    def cost(plan):
        return len(paths(tuple(plan["weights"]))[hidden])

    # Counterfactual deployment without the single-case sensitivity check.
    unguarded = cost(report)
    if report["status"] == "provisional":
        unguarded = len(paths(votes(RULES, past, report["lag"]))[hidden])

    return family, Counter(histories=1, nondefault=int(report["chosen"] != 0),
                           different=int(report["program"] != fixed["program"]),
                           held_fixed=held(fixed), held_selected=held(report),
                           active=int(report["status"] == "active"),
                           nested=int(report["status"] == "active" and len(report["program"]) == 5),
                           provisional=int(report["status"] == "provisional"),
                           previous=cost(revision), fixed=cost(fixed), unguarded=unguarded,
                           selected=len(routes[hidden]),
                           saved=int(len(routes[hidden]) < cost(revision)),
                           lost=int(len(routes[hidden]) > cost(revision)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fresh", action="store_true", help="use longer cycles and separate random seeds")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        program = Path(directory) / "planner"
        subprocess.run([ROOT / "origin.sh", "compile", ROOT / "cj/axiom.ori", program], check=True)
        totals = {}
        with ProcessPoolExecutor(4) as pool:
            cases = ((program, family, seq) for family, seq in histories(args.fresh))
            for family, row in pool.map(compare, cases, chunksize=16):
                totals.setdefault(family, Counter()).update(row)
        for family, total in totals.items():
            print(family, dict(total))


if __name__ == "__main__":
    main()
