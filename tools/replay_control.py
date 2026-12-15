"""Can binary table experiments recover an unknown switching mechanism?"""

import argparse
import random
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

from replay_constructor import apply, challenge, engine, prepare
from cj import constructor_control


def generator(seed, size):
    """Reachable graphs. A small vocabulary encourages states that look alike."""
    rng = random.Random(f"controller:{seed}:{size}")
    while True:
        edges = [rng.choices(range(size), k=2) for _ in range(size)]
        seen = [0]
        for i in seen:
            for j in edges[i]:
                if j not in seen:
                    seen.append(j)
        if size == len(seen):
            break
    # Up to eight event copies, with one occurrence of history. This keeps
    # even a six-step expansion within the 64-symbol observation budget.
    count = rng.randint(7, 8)
    left = rng.randint(0, count)
    vocabulary = ["XH", "HX", "X" * left + "H" + "X" * (count - left)]
    words = [rng.choices(vocabulary, k=2) for _ in range(size)]
    words[0] = ["XH", "XH"]
    return dict(words=words, transitions=edges)


def agrees(left, right, *, instructions):
    """Compare reachable pairs of controllers or compiled action tables."""
    pending = [(0, 0)]
    seen = set(pending)
    key = "words" if instructions else "outputs"
    for a, b in pending:
        if left[key][a] != right[key][b]:
            return False
        for pair in zip(left["transitions"][a], right["transitions"][b]):
            if pair not in seen:
                seen.add(pair)
                pending.append(pair)
    return True


def trial(case):
    word, size, seed, extend_to = case
    hidden = generator(seed, size)
    calls = 0

    def observe(outputs, table, h, events):
        nonlocal calls
        calls += 1
        state = 0
        for e in events:
            h = apply(hidden["words"][state][e], h, tuple(row[e] for row in table))
            state = hidden["transitions"][state][e]
        return outputs[h[0]]

    program = constructor_control.discover(word, observe, extend_to=extend_to)
    fixed = dict(words=[[word, word]], transitions=[[0, 0]])
    result = Counter(histories=1, calls=calls, fit=int(bool(program)))
    if program:
        result["depth_" + str(program["depth"])] += 1
        check = constructor_control.validate(program, observe)
        result[check["status"]] += 1
        result["checks"] = check["queries"]
        if calls != program["queries"] + check["queries"]:
            raise ValueError("Inconsistent probe count")
    outputs, table = challenge(seed, 5)
    # Two permutation events give at most 120 maps per controller node.
    table = [row[:2] for row in table]

    def compile_graph(model):
        return constructor_control.build(model, outputs, table, limit=120 * size)

    target = compile_graph(hidden)
    result["fixed"] = int(agrees(fixed, hidden, instructions=True))
    result["fixed_transfer"] = int(agrees(compile_graph(fixed), target, instructions=False))
    if program:
        if len(program["words"]) > size:
            raise ValueError("Excess controller states")
        exact = agrees(program, hidden, instructions=True)
        result["exact"] = int(exact)
        result["verified_exact"] = int(exact and check["status"] == "passed")
        result["long_exact"] = int(exact and any(len(w) > 7 for row in program["words"] for w in row))
        result["transfer"] = int(agrees(compile_graph(program), target, instructions=False))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--count", type=int, default=64)
    parser.add_argument("--start", type=int, default=480000)
    parser.add_argument("--extend-to", type=int, choices=(6, 7, 8), default=6,
                        help="probe deeper only if no consistent graph was found")
    args = parser.parse_args()
    if min(args.jobs, args.count) < 1:
        parser.error("jobs and count must be positive")
    log = prepare("qrrpqrppsqrppsqsspspqpqpprqqqsprppqq")[0]
    proposal = engine.run(log, view=len(log), audit=True)[-1]["strategy"]["constructor"]
    if proposal["status"] != "active" or proposal["program"]["word"] != "XH":
        raise ValueError("The initial word must come from a verified live review")
    total = Counter()
    with ProcessPoolExecutor(args.jobs) as pool:
        for size in (1, 2, 4, 8, 12):
            cases = [(proposal["program"]["word"], size, args.start + i, args.extend_to) for i in range(args.count)]
            scores = Counter()
            for row in pool.map(trial, cases):
                scores.update(row)
            total.update(scores)
            print(size, dict(scores), flush=True)
    print("total", dict(total))


if __name__ == "__main__":
    main()
