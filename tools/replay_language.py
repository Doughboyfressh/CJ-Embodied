"""Compare the learned action with the preceding release, including unseen continuations."""

import argparse
import random
import subprocess
import tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import chain
from pathlib import Path

from replay_boundary import ROOT, RULES, STATES, audit, check_plan, follow, paths, prepare
from language_trials import CODES, forecast
from cj import engine
from cj.algebra import describe, experiment

PREVIOUS = "eb1bb0875e1353b4f37bf96575c88752fdb858a1"


def generator(rng, m):
    """Draw a strongly connected teacher with m distinguishable states."""
    while True:
        outputs = rng.choices(range(2), k=m)
        edges = [rng.choices(range(m), k=2) for _ in range(m)]
        if len(set(outputs)) < 2:
            continue
        # Refine blocks by observable future behavior.
        labels = outputs
        for _ in range(m - 2):
            labels = [(labels[q], labels[a], labels[b]) for q, (a, b) in enumerate(edges)]
        if len(set(labels)) != m:
            continue
        for start in range(m):
            reached = [start]
            for q in reached:
                for dest in edges[q]:
                    if dest not in reached:
                        reached.append(dest)
            if len(reached) != m:
                break
        else:
            return outputs, edges


def teacher(size, seed):
    """Sample the process first. Never condition on model fit or search success."""
    rng = random.Random(seed)
    if not size:
        return "".join(rng.choices(RULES, k=29)), None, None
    classes = rng.choice(CODES)
    groups = [[k for k, c in zip(RULES, classes) if c == y] for y in range(2)]
    outputs, edges = generator(rng, size)
    q, seq, order = 0, "", []
    for x in rng.choices(range(2), k=29):
        if q not in order:
            order.append(q)
        y = outputs[q]
        seq += groups[y][x]
        q = edges[q][x]
    # Compare up to a renaming of states. The teacher is strongly connected.
    for q in order:
        for dest in edges[q]:
            if dest not in order:
                order.append(dest)
    truth = (list(classes), [outputs[i] for i in order], [[order.index(j) for j in edges[i]] for i in order])
    return seq, truth, groups[1 - y][x]


def costs(wire, report, override):
    """Verify the selected model, predictions and the actual native decision tree."""
    header, fields = wire.split(":language:")
    status, weights, encoded = fields.split(":boundary:")[0].split(":")
    model = "-"
    p = report["program"]
    if p:
        values = [len(p["outputs"]), *p["classes"], *p["events"], *p["outputs"],
                  *chain.from_iterable(p["transitions"]), report["state"]]
        model = ",".join(map(str, values))
    if (status != str(STATES.index(report["status"])) or encoded != model
            or weights != ",".join(map(str, report["weights"]))):
        raise ValueError("Native action disagrees with exhaustive enumeration")
    if override is not None:
        # The caller verifies this tree is identical to the prior release.
        if report["status"] == "active":
            raise ValueError("Earlier active intervention lost priority")
        return None
    nodes = [n.split(",") for n in header.split(":")[10].split("/")]
    actual = [[int(n[1]) for n in nodes if len(n) > 1 and int(n[0]) & (1 << i)] for i in range(4)]
    if actual != paths(tuple(report["weights"])) or int(header.split(":")[1]) != actual[0][0]:
        raise ValueError("Incorrect search under learned action")
    return list(map(len, actual))


def suffix_control(model, past, n, fallback):
    """Give the same machine the last n raw solutions, with no earlier state."""
    outputs, edges = model["outputs"], model["transitions"]
    states = set(range(len(outputs)))
    for k in past[-n:]:
        candidate = RULES.index(k)
        y, x = model["classes"][candidate], model["events"][candidate]
        states = {edges[q][x] for q in states if outputs[q] == y}
    if not states:
        raise ValueError("An active rule contradicts a past solution")
    labels = {outputs[q] for q in states}
    if len(labels) > 1:
        return fallback, True
    weights = tuple(5 if y in labels else 1 for y in model["classes"])
    return list(map(len, paths(weights))), False


def paired_trial(model, past, design, truth):
    """Run a predeclared pair against the hidden process. Failure of either counts."""
    groups, outputs, edges = truth
    real = [[i for i, c in enumerate(groups, 1) if c == bit] for bit in (0, 1)]
    state = 0
    for k in past:
        label = RULES.index(k) + 1
        state = edges[state][real[outputs[state]].index(label)]
    branches = []
    for first, prediction in zip(design["choices"], design["predictions"]):
        q, observed = state, []
        planned = [first] + design["suffix"]
        for candidate in planned:
            # The event selects a member within the TEACHER's actual group.
            # Never feed the predicted group or a simulated lesson to CJ.
            x = model["events"][candidate - 1]
            observed.append(real[outputs[q]][x])
            q = edges[q][x]
        expected = [i for i, y in enumerate(model["classes"], 1) if y == prediction]
        if observed != planned or real[outputs[q]] != expected:
            return Counter(pairs=1)
        branches.append(past + "".join(RULES[i - 1] for i in observed))

    # A mathematically successful pair can still cost too much. Check the
    # actual retirement decisions at the end of both independent journals.
    questions = []
    for branch in branches:
        log, _, _, examples = prepare(branch, ask_first=True)
        view = log.index("predict w 2") + 1
        before = engine.run(log[:examples[27][0]], view=view, audit=True)[-1]["strategy"]
        if before["algebra"]["experiment"] != design:
            raise ValueError("The unseen continuation changed the proposed experiment")
        plan = engine.run(log, view=view, audit=True)[-1]["strategy"]
        if plan["language"]["status"] == "active":
            questions.append(plan["tree"]["input"])
    return Counter(pairs=1, confirmed=1, both_active=int(len(questions) == 2),
                   different_questions=int(len(set(questions)) == 2))


def measure(case):
    current, previous, size, seed, live = case
    sequence, truth, switched = teacher(size, seed)
    past = sequence[:28]
    log, _, value, examples = prepare(past)
    report, prior, _, utility = forecast(past, examples)
    override = utility["input"] if utility["status"] == "active" else None
    allowed, wire = audit(current, log, len(log))
    earlier, before = audit(previous, log, len(log))
    if allowed or earlier or wire.split(":boundary:")[1] != before.split(":boundary:")[1]:
        raise ValueError("Changed earlier evidence, recommendation, or permission")
    old = check_plan(before, prior, override)
    new = costs(wire, report, override)
    active = report["status"] == "active"
    if not active and wire.split(":language:")[0] != before.split(":boundary:")[0]:
        raise ValueError("Inactive proposal changed the search")
    if new is None:
        new = old

    # Reveal the 29th solution only after freezing both plans.
    key = sequence[28]
    i = RULES.index(key)
    counts = Counter(histories=1, fitted=int(bool(report["program"])), active=int(active),
                     old=old[i], new=new[i], cheaper=int(old[i] > new[i]), dearer=int(old[i] < new[i]))
    if not active:
        return counts

    p = report["program"]
    hit = i + 1 in report["members"]
    algebra = describe(p, [RULES.index(k) + 1 for k in past])
    counts["hit"] = int(hit)
    counts["exact"] = int((p["classes"], p["outputs"], p["transitions"]) == truth)
    counts["unbounded"] = int(algebra["memory"]["limit"] is None)
    counts["noncommuting"] = int(not algebra["commute"])
    counts["active_old"], counts["active_new"] = old[i], new[i]
    counts["all_old"], counts["all_new"] = sum(old), sum(new)
    for width in (1, 6, 12):
        control, unsure = suffix_control(p, past, width, old)
        counts[f"window_{width}"] = control[i]
        counts[f"ambiguous_{width}"] = int(unsure)
    design = experiment(p, report["state"])
    if design and truth is not None:
        counts.update(paired_trial(p, past, design, truth))
    if switched is not None:
        j = RULES.index(switched)
        counts["switch_old"], counts["switch_new"] = old[j], new[j]
    if live:
        for name, binary, output in (("old", previous, before), ("new", current, wire)):
            root = int(output.split(":")[1])
            for k in RULES:
                found, saved = follow(binary, log, value, k, root)
                counts["all_saved_" + name] += saved
                if k == key:
                    counts["found_" + name] += found
                    counts["saved_" + name] += saved
                if k == switched:
                    counts["switch_saved_" + name] += saved
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=121000)
    parser.add_argument("--count", type=int, default=1024, help="histories per family")
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--frozen", action="store_true", help="skip follow-up measurements")
    args = parser.parse_args()
    if min(args.count, args.jobs) < 1:
        parser.error("count and jobs must be positive")
    with tempfile.TemporaryDirectory() as tmp:
        current, previous = Path(tmp) / "current", Path(tmp) / "previous"
        source = Path(tmp) / "previous.ori"
        source.write_bytes(subprocess.check_output(["git", "show", f"{PREVIOUS}:cj/axiom.ori"], cwd=ROOT))
        for src, binary in ((source, previous), (ROOT / "cj/axiom.ori", current)):
            subprocess.run([ROOT / "origin.sh", "compile", src, binary], check=True)
        totals = Counter()
        with ProcessPoolExecutor(args.jobs) as pool:
            for m in (2, 3, 4, 5, 0):
                cases = ((current, previous, m, seed, not args.frozen)
                         for seed in range(args.start, args.start + args.count))
                results = Counter()
                for row in pool.map(measure, cases, chunksize=8):
                    results.update(row)
                print(m or "independent", dict(results), flush=True)
                totals.update(results)
        print("total", dict(totals))


if __name__ == "__main__":
    main()
