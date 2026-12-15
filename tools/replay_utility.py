"""Score the learned evaluator before and after real observations."""

import argparse
import itertools
import random
import subprocess
import tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from replay_search import ROOT, run
from evolution_trials import CUTS, RULES, forecast, lineage, paths, prepare
from utility_trials import DEPTHS, schedules, utility

STATES = ("none", "outscored", "rejected", "retired", "active", "superseded")
PREVIOUS = "240c18b6423843fb0f858b050785d29d3b194d03"


def histories(start, count):
    # Two known relations with new seeds, then a broader family and a
    # negative control. Retain degenerate patterns and unsuccessful fits.
    probes = list(itertools.product(range(1, 5), range(1, 4)))
    gates = [m for m in range(16) if m not in (0, 3, 5, 10, 12, 15)]
    for seed in range(start, start + count):
        yield "xor", schedules(seed)[:29]
        yield "and", schedules(seed, conjunction=True)[:29]
        rng = random.Random(seed)
        a, b = rng.sample(probes, 2)
        table = rng.choice(gates)
        special = rng.choice("ps")
        seq = "".join(rng.choices(RULES, k=4))
        while len(seq) < 29:
            left, right = (int(CUTS[seq[-lag]] <= x) for lag, x in (a, b))
            hit = table & (1 << (2 * left + right))
            seq += special if hit else rng.choice(RULES.replace(special, ""))
        yield "mixed", seq
        yield "independent", "".join(random.Random(seed).choices(RULES, k=29))


def audit(program, log, view):
    rows = run(program, log, "--view", str(view), "--audit")
    can_save = rows[-3].split("|")[10] == "1"
    return can_save, rows[-1].split("|")[-1]


def follow(program, log, value, key, root):
    """Supply only the asked-for observation, re-plan and check the saved rule."""
    view = len(log)
    remaining = RULES
    identified = None
    journal = log.copy()
    x = root
    for n in range(1, 5):
        y = value(key, x)
        journal.append(f"teach w {x} {y}")
        remaining = "".join(k for k in remaining if value(k, x) == y)
        if len(remaining) == 1 and identified is None:
            identified = n
        learn, challenge = audit(program, journal, view)
        if learn:
            if remaining != key:
                raise ValueError("Ambiguous solution gained permission")
            solved = journal + [log[-1], f"learn {len(journal) + 1}"]
            probes = (5, 6, 7)
            if any(f"teach w {z} {value(key, z)}" in journal for z in probes):
                raise ValueError("Application check was observed")
            rows = run(program, solved + [f"apply {len(solved)} {z}" for z in probes])
            for row, z in zip(rows[-3:], probes):
                if row.split("|")[3:7] != ["value", "w", str(z), str(value(key, z))]:
                    raise ValueError("Incorrect saved rule")
            return identified, n
        x = int(challenge.split(":")[1])
    raise ValueError("Unsolved schedule")


def check_grouped_tree(header, past, examples, evo=None, earlier=False):
    """Verify a later representation without crediting it to an older learner."""
    if ":language:4:" in header:
        from language_trials import forecast as replacement
        marker = ":language:4:"
        # The independent replay also checks that neither earlier model fit.
        report = replacement(past, examples)[0]
        model = report["program"]
        if earlier or report["status"] != "active":
            raise ValueError("Unverified language intervention")
        fields = [len(model["outputs"]), *model["classes"], *model["events"], *model["outputs"],
                  *itertools.chain(*model["transitions"]), report["state"]]
        if header.split(marker)[1].split(":")[1] != ",".join(map(str, fields)):
            raise ValueError("Unexpected machine or hidden state")
    else:
        from representation_trials import oracle
        report = oracle(past, examples, RULES, evo["trials"], evo["weights"], earlier)
        marker = ":representation:4:"
        if ":boundary:4:" in header:
            from boundary_trials import oracle as wider
            marker = ":boundary:4:"
            report = wider(past, examples, evo["trials"], report["weights"], earlier,
                           blocked=report["program"] is not None)
    weights = list(map(int, header.split(marker)[1].split(":")[0].split(",")))
    tree = [list(map(int, node.split(","))) for node in header.split(":")[10].split("/")]
    routes = [[x[1] for x in tree if len(x) > 1 and x[0] & (1 << j)] for j in range(4)]
    if (report["status"] != "active" or weights != report["weights"]
            or routes != paths(tuple(weights)) or int(header.split(":")[1]) != routes[0][0]):
        raise ValueError("Unverified representation intervention")


def compare(case):
    current, previous, family, seq = case
    past, key = seq[:-1], seq[-1]
    log, _, value, examples = prepare(past)
    _, revision = forecast(RULES, past, CUTS, [i for i, _ in examples])
    evo, _ = lineage(RULES, past, revision)
    control = paths(tuple(evo["weights"]))
    superseded = "active" in (evo["status"], revision["status"])
    ref = utility(past, evo["trials"], evo["weights"], superseded)
    learn, row = audit(current, log, len(log))
    header, section = row.split(":utility:")
    code, weights, law, _ = section.split(":", 3)
    active = ref["status"] == "active"
    root = ref["input"] if active else control[0][0]
    grouped = ":representation:4:" in header or ":boundary:4:" in header or ":language:4:" in header
    if grouped:
        check_grouped_tree(header, past, examples, evo, superseded or active)
    if (learn or (not grouped and int(header.split(":")[1]) != root) or STATES[int(code)] != ref["status"]
            or list(map(int, weights.split(","))) != ref["weights"]):
        raise ValueError("Native plan differs from independent evaluation")
    program = ref["program"]
    encoded = "-"
    if program:
        probes = [v for p in program["probes"] for v in (p["lag"], p["input"])]
        encoded = ",".join(map(str, [*probes, program["alternative"], *program["counts"],
                                     *program["savings"], *program["coefficients"],
                                     program["denominator"], ref["input"]]))
    if law != encoded:
        raise ValueError("Learned formula differs from independent fit")
    old = list(map(len, control))
    now = DEPTHS[root] if active else old
    tree = [list(map(int, node.split(","))) for node in header.split(":")[10].split("/")]
    if not grouped and [sum(len(node) > 1 and bool(node[0] & (1 << i))
                            for node in tree) for i in range(4)] != now:
        raise ValueError("Unexpected path lengths")
    i = RULES.index(key)
    counts = Counter(histories=1, fitted=int(bool(program)), active=int(active),
                     changed=int(root != control[0][0]), previous=old[i], selected=now[i],
                     cheaper=int(now[i] < old[i]), dearer=int(now[i] > old[i]),
                     all_previous=sum(old), all_selected=sum(now))
    if active:
        # Signs in context order 00, 01, 10, 11 identify the learned
        # decision even when two equations have different magnitudes.
        signs = "".join("+" if x > 0 else "-" for x in program["savings"])
        counts[f"route_{signs}"] += 1
    # Compare both executables on every activation, including unchanged
    # first questions. Score the generated continuation alongside
    # each of the three counterfactual continuations on independent copies.
    if active and previous is not None:
        allowed, before = audit(previous, log, len(log))
        old_root = int(before.split(":")[1])
        if allowed or old_root != control[0][0]:
            raise ValueError("Previous planner disagrees with the control")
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
    parser.add_argument("--start", type=int, default=81100)
    parser.add_argument("--count", type=int, default=1024, help="histories per family")
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--frozen", action="store_true", help="skip live comparisons with the prior commit")
    args = parser.parse_args()
    if args.count < 1:
        parser.error("count must be positive")
    with tempfile.TemporaryDirectory() as work:
        def compile_origin(source, name):
            binary = Path(work) / name
            subprocess.run([ROOT / "origin.sh", "compile", source, binary], check=True)
            return binary

        current = compile_origin(ROOT / "cj/axiom.ori", "current")
        previous = None
        if not args.frozen:
            src = Path(work) / "previous.ori"
            src.write_bytes(subprocess.check_output(["git", "show", f"{PREVIOUS}:cj/axiom.ori"], cwd=ROOT))
            previous = compile_origin(src, "previous")
        totals = {}
        with ProcessPoolExecutor(args.jobs) as pool:
            cases = ((current, previous, family, seq) for family, seq in histories(args.start, args.count))
            for family, row in pool.map(compare, cases, chunksize=8):
                totals.setdefault(family, Counter()).update(row)
        for family, total in totals.items():
            print(family, dict(total))


if __name__ == "__main__":
    main()
