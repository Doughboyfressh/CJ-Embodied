"""Realize a verified word on a table of actions, independent of journal replay."""


class ConstructionLimit(ValueError):
    """The full set of transformations did not fit the exploration budget."""


def build(word, outputs, transitions, seed=None, *, limit=256):
    """Compile an update word on a finite action. The result is another action.

    A state of the new action is an entire map of the old states. This
    construction never sees a target sequence, fit score or question tree.
    It also works with more than two event and output symbols. Labels are
    single digits so that probe words and signatures remain unambiguous.
    """
    width = len(transitions[0]) if transitions else 0
    return compile_updates([[word] * width], [[0] * width],
                           outputs, transitions, seed, limit=limit)


def compile_updates(words, control, outputs, transitions, seed=None, *, limit=256):
    """A controller selects an instruction and a successor for each event.

    A fixed word is the one-state case. Multiple control states may share
    the same map, so both components participate in reachability.
    """
    n = len(outputs)
    if not (1 <= n <= 256 and len(transitions) == n and 1 <= len(transitions[0]) <= 10):
        raise ValueError("Invalid state or event count")
    width = len(transitions[0])
    if (any(type(y) is not int or y not in range(10) for y in outputs)
            or any(len(row) != width for row in transitions)
            or any(type(q) is not int or q not in range(n) for row in transitions for q in row)):
        raise ValueError("Invalid action table")
    if (not words or len(words) != len(control)
            or any(len(row) != width for row in (*words, *control))
            or any(type(q) is not int or q not in range(len(words)) for row in control for q in row)
            or any(not isinstance(w, str) or not 2 <= len(w) <= 64 or set(w) != {"H", "X"}
                   for row in words for w in row)):
        raise ValueError("Invalid update program")
    identity = tuple(range(n))
    first = identity if seed is None else tuple(seed)
    if len(first) != n or any(type(q) is not int or q not in range(n) for q in first):
        raise ValueError("Invalid starting map")
    if type(limit) is not int or limit < 1:
        raise ValueError("Expected a positive map budget")

    events = list(zip(*transitions))
    states, index, edges = [(0, first)], {(0, first): 0}, []
    for node, history in states:
        row = []
        for e, event in enumerate(events):
            result = identity
            for letter in words[node][e]:
                transform = history if letter == "H" else event
                result = tuple(transform[i] for i in result)
            successor = control[node][e], result
            if successor not in index:
                if len(states) >= limit:
                    raise ConstructionLimit("Incomplete action exceeds the map budget")
                index[successor] = len(states)
                states.append(successor)
            row.append(index[successor])
        edges.append(row)

    # Keep an experiment only when it splits a previously indistinguishable
    # block. Prepending each possible event to every retained experiment
    # gives a complete test: stability implies agreement on every suffix.
    maps = [h for _, h in states]
    probes = [""]
    signatures = [str(outputs[h[0]]) for h in maps]
    count = len(set(signatures))
    for column, probe in enumerate(probes):
        for event in range(width):
            if count == len(maps):
                break
            refined = [s + signatures[row[event]][column] for s, row in zip(signatures, edges)]
            distinct = len(set(refined))
            if distinct > count:
                probes.append(str(event) + probe)
                signatures, count = refined, distinct

    classes = {s: i for i, s in enumerate(dict.fromkeys(signatures))}
    blocks = [classes[s] for s in signatures]
    reduced = [None] * count
    for block, row in zip(blocks, edges):
        destinations = [blocks[i] for i in row]
        if reduced[block] is not None and reduced[block] != destinations:
            raise ValueError("Unstable action quotient")
        reduced[block] = destinations
    machine = dict(seed=list(first), maps=list(map(list, maps)), blocks=blocks,
                   outputs=[int(s[0]) for s in classes], transitions=reduced,
                   probes=probes, signatures=list(classes))
    if len(words) > 1:
        machine["nodes"] = [q for q, _ in states]
    return machine


def describe(program, current, prefix):
    """Reconstruct the generator seed from the 17 witnessed source events."""
    source = program["source"]
    seed = list(range(len(source["outputs"])))
    for candidate in prefix:
        x = source["events"][candidate - 1]
        seed = [source["transitions"][q][x] for q in seed]
    result = build(program["word"], source["outputs"], source["transitions"], seed)
    result["current"] = result["blocks"][result["maps"].index(current)]
    return result


def generations(word, first, *, depth=6, limit=256):
    """Feed each reduced action back to the learned compiler, without fitting.

    The first action starts with its observed seed. Every later action
    starts from the identity on the preceding machine. The stop reason is
    explicit. A partial exploration cannot supply a new action.
    """
    if type(depth) is not int or depth < 1:
        raise ValueError("Expected a positive generation budget")
    if type(limit) is not int or limit < 1:
        raise ValueError("Expected a positive map budget")
    machine = first
    seen, sizes = {}, []
    while True:
        key = tuple(machine["outputs"]), tuple(map(tuple, machine["transitions"]))
        sizes.append(len(key[0]))
        if key in seen:
            return dict(sizes=sizes, stop="repeat", repeat=seen[key])
        if len(sizes) >= depth:
            return dict(sizes=sizes, stop="depth", repeat=None)
        seen[key] = len(sizes) - 1
        try:
            machine = build(word, *key, limit=limit)
        except ConstructionLimit:
            return dict(sizes=sizes, stop="budget", repeat=None)
