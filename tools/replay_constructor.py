"""Transfer learned update words beyond their original event and state counts."""

import argparse
import itertools
import random
import subprocess
import tempfile
from collections import Counter, deque
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from replay_boundary import check_plan
from replay_language import ROOT, RULES, STATES, audit, costs, follow, paths, prepare, teacher
from constructor_trials import forecast, language
from cj import constructor, constructor_probe, engine

PREVIOUS = "727d9b7e8a14cfb8a779846731afeffccce6223a"
FAMILIES = ("short", "long", "outside", "ordinary", "independent")


def sources(start, count):
    """Select only on the first 18 observations. Keep misidentified sources."""
    chosen = 0
    for seed in itertools.count(start):
        size = 3 + seed % 2
        seq, truth, _ = teacher(size, seed)
        prefix = seq[:18]
        labels = [RULES.index(c) for c in prefix]
        if len(language.hypotheses(labels, range(18))) != 1:
            continue
        ids = [i + 1 for i in labels]
        if engine._fit_representation(ids, 4) or engine._fit_boundary(ids, 4, range(18)):
            continue
        yield seed, prefix, truth
        chosen += 1
        if chosen == count:
            break


def apply(word, h, x):
    # Compose right-to-left by substituting the image of each input.
    result = tuple(range(len(h)))
    for letter in reversed(word):
        result = tuple(result[q] for q in (x if letter == "X" else h))
    return result


def continuation(seed, prefix, truth, family):
    """Use the hidden teacher's actual action, even when CJ inferred a different one."""
    classes, outputs, transitions = truth
    groups = ["".join(c for c, y in zip(RULES, classes) if y == bit) for bit in (0, 1)]
    rng = random.Random(seed + 300000)
    if family == "independent":
        return prefix + "".join(rng.choices(RULES, k=19)), None
    if family == "ordinary":
        word = "HX"
    else:
        low, high = {"short": (2, 4), "long": (5, 7), "outside": (8, 12)}[family]
        length = rng.randint(low, high)
        while True:
            word = "".join(rng.choices("HX", k=length))
            if set(word) == {"H", "X"} and word != "HX":
                break
    maps = list(zip(*transitions))
    h = tuple(range(len(outputs)))
    for c in prefix[:17]:
        event = groups[classes[RULES.index(c)]].index(c)
        h = apply("HX", h, maps[event])
    # Share the event draws across every structured continuation of a prefix.
    seq = prefix
    for choice in random.Random(seed + 600000).choices(range(2), k=19):
        event = groups[classes[RULES.index(seq[-1])]].index(seq[-1])
        h = apply(word, h, maps[event])
        seq += groups[outputs[h[0]]][choice]
    return seq, word


def challenge(seed, size):
    """A new three-event, three-output action, chosen independently of success."""
    rng = random.Random(f"challenge:{seed}:{size}")
    outputs = list(range(3)) + rng.choices(range(3), k=size - 3)
    rng.shuffle(outputs)
    if size == 5:
        maps = [rng.sample(range(size), size) for _ in range(3)]
    else:
        maps = [rng.choices(range(size), k=size) for _ in range(3)]
    return outputs, list(zip(*maps))


def agrees(compiled, word, outputs, table):
    """Compare every event sequence via reachable pairs, without a horizon."""
    events = list(zip(*table))
    pending = deque([(0, tuple(range(len(outputs))))])
    seen = set(pending)
    while pending:
        q, h = pending.popleft()
        if compiled["outputs"][q] != outputs[h[0]]:
            return False
        for e, x in enumerate(events):
            pair = compiled["transitions"][q][e], apply(word, h, x)
            if pair not in seen:
                pending.append(pair)
                seen.add(pair)
    return True


def transfer(seed, learned, hidden):
    """No example from either new table may influence the update word."""
    def observe(outputs, table, events):
        h = tuple(range(len(outputs)))
        for e in events:
            h = apply(hidden, h, tuple(row[e] for row in table))
        return outputs[h[0]]

    probe = constructor_probe.identify(learned, observe)
    result = Counter(probes=probe["queries"], identified=int(probe["word"] == hidden),
                     recovered=int(probe["stop"] == "recovered"))
    for size in (4, 5):
        outputs, table = challenge(seed, size)
        for name, word in (("learned", learned), ("ordinary", "HX"),
                           ("frequent", "HXX"), ("probed", probe["word"])):
            if word is None:
                continue
            graph = constructor.build(word, outputs, table)
            result[f"{name}_{size}"] = int(agrees(graph, hidden, outputs, table))
        result["transfers"] += 1
    return result


def verify(wire, before, report, previous):
    header, section = wire.split(":constructor:")
    fields, old = section.split(":language:")
    if old != before.split(":language:")[1]:
        raise ValueError("Earlier reviews changed")
    model = report["program"]
    encoded = "-"
    if model:
        p = model["source"]
        code = int("1" + model["word"].translate(str.maketrans("HX", "01")), 2)
        data = [len(p["outputs"]), *p["classes"], *p["events"], *p["outputs"],
                *itertools.chain(*p["transitions"]), code, *report["map"]]
        encoded = ",".join(map(str, data))
    if fields.split(":") != [str(STATES.index(report["status"])),
                             ",".join(map(str, report["weights"])), encoded]:
        raise ValueError("Update program or deployment differs from independent enumeration")
    if report["status"] != "active":
        if header != before.split(":language:")[0]:
            raise ValueError("Inactive update changed a question")
        return previous
    nodes = [node.split(",") for node in header.split(":")[10].split("/")]
    actual = [[int(node[1]) for node in nodes if len(node) > 1 and int(node[0]) & (1 << i)]
              for i in range(4)]
    if actual != paths(tuple(report["weights"])) or int(header.split(":")[1]) != actual[0][0]:
        raise ValueError("Incorrect search with generated language")
    return list(map(len, actual))


def measure(case):
    current, previous, sample, family, live = case
    seed, prefix, truth = sample
    seq, hidden = continuation(*sample, family)
    past = seq[:36]
    log, _, value, examples = prepare(past)
    report, prior, boundary, _, utility = forecast(past, examples)
    allowed, wire = audit(current, log, len(log))
    earlier, before = audit(previous, log, len(log))
    if allowed or earlier:
        raise ValueError("No solution has been identified yet")
    override = utility["input"] if utility["status"] == "active" else None
    old = costs(before, prior, override)
    if old is None:
        old = check_plan(before, boundary, override)
    new = verify(wire, before, report, old)
    # Only now score the withheld solution.
    target = RULES.index(seq[36])
    model = report["program"]
    active = report["status"] == "active"
    result = Counter(histories=1, fitted=int(bool(model)), active=int(active),
                     old=old[target], new=new[target], cheaper=int(old[target] > new[target]),
                     dearer=int(old[target] < new[target]))
    if not active:
        return family, result
    result["correct"] = int(target + 1 in report["members"])
    result["exact_word"] = int(model["word"] == hidden)
    strategy = engine.run(log, view=len(log), audit=True)[-1]["strategy"]
    if strategy["constructor"] != report:
        raise ValueError("Journal replay disagrees with independent enumeration")
    action = strategy["construction"]
    result["larger"] = int(len(action["outputs"]) > 4)
    result["required"] = int(len(action["evidence"]["positions"]) > 4)
    result["reuses_history"] = int(model["word"].count("H") > 1)
    result["frequent_word"] = int(model["word"] == "HXX")
    result["old_active"] = old[target]
    result["new_active"] = new[target]
    result["all_old"], result["all_new"] = sum(old), sum(new)
    if hidden is not None:
        scores = transfer(seed, model["word"], hidden)
        result.update(scores)
        if result["reuses_history"]:
            result["reuse_wins"] = scores["learned_4"] + scores["learned_5"]
    if live:
        for name, binary, output in (("old", previous, before), ("new", current, wire)):
            root = int(output.split(":")[1])
            for k in RULES:
                found, saved = follow(binary, log, value, k, root)
                result["all_saved_" + name] += saved
                if k == seq[36]:
                    result["found_" + name] += found
                    result["saved_" + name] += saved
    return family, result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=220000)
    parser.add_argument("--count", type=int, default=512, help="eligible source prefixes")
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--frozen", action="store_true", help="skip observations through saving")
    args = parser.parse_args()
    if min(args.count, args.jobs) < 1:
        parser.error("count and jobs must be positive")
    samples = list(sources(args.start, args.count))
    print("Sources screened", samples[-1][0] - args.start + 1, flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        current, previous = Path(tmp) / "current", Path(tmp) / "previous"
        source = Path(tmp) / "previous.ori"
        source.write_bytes(subprocess.check_output(["git", "show", f"{PREVIOUS}:cj/axiom.ori"], cwd=ROOT))
        for src, binary in ((source, previous), (ROOT / "cj/axiom.ori", current)):
            subprocess.run([ROOT / "origin.sh", "compile", src, binary], check=True)
        totals = Counter()
        with ProcessPoolExecutor(args.jobs) as pool:
            for family in FAMILIES:
                cases = ((current, previous, sample, family, not args.frozen) for sample in samples)
                scores = Counter()
                for _, row in pool.map(measure, cases, chunksize=8):
                    scores.update(row)
                print(family, dict(scores), flush=True)
                totals.update(scores)
        print("total", dict(totals))


if __name__ == "__main__":
    main()
