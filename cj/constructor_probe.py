"""Design a binary test of an update, with optional active identification.

The live audit can propose a test. Only a laboratory with access to an
external process on fresh tables can supply the observations below.
"""


def _recognizer(path, *, prefix=False, width=2):
    """Accept the given event sequence, sending every mistake to a dead state."""
    end = len(path)
    dead = end + 1
    table = [[dead] * width for _ in range(dead + 1)]
    for i, bit in enumerate(path):
        table[i][int(bit)] = i + 1
    if prefix:
        table[end] = [end] * width
    outputs = [int(i == end) for i in range(dead + 1)]
    return dict(outputs=outputs, transitions=table, events=[0, 1])


def experiment(word):
    """Two events act as an injective encoding of every mixed update word.

    Starting from identity, event 0 leaves exactly k copies of 0, where k
    counts the Xs. Event 1 then substitutes 0**k for H and 1 for X. Count
    the ones to recover k and split each run of zeros into blocks of k.
    """
    if not isinstance(word, str) or not 2 <= len(word) <= 64 or set(word) != {"H", "X"}:
        raise ValueError("Expected an update using H and X")
    path = word.replace("H", "0" * word.count("X")).replace("X", "1")
    if len(path) > 64:
        raise ValueError("Expanded test exceeds the probe budget")
    return _recognizer(path)


def _decode(path):
    count = path.count("1")
    if count == 0 or "0" not in path:
        return None
    runs = path.split("1")
    if any(len(run) % count for run in runs):
        return None
    return "X".join("H" * (len(run) // count) for run in runs)


def identify(word, observe, *, limit=64):
    """Interrogate an unknown process using only one output bit per table.

    No candidate list is used. After a failed test, grow a path one event
    at a time. The result is a hypothesis about a *fixed* update. Even a
    successful test cannot certify that assumption on other inputs.
    """
    if type(limit) is not int or not 1 <= limit <= 64:
        raise ValueError("Expected one through 64 probe events")
    queries = 0

    def ask(machine):
        nonlocal queries
        queries += 1
        answer = observe(machine["outputs"], machine["transitions"], machine["events"])
        if type(answer) is not int or answer not in (0, 1):
            raise ValueError("Expected one output bit")
        return answer

    if ask(experiment(word)):
        return dict(word=word, queries=queries, stop="match")
    path = ""
    while True:
        for bit in "01":
            if len(path) < limit and ask(_recognizer(path + bit, prefix=True)):
                path += bit
                break
        else:
            if not ask(_recognizer(path)):
                why = "budget" if len(path) >= limit else "inconsistent"
                return dict(word=None, queries=queries, stop=why)
            decoded = _decode(path)
            if not decoded or decoded == word:
                return dict(word=None, queries=queries, stop="inconsistent")
            return dict(word=decoded, queries=queries, stop="recovered")
