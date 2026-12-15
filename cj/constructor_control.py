"""Infer a graph of updates from one-bit experiments with a resettable seed.

This laboratory needs a process that accepts chosen action tables. It has
no access to profiles, search weights or permission to record lessons.
"""

from itertools import product

from .constructor import compile_updates
from .constructor_probe import _recognizer


def _factor(path, previous, event):
    """Parse a new expansion as copies of the old expansion and this event.

    Each copy contains the seed marker 2. A run of leading event symbols
    cannot shift a copy because the position of its first marker is fixed.
    """
    word = ""
    while path:
        if path.startswith(previous):
            word += "H"
            path = path[len(previous):]
        elif path.startswith(event):
            word += "X"
            path = path[1:]
        else:
            return None
    return word if set(word) == {"H", "X"} else None


def _controller(updates, depth):
    """Group histories by their future instructions, refining on conflict.

    Require both edges of every inferred node to have witnessed successors.
    Check the entire finite experiment, including its incomplete last layer.
    """
    signatures = {p + b: () for p in updates for b in "01"}
    for horizon in range(1, depth):
        signatures = {p: (tuple(row), signatures[p + "0"], signatures[p + "1"])
                      for p, row in updates.items() if p + "0" in signatures}
        ids = {key: i for i, key in enumerate(dict.fromkeys(signatures.values()))}
        nodes = {p: ids[key] for p, key in signatures.items()}
        words = [None] * len(ids)
        edges = [None] * len(ids)
        for p, q in nodes.items():
            words[q] = updates[p]
            if p + "0" in nodes:
                row = [nodes[p + "0"], nodes[p + "1"]]
                if edges[q] is not None and edges[q] != row:
                    break
                edges[q] = row
        else:
            if None in edges:
                continue
            replay = {"": 0}
            for p, observed in updates.items():
                q = replay[p]
                if words[q] != observed:
                    break
                for e in range(2):
                    replay[p + str(e)] = edges[q][e]
            else:
                return dict(words=words, transitions=edges, horizon=horizon)
    return None


def _test(observe, events, path, prefix=False):
    test = _recognizer(path, prefix=prefix, width=3)
    rows = test["transitions"]
    answer = observe(test["outputs"], [row[:2] for row in rows],
                     [row[2] for row in rows], list(map(int, events)))
    if type(answer) is not int or answer not in (0, 1):
        raise ValueError("Expected one output bit")
    return answer


def discover(word, observe, *, depth=6, limit=64, extend_to=None):
    """Try a fixed update, then ask which expansions the process actually uses.

    The callback receives outputs, two event columns as rows, an initial
    map and an event sequence. It returns just the final output bit. There
    are at most 510 histories and at most 64 symbols per expansion.
    If extend_to is set, request another layer only when no consistent
    graph has been found. A successful proposal ends discovery.
    """
    if not isinstance(word, str) or not 2 <= len(word) <= 64 or set(word) != {"H", "X"}:
        raise ValueError("Expected an update using H and X")
    if type(depth) is not int or not 1 <= depth <= 8 or type(limit) is not int or not 1 <= limit <= 64:
        raise ValueError("Invalid experiment budget")
    if extend_to is None:
        extend_to = depth
    if type(extend_to) is not int or not depth <= extend_to <= 8:
        raise ValueError("Invalid maximum experiment depth")
    queries = 0

    def ask(events, path, prefix=False):
        nonlocal queries
        queries += 1
        return _test(observe, events, path, prefix)

    def read(events, previous, guesses):
        # A confirmed expansion saves probing its individual symbols.
        for guess in guesses:
            path = guess.replace("H", previous).replace("X", events[-1])
            if len(path) <= limit and ask(events, path):
                return path
        path = ""
        while len(path) < limit:
            for symbol in "012":
                if ask(events, path + symbol, prefix=True):
                    path += symbol
                    break
            else:
                break
        return path if path and ask(events, path) else None

    paths = {"": "2"}
    guesses = [[word], [word]]
    updates = {}
    for level in range(1, extend_to + 1):
        layer = {}
        for p, previous in paths.items():
            updates[p] = []
            for i, event in enumerate("01"):
                path = read(p + event, previous, guesses[i])
                instruction = _factor(path, previous, event) if path else None
                if instruction is None:
                    return None
                if instruction not in guesses[i] and len(guesses[i]) < 4:
                    guesses[i].append(instruction)
                updates[p].append(instruction)
                layer[p + event] = path
        paths = layer
        if level >= depth:
            program = _controller(updates, level)
            if program:
                program.update(queries=queries, depth=level, histories=2**(level + 1) - 2, limit=limit)
                return program
    return None


def validate(program, observe):
    """Test the frozen controller one level beyond design, without refitting."""
    depth = program["depth"]
    if type(depth) is not int or not 1 <= depth <= 8:
        raise ValueError("Invalid experiment depth")
    queries = 0
    for seq in product("01", repeat=depth + 1):
        node, path = 0, "2"
        for e in seq:
            word = program["words"][node][int(e)]
            path = word.replace("H", path).replace("X", e)
            if len(path) > program["limit"]:
                return dict(status="budget", queries=queries, events=list(map(int, seq)))
            node = program["transitions"][node][int(e)]
        queries += 1
        if not _test(observe, seq, path):
            return dict(status="rejected", queries=queries, events=list(map(int, seq)))
    return dict(status="passed", queries=queries, events=None)


def build(program, outputs, transitions, seed=None, *, limit=256):
    """Instantiate the inferred controller on an unfamiliar finite action."""
    return compile_updates(program["words"], program["transitions"], outputs, transitions,
                           seed, limit=limit)
