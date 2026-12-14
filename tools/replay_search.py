"""Exhaustively replay a native Origin planner on the periodic search trials."""

import argparse
import itertools
import subprocess
import sys
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from revision_trials import RULES, prepare


def run(program, log, *options):
    if len(log) > 256:
        raise ValueError("Journal exceeds the engine limit")
    data = ("\n".join(log) + "\n").encode("ascii")
    result = subprocess.check_output([program, "--engine", *options], input=data, timeout=60)
    return result.decode("ascii").splitlines()


def replay(program, past, hidden):
    log, cuts, outcome, _, _ = prepare(past, 0)
    view = len(log)
    costs = {}

    def follow(journal, remaining):
        # Share the journal only until two possible outputs diverge.
        # Never send a hidden label, the motif or its length to Origin.
        if len(remaining) == 1:
            cut = cuts[remaining]
            probes = (cut - 1, cut + 1)
            if any(c.startswith(f"teach w {x} ") for c in journal for x in probes):
                raise ValueError("Application probe was already measured")
            solved = journal + [log[-1], f"learn {len(journal) + 1}"]
            results = run(program, solved + [f"apply {len(solved)} {x}" for x in probes])
            for row, x in zip(results[-2:], probes):
                fields = row.split("|")
                if fields[3:7] != ["value", "w", str(x), str(outcome(remaining, x))]:
                    raise ValueError("Incorrect saved solution")
            costs[remaining] = len(journal) - view
            return

        rows = run(program, journal, "--view", str(view), "--audit")
        if rows[-3].split("|")[9:11] != ["0", "0"]:
            raise ValueError("Unresolved prediction gained permissions")
        name, token, *_ = rows[-1].split("|")[-1].split(":")
        x = int(token)
        groups = {}
        for key in remaining:
            y = outcome(key, x)
            groups[y] = groups.get(y, "") + key
        if name != "w" or len(groups) != 2:
            raise ValueError("Question does not separate the remaining switches")
        for y, group in groups.items():
            follow(journal + [f"teach w {x} {y}"], group)

    follow(log, RULES)
    opposite = "s" if hidden == "p" else "p"
    return Counter(histories=1, continued=costs[hidden], reversed=costs[opposite],
                   all_four=sum(costs.values()), probes=2 * len(costs))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "cj/axiom.ori")
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--length", type=int, choices=range(1, 11), nargs="+", default=[6, 9])
    options = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        program = Path(directory) / "planner"
        subprocess.run([ROOT / "origin.sh", "compile", options.source, program], check=True)
        with ThreadPoolExecutor(options.jobs) as pool:
            for width in options.length:
                sequences = ("".join(bits) * (28 // width + 1)
                             for bits in itertools.product("ps", repeat=width))
                cases = ((s[:k], s[k]) for s in sequences for k in range(20, 28))
                totals = Counter()
                for result in pool.map(lambda case: replay(program, *case), cases):
                    totals.update(result)
                print(f"Length {width}", dict(totals), flush=True)


if __name__ == "__main__":
    main()
