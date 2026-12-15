"""Fit ordinary expressions from evidence and replay checked recipes.

Only measured rows and lesson definitions enter expressions. Origin's
witnesses independently constrain candidate identity, paths and authority.
"""

from . import evaluation, program


def _check(condition):
    if not condition:
        raise ValueError("Executable recipe disagrees with Origin proof")


def _stage(name, x, expressions):
    return dict(name=name, input=x, programs=expressions,
                outputs=[program.evaluate(expr, x) for expr in expressions])


def _features():
    # Feature columns from Axiom's fictional samples, including held-out
    # cube #4. No observation of whether any object floated is included.
    def feature(*values):
        return ["at", ["data", list(values)], ["input"]]

    mass = feature(30, 20, 20, 160, 75)
    volume = feature(90, 32, 8, 20, 125)
    red = feature(1, 1, 0, 1, 0)
    light = ["lt", mass, 50]
    return {
        "red-v1": red,
        "round-v1": feature(1, 0, 1, 0, 0),
        "light-v1": light,
        "density-v1": ["lt", mass, volume],
        "light-red-v1": ["mul", light, red],
    }


def _numeric(mode, points):
    if not points:
        return
    # Once shape and slope are fixed, two distinct inputs suffice to
    # reject an impossible intercept. Survivors still face every example.
    anchor = list(points.items())[:2]
    for square in range(1 if mode == "affine-v1" else 2):
        for slope in range(10):
            _, offset = evaluation.agreement(y - x * (slope + square * x) for x, y in anchor)
            if offset is None:
                continue
            rule = dict(slope=slope, intercept=offset)
            if square:
                rule["square"] = square
            yield rule, program.compile_candidate("rule", rule)
    if mode == "cycle-v1":
        # The same projection search used on sequences works on sparse
        # inputs. One column per period, indexed by its residue.
        columns = {}
        for period in range(2, 5):
            phase = program.feature((2, period))
            columns[period] = [program.evaluate(phase, x) for x in points]
        for (period,), cells in program.induce_columns(columns, list(points.values()), width=1):
            table = dict(cells)
            cycle = [table.get(i) for i in range(period)]
            # Collapse a complete repetition of a shorter block only.
            if None not in cycle and any(cycle == cycle[:k] * (period // k)
                                         for k in range(1, period)):
                continue
            rule = dict(cycle=cycle)
            yield rule, program.compile_candidate("rule", rule)


def _fit(candidates, evidence):
    if evidence.conflict is not None:
        return []

    def trials():
        for rule, expr in candidates:
            # A single counterexample excludes a rule, even if every
            # candidate fails. All exact fits have equal standing.
            failed = any(program.evaluate(expr, x) != y for x, y in evidence.values.items())
            yield failed, rule

    return [rule for failed, rule in evaluation.select(trials(), lambda trial: trial[0])
            if not failed]


def induce(state, history, omitted=None):
    """Rebuild the full ordered candidate set for this evidence revision."""
    def measurements(name):
        # An older watched decision can be revisited after a correction.
        # Its active IDs were checked against the journal at that revision.
        return evaluation.read((n, history.inputs[n], history.reported[n])
                               for n in state["active"] if n != omitted
                               and history.proofs[n].get("subject", "cube") == name)

    if "subject" not in state:
        pool = _features()
        if state["catalog"] == "v1":
            del pool["light-red-v1"]
        rules = _fit(pool.items(), measurements("cube"))
        _check(rules == state["rules"])
        return dict(state, rules=rules)

    stages = []
    modes = state["catalog"].split("/")[::-1]
    for i, stage in enumerate(state["stages"]):
        if "scope" in stage:
            # Saved procedures are identified by their lesson references.
            stages.append(stage)
            continue
        mode = modes[i] if len(modes) > 1 else modes[0]
        evidence = measurements(stage["name"])
        rules = _fit(_numeric(mode, evidence.values), evidence)
        _check(rules == stage["rules"])
        if not rules:
            _check(state["verdict"] == ("conflict" if evidence.values else "missing"))
        stages.append(dict(stage, rules=rules))
    return dict(state, stages=stages)


def _stream(state):
    expressions = _features()
    rules = state["rules"]
    result = _stage("cube", 4, [expressions[name] for name in rules])
    votes = result["outputs"]
    _check([name for name, vote in zip(rules, votes) if vote] == state["floating"])
    status, value = evaluation.agreement(votes)
    if status == "withheld":
        verdict = "conflict"
    elif status == "conflict":
        verdict = "disputed"
    else:
        verdict = "floats" if value else "sinks"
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
