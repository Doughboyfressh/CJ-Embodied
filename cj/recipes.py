"""Lower authenticated Axiom receipts to portable, executable expressions.

Origin supplies candidates, evidence and permissions. Replay does no search.
Only lesson definitions enter expressions. Recorded selections, paths and
answers are independent checks on what those expressions actually compute.
"""

from . import program


def _check(condition):
    if not condition:
        raise ValueError("Executable recipe disagrees with Origin proof")


def _stage(name, x, expressions):
    return dict(name=name, input=x, programs=expressions,
                outputs=[program.evaluate(expr, x) for expr in expressions])


def _stream(state):
    # Feature columns from Axiom's fictional samples, including held-out
    # cube #4. No observation of whether any object floated is included.
    def feature(*values):
        return ["at", ["data", list(values)], ["input"]]

    mass = feature(30, 20, 20, 160, 75)
    volume = feature(90, 32, 8, 20, 125)
    red = feature(1, 1, 0, 1, 0)
    light = ["lt", mass, 50]
    expressions = {
        "red-v1": red,
        "round-v1": feature(1, 0, 1, 0, 0),
        "light-v1": light,
        "density-v1": ["lt", mass, volume],
        "light-red-v1": ["mul", light, red],
    }
    rules = state["rules"]
    result = _stage("cube", 4, [expressions[name] for name in rules])
    votes = result["outputs"]
    _check([name for name, vote in zip(rules, votes) if vote] == state["floating"])
    if not votes:
        verdict = "conflict"
    elif len(set(votes)) > 1:
        verdict = "disputed"
    else:
        verdict = "floats" if votes[0] else "sinks"
    _check(state["verdict"] == verdict and state["answer"] == (verdict in ("floats", "sinks")))
    return [result]


def _regions(route, branches, edge):
    """At any x only one cut can be uncertain. Its two endpoints suffice."""
    expr = branches[-1]
    for cut, branch in reversed(list(zip(route["cuts"], branches))):
        expr = ["if", ["lt", ["input"], cut[edge] + 1], branch, expr]
    return expr


class _Compiler:
    def __init__(self, proofs):
        self.proofs = proofs
        self.scalars = {}
        self.signals = {}

    def lesson(self, ref):
        _check(0 < ref < len(self.proofs))
        source = self.proofs[ref]
        _check(source["learn"] and len(source.get("stages", ())) == 1)
        stage = source["stages"][0]
        _check(all(0 < parent < ref for parent in stage.get("scope", ())))
        return stage

    def scalar(self, ref):
        if ref not in self.scalars:
            expr, = self.expressions(self.lesson(ref))
            self.scalars[ref] = expr
        return self.scalars[ref]

    def signal(self, ref):
        # A selector is departure from the default lesson. Even a return
        # to that lesson in the third region must switch the signal off.
        if ref not in self.signals:
            stage = self.lesson(ref)
            if stage.get("routes"):
                route, = stage["routes"]
                ids = route["lessons"]
                expr = _regions(route, [int(i != ids[0]) for i in ids], 1)
            else:
                operator, = stage["operators"]
                expr = self.condition(operator)
            self.signals[ref] = expr
        return self.signals[ref]

    def condition(self, operator):
        if operator["tests"]:
            tests = [self.signal(ref) for ref in operator["tests"]]
            index = tests[0]
            if len(tests) == 2:
                index = ["add", ["mul", 2, index], tests[1]]
            bits = [(operator["table"] >> i) & 1 for i in range(2 ** len(tests))]
            return ["at", ["data", bits], index]
        expr = 0
        for x in operator["exceptions"]:
            expr = ["if", ["eq", ["input"], x], 1, expr]
        return expr

    def expressions(self, stage):
        for rule in stage["rules"]:
            yield program.compile_candidate("rule", rule)
        for pair in stage.get("pairs", ()):
            first = self.scalar(pair["first"])
            yield program.compose(self.scalar(pair["second"]), ["range", first, 0, 999])
        for route in stage.get("routes", ()):
            branches = [self.scalar(ref) for ref in route["lessons"]]
            yield _regions(route, branches, 1)
            if any(lo < hi for lo, hi in route["cuts"]):
                yield _regions(route, branches, 0)
        for op in stage.get("operators", ()):
            branches = [self.scalar(ref) for ref in op["branches"]]
            if len(branches) == 1:
                yield branches[0]
            else:
                yield ["if", self.condition(op), branches[1], branches[0]]

    def steps(self, ref):
        # A conditional is one path step. Only saved pairs are flattened.
        stage = self.lesson(ref)
        if stage.get("pairs"):
            pair, = stage["pairs"]
            yield from self.steps(pair["first"])
            yield from self.steps(pair["second"])
        else:
            yield self.scalar(ref)

    def run(self, stage):
        x = stage["input"]
        result = _stage(stage["name"], x, list(self.expressions(stage)))
        outputs = iter(result["outputs"][len(stage["rules"]):])
        for pair in stage.get("pairs", ()):
            mid = program.evaluate(self.scalar(pair["first"]), x)
            _check(mid == pair["intermediate"] and next(outputs) == pair["value"])
            if "path" in pair:
                value, path = x, []
                for ref in (pair["first"], pair["second"]):
                    for step in self.steps(ref):
                        if value is None or not 0 <= value <= 999:
                            break
                        value = program.evaluate(step, value)
                        path.append(value)
                _check(path == pair["path"])
        for route in stage.get("routes", ()):
            observed = [next(outputs)]
            if any(lo < hi for lo, hi in route["cuts"]):
                other = next(outputs)
                if any(lo < x <= hi for lo, hi in route["cuts"]):
                    observed.append(other)
                else:
                    _check(observed[0] == other)
            _check(observed == route["outputs"])
        for op in stage.get("operators", ()):
            selected = op["branches"][program.evaluate(self.condition(op), x)]
            _check(selected == op["selected"] and next(outputs) == op["output"])
        return result


def replay(state, proofs):
    """Execute every surviving alternative using one-based journal references.

    A route with a gap emits both extreme cuts, including when they agree
    here. A missing cell or failed intermediate stays undefined. Never
    promote local agreement to permission to learn, answer or act.
    """
    if "subject" not in state:
        return _stream(state)

    compiler = _Compiler(proofs)
    stages = [compiler.run(stage) for stage in state["stages"]]
    names = state["subject"].split("/")[::-1]
    _check(stages and [s["name"] for s in stages] == names[:len(stages)])
    _check(stages[0]["input"] == state["input"])
    for inner, outer in zip(stages, stages[1:]):
        _check(set(inner["outputs"]) == {outer["input"]} and 0 <= outer["input"] <= 999)
    outputs = set(stages[-1]["outputs"])
    if not outputs:
        # Origin distinguishes absent evidence, contradictions, exhausted
        # search and invalidated scopes. None supplies a runnable candidate.
        _check(state["verdict"] in ("missing", "conflict", "limit", "expired"))
        verdict = state["verdict"]
    elif any(None in r.get("cycle", ()) for r in state["stages"][-1]["rules"]):
        verdict = "partial"
    elif None in outputs:
        verdict = "range"
    elif len(outputs) > 1:
        verdict = "disputed"
    elif len(stages) < len(names):
        _check(not 0 <= next(iter(outputs)) <= 999)
        verdict = "range"
    else:
        verdict = "value"
    value = next(iter(outputs)) if verdict == "value" else None
    _check(state["verdict"] == verdict and state["value"] == value
           and state["answer"] == (verdict == "value"))
    return stages
