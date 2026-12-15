"""Infer finite substitutions whose fixed point begins with an observed sequence."""


def canonical(series):
    """Number each new label on first appearance and keep the inverse map."""
    labels = {}
    roles = tuple(labels.setdefault(x, len(labels)) for x in series)
    return roles, tuple(labels)


def collision(series):
    """Earliest different targets with identical twelve-symbol histories."""
    first = {}
    for u in range(12, len(series)):
        t = first.setdefault(tuple(series[u - 12:u]), u)
        if series[t] != series[u]:
            return t, u
    return None


def proposals(roles):
    """Enumerate every fully witnessed substitution before ranking.

    The source of each rewrite is the observed sequence itself. Its first
    rule writes at least two symbols starting with zero. Each later rule
    writes at least one, so the source cursor always reads a symbol already
    produced by an earlier rewrite.
    """
    roles = tuple(roles)
    n = len(roles)
    if n > 256 or any(type(x) is not int for x in roles):
        return ()
    normalized, labels = canonical(roles)
    size = len(labels)
    if not 2 <= size <= 5 or roles != normalized:
        return ()

    # Canonical order makes the first occurrence of size-1 the final
    # binding. Every intervening application needs at least one output.
    last = roles.index(size - 1)
    rules, solutions = [], []

    def bind(source, output):
        while output < n:
            role = roles[source]
            if role == len(rules):
                # The offset fixes the entire word once we choose its
                # length. A partial first occurrence cannot bind a rule.
                maximum = min(6, n - output - (last - source))
                for width in range(2 if role == 0 else 1, maximum + 1):
                    rules.append(roles[output:output + width])
                    bind(source + 1, output + width)
                    rules.pop()
                return
            word = rules[role]
            # A repeated application can straddle the observation boundary.
            if roles[output:output + len(word)] != word[:n - output]:
                return
            output += len(word)
            source += 1
        if len(rules) == size:
            solutions.append(tuple(rules))

    bind(0, 0)
    return solutions


def size(grammar):
    return sum(map(len, grammar))


def synthesize(roles):
    """Return the full enumeration in size and spelling order for comparisons."""
    return tuple(sorted(proposals(roles), key=lambda g: (size(g), g)))


def generate(grammar, n):
    """Read the fixed point as a queue, appending one image per source symbol."""
    if type(n) is not int or not 0 <= n <= 268:
        raise ValueError("Expected a prefix length from 0 through 268")
    size = len(grammar)
    if (not 2 <= size <= 5 or any(not 1 <= len(word) <= 6 for word in grammar)
            or len(grammar[0]) < 2 or grammar[0][0] != 0
            or any(type(x) is not int or not 0 <= x < size for word in grammar for x in word)):
        raise ValueError("Invalid substitution grammar")
    # The first zero expands to itself followed by a nonempty tail.
    queue = list(grammar[0])
    cursor = 1
    while len(queue) < n:
        queue.extend(grammar[queue[cursor]])
        cursor += 1
    return tuple(queue[:n])
