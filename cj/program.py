"""Lower rules, measurements and search experience to the same executable data.

An integer is a constant. A list names an operation and its arguments.
Only the compiler sees the source family. Programs hold no permissions,
scores, forecasts or journal references. Only prior inputs are readable.
"""

from copy import deepcopy
from operator import add, eq, floordiv, lt, mod, mul


_BINARY = {"add": add, "mul": mul, "rem": mod, "div": floordiv, "eq": eq, "lt": lt}
_ARITY = dict(input=0, pos=0, state=0, data=1, size=1, history=1, at=2, join=2,
              apply=2, loop=6, **{"if": 3, "range": 3})
_INPUT, _POS, _STATE = ["input"], ["pos"], ["state"]


class _Missing(Exception):
    """An expression needs an unobserved input or an absent cell."""


def compose(outer, inner):
    """Bind the outer program's input to the output of the inner program."""
    return ["apply", outer, inner]


def evaluate(program, x, series=()):
    """Execute a bounded expression. Cells beyond the prefix are never consulted."""
    if type(x) is not int or x < 0:
        raise ValueError("Expected a nonnegative integer input")
    limit = min(x, len(series))
    work = 131072

    def visit(expr, arg, pos=None, state=None):
        nonlocal work
        work -= 1
        if work < 0:
            raise ValueError("Program exceeded its execution bound")
        if type(expr) is int:
            return expr
        if expr is None:
            raise _Missing
        if not isinstance(expr, list) or not expr:
            raise ValueError("Invalid program expression")
        op, *args = expr
        if op in _ARITY and len(args) != _ARITY[op]:
            raise ValueError("Invalid argument count")

        def run(child):
            return visit(child, arg, pos, state)

        if op == "input":
            return arg
        if op == "pos":
            return pos
        if op == "state":
            return state
        if op == "data":
            return args[0]
        if op == "apply":
            return visit(args[0], run(args[1]))
        if op == "if":
            return run(args[1] if run(args[0]) else args[2])
        if op == "range":
            value = run(args[0])
            if not args[1] <= value <= args[2]:
                raise _Missing
            return value
        if op == "loop":
            # Advance cursor and accumulator simultaneously. Both right
            # sides see the old state, including repeated uses of a map.
            pos, state = run(args[0]), run(args[1])
            while run(args[2]):
                pos, state = run(args[3]), run(args[4])
            return run(args[5])
        if op == "vector":
            return [run(child) for child in args]
        if op == "size":
            return len(run(args[0]))
        if op == "join":
            left, right = map(run, args)
            if len(left) + len(right) > 4096:
                raise ValueError("Program exceeded its vector bound")
            return left + right
        if op in ("history", "at"):
            table = series if op == "history" else run(args[0])
            i = run(args[-1])
            if not 0 <= i < (limit if op == "history" else len(table)) or table[i] is None:
                raise _Missing
            return table[i]
        if op == "lookup":
            key = [run(child) for child in args[1:]]
            for row in args[0]:
                if row[:-1] == key:
                    return row[-1]
            raise _Missing
        if op in _BINARY:
            a, b = map(run, args)
            if type(a) is not int or type(b) is not int:
                raise ValueError("Expected integer operands")
            return int(_BINARY[op](a, b))
        raise ValueError("Unknown program operation")

    try:
        value = visit(program, x)
    except _Missing:
        return None
    except (IndexError, TypeError, ArithmeticError, RecursionError) as exc:
        raise ValueError("Malformed program") from exc
    if type(value) is not int:
        raise ValueError("Expected an integer result")
    return value


def rollout(program, series, horizon):
    """Run the program forward privately until it abstains or reaches the horizon."""
    if type(horizon) is not int or horizon < 0:
        raise ValueError("Expected a nonnegative integer horizon")
    prefix = list(series)
    for _ in range(horizon):
        y = evaluate(program, len(prefix), prefix)
        if y is None:
            break
        prefix.append(y)
    return prefix[len(series):]


def _at(values, *indices):
    result = ["data", values]
    for i in indices:
        result = ["at", result, i]
    return result


def _lookup(rows, *keys):
    cells = {}
    for row in rows:
        if len(row) != len(keys) + 1 or any(type(v) is not int for v in row):
            raise ValueError("Invalid operation cell")
        key = tuple(row[:-1])
        if cells.setdefault(key, row[-1]) != row[-1]:
            raise ValueError("Contradictory operation cells")
    return ["lookup", [[*key, value] for key, value in cells.items()], *keys]


def _graph(model):
    if "factors" in model:
        a, b = model["factors"]
        return _at(model["grid"], _graph(a), _graph(b))
    row = _at(model["rows"], _STATE)
    width = ["size", row]
    return ["loop", _INPUT, 0, _POS, ["div", _POS, width],
            ["at", row, ["rem", _POS, width]], _at(model["outputs"], _STATE)]


def _law(law):
    stride = law["stride"]
    advance = ["div", _POS, stride]
    if "cycle" in law:
        cycle = law["cycle"]
        step = _at(law["steps"], ["rem", _POS, stride])
        return ["loop", _INPUT, 0, _POS, advance, ["add", _STATE, step],
                _at(cycle, ["rem", _STATE, len(cycle)])]
    # General label transitions need the digits most significant first.
    labels = law["labels"]
    rows = [[labels.index(y) for y in row] for row in law["rows"]]
    top = ["loop", _INPUT, 1, ["lt", 0, _POS], advance, ["mul", stride, _STATE], _STATE]
    digit = ["rem", ["div", _INPUT, _POS], stride]
    return ["loop", ["div", top, stride], 0, _POS, advance,
            _at(rows, _STATE, digit), _at(labels, _STATE)]


def _machine(source, word=None):
    """Project earlier lesson identifiers into events, then fold their transitions."""
    event = _at(source["events"], ["add", ["history", _POS], -1])

    def move(q):
        return _at(source["transitions"], q, event)

    if word is None:
        initial, step, result = 0, move(_STATE), _STATE
    else:
        if not 2 <= len(word) <= 7 or set(word) != {"H", "X"}:
            raise ValueError("Invalid map composition")
        initial = list(range(len(source["outputs"])))

        def image(q):
            for operation in word:
                q = ["at", _STATE, q] if operation == "H" else move(q)
            return q

        # Seventeen transitions fit the original machine. Then each
        # observed event updates its entire learned map in parallel.
        step = ["if", ["lt", _POS, 17],
                ["vector", *(move(["at", _STATE, i]) for i in initial)],
                ["vector", *(image(i) for i in initial)]]
        initial, result = ["data", initial], ["at", _STATE, 0]
    return ["loop", 0, initial, ["lt", _POS, _INPUT], ["add", _POS, 1],
            step, _at(source["outputs"], result)]


def _lower(name, candidate):
    if name == "rule":
        if "cycle" in candidate:
            cycle = candidate["cycle"]
            return _at(cycle, ["rem", _INPUT, len(cycle)])
        slope = ["add", candidate["slope"], ["mul", _INPUT, candidate.get("square", 0)]]
        return ["add", candidate["intercept"], ["mul", _INPUT, slope]]
    if name == "table":
        return _lookup(candidate["cells"], _INPUT)
    if name == "report":
        model = candidate["model"]
        order, tables = model["order"], model["program"]
        if not order or len(tables) != len(order) or any(type(k) is not int or k < 1 for k in order):
            raise ValueError("Invalid lag table")
        value = 0
        for lag, table in zip(order, tables):
            value = _lookup(table, value, ["history", ["add", _INPUT, -lag]])
        return value
    if name in ("replacement", "relation", "transfer"):
        rules = [list(word) for word in candidate["grammar"]]
        chunk = _at(rules, ["at", _STATE, _POS])
        return ["loop", 1, ["data", rules[0]], ["lt", ["size", _STATE], ["add", _INPUT, 1]],
                ["add", _POS, 1], ["join", _STATE, chunk],
                _at(candidate["labels"], ["at", _STATE, _INPUT])]
    if name in ("framework", "analogy"):
        return _law(candidate["law"]) if "law" in candidate else _graph(candidate["model"])
    if name in ("representation", "boundary"):
        inputs = [_at(candidate["classes"], ["add", ["history", ["add", _INPUT, -lag]], -1])
                  for lag in candidate["lags"]]
        if name == "representation":
            return _at(candidate["table"], *inputs)
        total = 0
        for mask in candidate["terms"]:
            term = 1
            for bit, operand in enumerate(inputs):
                if mask & (1 << bit):
                    term = ["mul", term, operand]
            total = ["add", total, term]
        return ["rem", total, 2]
    if name == "language":
        return _machine(candidate)
    if name == "constructor":
        return _machine(candidate["source"], candidate["word"])
    raise ValueError("Unknown program family")


def compile_candidate(name, candidate):
    """Detach executable terms from the evidence and diagnostics that supplied them."""
    return deepcopy(_lower(name, candidate))
