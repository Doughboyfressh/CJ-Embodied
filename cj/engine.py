"""Run the same Origin decision program for live requests and history checks."""

import hashlib
import os
import re
import shutil
import subprocess
import tempfile
from collections import Counter
from functools import lru_cache
from itertools import chain, combinations, combinations_with_replacement, permutations, product
from math import prod
from pathlib import Path
from typing import Callable, Optional

from . import evaluation, tactics

_ROOT = Path(__file__).resolve().parents[1]
_DRIVER = _ROOT / "origin.sh"
_SOURCE = _ROOT / "cj/axiom.ori"
_BUILD = _ROOT / "build"

_V1 = ["red-v1", "round-v1", "light-v1", "density-v1"]
_CATALOGS = {"v1": _V1, "v2": _V1 + ["light-red-v1"]}
DISCOVERY = "discovery-v1"
CYCLE = "cycle-v1"
DISCOVERY_LIMIT = 4
INDUCTION_LIMIT = 8
ROUTE_LIMIT = 8
RUN_LIMIT = 3
OPERATOR_LIMIT = 8
PARTITION_LIMIT = 32
EXCEPTION_LIMIT = 5
RELATION_TABLES = frozenset((2, 4, 6, 8, 14))
STEP_LIMIT = 8
_MODES = {"v1": "affine-v1", "v2": "curve-v1", "v3": DISCOVERY, "v4": CYCLE}
NUMERIC_CATALOGS = frozenset(_MODES.values()) | frozenset(
    f"{outer}/{inner}" for outer in _MODES.values() for inner in _MODES.values()
    if outer != "affine-v1" or inner != "affine-v1"
)


def _execute(argv: list, data: bytes = b"") -> bytes:
    # A failed replay can have a perfectly valid prefix. Never publish it.
    try:
        result = subprocess.run(argv, input=data, capture_output=True, timeout=60)
    except subprocess.TimeoutExpired as exc:
        raise ValueError("Origin timed out") from exc
    if result.returncode:
        message = result.stderr[:512].decode("utf-8", "replace").strip()
        raise ValueError(message or f"Origin failed with status {result.returncode}")
    return result.stdout


def _native_path() -> Path:
    cc = shutil.which(os.environ.get("CC") or "cc")
    if cc is None:
        raise ValueError("C compiler not found")
    key = hashlib.sha256(os.fsencode(os.path.abspath(cc)))
    inputs = (_SOURCE, _DRIVER, _BUILD / "originc", _ROOT / "origin/runtime/origin.h", Path(cc))
    for path in inputs:
        digest = hashlib.sha256()
        with path.open("rb") as source:
            while block := source.read(1024 * 1024):
                digest.update(block)
        key.update(digest.digest())
    return _BUILD / f"cj-{key.hexdigest()}"


def _native() -> Path:
    # Let the driver refresh the toolchain before computing the cache key.
    _execute([_DRIVER, "check", _SOURCE])
    target = _native_path()
    if not target.is_file():
        # Only expose complete builds, even if two callers miss the cache.
        with tempfile.TemporaryDirectory(dir=_BUILD) as work:
            binary = Path(work) / "axiom"
            _execute([_DRIVER, "compile", _SOURCE, binary])
            if target != _native_path():
                raise ValueError("Origin inputs changed during compilation")
            binary.replace(target)
    return target


def _both(args: list[str], payload: bytes, native: bool) -> bytes:
    """Run the same Origin source on both targets and compare their full response."""
    def evaluate(use_native):
        program = [_native()] if use_native else [_DRIVER, "run-fabric", _SOURCE]
        return _execute([*program, *args], payload)

    try:
        output = evaluate(native)
        if output != evaluate(not native):
            raise ValueError("Fabric and native Origin disagree on this request")
        return output
    except OSError as exc:
        raise ValueError(f"Cannot run Origin: {exc}") from exc


def _number(token: str, limit: int, minimum: int = 0) -> int:
    if not re.fullmatch(r"0|-?[1-9][0-9]{0,6}", token) or not minimum <= int(token) <= limit:
        raise ValueError("Invalid proof number")
    return int(token)


def _subset(token: str, order: list[str]) -> list[str]:
    items = token.split(",") if token else []
    if items != [name for name in order if name in items]:
        raise ValueError("Invalid rule list in proof")
    return items


def _event_ids(field: str, limit: int) -> list[int]:
    ids = [_number(token, limit) for token in field.split(",")] if field else []
    if ids != sorted(set(ids)) or 0 in ids:
        raise ValueError("Invalid event list")
    return ids


def subjects(subject: str) -> list[str]:
    """Validate a direct or composed numeric question, in written order."""
    names = subject.split("/")
    if (len(names) > 2 or len(set(names)) != len(names) or "cube" in names
            or not all(re.fullmatch("[a-z]{1,8}", name) for name in names)):
        raise ValueError("Invalid numeric subject")
    return names


def numeric_modes(catalog: str, names: list[str]) -> list[str]:
    """Return the catalog of each name in written order, outermost first."""
    # Both names share one label in legacy proofs. Mixed catalogs name
    # both modes even if execution stopped before reaching the outer stage.
    if catalog not in NUMERIC_CATALOGS:
        raise ValueError("Unknown numeric catalog")
    modes = [catalog] * len(names) if catalog == "affine-v1" else catalog.split("/")
    if len(modes) != len(names):
        raise ValueError("Catalog does not match numeric subject")
    return modes


def selected(route: dict, x: int) -> list[int]:
    """Return the possible lessons at x, in region order."""
    for i, (lo, hi) in enumerate(route["cuts"]):
        if x <= hi:
            return route["lessons"][i:i + (2 if x > lo else 1)]
    return route["lessons"][-1:]


def _routes(encoded: str, scope: list[int], x: int) -> list[dict]:
    routes = []
    seen = set()
    for record in encoded.split("/") if encoded else []:
        ids, boundaries, flags, outputs = record.split(".")
        lessons = [_number(ref, 256, 1) for ref in ids.split(",")]
        runs = len(lessons)
        if (not 1 <= runs <= RUN_LIMIT or len(routes) >= ROUTE_LIMIT
                or (routes and len(routes[0]["lessons"]) != runs)
                or not set(lessons).issubset(scope)
                or any(a == b for a, b in zip(lessons, lessons[1:]))
                or (ids, boundaries) in seen):
            raise ValueError("Invalid induction lessons")
        seen.add((ids, boundaries))
        bounds = [_number(c, 998) for c in boundaries.split(",")] if boundaries else []
        cuts = [bounds[i:i + 2] for i in range(0, len(bounds), 2)]
        thin = [bool(_number(flag, 1)) for flag in flags.split(",")]
        if (len(bounds) != 2 * (runs - 1) or len(thin) != runs
                or any(lo > hi for lo, hi in cuts)
                or any(a[1] >= b[0] for a, b in zip(cuts, cuts[1:]))):
            raise ValueError("Invalid induction regions")
        values = [_number(y, 1016991, -1006992) if y else None for y in outputs.split(",")]
        route = dict(lessons=lessons, cuts=cuts, thin=thin, outputs=values)
        if len(values) != len(selected(route, x)):
            raise ValueError("Invalid induction outputs")
        routes.append(route)
    return routes


def _operators(encoded: str, scope: list[int]) -> list[dict]:
    """Validate one search tier. The journal checks the predicate evidence."""
    operators = []
    seen = set()
    tier = None
    for record in encoded.split("/") if encoded else []:
        ids, refs, code, xs, flag, chosen, value = record.split(".")
        branches = [_number(ref, 256, 1) for ref in ids.split(",")]
        tests = _event_ids(refs, 256)
        table = _number(code, 15)
        exceptions = [_number(x, 999) for x in xs.split(",")] if xs else []
        selected = _number(chosen, 256, 1)
        # Only the tests have canonical ID order. Exchanging branches
        # changes the program. A test may also be used as a branch.
        if (not 1 <= len(branches) <= 2 or len(set(branches)) != len(branches)
                or selected not in branches or not set(branches + tests).issubset(scope)
                or len(tests) > 2 or len(exceptions) > EXCEPTION_LIMIT
                or exceptions != sorted(set(exceptions))
                or (len(branches) == 2) != bool(tests or exceptions)
                or (tests and exceptions)
                or table not in ((0,), (2,), RELATION_TABLES)[len(tests)]):
            raise ValueError("Invalid operator definition")
        shape = len(branches), len(tests), len(exceptions)
        key = ids, refs, table
        if (tier and shape != tier) or key in seen or len(operators) >= OPERATOR_LIMIT:
            raise ValueError("Inconsistent operator alternatives")
        tier = shape
        seen.add(key)
        operators.append(dict(branches=branches, tests=tests, table=table, exceptions=exceptions,
                              ready=bool(_number(flag, 1)), selected=selected,
                              output=_number(value, 1016991, -1006992) if value else None))
    return operators


def _pairs(encoded: str, scope: list[int], pinned: bool) -> list[dict]:
    # Each path ends at the first unusable input or the last leaf output.
    # The journal check below also verifies the exact lesson boundaries.
    pairs = []
    previous = (0, 0)
    for record in encoded.split("/") if encoded else []:
        a, b, mid, end, *steps = record.split(",")
        first, second = _number(a, 256, 1), _number(b, 256, 1)
        if (first not in scope or second not in scope or first == second
                or (first, second) <= previous):
            raise ValueError("Invalid discovery lesson pair")
        previous = first, second
        intermediate = _number(mid, 1016991, -1006992) if mid else None
        value = _number(end, 1016991, -1006992) if end else None
        pair = dict(first=first, second=second, intermediate=intermediate, value=value)
        if steps:
            path = [_number(step, 1016991, -1006992) if step else None for step in steps]
            if (not pinned or len(path) > STEP_LIMIT
                    or any(y is None or not 0 <= y <= 999 for y in path[:-1])
                    or (value is not None and (
                        len(path) < 3 or path[-1] != value or intermediate not in path[:-1]))
                    or (value is None and (
                        len(path) == STEP_LIMIT or (path[-1] is not None and 0 <= path[-1] <= 999)
                        or (intermediate is not None and intermediate not in path)))):
                raise ValueError("Invalid discovery path")
            pair["path"] = path
        elif value is not None:
            if intermediate is None or not 0 <= intermediate <= 999:
                raise ValueError("Invalid discovery intermediate")
        elif not pinned and (intermediate is None or 0 <= intermediate <= 999):
            raise ValueError("Invalid discovery intermediate")
        pairs.append(pair)
    return pairs


def _stage(encoded: str, expected: str, mode: str, generation: int) -> dict:
    name, argument, direct, *extension = encoded.split(":")
    max_tag = 22 if mode == CYCLE else 9 if mode == "affine-v1" else 19
    if name != expected:
        raise ValueError("Unexpected numeric stage")
    rules = []
    # Tags encode 10 * square + slope, followed by cycles of length 2..4.
    minimum = 0
    for pair in direct.split("/") if direct else []:
        token, *fields = pair.split(",")
        tag = _number(token, max_tag, minimum)
        minimum = tag + 1
        if tag >= 20:
            cells = [_number(field, 9999) if field else None for field in fields]
            if (len(cells) != tag - 18 or len(set(cells)) == 1
                    or (tag == 22 and None not in cells and cells[:2] == cells[2:])):
                raise ValueError("Invalid or redundant cycle")
            rules.append(dict(cycle=cells))
            continue
        intercept, = fields
        lower = -1006992 if tag >= 10 else -8991
        rule = dict(slope=tag % 10, intercept=_number(intercept, 9999, lower))
        if tag >= 10:
            rule["square"] = 1
        rules.append(rule)
    stage = dict(name=name, input=_number(argument, 999), rules=rules)
    if mode == DISCOVERY:
        sources, recipes, *binding = extension
        scope = _event_ids(sources, generation)
        if binding:
            if len(binding) > 2:
                if rules or recipes:
                    raise ValueError("Unexpected direct rule or pair in conditional discovery")
                if len(binding) == 4 and not binding[2]:
                    stage["operators"] = _operators(binding.pop(), scope)
                    binding.pop()
                elif len(binding) == 3:
                    stage["routes"] = _routes(binding.pop(), scope, stage["input"])
                else:
                    raise ValueError("Invalid conditional discovery stage")
            ref, lost = binding
            limit = INDUCTION_LIMIT if "routes" in stage or "operators" in stage else DISCOVERY_LIMIT
            if not 2 <= len(scope) <= limit:
                raise ValueError("Invalid pinned discovery scope")
            expired = _event_ids(lost, generation)
            if expired and (rules or recipes or stage.get("routes") or stage.get("operators")
                            or not set(expired).issubset(scope)):
                raise ValueError("Invalid expired discovery scope")
            stage.update(binding=_number(ref, generation, scope[-1] + 1), expired=expired)
        elif len(scope) > DISCOVERY_LIMIT + 1 or (len(scope) > DISCOVERY_LIMIT and (rules or recipes)):
            raise ValueError("Invalid discovery search limit")
        stage.update(scope=scope, pairs=_pairs(recipes, scope, bool(binding)))
    elif extension:
        raise ValueError("Unexpected discovery data")
    return stage


def _count(stage: dict) -> int:
    return (len(stage["rules"]) + len(stage.get("pairs", ())) + len(stage.get("routes", ()))
            + len(stage.get("operators", ())))


def _definite(stage: dict) -> bool:
    if _count(stage) != 1:
        return False
    if "operators" in stage:
        return stage["operators"][0]["ready"]
    if "routes" not in stage:
        return True
    route, = stage["routes"]
    return not any(route["thin"]) and all(lo == hi for lo, hi in route["cuts"])


def _gap(stage: dict) -> Optional[int]:
    return min((rule["cycle"].index(None) for rule in stage["rules"]
                if None in rule.get("cycle", ())), default=None)


def _outputs(stage: dict) -> list[Optional[int]]:
    if "operators" in stage:
        return [op["output"] for op in stage["operators"]]
    if "routes" in stage:
        return [y for route in stage["routes"] for y in route["outputs"]]
    return [pair["value"] for pair in stage.get("pairs", ())]


def _numeric(catalog: str, verdict: str, subject: str, argument: str, value: str, encoded: str,
             generation: int) -> dict:
    # Validate the wire shape. Origin alone fits rules and evaluates them.
    names = subjects(subject)
    modes = numeric_modes(catalog, names)
    parts = encoded.split(";")
    if (verdict not in ("value", "disputed", "missing", "conflict", "range", "limit", "expired", "partial")
            or (verdict == "value") != bool(value) or len(parts) > len(names)
            or (value and len(parts) != len(names))):
        raise ValueError("Invalid numeric verdict or stage count")
    stages = [_stage(part, name, mode, generation)
              for part, name, mode in zip(parts, reversed(names), reversed(modes))]
    x = _number(argument, 999)
    low, high = (-8991, 18990) if modes[0] == "affine-v1" else (-1006992, 1016991)
    if stages[0]["input"] != x or any(not _count(s) or _gap(s) is not None for s in stages[:-1]):
        raise ValueError("Invalid numeric stage data")
    last = stages[-1]
    # Either conditional search can hit a bound even with a small pool.
    limited = len(last.get("scope", [])) == DISCOVERY_LIMIT + 1
    outputs = set(_outputs(last))
    bad_mid = None in outputs
    if (("routes" not in last and "operators" not in last and limited != (verdict == "limit"))
            or bool(last.get("expired")) != (verdict == "expired")
            or (_gap(last) is not None) != (verdict == "partial")
            or (not _count(last)) != (verdict in ("missing", "conflict", "limit", "expired"))
            or (bad_mid and verdict != "range")
            or (verdict == "range" and not bad_mid and len(stages) == len(names))
            or (verdict == "disputed" and _count(last) < 2 and len(outputs) < 2)):
        raise ValueError("Inconsistent numeric alternatives")
    if outputs and not bad_mid:
        if verdict == "range" and (len(outputs) != 1 or 0 <= next(iter(outputs)) <= 999):
            raise ValueError("Invalid discovery range failure")
        if verdict == "disputed" and not last["rules"] and len(outputs) == 1:
            raise ValueError("Invalid discovery disagreement")
    # A surviving composition must agree with the recorded output of an
    # answered stage. Check the receipt itself, without evaluating any rule.
    if len(stages) > 1 and any(y != last["input"] for y in _outputs(stages[0])):
        raise ValueError("Invalid discovery stage binding")
    result = _number(value, high, low) if value else None
    if value and outputs and outputs != {result}:
        raise ValueError("Invalid discovery result")
    for stage, output in zip(stages, [s["input"] for s in stages[1:]] + [result]):
        if output is not None and any("cycle" in rule and output not in rule["cycle"]
                                      for rule in stage["rules"]):
            raise ValueError("Unreported cycle output")
    return dict(subject=subject, input=x, stages=stages, value=result)


def _proof(line: str, revision: int) -> dict:
    fields = line.split("|")
    catalog, generation, epoch, verdict = fields[:4]
    generation = _number(generation, revision)
    if catalog in NUMERIC_CATALOGS:
        subject, argument, value, active, answer, act, learn, ticks, score, stages = fields[4:]
        data = _numeric(catalog, verdict, subject, argument, value, stages, generation)
        if bool(value) != (answer == "1"):
            raise ValueError("Inconsistent answer and numeric value")
    else:
        if catalog not in _CATALOGS or verdict not in ("floats", "sinks", "disputed", "conflict"):
            raise ValueError("Unknown catalog or verdict")
        rules, floating, active, answer, act, learn, ticks, score = fields[4:]
        rules = _subset(rules, _CATALOGS[catalog])
        data = dict(rules=rules, floating=_subset(floating, rules))
    if catalog in NUMERIC_CATALOGS:
        # Point agreement across several recipes never identifies a
        # procedure. Ordinary stages retain their original action policy.
        unique = all(_definite(stage) for stage in data["stages"])
        definite = all(_definite(stage) for stage in data["stages"] if "scope" in stage)
        if ((act == "1") != (answer == "1" and definite)
                or (learn == "1") != (answer == "1" and unique)):
            raise ValueError("Inconsistent discovery permissions")
    elif act != answer or (learn == "1" and answer != "1"):
        raise ValueError("Inconsistent permission fields")
    ticks = _number(ticks, revision)
    return {
        "catalog": catalog,
        "generation": generation,
        "epoch": _number(epoch, generation),
        "verdict": verdict,
        **data,
        "active": _event_ids(active, generation),
        "answer": bool(_number(answer, 1)),
        "act": bool(_number(act, 1)),
        "learn": bool(_number(learn, 1)),
        "ticks": ticks,
        "score": _number(score, ticks),
    }


def _view(line: str, number: int, commands: list[str]) -> dict:
    if number:
        freshness, usable, revisions = line.split("|")
        changes = _event_ids(revisions, len(commands))
        if (f"{freshness}|{usable}" not in ("current|1", "current|0", "stale|0")
                or bool(changes) != (freshness == "stale")
                or (changes and changes[0] <= number)):
            raise ValueError("Invalid prediction view")
        return dict(freshness=freshness, usable=usable == "1", changes=changes)

    if line.count("|") != 1:
        raise ValueError("Invalid profile view")
    plans, lessons = (_event_ids(field, len(commands)) for field in line.split("|"))
    for kind, ids in (("plan", plans), ("learn", lessons)):
        if any(not commands[n - 1].startswith(kind + " ") for n in ids):
            raise ValueError("Invalid event type in profile view")
    return {"plans": plans, "lessons": lessons}


def _challenge(field: str, current: dict) -> Optional[dict]:
    if not field:
        if current["verdict"] == "partial":
            raise ValueError("Missing challenge for partial cycle")
        return None
    if field.endswith(":fill"):
        name, x, _ = field.split(":")
        stage = next((s for s in current.get("stages", []) if s["name"] == name), None)
        if stage and "operators" in stage:
            op, = stage["operators"]
            if op["ready"]:
                raise ValueError("Unexpected operator challenge")
            return dict(name=name, input=_number(x, 999), kind="fill")
        if stage and "routes" in stage:
            argument = _number(x, 999)
            route, = stage["routes"]
            region = sum(argument > hi for _, hi in route["cuts"])
            if any(lo != hi for lo, hi in route["cuts"]) or not route["thin"][region]:
                raise ValueError("Invalid induction challenge")
            return dict(name=name, input=argument, kind="fill")
        argument = _number(x, 3)
        if stage is None or _gap(stage) != argument:
            raise ValueError("Invalid cycle challenge")
        return dict(name=name, input=argument, kind="fill")
    name, x, first, second, *kind = field.split(":")
    limit = 999 if kind == ["first"] else 9999
    outputs = [_number(first, limit), _number(second, limit)]
    stage = next((s for s in current.get("stages", []) if s["name"] == name), None)
    argument = _number(x, 999)
    if outputs[0] == outputs[1] or not stage or _gap(stage) is not None:
        raise ValueError("Invalid challenge for current stages")
    if len(kind) == 2 and kind[0] == "check":
        rival = _number(kind[1], current["generation"], 1)
        if (current["verdict"] == "partial" or "routes" not in stage or not _definite(stage)
                or stage["routes"][0]["cuts"] or rival not in stage["scope"]
                or rival in stage["routes"][0]["lessons"]):
            raise ValueError("Invalid induction rival")
        return dict(name=name, input=argument, outputs=outputs, kind="check", rival=rival)
    if kind and (kind != ["first"] or len(stage.get("pairs", [])) < 2):
        raise ValueError("Invalid challenge kind")
    if "routes" in stage:
        if len({ref for route in stage["routes"] for ref in selected(route, argument)}) < 2:
            raise ValueError("Invalid induction challenge")
    elif _count(stage) < 2:
        raise ValueError("Invalid challenge for current stages")
    result = dict(name=name, input=argument, outputs=outputs)
    if kind:
        result["kind"] = "first"
    return result


def _check_continuity(original: dict, current: dict, lesson: bool = False) -> None:
    # Origin checks every intervening revision. The two receipts must also
    # agree on the claimed point, including each recorded intermediate.
    def point(proof):
        inputs = [stage["input"] for stage in proof.get("stages", [])]
        return proof["catalog"], proof["epoch"], proof["verdict"], proof.get("value"), inputs

    if not original["answer"] or not current["answer"] or point(original) != point(current):
        raise ValueError("Inconsistent answer continuity")
    for old, new in zip(original.get("stages", []), current.get("stages", [])):
        if old.get("scope") != new.get("scope") or old.get("binding") != new.get("binding"):
            raise ValueError("Inconsistent discovery scope continuity")
        if (old.get("pairs") or old.get("routes") or old.get("operators")) and _definite(old):
            if new != old:
                raise ValueError("Inconsistent discovery recipe continuity")
    if lesson and any(original.get(key) != current.get(key) for key in ("rules", "stages")):
        raise ValueError("Inconsistent lesson continuity")


def _audit(line: str, view: dict, number: int, original: dict, current: dict, history: "_History") -> dict:
    # Permissions refer to the original receipt. Witnesses and the proposed
    # experiment refer to the current proof, even after a permanent loss.
    point, lesson, act, point_loss, lesson_loss, point_ids, lesson_ids, challenge = line.split("|")
    permissions = dict(answer=bool(_number(point, 1)), lesson=bool(_number(lesson, 1)),
                       act=bool(_number(act, 1)))
    if (permissions["act"] != view["usable"]
            or ((permissions["act"] or permissions["lesson"]) and not permissions["answer"])):
        raise ValueError("Inconsistent audit permissions")
    lost, support = {}, {}
    for key, gate, loss, ids in (("answer", "answer", point_loss, point_ids),
                                 ("lesson", "learn", lesson_loss, lesson_ids)):
        lost[key] = _number(loss, max(number, current["generation"])) or None
        if (permissions[key] != (lost[key] is None)
                or (lost[key] == number) != (not original[gate])
                or (lost[key] not in (None, number) and lost[key] not in view["changes"])
                or (permissions[key] and not current[gate])):
            raise ValueError("Inconsistent audit loss")
        support[key] = _event_ids(ids, current["generation"])
        if bool(support[key]) != current[gate] or not set(support[key]).issubset(current["active"]):
            raise ValueError("Invalid evidence for current proof")
    if lost["answer"] and lost["lesson"] > lost["answer"]:
        raise ValueError("Inconsistent audit loss order")
    if permissions["answer"]:
        _check_continuity(original, current, permissions["lesson"])
    field, marker, program = challenge.partition(":search:")
    trial = _challenge(field, current)
    history.check_challenge(current, trial)
    result = dict(permissions=permissions, lost=lost, support=support, challenge=trial)
    for stage in current.get("stages", []):
        here = trial and trial["name"] == stage["name"]
        if len(stage.get("operators", ())) >= 3 and history.bindings[stage["name"]][2] == "invent2":
            if here and marker:
                result["strategy"] = history.read_strategy(stage, trial, program)
                return result
            history.check_questions(stage, {}, [])
        if here and trial.get("kind") != "check":
            break
    if marker:
        raise ValueError("Unexpected search strategy")
    return result


def _target(proof: dict) -> str:
    if "subject" in proof:
        return f'{proof["subject"]} {proof["input"]}'
    return "cube"


def _recipe(stage: dict) -> tuple:
    if "operators" in stage:
        return tuple((op["branches"], op["tests"], op["table"], op["exceptions"], op["ready"])
                     for op in stage["operators"])
    if "routes" in stage:
        return tuple((route["lessons"], route["cuts"], route["thin"]) for route in stage["routes"])
    return stage["rules"], [(pair["first"], pair["second"]) for pair in stage.get("pairs", [])]


_POLICIES = ("uniform", "history", "recent", "context")
_REFERENCES = (*_POLICIES, "best")
_LAGS = tuple(combinations_with_replacement(range(7), 2))
_REVISION_STATES = ("none", "rejected", "retired", "ready", "active")
_SINGLE_LAGS = range(1, 5)
_EVOLUTION_STATES = ("none", "outscored", "rejected", "retired", "active", "provisional")
_PROPOSAL_STATES = ("none", "outscored", "rejected", "retired", "active", "superseded")


def _policy_scores(paths: dict, end: int) -> dict:
    # The incumbent for an episode is chosen before seeing that episode.
    window = range(max(2, end - 8), end)
    return {name: sum(len(paths[i][name]) for i in window) for name in _POLICIES}


def _repair_weights(episodes: list, pos: int, count: int, lags: tuple) -> list:
    weights = [1] * count
    for lag in lags:
        if lag:
            _, candidate = episodes[pos - lag]
            weights[candidate - 1] += 2
    return weights


def _repair_totals(rows: range, baseline: dict, repairs: dict, pair: tuple, fired: set) -> dict:
    return dict(incumbent=sum(len(baseline[i]) for i in rows),
                repair=sum(len(repairs[i][pair]) for i in rows),
                conditional=sum(len(repairs[i][pair] if i in fired else baseline[i]) for i in rows),
                triggers=sum(i in fired for i in rows))


def _fit_revision(rows: range, episodes: list, baseline: dict, repairs: dict,
                  margin: Callable[[int, int, int], int]) -> Optional[tuple]:
    # Compare only the six fit rows. A failure on subsequent rows must
    # never cause a different hypothesis to be selected for this block.
    best = None
    for span in range(1, 5):
        for ref in range(len(_REFERENCES)):
            features = {i: margin(i, span, ref) for i in rows}
            for threshold in {x for x in features.values() if x > 0}:
                fired = {i for i in rows if features[i] >= threshold}
                if not 2 <= len(fired) <= 4:
                    continue
                for pair in _LAGS:
                    totals = _repair_totals(rows, baseline, repairs, pair, fired)
                    cost = totals["conditional"]
                    if cost >= min(totals["incumbent"], totals["repair"]):
                        continue
                    rank = (cost, len(fired), sum(bool(x) for x in pair),
                            span, ref, threshold, *pair)
                    if best is None or rank < best:
                        best = rank
    # Only the shortest exact recurrence may compete. Ties preserve
    # the existing conditional choice, even if a longer lag fits too.
    for period in range(1, rows.start + 1):
        if all(episodes[i][1] == episodes[i - period][1] for i in rows):
            cost = sum(len(repairs[i][0, period]) for i in rows)
            if cost < sum(len(baseline[i]) for i in rows) and (best is None or cost < best[0]):
                return (0, 5, 0, 0, period)
            break
    return best[3:] if best else None


def _check_revision(episodes: list, paths: dict, repairs: dict, weights: list, claims: list) -> dict:
    """Reconstruct the decision from the checked paths, without solving any trees."""
    first = min(repairs)
    fit = range(first, first + 6)
    validation = range(first + 6, first + 10)
    monitor = range(first + 10, len(episodes))
    names, baseline, differences = {}, {}, {}
    for i in range(first - 4, len(episodes)):
        scores = _policy_scores(paths, i)
        names[i] = min(scores, key=scores.get)
        baseline[i] = paths[i][names[i]]
        lengths = [len(paths[i][name]) for name in _POLICIES]
        differences[i] = [len(baseline[i]) - n for n in (*lengths, min(lengths))]

    def margin(pos, span, ref):
        # Even the retrospective best comparator can only see prior rows.
        return sum(differences[i][ref] for i in range(pos - span, pos))

    winner = _fit_revision(fit, episodes, baseline, repairs, margin)
    program = current = retired = training = test = None
    status = "none"
    margins, fired = {}, set()
    if winner:
        span, ref, threshold, a, b = winner
        pair = (a, b)
        mismatches = set()
        if span:
            program = dict(span=span, reference=_REFERENCES[ref], threshold=threshold, lags=[a, b])
            margins = {i: margin(i, span, ref) for i in repairs}
            current = margin(len(episodes), span, ref)
            fired = {i for i in repairs if margins[i] >= threshold}
        else:
            # A recurrence predicts the candidate itself. A mismatch
            # disproves it even when both searches used equally many inputs.
            program = dict(period=b)
            fired = set(repairs)
            mismatches = {i for i in repairs if episodes[i][1] != episodes[i - b][1]}
        training = _repair_totals(fit, baseline, repairs, pair, fired)
        test = _repair_totals(validation, baseline, repairs, pair, fired)
        if (test["triggers"] < 2 or test["conditional"] >= test["incumbent"]
                or test["conditional"] > test["repair"] or mismatches.intersection(validation)):
            status = "rejected"
        else:
            retired = next((episodes[i][0] for i in monitor if i in fired
                            and (i in mismatches or len(repairs[i][pair]) > len(baseline[i]))), None)
            if retired is not None:
                status = "retired"
            elif not span or current >= threshold:
                status = "active"
                weights = _repair_weights(episodes, len(episodes), len(weights), pair)
            else:
                status = "ready"

    # Matching the exact encoding also checks canonical numbers and pair order.
    if claims != [",".join(map(str, winner)) if winner else "-",
                  str(_REVISION_STATES.index(status)), ",".join(map(str, weights))]:
        raise ValueError("Inconsistent search revision")
    trials = []
    for i in repairs:
        phase = "fit" if i in fit else "validation" if i in validation else "monitor"
        trials.append(dict(lesson=episodes[i][0], phase=phase, incumbent=names[i],
                           path=baseline[i], margin=margins.get(i), triggered=i in fired,
                           repair=repairs[i][pair] if winner else None))
    return dict(status=status, weights=weights, program=program, margin=current, retired=retired,
                fit=training, validation=test, trials=trials)


def _lag_trace(program: list, pos: int, errors: dict) -> list:
    """Choices of the seed and each successive child before seeing pos."""
    choices = [program[0]]
    for j in range(1, len(program), 2):
        delay, alternative = program[j:j + 2]
        # Test the parent's decision at that earlier time. Its own
        # condition may reach back another two episodes.
        earlier = pos - delay
        prior = _lag_trace(program[:j], earlier, errors)[-1]
        choices.append(alternative if errors[earlier][prior] else choices[-1])
    return choices


def _fit_lags(rows: range, penalty: int, costs: dict, misses: dict, errors: dict) -> tuple:
    """Verify the greedy lineage using only the six training cases."""
    def loss(i, lag):
        return costs[i][lag] + penalty * misses[i][lag]

    score, seed = min((sum(loss(i, lag) for i in rows), lag) for lag in _SINGLE_LAGS)
    program, scores = [seed], [score]
    for _ in range(2):
        # The parent is frozen, even on rows preceding its training window.
        parent = {i: _lag_trace(program, i, errors)[-1]
                  for i in range(rows.start - 2, rows.stop)}
        children = []
        for delay in (1, 2):
            fired = {i for i in rows if errors[i - delay][parent[i - delay]]}
            if 2 <= len(fired) <= 4:
                for lag in _SINGLE_LAGS:
                    total = sum(loss(i, lag if i in fired else parent[i]) for i in rows)
                    if total < scores[-1]:
                        children.append((total, delay, lag))
        if not children:
            break
        score, delay, lag = min(children)
        program.extend((delay, lag))
        scores.append(score)
    return program, scores


def remaining_savings(trials: list, control: str) -> int:
    """Questions saved after dropping the single best result against this control."""
    # Keep every choice fixed. The biggest saving may occur on a
    # different validation or monitoring case for each control.
    savings = [r[control] - r["costs"][-1] for r in trials if r["phase"] in ("validation", "monitor")]
    return sum(savings) - max(savings)


def _check_evolution(episodes: list, paths: dict, revision: dict, claims: list) -> dict:
    """Compare generators on the pilot, then check a fresh, frozen lineage."""
    first = len(episodes) - len(revision["trials"])
    costs = {i: {lag: len(path) for lag, path in row.items()} for i, row in paths.items()}
    misses = {i: {lag: episodes[i - lag][1] != episodes[i][1] for lag in _SINGLE_LAGS}
              for i in paths}
    slow = {i: {lag: cost > min(row.values()) for lag, cost in row.items()}
            for i, row in costs.items()}
    signals = dict(miss=misses, slow=slow)
    training = range(first - 10, first - 4)
    judge = range(first - 4, first)
    pilots = []
    for penalty in (0, 1, 2):
        for signal, errors in signals.items():
            program, fit = _fit_lags(training, penalty, costs, misses, errors)
            raw = [costs[i][_lag_trace(program, i, errors)[-1]] for i in judge]
            pilots.append(dict(penalty=penalty, signal=signal, program=program, fit=fit, costs=raw))

    # Only raw pilot questions can select the generator. Discard its
    # fitted program and learn a new one on the main training window.
    chosen = min(range(len(pilots)), key=lambda g: sum(pilots[g]["costs"]))
    selected = pilots[chosen]
    errors = signals[selected["signal"]]
    program, fit = _fit_lags(range(first, first + 6), selected["penalty"], costs, misses, errors)
    lag = _lag_trace(program, len(episodes), errors)[-1]
    trials = []
    for i, row in enumerate(revision["trials"], first):
        lags = _lag_trace(program, i, errors)
        # Compare against the hypothetical repair even if it was rejected.
        previous = row["repair"] if row["triggered"] else row["path"]
        trials.append(dict(lesson=row["lesson"], phase=row["phase"], lags=lags,
                           costs=[costs[i][x] for x in lags], baseline=len(row["path"]),
                           revision=len(previous)))

    def improves(rows):
        totals = [sum(col) for col in zip(*(row["costs"] for row in rows))]
        controls = [sum(row[key] for row in rows) for key in ("baseline", "revision")]
        return totals[-1] < min(controls + totals[:-1])

    weights = revision["weights"]
    retired = None
    if len(program) == 1:
        status = "none"
    elif not improves(trials[:6]):
        status = "outscored"
    elif not improves(trials[6:10]):
        status = "rejected"
    else:
        retired = next((r["lesson"] for r in trials[10:]
                        if r["costs"][-1] > min(r["baseline"], r["revision"])), None)
        if retired is not None:
            status = "retired"
        elif any(remaining_savings(trials, key) <= 0 for key in ("baseline", "revision")):
            status = "provisional"
        else:
            status = "active"
            weights = _repair_weights(episodes, len(episodes), len(weights), (0, lag))

    programs = [pilot["program"] for pilot in pilots] + [program]
    if claims != [str(chosen), str(_EVOLUTION_STATES.index(status)), ",".join(map(str, weights)),
                  "/".join(",".join(map(str, p)) for p in programs)]:
        raise ValueError("Inconsistent search evolution")
    return dict(status=status, weights=weights, chosen=chosen, pilots=pilots, program=program,
                fit=fit, lag=lag, retired=retired, trials=trials)


def _bank_depths(bank: dict, weights: list) -> tuple:
    """Check optimal continuations using only the admitted answer columns."""
    full = tuple(range(1, len(weights) + 1))
    memo, choices, forced = {}, {}, {}

    def solve(indices):
        if indices in memo:
            return memo[indices]
        # If no column separates these candidates, their shared leaf
        # requires no further measurement.
        ranking = evaluation.Ranking(limit=0)
        for x, column in bank.items():
            groups = {}
            for i in indices:
                groups.setdefault(column[i - 1], []).append(i)
            if len(groups) == 1:
                continue
            lengths = {i: 1 + depth for group in groups.values()
                       for i, depth in solve(tuple(group)).items()}
            if indices == full:
                forced[x] = lengths
            cost = sum(weights[i - 1] * depth for i, depth in lengths.items())
            ranking.offer((cost, max(lengths.values()), x), (x, lengths))
        if ranking.winners:
            choices[indices], depths = ranking.winners[0]
        else:
            depths = dict.fromkeys(indices, 0)
        memo[indices] = depths
        return depths

    solve(full)
    return choices, forced


def _fit_utility(bank: dict, sequence: list, first: int, gains: dict) -> Optional[dict]:
    """Check all pairs of binary features on the fourteen discovery cases."""
    binary = [x for x, col in bank.items() if len(set(col)) == 2][:8]
    rows = range(first - 14, first)
    features = {(lag, x): [int(bank[x][sequence[i - lag] - 1] == bank[x][0]) for i in rows]
                for lag in _SINGLE_LAGS for x in binary}
    observed = {x: [changes[sequence[i]] for i in rows] for x, changes in gains.items()}
    observed = {x: values for x, values in observed.items() if sum(v > 0 for v in values) >= 3}
    best = program = None
    for left, right in combinations(features, 2):
        cells = [2 * a + b for a, b in zip(features[left], features[right])]
        counts = [cells.count(j) for j in range(4)]
        if min(counts) < 2:
            continue
        denominator = prod(counts)
        for x, values in observed.items():
            savings = [0] * 4
            for cell, change in zip(cells, values):
                savings[cell] += change
            # Each cell needs a nonzero witness and no contrary sign.
            if 0 in savings or any(savings[j] * v < 0 for j, v in zip(cells, values)):
                continue
            mask = sum(1 << j for j, s in enumerate(savings) if s > 0)
            if mask in (0, 15, 3, 12, 5, 10):
                continue
            # Interpolate the four signed means in the 00,01,10,11 order.
            v0, v1, v2, v3 = (s * (denominator // n) for s, n in zip(savings, counts))
            interaction = v3 - v2 - v1 + v0
            if not interaction:
                continue
            rank = (-sum(s for s in savings if s > 0), -min(counts), left, right, x)
            if best is None or rank < best:
                best = rank
                program = dict(probes=[dict(lag=lag, input=q) for lag, q in (left, right)],
                               alternative=x, counts=counts, savings=savings,
                               coefficients=[v0, v2 - v0, v1 - v0, interaction],
                               denominator=denominator)
    return program


def utility_sign_error(trial: dict) -> bool:
    """A zero gain is consistent with either routing decision."""
    return trial["gain"] != 0 and (trial["score"] > 0) != (trial["gain"] > 0)


def _utility_status(trials: list, reports: dict) -> tuple:
    def wins(rows):
        total = sum(r["cost"] for r in rows)
        return (not any(map(utility_sign_error, rows))
                and all(total < sum(r[key] for r in rows) for key in ("baseline", "uniform")))

    if not wins(trials[:6]):
        return "outscored", None
    if not wins(trials[6:10]):
        return "rejected", None
    for key in ("baseline", "uniform"):
        savings = [r[key] - r["cost"] for r in trials[:10]]
        if sum(savings) <= max(savings):
            return "outscored", None
    for trial in trials[10:]:
        if utility_sign_error(trial) or trial["cost"] > trial["baseline"]:
            return "retired", trial["lesson"]
    if any(reports[key]["status"] == "active" for key in ("revision", "evolution")):
        return "superseded", None
    return "active", None


def _check_utility(bank: dict, sequence: list, uniform: int, forced: dict,
                   reports: dict, claims: list) -> dict:
    evolution = reports["evolution"]
    weights = evolution["weights"]
    first = len(sequence) - len(evolution["trials"])
    base = forced[uniform]
    gains = {x: {i: base[i] - d for i, d in depths.items()}
             for x, depths in forced.items() if x != uniform}
    program = _fit_utility(bank, sequence, first, gains)
    status, encoded, trials = "none", "-", []
    context = score = proposed = retired = None
    if program:
        probes = program["probes"]
        q = program["alternative"]
        a, b, c, d = program["coefficients"]

        def evaluate(pos):
            bits = []
            for probe in probes:
                column = bank[probe["input"]]
                candidate = sequence[pos - probe["lag"]]
                bits.append(int(column[candidate - 1] == column[0]))
            left, right = bits
            return bits, a + b * left + c * right + d * left * right

        for i, old in enumerate(evolution["trials"], first):
            bits, value = evaluate(i)
            gain = gains[q][sequence[i]]
            length = base[sequence[i]]
            phase = "check" if old["phase"] == "fit" else old["phase"]
            trials.append(dict(lesson=old["lesson"], phase=phase, context=bits, score=value,
                               gain=gain, baseline=old["baseline"], uniform=length,
                               cost=length - gain if value > 0 else length))
        status, retired = _utility_status(trials, reports)
        context, score = evaluate(len(sequence))
        proposed = q if score > 0 else uniform
        if status == "active":
            weights = [1] * len(weights)
        fields = [v for p in probes for v in (p["lag"], p["input"])]
        fields.extend((q, *program["counts"], *program["savings"], a, b, c, d,
                       program["denominator"], proposed))
        encoded = ",".join(map(str, fields))

    if claims != [str(_PROPOSAL_STATES.index(status)), ",".join(map(str, weights)), encoded]:
        raise ValueError("Inconsistent search utility")
    return dict(status=status, weights=weights, uniform=uniform, program=program, context=context,
                score=score, input=proposed, retired=retired, trials=trials)


def _fit_table(states: tuple, latin: list, pairs: list, outputs: list) -> Optional[tuple]:
    """Only a unique cancellative operation may supply an unwitnessed cell."""
    size = len(states)
    cells = dict(zip(pairs, outputs))
    if len(cells) < (3 if size == 2 else 6):
        return None
    if any(cells[pair] != y for pair, y in zip(pairs, outputs)):
        return None
    if len(cells) == size * size:
        # A fully witnessed table needs no cancellation assumption.
        # Distinct rows and columns keep both arguments informative.
        rows = tuple(tuple(cells[i, j] for j in states) for i in states)
        if len(set(rows)) == size and len(set(zip(*rows))) == size:
            return rows
        return None
    matches = [table for table in latin
               if all(table[i][j] == y for (i, j), y in cells.items())]
    return matches[0] if len(matches) == 1 else None


def _fit_representation(history: list, n: int) -> Optional[dict]:
    """Fit a code and operation jointly from six prior cases and twelve examples."""
    # Every candidate must occur in a fit triple. The earlier operand
    # starts at 6 - b and overlaps the output window for every allowed lag.
    lags = [(a, b) for a, b in combinations(range(1, 7), 2)
            if len(set(history[6 - b:])) == n]
    if not lags:
        return None
    best = program = None
    for size in (2, 3):
        states = tuple(range(size))
        # Enumerate Latin squares independently of Origin's completion procedure.
        latin = [rows for rows in product(permutations(states), repeat=size)
                 if all(len(set(column)) == size for column in zip(*rows))]
        for tail in product(states, repeat=n - 1):
            classes = (0, *tail)
            if tuple(dict.fromkeys(classes)) != states:
                continue  # Number classes by first appearance in candidate order.
            trace = [classes[i - 1] for i in history]
            outputs = trace[6:]
            if any(outputs.count(state) < 2 for state in states):
                continue
            for a, b in lags:
                pairs = [(trace[t - a], trace[t - b]) for t in range(6, 18)]
                table = _fit_table(states, latin, pairs, outputs)
                if table is None:
                    continue
                counts = Counter(pairs)
                rank = table not in latin, size, -len(counts), a, b, classes
                if best is not None and rank >= best:
                    continue
                best = rank
                program = dict(classes=list(classes), lags=[a, b],
                               table=[list(row) for row in table],
                               counts=[[counts[i, j] for j in states] for i in states])
        if best is not None and not best[0]:
            break
    return program


def _add_feature(basis: dict, column: int, coefficients: int) -> int:
    """Insert a column, retaining the terms that generate it. Return its new pivot or zero."""
    for pivot, (prior, code) in basis.items():
        if column & pivot:
            column ^= prior
            coefficients ^= code
    if not column:
        return 0
    bit = column & -column
    for pivot, (prior, code) in basis.items():
        if prior & bit:
            basis[pivot] = prior ^ column, code ^ coefficients
    basis[bit] = column, coefficients
    return bit


def _fit_polynomial(points: dict, terms: list) -> Optional[tuple]:
    """Reduce monomial columns on distinct contexts, keeping their coefficient masks."""
    basis = {}
    for i, term in enumerate(terms):
        column = sum(1 << j for j, x in enumerate(points) if x & term == term)
        if not _add_feature(basis, column, 1 << i):
            return None  # More than one possible coefficient vector.

    residual = sum(y << j for j, y in enumerate(points.values()))
    solution = 0
    for pivot, (column, code) in basis.items():
        if residual & pivot:
            residual ^= column
            solution ^= code
    if residual:
        return None

    # Each nonpivot output must equal the parity of its contributing
    # pivot outputs. These independent relations span all parity checks.
    relations = []
    for i in range(len(points)):
        bit = 1 << i
        if bit not in basis:
            relations.append(bit | sum(p for p, (col, _) in basis.items() if col & bit))
    return [term for i, term in enumerate(terms) if solution & (1 << i)], relations


def _extrapolation(program: dict, trace: list, lessons: list, start: int) -> Optional[dict]:
    """After deployment, find the first degree where the current forecast can flip.

    Hold the grouping, delays and observed inputs fixed. Add today's context
    last. Until its row is a pivot, its output is the XOR of earlier pivot
    outputs. When it becomes a pivot, the new column is zero everywhere
    except today. Adding it to the learned equation gives a concrete rival.
    """
    lags = program["lags"]

    def context(t):
        return sum(trace[t - lag] << i for i, lag in enumerate(lags))

    evidence = {}
    for t in range(start, len(trace)):
        evidence.setdefault(context(t), lessons[t])
    target = context(len(trace))
    if target in evidence:
        return None
    points = [*evidence, target]
    last = 1 << len(evidence)
    basis, proof = {}, []
    terms = range(1 << len(lags))
    for degree in range(len(lags) + 1):
        for term in terms:
            if bin(term).count("1") != degree:
                continue
            column = sum(1 << i for i, x in enumerate(points) if x & term == term)
            if _add_feature(basis, column, 1 << term) == last:
                delta = {t for t in terms if basis[last][1] & (1 << t)}
                rival = sorted(delta.symmetric_difference(program["terms"]))
                return dict(lessons=proof, degree=degree, terms=rival)
        proof = [lesson for i, lesson in enumerate(evidence.values())
                 if 1 << i in basis and basis[1 << i][0] & last]
    raise ValueError("Distinct contexts must separate under the full polynomial basis")


def _boundary_checks(points: dict, relations: list) -> list:
    """Enumerate just the inclusion-minimal dependencies of the winning fit."""
    span = [0]
    for relation in relations:
        span += [mask ^ relation for mask in span]
    checks = []
    for mask in span[1:]:
        if not any(other != mask and mask & other == other for other in span[1:]):
            checks.append(sorted(x for i, x in enumerate(points) if mask & (1 << i)))
    return sorted(checks)


def _separating_lags(trace: list) -> list:
    """Select the smallest separating subsets before testing coverage or fit."""
    past = [sum(trace[t - lag] << (lag - 1) for lag in range(1, 7))
            for t in range(6, 18)]
    conflicts = {past[i] ^ past[j] for i, j in combinations(range(12), 2)
                 if trace[i + 6] != trace[j + 6]}
    if 0 in conflicts:
        return []
    for arity in range(1, 7):
        choices = []
        for lags in combinations(range(1, 7), arity):
            mask = sum(1 << (lag - 1) for lag in lags)
            # Every opposite-outcome pair must differ at some chosen lag.
            if all(diff & mask for diff in conflicts):
                if arity <= 2:
                    return []  # This code needs no additional inputs.
                choices.append((mask, lags))
        if choices:
            return choices
    return []


def _fit_boundary(history: list, n: int, lessons: list) -> Optional[dict]:
    """Find the least memory needed to separate contradictory fit outcomes."""
    if len(set(history)) != n:
        return None
    best = winner = None
    for tail in product(range(2), repeat=n - 1):
        classes = (0, *tail)
        trace = [classes[i - 1] for i in history]
        outputs = trace[6:]
        if min(outputs.count(0), outputs.count(1)) < 2:
            continue
        for mask, lags in _separating_lags(trace):
            arity = len(lags)
            if best and arity > best[0]:
                break
            if len(set(history[6 - lags[-1]:])) != n:
                continue
            contexts = [sum(trace[t - lag] << i for i, lag in enumerate(lags))
                        for t in range(6, 18)]
            points = dict(zip(contexts, outputs))
            # A cubic on three inputs consumes all eight possible
            # contexts. On four or more it requires over twelve rows.
            for degree in (1, 2):
                terms = [x for x in range(1 << arity) if bin(x).count("1") <= degree]
                if len(terms) >= len(points):
                    break
                fit = _fit_polynomial(points, terms)
                if fit is None:
                    continue
                active, relations = fit
                # Removing all witnesses for one context preserves rank
                # exactly when that row belongs to a dependency.
                recoverable = sum(any(r & (1 << i) for r in relations)
                                  for i in range(len(points)))
                rank = arity, degree, -recoverable, -len(points), mask, classes
                if recoverable and (best is None or rank < best):
                    best = rank
                    winner = classes, lags, degree, active, contexts, points, relations, recoverable
                break

    if winner is None:
        return None
    classes, lags, degree, terms, contexts, points, relations, recoverable = winner
    # Each chosen lag must be necessary. Dropping it leaves at least
    # one pair of contradictory outcomes with indistinguishable inputs.
    witnesses = [next([lessons[6 + i], lessons[6 + j]]
                      for i, j in combinations(range(12), 2)
                      if contexts[i] ^ contexts[j] == 1 << bit
                      and points[contexts[i]] != points[contexts[j]])
                 for bit in range(len(lags))]
    return dict(classes=list(classes), lags=list(lags), degree=degree, terms=terms,
                counts=[contexts.count(x) for x in range(1 << len(lags))],
                recoverable=recoverable, witnesses=witnesses, checks=_boundary_checks(points, relations))


@lru_cache(maxsize=3)
def _action_graphs(size: int) -> tuple:
    """Enumerate rooted binary transition graphs independently of the evidence."""
    # Every edge must be observed, so every state is reachable from zero.
    # Number states in breadth-first order, visiting event 0 before event 1.
    # This gives one graph per isomorphism class, even when the actual
    # observations visit the states in a different order.
    def grow(cells, seen):
        if len(cells) == 2 * seen:
            if seen == size:
                yield cells
            return
        for target in range(min(size, seen + 1)):
            yield from grow((*cells, target), max(seen, target + 1))

    return tuple(grow((), 1))


def _distinguish(outputs: list, transitions: list, a: int, b: int) -> list:
    """Shortest event sequence proving that two hidden states differ."""
    # Start with the two output classes. Until all states are separated,
    # each extra event must refine the partition of a minimal machine.
    for length in range(len(outputs) - 1):
        for word in product((0, 1), repeat=length):
            left, right = a, b
            for event in word:
                left, right = transitions[left][event], transitions[right][event]
            if outputs[left] != outputs[right]:
                return list(word)
    raise ValueError("Indistinguishable states in a minimum machine")


def _fit_language(history: list, n: int, lessons: list) -> Optional[dict]:
    """Find a unique smallest graph after proving a six-output rule impossible."""
    if n != 4 or len(set(history)) != n:
        return None
    codes = ((0, 0, 1, 1), (0, 1, 0, 1), (0, 1, 1, 0))
    cases = []
    for classes in codes:
        trace = [classes[i - 1] for i in history]
        if not 2 <= sum(trace[6:]) <= 10:
            continue
        conflict = next(([lessons[i], lessons[j]] for i, j in combinations(range(6, 18), 2)
                         if trace[i] != trace[j] and trace[i - 6:i] == trace[j - 6:j]), None)
        if not conflict:
            continue
        # The two choices of event differ by XOR with the current output.
        # Swapping the edges of output-one states makes them equivalent.
        events = next(code for code in codes if code != classes)
        steps = [(events[i - 1], y) for i, y in zip(history, trace[1:])]
        cases.append((classes, events, conflict, trace[0], steps))

    for size in (2, 3, 4):
        winner = None
        for classes, events, conflict, initial, steps in cases:
            for graph in _action_graphs(size):
                state = 0
                labels = {0: initial}
                counts = [0] * (2 * size)
                for event, output in steps:
                    cell = 2 * state + event
                    counts[cell] += 1
                    state = graph[cell]
                    if labels.setdefault(state, output) != output:
                        break
                else:
                    if 0 in counts:
                        continue
                    if winner:
                        return None  # Even an exact fit can be ambiguous.
                    # Translate breadth-first numbering back to visit order.
                    order = {key: i for i, key in enumerate(labels)}
                    transitions = [[order[graph[2 * q + e]] for e in (0, 1)] for q in labels]
                    winner = dict(classes=list(classes), events=list(events), outputs=list(labels.values()),
                                  transitions=transitions, counts=[counts[2 * q:2 * q + 2] for q in labels],
                                  conflict=conflict)
        if winner:
            winner["distinctions"] = [
                [a, b, _distinguish(winner["outputs"], winner["transitions"], a, b)]
                for a, b in combinations(range(size), 2)]
            return winner
    return None


def _constructor_path(source: dict, word: str, sequence: list):
    """Replay each word pointwise, keeping ordinary state replay independent."""
    edges, outputs = source["transitions"], source["outputs"]
    image = list(range(len(edges)))
    ordinary = 0
    for t, candidate in enumerate(sequence):
        event = source["events"][candidate - 1]
        ordinary = edges[ordinary][event]
        if t < 17:
            image = [edges[q][event] for q in image]
            continue
        # Each H in this step denotes the same incoming map, including
        # for words that reuse it at different positions.
        after = []
        for q in range(len(edges)):
            for operation in word:
                q = image[q] if operation == "H" else edges[q][event]
            after.append(q)
        image = after
        yield dict(event=event, map=image, ordinary=outputs[ordinary])


def _fit_constructor(history: list, n: int, lessons: list) -> Optional[dict]:
    """Use the previous design's machine to infer a unique shortest update word."""
    seed = history[:18]
    if n != 4 or len(set(seed)) != 4:
        return None
    if _fit_representation(seed, n) or _fit_boundary(seed, n, lessons[:18]):
        return None
    source = _fit_language(seed, n, lessons[:18])
    if not source:
        return None

    # The last design solution supplies a target but its event belongs
    # to the first held-out prediction. No transition may use that event.
    observed = history[:-1]
    targets = [source["classes"][i - 1] for i in history[18:]]
    baseline = list(_constructor_path(source, "HX", observed))
    if (len(set(targets)) < 2 or len({r["event"] for r in baseline}) < 2
            or [r["ordinary"] for r in baseline] == targets):
        return None

    for length in range(2, 8):
        winner = None
        for letters in product("HX", repeat=length):
            if "H" not in letters or "X" not in letters:
                continue
            word = "".join(letters)
            design = []
            for i, row in enumerate(_constructor_path(source, word, observed)):
                if source["outputs"][row["map"][0]] != targets[i]:
                    break
                design.append(dict(lesson=lessons[18 + i], actual=targets[i], **row))
            else:
                if winner:
                    return None  # Equal predictions cannot break a tie in syntax.
                winner = dict(source=source, word=word, design=design)
        if winner:
            return winner
    return None


def _representation_status(trials: list, reports: dict) -> tuple:
    def wins(rows):
        total = sum(r["cost"] for r in rows)
        return (all(r["predicted"] == r["actual"] for r in rows)
                and all(total < sum(r[key] for r in rows) for key in ("baseline", "uniform")))

    if not wins(trials[:6]):
        return "outscored", None
    if not wins(trials[6:10]):
        return "rejected", None
    for row in trials[10:]:
        if row["predicted"] != row["actual"] or row["cost"] > min(row["baseline"], row["uniform"]):
            return "retired", row["lesson"]
    if any(report.get("status") == "active" for report in reports.values()):
        return "superseded", None
    return "active", None


class _SearchReview:
    """Check Origin's paths against the same frozen bank as the final tree."""

    def __init__(self, sources: list, bank: dict):
        self.sources = sources
        self.bank = bank
        self.signatures = dict(enumerate(zip(*bank.values()), 1))
        self.choices = {}

    def _check_plan(self, weights: list) -> tuple:
        choices, forced = _bank_depths(self.bank, weights)
        for indices, x in choices.items():
            key = tuple((i, weights[i - 1]) for i in indices)
            if self.choices.setdefault(key, x) != x:
                raise ValueError("Search path contradicts the question bank")
        return choices[tuple(self.signatures)], forced

    def question(self, indices: list, weights: list, x: int) -> list:
        if x not in self.bank:
            raise ValueError("Unadmitted search question")
        # The same subproblem must have the same answer, including when
        # encountered in a different trial or in the refitted tree.
        key = tuple((i, weights[i - 1]) for i in indices)
        if key in self.choices:
            if self.choices[key] != x:
                raise ValueError("Inconsistent search choice")
            return self.bank[x]
        # Check obvious contradictions without optimizing a tree here.
        # A complete split wins in one step. Identical partitions on
        # this subset tie on cost and depth, so the first input wins.
        pairs = [(i - 1, j - 1) for i, j in combinations(indices, 2)
                 if self.signatures[i] != self.signatures[j]]
        ties = {q: {(i, j) for i, j in pairs if row[i] == row[j]}
                for q, row in self.bank.items()}
        if len(ties[x]) == len(pairs):
            raise ValueError("Search question cannot separate candidates")
        if any((not tied and ties[x]) or (q < x and tied == ties[x]) for q, tied in ties.items()):
            raise ValueError("Search skips a complete or earlier equivalent split")
        self.choices[key] = x
        return self.bank[x]

    def _priors(self, prefix: list, before: int = 257) -> tuple:
        # Each matching suffix must end before its successor, and the
        # successor must itself already be known. Matches may overlap.
        for width in range(len(prefix) - 2, 0, -1):
            suffix = prefix[-width:]
            followers = [prefix[j] for j in range(width, len(prefix))
                         if prefix[j - width:j] == suffix]
            if len(followers) >= 2:
                break
        else:
            suffix, followers = [], []

        # Only history uses every match, including ambiguous transfers.
        uniform = [1] * len(self.sources)
        history = [1 + sum(ref < before for ref in ids) for ids in self.sources]
        recent = [1 + prefix[-2:].count(i) for i in self.signatures]
        context = [1 + followers.count(i) for i in self.signatures]
        return (uniform, history, recent, context), suffix

    def _paths(self, row: str, episode: tuple, priors: dict) -> dict:
        lesson, target = episode
        ref, *encoded = row.split(";")
        if _number(ref, 256, 1) != lesson or len(encoded) != len(priors):
            raise ValueError("Invalid search trial")
        paths = {}
        for key, path in zip(priors, encoded):
            indices = list(self.signatures)
            paths[key] = []
            for token in path.split(","):
                x = _number(token, 999)
                values = self.question(indices, priors[key], x)
                indices = [i for i in indices if values[i - 1] == values[target - 1]]
                paths[key].append(x)
            if indices != [target]:
                raise ValueError("Unfinished search trial")
        return paths

    def _evolution(self, fields: list, episodes: list, repairs: dict, revision: dict) -> dict:
        # Two nested conditions can look back four cases before the
        # pilot. The main cases reuse the checked revision witnesses.
        early = fields[5].split("/")
        if len(early) != 14:
            raise ValueError("Invalid evolution trial count")
        singles = {}
        for pos, row in enumerate(early, min(repairs) - 14):
            options = {lag: _repair_weights(episodes, pos, len(self.sources), (0, lag))
                       for lag in _SINGLE_LAGS}
            singles[pos] = self._paths(row, episodes[pos], options)
        for pos, options in repairs.items():
            singles[pos] = {lag: options[0, lag] for lag in _SINGLE_LAGS}
        report = _check_evolution(episodes, singles, revision, fields[1:5])
        tactics.evolution(report, episodes, singles, revision["weights"])
        return report

    def _check_baselines(self, sequence: list, first: int, lessons: list) -> None:
        # The rolling policy depends on all eight trials preceding
        # each comparison. Verify each distinct weighted
        # optimum against the path choices already recorded by _paths.
        checked = set()
        for pos in range(first - 8, len(sequence)):
            priors, _ = self._priors(sequence[:pos], lessons[pos])
            for weights in priors:
                key = tuple(weights)
                if key not in checked:
                    self._check_plan(weights)
                    checked.add(key)

    def _representation(self, sequence: list, base: dict, reports: dict, claims: list,
                        kind: str) -> dict:
        order = ("representation", "boundary", "language", "constructor")
        earlier = order[:order.index(kind)]
        weights = reports[earlier[-1] if earlier else "utility"]["weights"]
        n = len(weights)
        prior = reports["evolution"]["trials"]
        first = len(sequence) - len(prior)
        program = None
        # A previous fit blocks redesign even if its later evaluation failed.
        if max(base.values()) > 1 and all(reports[key]["program"] is None for key in earlier):
            width = 26 if kind == "constructor" else 18
            window = slice(first - width, first)
            lessons = [e["lesson"] for e in reports["evaluation"]["episodes"]]
            if kind == "representation":
                program = _fit_representation(sequence[window], n)
            else:
                fit = {"boundary": _fit_boundary, "language": _fit_language,
                       "constructor": _fit_constructor}[kind]
                program = fit(sequence[window], n, lessons[window])
                if program:
                    self._check_baselines(sequence, first, lessons)
        status, encoded, trials = "none", "-", []
        context = dict(state=None) if kind == "language" else dict(operands=[])
        if kind == "constructor":
            context = dict(map=[])
        members = []
        predicted = retired = None
        if program:
            source = program["source"] if kind == "constructor" else program
            classes, counts = source["classes"], source["counts"]
            trace = [classes[i - 1] for i in sequence]
            if kind == "constructor":
                events, outputs = source["events"], source["outputs"]
                replay = _constructor_path(source, program["word"], sequence[first - 26:])
                forecasts = list(replay)[8:]  # Six checks, four validations, monitors, then today.
            elif kind == "language":
                # At each trial the machine has consumed only earlier events.
                # Keep replaying even a failed program for the retirement audit.
                events, outputs = program["events"], program["outputs"]
                states = [0]
                for candidate in sequence[first - 18:]:
                    event = events[candidate - 1]
                    states.append(program["transitions"][states[-1]][event])
            else:
                lags = program["lags"]

            from . import program as executable
            offset = first - (26 if kind == "constructor" else 18)
            expression = executable.compile_candidate(kind, program)

            def witness(pos):
                if kind == "constructor":
                    row = forecasts[pos - first]
                    return outputs[row["map"][0]], dict(map=row["map"], ordinary=row["ordinary"])
                if kind == "language":
                    q = states[pos - first + 18]
                    return outputs[q], dict(state=q)
                inputs = [trace[pos - lag] for lag in lags]
                if kind == "boundary":
                    x = sum(bit << i for i, bit in enumerate(inputs))
                    result = sum(x & term == term for term in program["terms"]) % 2
                    return result, dict(operands=inputs, inferred=counts[x] == 0)
                left, right = inputs
                return program["table"][left][right], dict(operands=inputs, inferred=counts[left][right] == 0)

            def predict(pos):
                expected, details = witness(pos)
                value = executable.evaluate(expression, pos - offset, sequence[offset:pos])
                if value != expected:
                    raise ValueError("Executable strategy disagrees with its witness")
                return value, details

            # A predicted class changes weights throughout the tree. Verify
            # each distinct plan once and reuse its depths on every trial.
            plans, depths = {}, {}
            for state in range(max(classes) + 1):
                plans[state] = [n + 1 if code == state else 1 for code in classes]
                root, forced = self._check_plan(plans[state])
                depths[state] = forced[root]
            for pos, old in enumerate(prior, first):
                state, details = predict(pos)
                target = sequence[pos]
                phase = "check" if old["phase"] == "fit" else old["phase"]
                trials.append(dict(lesson=old["lesson"], phase=phase,
                                   predicted=state, actual=trace[pos], cost=depths[state][target],
                                   baseline=old["baseline"], uniform=base[target], **details))
            status, retired = _representation_status(trials, reports)
            predicted, context = predict(len(sequence))
            context.pop("inferred", None)
            context.pop("ordinary", None)
            members = [i for i, code in enumerate(classes, 1) if code == predicted]
            if status == "active":
                weights = plans[predicted]
            if kind in ("language", "constructor"):
                fields = [len(outputs), *classes, *events, *outputs,
                          *chain(*source["transitions"])]
                if kind == "constructor":
                    code = int("1" + program["word"].replace("H", "0").replace("X", "1"), 2)
                    fields.extend([code, *context["map"]])
                else:
                    fields.append(context["state"])
            elif kind == "boundary":
                mask = sum(1 << (lag - 1) for lag in lags)
                terms = program["terms"]
                fields = [mask, program["degree"], program["recoverable"], sum(c > 0 for c in counts),
                          *classes, len(terms), *terms, predicted]
            else:
                table = program["table"]
                fields = [len(table), *lags, *classes, *chain(*table), *chain(*counts), predicted]
            encoded = ",".join(map(str, fields))
        if claims != [str(_PROPOSAL_STATES.index(status)), ",".join(map(str, weights)), encoded]:
            raise ValueError(f"Inconsistent search {kind}")
        report = dict(status=status, weights=weights, program=program, **context,
                      predicted=predicted, members=members, trials=trials, retired=retired)
        if kind == "boundary" and status == "active":
            # Only explain a verified decision. Never feed later observations
            # or the rival back into selection, scoring or the question tree.
            limit = _extrapolation(program, trace, lessons, first - 12)
            if limit:
                report["extrapolation"] = limit
        return report

    def read(self, fields: list) -> tuple:
        matches = Counter(chain.from_iterable(self.sources))
        outcomes = Counter(self.signatures.values())
        episodes = sorted((ref, i) for i, ids in enumerate(self.sources, 1) for ref in ids
                          if matches[ref] == 1 and outcomes[self.signatures[i]] == 1)
        k = len(episodes)
        if k < 3:
            if fields:
                raise ValueError("Unexpected search evaluation")
            return [1 + len(ids) for ids in self.sources], {}
        if len(fields) < 5 or fields[0] != "review":
            raise ValueError("Missing or malformed search evaluation")
        _, policy, weights, totals, rows, *extra = fields
        start = max(2, k - 8)
        rows = rows.split("/")
        if len(rows) != k - start:
            raise ValueError("Invalid search trial count")
        # The ordinary review contains up to eight recent trials.
        # Older witnesses supply the baselines as of each earlier prefix.
        earliest = start
        evolution = None
        if k >= 36:
            if len(extra) != 32 or extra[0] != "constructor":
                raise ValueError("Missing or malformed search constructor")
            constructor, extra = extra[1:4], extra[4:]
        if k >= 28:
            if len(extra) != 28 or extra[0] != "language":
                raise ValueError("Missing or malformed search language")
            language, extra = extra[1:4], extra[4:]
            if extra[0] != "boundary":
                raise ValueError("Missing or malformed search boundary")
            boundary, extra = extra[1:4], extra[4:]
            if extra[0] != "representation":
                raise ValueError("Missing or malformed search representation")
            representation, extra = extra[1:4], extra[4:]
            if extra[0] != "utility" or extra[4] != "evolve":
                raise ValueError("Missing or malformed search evolution")
            utility, evolution, extra = extra[1:4], extra[4:10], extra[10:]
            uniform, forced = self._check_plan([1] * len(self.sources))
        if k >= 20:
            if len(extra) != 6 or extra[0] != "revision":
                raise ValueError("Missing or malformed search revision")
            first = 10 + 8 * ((k - 20) // 8)
            earliest = max(2, first - 12)
            earlier, repairs = extra[4].split("/"), extra[5].split("/")
            if len(earlier) != start - earliest or len(repairs) != k - first:
                raise ValueError("Invalid revision trial count")
            rows = earlier + rows
        elif extra:
            raise ValueError("Unexpected search revision")
        sequence = [i for _, i in episodes]
        paths = {}
        for pos, row in enumerate(rows, earliest):
            priors, _ = self._priors(sequence[:pos], episodes[pos][0])
            paths[pos] = self._paths(row, episodes[pos], dict(zip(_POLICIES, priors)))

        scores, best = tactics.prices(paths, k)
        if scores != _policy_scores(paths, k):
            raise ValueError("Executable search costs disagree with policy paths")
        winner = _number(policy, len(_POLICIES) - 1)
        priors, suffix = self._priors(sequence)
        if (_POLICIES[winner] != best
                or [_number(t, 256, 1) for t in totals.split(",")] != list(scores.values())
                or [_number(w, 257, 1) for w in weights.split(",")] != priors[winner]):
            raise ValueError("Inconsistent search evaluation")
        actual = priors[winner]
        trials = [dict(lesson=episodes[i][0], paths=paths[i]) for i in range(start, k)]
        evaluation = dict(policy=best, weights=actual, scores=scores,
                          episodes=[dict(lesson=ref, candidate=i) for ref, i in episodes],
                          trials=trials, context=suffix)
        reports = dict(evaluation=evaluation)
        if extra:
            alternatives = {}
            pairs = _LAGS + tuple((0, lag) for lag in range(7, first + 1))
            for pos, row in enumerate(repairs, first):
                options = {pair: _repair_weights(episodes, pos, len(actual), pair) for pair in pairs}
                alternatives[pos] = self._paths(row, episodes[pos], options)
            revision = _check_revision(episodes, paths, alternatives, actual, extra[1:4])
            tactics.revision(revision, episodes, paths, actual)
            reports["revision"] = revision
            actual = revision["weights"]
            if evolution:
                reports["evolution"] = self._evolution(evolution, episodes, alternatives, revision)
                reports["utility"] = _check_utility(self.bank, sequence, uniform, forced,
                                                    reports, utility)
                tactics.utility(reports["utility"], sequence, self.bank, reports["evolution"]["weights"])
                actual = reports["utility"]["weights"]
                if any(w != 1 for w in actual):
                    self._check_plan(actual)
                for kind, claims in (("representation", representation), ("boundary", boundary),
                                     ("language", language)):
                    reports[kind] = self._representation(sequence, forced[uniform], reports, claims, kind)
                proposal = reports["language"]
                if proposal["program"]:
                    from cj.algebra import describe, experiment
                    algebra = describe(proposal["program"], sequence[first - 18:])
                    if algebra["maps"][algebra["current"]][0] != proposal["state"]:
                        raise ValueError("Event composition disagrees with state replay")
                    # Seven monitored solutions fit before the next review.
                    # A hypothetical test has no role in choosing the plan.
                    if proposal["status"] == "active" and len(proposal["trials"]) == 10:
                        test = experiment(proposal["program"], proposal["state"])
                        if test:
                            algebra["experiment"] = test
                    reports["algebra"] = algebra
                if k >= 36:
                    proposal = self._representation(sequence, forced[uniform], reports,
                                                    constructor, "constructor")
                    reports["constructor"] = proposal
                    if proposal["program"]:
                        from cj.constructor import describe, generations
                        from cj.constructor_evidence import evidence
                        from cj.constructor_probe import experiment as probe
                        program = proposal["program"]
                        machine = describe(program, proposal["map"], sequence[first - 26:first - 9])
                        source = program["source"]
                        observed = sequence[first - 9:]
                        events = [source["events"][i - 1] for i in observed]
                        groups = [source["classes"][i - 1] for i in observed]
                        # The evidence bound is separate from the size of our
                        # chosen continuation. Never use either to rescore it.
                        machine["design_evidence"] = evidence(events[:9], groups[:9])
                        machine["evidence"] = evidence(events, groups)
                        machine["generations"] = generations(program["word"], machine)
                        machine["experiment"] = probe(program["word"])
                        reports["construction"] = machine
                actual = proposal["weights"]
        return actual, reports


class _History:
    """Check proof references against the journal, without running any rules."""

    def __init__(self, proofs: list[dict]):
        self.proofs = proofs
        self.versions = {"cube": "v1"}
        self.bindings = {}  # name -> (scope command ID, immutable lesson IDs, search)
        self.live = {}  # current single-name numeric lessons, including duplicates
        self.steps = {}  # flattened pair paths, with each conditional as one step
        self.costs = {}  # worst-case steps, including conditional internals
        self.selectors = {}  # learned predicates -> witnessed branch choices by input
        self.test_sources = {}  # predicate ancestry, excluding scalar branches and rivals
        self.joint_inputs = {}  # earliest reachable witness for a fixed pair of tests
        self.outputs = {}  # previously reported (lesson ID, input) -> output
        self.excluded = set()  # exact residuals attest that this default did not fit
        self.recipes = {}
        self.decisions = {}
        self.active = {}
        self.reported = {}
        self.inputs = {}
        self.traces = set()
        self.changes = {}
        self.barriers = {}
        self.executed = set()
        self.epoch = 0

    def _first(self, exclude: Optional[str] = None, primitives: bool = False) -> list[int]:
        first = {}
        for ref, name in self.live.items():
            if name != exclude and (not primitives or self.proofs[ref]["catalog"] != DISCOVERY):
                first.setdefault(name, ref)
        return list(first.values())

    def _ancestry(self, refs: list[int]) -> set[int]:
        # Authority depends on the whole scope, even unused alternatives.
        pending = refs.copy()
        seen = set()
        while pending:
            ref = pending.pop()
            if ref not in seen:
                seen.add(ref)
                pending.extend(self.proofs[ref]["stages"][0].get("scope", ()))
        return seen

    def _bind(self, number: int, name: str, words: list[str]) -> None:
        if self.versions.get(name) != DISCOVERY:
            raise ValueError("Expected a discovery catalog for scope")
        if words == ["auto"]:
            if self.bindings.pop(name, None) is None:
                raise ValueError("Expected a pinned discovery scope")
            return
        search = words[0] if len(words) == 1 and words[0] in ("induce", "invent", "invent2") else None
        if search and any(self.active.get(n) == name for n in self.traces):
            raise ValueError("Conditional discovery requires final measurements")
        limit = INDUCTION_LIMIT if search else DISCOVERY_LIMIT
        refs = self._first(name) if search or words == ["saved"] else _event_ids(",".join(words), number - 1)
        if (not 2 <= len(refs) <= limit or any(ref not in self.live for ref in refs)
                or len({self.live[ref] for ref in refs}) != len(refs)
                or any(self.live[ref] == name for ref in self._ancestry(refs))):
            raise ValueError("Invalid discovery scope references")
        costs = sorted(self.costs[ref] for ref in refs)
        worst = 1 + costs[-1] if search else sum(costs[-2:])
        if search in ("invent", "invent2"):
            worst += min(2, sum(ref in self.selectors for ref in refs))
        if worst > STEP_LIMIT:
            raise ValueError("Discovery scope exceeds step limit")
        self.bindings[name] = number, refs, search

    def advance(self, number: int, op: str, words: list[str], target: str) -> None:
        name = target.partition(" ")[0]
        if op == "scope":
            self._bind(number, name, words[1:])
        if op == "catalog":
            self.bindings.pop(name, None)
        if op in ("correct", "withdraw") and self.active.pop(int(words[0]), None) != name:
            raise ValueError("Expected an active observation")
        report = op in ("teach", "trace", "correct", "ball", "wood", "marble", "metal")
        if report:
            self.active[number] = name
            if name == "cube":
                self.inputs[number] = (self.inputs[int(words[0])] if op == "correct" else
                                       ("ball", "wood", "marble", "metal").index(op))
                self.reported[number] = int(words[-1] == "floats")
            else:
                self.reported[number] = _number(words[-1], 9999)
                self.inputs[number] = int(target.partition(" ")[2])
                if op == "trace" or (op == "correct" and int(words[0]) in self.traces):
                    if name in self.bindings and self.bindings[name][2]:
                        raise ValueError("Cannot trace a conditional subject")
                    self.traces.add(number)
        if op == "recover":
            self.epoch += 1
            self.live.clear()
            self.recipes.clear()
            self.changes[number] = self.barriers[number] = {"*"}
            return
        changed = {name} if report or op in ("withdraw", "scope", "catalog") else set()
        hard = {name} if op in ("scope", "catalog") else set()
        ambient = False
        if op == "learn" and name != "cube" and "/" not in name:
            ambient = self.versions.get(name) != DISCOVERY and name not in self.live.values()
            stage = self.proofs[number]["stages"][0]
            if stage.get("pairs"):
                pair = stage["pairs"][0]
                self.steps[number] = self.steps[pair["first"]] + self.steps[pair["second"]]
                self.costs[number] = self.costs[pair["first"]] + self.costs[pair["second"]]
            else:
                self.steps[number] = (number,)
                self.costs[number] = 1
                if stage.get("routes"):
                    route, = stage["routes"]
                    self.costs[number] += max(self.costs[ref] for ref in route["lessons"])
                    if len(route["lessons"]) > 1:
                        self.selectors[number] = {}
                if stage.get("operators"):
                    operator, = stage["operators"]
                    self.costs[number] += len(operator["tests"]) + max(
                        self.costs[ref] for ref in operator["branches"])
                    if len(operator["branches"]) > 1:
                        self.selectors[number] = {}
            if number in self.selectors:
                ancestors = {number}
                if stage.get("operators"):
                    for ref in stage["operators"][0]["tests"]:
                        ancestors.update(self.test_sources[ref])
                self.test_sources[number] = ancestors
            # Save all witnessed endpoints, not just the input at which
            # the lesson was granted. A trace constrains an intermediate.
            self._output(number, stage["input"], self.proofs[number]["value"])
            for n in self.proofs[number]["active"]:
                if n not in self.traces:
                    self._output(number, self.inputs[n], self.reported[n])
            self.live[number] = name
        elif changed:
            ambient = any(owner == name and self.proofs[ref]["catalog"] != DISCOVERY
                          for ref, owner in self.live.items())
        if ambient:
            hard.update(owner for owner, mode in self.versions.items()
                        if mode == DISCOVERY and owner not in self.bindings)
        # Every lesson references earlier IDs. A single chronological pass
        # therefore propagates a loss through any number of frozen scopes.
        if changed or hard:
            retired = set()
            for ref, owner in list(self.live.items()):
                if (owner in changed or owner in hard
                        or retired.intersection(self.proofs[ref]["stages"][0].get("scope", ()))):
                    retired.add(ref)
                    del self.live[ref]
            hard.update(owner for owner, (_, refs, _) in self.bindings.items() if retired.intersection(refs))
            self.changes[number] = changed | hard
            for owner in self.changes[number]:
                self.recipes.pop(owner, None)
            if hard:
                self.barriers[number] = hard

    def revisions(self, proof: dict, after: int = 0, hard: bool = False) -> list[int]:
        names = {"*", *proof.get("subject", "cube").split("/")}
        index = self.barriers if hard else self.changes
        revisions = [n for n, changed in index.items() if n > after and names.intersection(changed)]
        if hard:
            # Restoring a lost conditional cannot restore its authority.
            fixed = {s["name"]: _recipe(s) for s in proof.get("stages", [])
                     if (s.get("routes") or s.get("operators")) and _definite(s)}
            if fixed:
                for n, changed in self.changes.items():
                    if n > after and changed.intersection(fixed) and any(
                            s["name"] in fixed and _recipe(s) != fixed[s["name"]]
                            for s in self.proofs[n].get("stages", [])):
                        revisions.append(n)
                revisions = sorted(set(revisions))
        return revisions

    def _known(self, ref: int, x: int, default=None):
        if (ref, x) in self.outputs:
            return self.outputs[ref, x]
        # The source may also have answered this question directly, at
        # the same evidence revision, before or after it was learned.
        source = self.proofs[ref]
        prior = self.decisions.get((f'{source["subject"]} {x}', source["generation"]))
        return prior["value"] if prior else default

    def _signal(self, ref: int, x: int) -> bool:
        if ref not in self.selectors:
            raise ValueError("Expected an earlier learned predicate")
        choices = self.selectors[ref]
        if x not in choices:
            self._branch(ref, x)
        return choices[x]

    def _selection(self, operator: dict, x: int) -> tuple[int, int]:
        # Follow just the branch choices attested by earlier lessons.
        # Origin alone searches for a table and evaluates scalar functions.
        if not operator["tests"]:
            return 0, operator["branches"][int(x in operator["exceptions"])]
        bucket = 0
        for ref in operator["tests"]:
            bucket = 2 * bucket + self._signal(ref, x)
        return bucket, operator["branches"][(operator["table"] >> bucket) & 1]

    def _branch(self, ref: int, x: int) -> int:
        source = self.proofs[ref]["stages"][0]
        if "routes" in source:
            route, = source["routes"]
            branch, = selected(route, x)
            default = route["lessons"][0]
        else:
            operator, = source["operators"]
            _, branch = self._selection(operator, x)
            default = operator["branches"][0]
        if ref in self.selectors:
            self.selectors[ref][x] = branch != default
        return branch

    def _output(self, ref: int, x: int, y: Optional[int], record: bool = True) -> None:
        # An immutable lesson must make the same claim in every route,
        # nested pair, and hypothetical probe, including failures.
        if self._known(ref, x, y) != y or (ref, x, y) in self.excluded:
            raise ValueError("Inconsistent discovery recipe continuity")
        if record:
            self.outputs[ref, x] = y
        stage = self.proofs[ref]["stages"][0]
        if stage.get("routes") or stage.get("operators"):
            self._output(self._branch(ref, x), x, y, record)
        elif y is None and not stage.get("pairs"):
            raise ValueError("Missing primitive lesson output")

    def _check_path(self, pair: dict, argument: int) -> None:
        first = self.steps[pair["first"]]
        steps = first + self.steps[pair["second"]]
        boundary, count = len(first), len(steps)
        path = pair.get("path")
        if (count > 2) != bool(path):
            raise ValueError("Wrong path for discovery lesson pair")
        if path:
            mid = path[boundary - 1] if len(path) >= boundary else None
            if (len(path) > count or (len(path) == count and path[-1] != pair["value"])
                    or (len(path) < count and pair["value"] is not None)
                    or pair["intermediate"] != mid):
                raise ValueError("Wrong discovery path boundary")
        else:
            mid = pair["intermediate"]
            path = [mid, pair["value"]] if mid is not None and 0 <= mid <= 999 else [mid]
        self._output(pair["first"], argument, mid)
        if mid is not None and 0 <= mid <= 999:
            self._output(pair["second"], mid, pair["value"])
        for ref, value in zip(steps, path):
            self._output(ref, argument, value)
            argument = value

    def _points(self, stage: dict, verdict: str, omitted: int) -> dict[int, int]:
        # Duplicates at one input provide only one witness for a branch.
        points = {}
        for n, owner in self.active.items():
            if owner == stage["name"] and n != omitted:
                x, y = self.inputs[n], self.reported[n]
                if points.setdefault(x, y) != y and verdict != "conflict":
                    raise ValueError("Contradictory induction evidence")
        if (not points) != (verdict == "missing") or (verdict == "limit" and len(points) < 2):
            raise ValueError("Inconsistent induction evidence")
        return points

    def _check_routes(self, stage: dict, points: dict[int, int]) -> None:
        # A cut describes the entire gap between adjacent measurements.
        for route in stage["routes"]:
            support = [0] * len(route["lessons"])
            for lo, hi in route["cuts"]:
                if lo not in points or hi + 1 not in points or any(lo < x <= hi for x in points):
                    raise ValueError("Unwitnessed induction cut")
            for x, y in points.items():
                region = sum(x > hi for _, hi in route["cuts"])
                support[region] += 1
                self._output(route["lessons"][region], x, y)
            if route["thin"] != [count == 1 for count in support]:
                raise ValueError("Invalid induction support")
            for ref, y in zip(selected(route, stage["input"]), route["outputs"]):
                self._output(ref, stage["input"], y)

    def _joint_gap(self, stage: dict, observed: set[int]) -> Optional[int]:
        """Find a missing selector combination behind an apparent shortcut."""
        operators = stage.get("operators", ())
        binding = self.bindings.get(stage["name"])
        if (not binding or binding[2] != "invent2" or len(observed) < 3
                or len(operators) != 1):
            return None
        operator, = operators
        eligible = [ref for ref in stage["scope"] if ref in self.selectors]
        if len(operator["tests"]) == 1:
            # A transfer already includes its own component tests.
            root, = operator["tests"]
            pairs = ((root, ref) for ref in eligible if ref not in self.test_sources[root])
        elif len(operator["branches"]) == 1 and max(observed) - min(observed) + 1 == len(observed):
            # An intact skill names no test. Once its span is covered,
            # all pairs count, in the order their sources were learned.
            pairs = combinations(eligible, 2)
        else:
            return None
        for test, other in pairs:
            if other < test:
                test, other = other, test
            seen = frozenset((self._signal(test, x), self._signal(other, x)) for x in observed)
            if len(seen) != 3:
                continue
            # Only the predicates matter here. A scalar branch could
            # itself fail at the first input exposing the fourth pairing.
            key = test, other, seen
            if key not in self.joint_inputs:
                self.joint_inputs[key] = next(
                    (x for x in range(1000)
                     if (self._signal(test, x), self._signal(other, x)) not in seen),
                    None)
            if self.joint_inputs[key] is not None:
                return self.joint_inputs[key]
        return None

    def _check_operators(self, stage: dict, points: dict[int, int]) -> None:
        operators = stage["operators"]
        witnesses = []
        for operator in operators:
            tests = operator["tests"]
            exceptions = operator["exceptions"]
            default = operator["branches"][0]
            if not set(exceptions) < points.keys() or 2 * len(exceptions) > len(points):
                raise ValueError("Missing operator witnesses")
            # A larger exception set would have a shorter reverse fit.
            # At exact equality the complementary assignment must tie.
            if 2 * len(exceptions) == len(points) and not any(
                    rival["branches"] == operator["branches"][::-1]
                    and rival["exceptions"] == sorted(points.keys() - set(exceptions))
                    for rival in operators):
                raise ValueError("Missing complementary operator")
            for x in exceptions:
                # A literal exception is a mismatch, not an arbitrary
                # reassignment of an input also covered by the default.
                if self._known(default, x) == points[x]:
                    raise ValueError("Spurious operator exception")
                self.excluded.add((default, x, points[x]))
            buckets = set()
            support = {ref: [] for ref in operator["branches"]}
            for x, y in points.items():
                bucket, branch = self._selection(operator, x)
                buckets.add(bucket)
                support[branch].append((x, y))
                self._output(branch, x, y)
            witnesses.append(support)
            if len(buckets) != 1 << len(tests):
                raise ValueError("Unwitnessed operator bucket")
            if tests:
                ready = len(points) >= 3
            else:
                ready = len(points) - len(exceptions) >= 2 and len(points) == max(points) - min(points) + 1
            if ready and len(operators) == 1:
                ready = self._joint_gap(stage, set(points)) is None
            _, chosen = self._selection(operator, stage["input"])
            if operator["ready"] != ready or operator["selected"] != chosen:
                raise ValueError("Invalid operator support or selected branch")
            self._output(chosen, stage["input"], operator["output"])
        # If two lessons already gave identical answers on every witness
        # for a displayed role, dropping the alias can turn a tie into
        # authority. Compare only known receipts for that same selector.
        for op, support in zip(operators, witnesses):
            roles = [alt["branches"] for alt in operators if all(
                alt[field] == op[field] for field in ("tests", "table", "exceptions"))]
            for i, ref in enumerate(op["branches"]):
                branches = op["branches"].copy()
                for alias in stage["scope"]:
                    branches[i] = alias
                    if branches not in roles and all(self._known(alias, x) == y for x, y in support[ref]):
                        raise ValueError("Missing witnessed operator alternative")
            if len(op["tests"]) == 1:
                # A transferred predicate can have a witnessed alias
                # even when the two lessons compute unrelated numbers.
                choices = self.selectors[op["tests"][0]]
                tests = [alt["tests"] for alt in operators if alt["branches"] == op["branches"]]
                for ref in stage["scope"]:
                    if ref in self.selectors and [ref] not in tests and all(
                            self.selectors[ref].get(x) == choices[x] for x in points):
                        raise ValueError("Missing witnessed predicate alternative")

    def _check_interior(self, stage: dict, challenge: dict, observed: set[int]) -> None:
        winner, = stage["routes"][0]["lessons"]
        x, rival = challenge["input"], challenge["rival"]
        a, b = challenge["outputs"]
        self._output(winner, x, a, record=False)
        self._output(rival, x, b, record=False)
        # Leave two witnesses on each side. Stable sorts preserve earlier
        # gaps and lower inputs on ties. Only witnessed outputs can prove
        # that an earlier experiment would distinguish two lessons.
        points = sorted(observed)
        gaps = zip(points[1:-2], points[2:-1])
        for lo, hi in sorted(gaps, key=lambda gap: gap[1] - gap[0], reverse=True):
            if hi - lo < 3:
                break
            for q in sorted(range(lo + 1, hi), key=lambda n: abs(2 * n - lo - hi)):
                y = a if q == x else self._known(winner, q)
                if y is None or not 0 <= y <= 9999:
                    continue
                for ref in stage["scope"]:
                    if q == x and ref == rival:
                        return
                    other = self._known(ref, q)
                    if other is not None and 0 <= other <= 9999 and other != y:
                        raise ValueError("Skipped a known induction check")
        raise ValueError("Invalid induction check input")

    def _check_fill(self, operator: dict, observed: set[int], x: int) -> None:
        lo, hi = min(observed), max(observed)
        missing = object()
        # The first reportable gap takes priority. A witnessed output
        # can disprove a claimed skip without running the source lesson.
        for q in chain(range(lo + 1, hi), (hi + 1, lo - 1), range(1000)):
            if q in observed or not 0 <= q <= 999:
                continue
            _, ref = self._selection(operator, q)
            y = self._known(ref, q, missing)
            if y is missing:
                if q == x:
                    return
            elif y is not None and 0 <= y <= 9999:
                if q == x:
                    return
                raise ValueError("Skipped a known operator measurement")
        raise ValueError("Invalid operator measurement")

    def check_challenge(self, proof: dict, challenge: Optional[dict]) -> None:
        # Ordinary trials follow stage order. A speculative interior
        # check can never displace a required measurement.
        for stage in proof.get("stages", []):
            if stage.get("operators"):
                inputs = {self.inputs[n] for n, owner in self.active.items() if owner == stage["name"]}
                gap = self._joint_gap(stage, inputs)
                if gap is not None:
                    if challenge != dict(kind="fill", input=gap, name=stage["name"]):
                        raise ValueError("Missing joint predicate measurement")
                    return
            if challenge and challenge["name"] == stage["name"] and challenge.get("kind") != "check":
                break
        if not challenge:
            return
        name, x = challenge["name"], challenge["input"]
        for stage in proof.get("stages", []):
            if stage["name"] != name or not ("routes" in stage or "operators" in stage):
                continue
            observed = {self.inputs[n] for n, owner in self.active.items() if owner == name}
            if x in observed:
                raise ValueError("Induction challenge repeats an observation")
            if challenge.get("kind") == "check":
                return self._check_interior(stage, challenge, observed)
            # A proposed experiment may make new claims, but cannot
            # contradict the saved lessons at an already witnessed input.
            if "operators" in stage:
                if challenge.get("kind") == "fill":
                    return self._check_fill(stage["operators"][0], observed, x)
                refs = {self._selection(op, x)[1] for op in stage["operators"]}
            else:
                refs = {ref for route in stage["routes"] for ref in selected(route, x)}
            missing = object()
            known = [y for ref in refs if (y := self._known(ref, x, missing)) is not missing]
            unknown = len(refs) - len(known)
            if (None in known or len(set(challenge.get("outputs", ())).difference(known)) > unknown
                    or (challenge.get("kind") == "fill" and known and not 0 <= known[0] <= 9999)):
                raise ValueError("Inconsistent induction challenge")

    def _strategy_sources(self, stage: dict) -> list[list[int]]:
        # A resolved task counts once, even if its lesson was saved more
        # than once. No task can increase its own weight through a descendant.
        name = stage["name"]
        operators = stage["operators"]
        sources = [[] for _ in operators]
        for ref in self._first(name):
            saved = self.proofs[ref]["stages"][0].get("operators")
            if not saved or any(self.live[r] == name for r in self._ancestry([ref])):
                continue
            prior, = saved
            for op, ids in zip(operators, sources):
                # A test can transfer to new output roles. Literal rules
                # and whole lessons need the exact recipe to match.
                fields = ("tests", "table") if op["tests"] else ("tests", "branches", "exceptions")
                if all(prior[key] == op[key] for key in fields):
                    ids.append(ref)
        return sources

    def check_questions(self, stage: dict, questions: dict, leaves: list, stop: int = 1000) -> None:
        # Verify only columns witnessed by receipts or the proposed tree.
        # A known split can disprove an absent strategy or premature leaf.
        # Hypothetical outcomes stay local and never enter the evidence.
        missing = object()
        seen = set()
        inputs = {x for _, x in self.outputs} | questions.keys()
        inputs.update(p["input"] for p in self.decisions.values() if "input" in p)
        for x in sorted(inputs):
            if x > stop:
                break
            forecasts = questions.get(x)
            values = {}
            roles = []
            for i, op in enumerate(stage["operators"]):
                _, ref = self._selection(op, x)
                if forecasts:
                    self._output(ref, x, forecasts[i], record=False)
                # Operators can share the same underlying scalar lesson.
                while True:
                    source = self.proofs[ref]["stages"][0]
                    if not (source.get("routes") or source.get("operators")):
                        break
                    ref = self._branch(ref, x)
                roles.append(ref)
                if forecasts and values.setdefault(ref, forecasts[i]) != forecasts[i]:
                    raise ValueError("Inconsistent search outcomes")
            column = [self._known(ref, x, values.get(ref, missing)) for ref in roles]
            if any(y is not missing and (y is None or not 0 <= y <= 9999) for y in column):
                if forecasts:
                    raise ValueError("Unreportable search input")
                continue
            if missing in column or len(set(column)) == 1:
                continue
            signature = tuple(column.index(y) for y in column)
            if forecasts and signature in seen:
                raise ValueError("Repeated search partition")
            if not forecasts and signature not in seen:
                raise ValueError("Missing witnessed search partition")
            seen.add(signature)
            if x < stop and any(len({column[i - 1] for i in leaf}) > 1 for leaf in leaves):
                raise ValueError("Unfinished search branch")

    def read_strategy(self, stage: dict, trial: dict, program: str) -> dict:
        """Validate the proposed decision tree and its associated search reports."""
        cost, depth, count, flag, ids, encoded, bank, *fields = program.split(":")
        n = len(stage["operators"])
        sources = [_event_ids(group, 256) for group in ids.split("/")]
        if sources != self._strategy_sources(stage):
            raise ValueError("Invalid search experience")
        # Three candidates admit four nontrivial partitions, four admit
        # fourteen. Larger sets can reach the bounded search frontier.
        partitions = _number(count, {3: 4, 4: 14}.get(n, PARTITION_LIMIT), 1)
        truncated = bool(_number(flag, 1))
        if truncated and partitions != PARTITION_LIMIT:
            raise ValueError("Invalid search truncation")
        observed = {self.inputs[k] for k, owner in self.active.items() if owner == stage["name"]}
        # Every available partition has a witness. Truncation also needs a
        # witness for the first excluded partition, which no node can use.
        questions = {}
        last = -1
        for row in bank.split("/"):
            argument, *tokens = row.split(",")
            last = _number(argument, 999, last + 1)
            outputs = [_number(token, 9999) for token in tokens]
            if last in observed or len(outputs) != n or len(set(outputs)) < 2:
                raise ValueError("Invalid partition witness")
            questions[last] = outputs
        if len(questions) != partitions + truncated:
            raise ValueError("Inconsistent search partition count")
        stop = last if truncated else 1000
        review = _SearchReview(sources, {x: row for x, row in questions.items() if x < stop})
        weights, reports = review.read(fields)
        utility = reports.get("utility", {})
        records = iter(encoded.split("/"))
        leaves = []

        def visit(indices, path):
            record = next(records, "").split(",")
            if _number(record[0], (1 << n) - 1) != sum(1 << (i - 1) for i in indices):
                raise ValueError("Invalid search candidates")
            node = dict(candidates=indices)
            if len(record) == 1:
                leaves.append(indices)
                return node, 0, 0
            x = _number(record[1], 999)
            if len(record) != len(indices) + 2 or x in path:
                raise ValueError("Invalid search question")
            if not path and utility.get("status") == "active":
                # Only the first question can override the uniform optimum.
                # Every subtree must still match the checked continuation.
                if x != utility["input"]:
                    raise ValueError("Search root disagrees with the utility program")
                values = review.bank[x]
            else:
                values = review.question(indices, weights, x)
            groups = {}
            for i, token in zip(indices, record[2:]):
                y = _number(token, 9999)
                if values[i - 1] != y:
                    raise ValueError("Search branch disagrees with partition witness")
                groups.setdefault(y, []).append(i)
            total = sum(weights[i - 1] for i in indices)
            height = 0
            branches = []
            for y, subset in groups.items():
                child, work, levels = visit(subset, path | {x})
                total += work
                height = max(height, levels + 1)
                branches.append(dict(output=y, next=child))
            node.update(input=x, branches=branches)
            return node, total, height

        tree, total, height = visit(list(range(1, n + 1)), set())
        if (next(records, None) is not None or tree.get("input") != trial["input"]
                or [b["output"] for b in tree["branches"][:2]] != trial["outputs"]
                or _number(cost, total) != total or _number(depth, n - 1) != height):
            raise ValueError("Inconsistent search summary")
        self.check_questions(stage, questions, leaves, stop)
        self.bank = review.bank
        return dict(name=stage["name"], sources=sources, cost=total, depth=height,
                    partitions=partitions, truncated=truncated, tree=tree, **reports)

    def depends_on(self, refs: list[int], omitted: int) -> bool:
        return any(omitted in self.proofs[ref]["active"]
                   for ref in self._ancestry([ref for ref in refs if ref in self.live]))

    def check_stages(self, proof: dict, omitted: int = 0) -> None:
        for stage in proof.get("stages", []):
            name = stage["name"]
            if self.versions.get(name) == CYCLE:
                # Every known cell must cite a reported outcome. Only
                # Origin associates those outcomes with input phases.
                values = [self.reported[n] for n, owner in self.active.items()
                          if owner == name and n != omitted]
                for rule in stage["rules"]:
                    if "cycle" in rule:
                        known = [cell for cell in rule["cycle"] if cell is not None]
                        if set(known) != set(values) or len(known) > len(values):
                            raise ValueError("Cycle does not match reported outcomes")
            if "scope" not in stage:
                continue
            if name in self.bindings:
                binding, scope, search = self.bindings[name]
                expired = [ref for ref in scope if ref not in self.live
                           or (omitted and self.depends_on([ref], omitted))]
                if (stage.get("binding") != binding or stage.get("expired") != expired
                        or ("routes" in stage) != (search == "induce")
                        or ("operators" in stage) != (search in ("invent", "invent2"))):
                    raise ValueError("Wrong discovery binding or expired references")
            else:
                scope = self._first(self.active.get(omitted), primitives=True)[:DISCOVERY_LIMIT + 1]
                if "binding" in stage:
                    raise ValueError("Unexpected discovery binding")
            if stage["scope"] != scope:
                raise ValueError("Wrong lesson references in discovery stage")
            if ("routes" in stage or "operators" in stage) and not stage["expired"]:
                verdict = proof["verdict"] if stage is proof["stages"][-1] else "value"
                points = self._points(stage, verdict, omitted)
                if "operators" in stage:
                    self._check_operators(stage, points)
                else:
                    self._check_routes(stage, points)
            for pair in stage["pairs"]:
                self._check_path(pair, stage["input"])

    def check(self, proof: dict, target: str) -> None:
        if _target(proof) != target:
            raise ValueError("Origin returned a proof for a different question")
        names = target.split(" ")[0].split("/")
        if target == "cube":
            if proof["catalog"] != self.versions["cube"]:
                raise ValueError("Wrong cube catalog in proof")
        else:
            expected = [self.versions.get(name, "affine-v1") for name in names]
            if numeric_modes(proof["catalog"], names) != expected:
                raise ValueError("Wrong numeric catalog in proof")
            self.check_stages(proof)
            for stage in proof["stages"]:
                recipe = _recipe(stage)
                if self.recipes.setdefault(stage["name"], recipe) != recipe:
                    raise ValueError("Inconsistent discovery recipe continuity")
        if (proof["epoch"] != self.epoch or proof["generation"] != max(self.revisions(proof), default=0)
                or proof["active"] != [n for n, owner in self.active.items() if owner in names]):
            raise ValueError("Inconsistent proof evidence revision")
        prior = self.decisions.setdefault((target, proof["generation"]), proof)
        if dict(prior, ticks=proof["ticks"], score=proof["score"]) != proof:
            raise ValueError("Inconsistent decision for the same evidence revision")


def _check_use(op: str, command: str, source: dict, current: dict) -> None:
    # A successful replay must point back to a receipt that actually
    # granted the requested use under the same evidence revision.
    kinds = {"execute": ("plan",), "apply": ("learn",)}.get(op, ("predict", "apply", "renew"))
    gate = "learn" if op in ("learn", "apply") else "act"
    if command.partition(" ")[0] not in kinds or not source[gate]:
        raise ValueError("Invalid source permission")
    if any(source[key] != current[key] for key in ("generation", "epoch", "catalog")):
        raise ValueError("Stale source receipt")
    # At a new input a lesson may stop at a range error. Every attempted
    # stage must still use exactly the procedure that the source granted.
    if op == "apply" and source.get("input") != current.get("input"):
        if current["verdict"] not in ("value", "range") or any(
                _recipe(old) != _recipe(new) for old, new in zip(source["stages"], current["stages"])):
            raise ValueError("Changed source procedure")
    elif dict(source, ticks=current["ticks"], score=current["score"]) != current:
        raise ValueError("Changed source decision")


def _check_targets(commands: list[str], proofs: list[dict], request: Optional[str], replay) -> _History:
    # Check the identity of each receipt against its request. A valid proof
    # from another question or catalog cannot be substituted for this one.
    history = _History(proofs)
    history.check(proofs[0], "cube")
    replay.current = replay.decide(proofs[0], history, 0)
    for number, command in enumerate(commands, 1):
        op, *words = command.split(" ")
        if op in ("teach", "trace", "predict") and words:
            if op == "trace" and history.versions.get(words[0]) != DISCOVERY:
                raise ValueError("Expected a discovery trace")
            target = " ".join(words[:2])
        elif op == "scope" and words:
            target = f"{words[0]} 0"
        elif op == "catalog" and len(words) == 2:
            target = f"{words[0]} 0"
            if words[1] not in _MODES:
                raise ValueError("Unknown numeric catalog version")
            history.versions[words[0]] = _MODES[words[1]]
        elif op == "catalog" and len(words) == 1:
            target = "cube"
            history.versions["cube"] = words[0]
        elif op in ("withdraw", "correct", "learn", "apply", "plan", "act", "execute", "renew") and words:
            source = _number(words[0], number - 1, 1)
            target = _target(proofs[source])
            if op in ("learn", "apply", "plan", "act", "execute"):
                _check_use(op, commands[source - 1], proofs[source], proofs[number])
            if op == "execute":
                if source in history.executed:
                    raise ValueError("Plan already executed")
                history.executed.add(source)
            if op == "renew":
                # Only the answer carries over. A renewed prediction may
                # now have a different lesson or no unique lesson at all.
                _check_continuity(proofs[source], proofs[number])
                if (commands[source - 1].split()[0] not in ("predict", "apply", "renew")
                        or history.revisions(proofs[source], source, hard=True)):
                    raise ValueError("Inconsistent answer continuity")
            if op == "apply" and len(words) == 2:
                target = target.partition(" ")[0] + " " + words[1]
        else:
            target = "cube"
        history.advance(number, op, words, target)
        history.check(proofs[number], target)
        replay.observe(history, number, op, words)
    if request is not None:
        target = _target(proofs[int(request[1:])]) if request.startswith("@") else request
        history.check(proofs[-1], target)
    return history


def _probe(line: str, revision: int, proofs: list[dict], omitted: int, history: _History, outcome) -> dict:
    current = proofs[-1]
    without = _proof(line, revision)
    # An indirect report must belong to a lesson in an attempted stage.
    # Its original lesson receipt establishes the report's identity.
    if omitted not in current["active"] and not any(
            history.depends_on(stage.get("scope", []), omitted) for stage in current.get("stages", [])):
        donors = (outcome.evidence or {}).get("sources", {})
        if without != current or not any(ref == omitted for rows in donors.values() for ref, _, _ in rows):
            raise ValueError("Unrelated evidence probe")
        # Origin attested that this is an active final observation with
        # no ordinary role. The joint evaluator removes its sequence role.
        return without
    unchanged = ("catalog", "generation", "epoch", "ticks", "score")
    if (_target(without) != _target(current)
            or without["active"] != [n for n in current["active"] if n != omitted]
            or any(without[key] != current[key] for key in unchanged)):
        raise ValueError("Inconsistent evidence probe")
    history.check_stages(without, omitted)
    return without


def _measurements(subject: str, history: _History) -> list:
    """Recover active final observations from the independently checked journal."""
    # Corrections inherit their input and role. Traces describe intermediate
    # results, even if a final observation also exists at the same input.
    ids = [ref for ref, owner in history.active.items()
           if owner == subject and ref not in history.traces]
    ids.sort(key=lambda ref: (history.inputs[ref], ref))
    return [[ref, history.inputs[ref], history.reported[ref]] for ref in ids]


def _sequence_evidence(subject: str, observations: list, history: _History) -> dict:
    """Attach other measured sequences from the same verified journal revision."""
    evidence = dict(subject=subject, observations=observations)
    if not set(range(16)).issubset(x for _, x, _ in observations):
        return evidence

    # Count distinct inputs to establish coverage only. Keep all final
    # reports, including disagreements, for the sequence review itself.
    coverage = {}
    for ref, name in history.active.items():
        if name not in (subject, "cube") and ref not in history.traces:
            coverage.setdefault(name, set()).add(history.inputs[ref])
    required = set(range(60))
    names = sorted(name for name, inputs in coverage.items() if required <= inputs)
    if len(names) >= 2:
        evidence["sources"] = {name: _measurements(name, history) for name in names}
    elif names and set(range(22)).issubset(x for _, x, _ in observations):
        # One example can teach a recursive subsystem if the original
        # problem demonstrates the insufficiency of a twelve-lag rule.
        from . import evaluation, rewrite

        rows = _measurements(names[0], history)
        source = evaluation.read(rows)
        if source.conflict is None and rewrite.collision(source.prefix):
            evidence["sources"] = {names[0]: rows}
    return evidence


def _practice(details, history, native):
    """A measured process can predict a role in the search for a different lesson."""
    strategy = details.get("strategy", {})
    episodes = strategy.get("evaluation", {}).get("episodes", [])
    if len(episodes) < 22:
        return
    from . import evaluation, learning, practice

    start = episodes[0]["lesson"]
    excluded = {"cube", strategy["name"]}
    # No part of a solved problem (even a rejected alternative in its
    # scope) can be its own independent demonstration.
    for ref in history._ancestry([e["lesson"] for e in episodes]):
        excluded.add(history.proofs[ref]["subject"])
    for n, changed in history.changes.items():
        if n >= start:
            excluded.update(changed)
    donors, evidence = {}, {}
    for name in sorted(set(history.active.values()) - excluded):
        rows = _measurements(name, history)
        if len(rows) < 60 or any(ref >= start for ref, _, _ in rows):
            continue
        source = learning.checked_source(evaluation.read(rows), native=native)
        if source:
            donors[name] = source
            evidence[name] = [r[0] for r in rows]
    if donors:
        patch = practice.improve(strategy, history.bank, donors, native=native)
        if patch:
            details["challenge"] = patch.pop("challenge")
            info = patch["practice"]
            info["evidence"] = evidence[info["source"]]
            strategy.update(patch)


def _study(line: str, subject: str, history: _History) -> dict:
    observations = _measurements(subject, history)
    encoded = "/".join(f"{ref},{x},{y}" for ref, x, y in observations)
    if line != f"study|{subject}|{encoded}":
        raise ValueError("Study observations disagree with the journal")
    return _sequence_evidence(subject, observations, history)


class Proofs(list):
    """Original wire receipts together with the decision they currently support."""


def run(commands: list[str], native: bool = False, preview: Optional[int] = None,
        view: Optional[int] = None, query: Optional[str] = None, audit: bool = False,
        probe: Optional[tuple[int, int]] = None, study: Optional[str] = None,
        consult: bool = False, profile: Optional[str] = None) -> Proofs:
    """Return the initial and event proofs, then any current proof and read details."""
    # Check framing here. Origin validates each command and authorizes uses.
    if not isinstance(commands, list) or len(commands) > 256:
        raise ValueError("Expected a journal of at most 256 events")
    for command in commands:
        if not isinstance(command, str) or not re.fullmatch(r"[a-z0-9 /]{1,32}", command):
            raise ValueError("Invalid journal line")
    payload = "".join(command + "\n" for command in commands).encode("ascii")
    args = ["--engine"]
    request = query
    if sum(x is not None for x in (view, preview, query, probe, study)) > 1:
        raise ValueError("Choose only one query, view, preview, probe or study")
    if type(consult) is not bool or (consult and not (query or (view and audit))):
        raise ValueError("Only questions and audited reviews can consult sequence measurements")
    if type(audit) is not bool or (audit and not view):
        raise ValueError("Expected an audit flag for a prediction view")
    if study is not None:
        if not isinstance(study, str) or len(subjects(study)) != 1:
            raise ValueError("Expected a single numeric subject for study")
        args.extend(["--focus", study])
    if query is not None:
        if not isinstance(query, str):
            raise ValueError("Invalid query")
        if query.startswith("@"):
            _number(query[1:], len(commands), 1)
        elif query != "cube":
            name, _, argument = query.partition(" ")
            subjects(name)
            _number(argument, 999)
        args.extend(["--query", query])
    if view is not None:
        if type(view) is not int or not 0 <= view <= len(commands):
            raise ValueError("Expected 0 for status or an earlier prediction ID")
        request = f"@{view}"
        args.extend(["--view", str(view), "--audit" if audit else "--current"])
    if probe is not None:
        if (not isinstance(probe, tuple) or len(probe) != 2
                or any(type(n) is not int or not 1 <= n <= len(commands) for n in probe)):
            raise ValueError("Expected prediction and evidence IDs")
        request = f"@{probe[0]}"
        args.extend(["--branch", str(probe[0]), str(probe[1])])
    if preview is not None:
        if type(preview) is not int or not 1 <= preview <= len(commands):
            raise ValueError("Expected an earlier prediction ID")
        request = f"@{preview}"
        args.extend(["--preview", str(preview), "--current"])

    output = _both(args, payload, native)
    detail = preview is not None or view is not None or probe is not None
    count = len(commands) + 1 + (query is not None) + 2 * detail + audit + 2 * (study is not None)
    if not output.endswith(b"\n") or output.count(b"\n") != count:
        raise ValueError("Missing or extra proof records")
    lines = output[:-1].decode("ascii").split("\n")
    audit_row = lines.pop() if audit else None
    trailer = lines.pop() if detail or study is not None else None
    from .kernel import Replay
    replay = Replay(profile, len(commands), native)
    proofs = Proofs(_proof(line, min(index, len(commands))) for index, line in enumerate(lines))
    history = _check_targets(commands, proofs, request, replay)
    if study is not None:
        positions = {x for _, x, _ in _measurements(study, history)}
        gap = next(i for i in range(257) if i not in positions)
        history.check(proofs[-1], f"{study} {gap}")
    state = proofs[-1]
    writing = request is None and study is None and bool(commands)
    if writing:
        outcome = replay.current
        lost = replay.loss.get(len(commands))
    else:
        outcome = replay.decide(state, history, len(commands), explicit=study is not None)
        # The current answer can recover while the original receipt stays
        # retired. Only the latter governs a preview or a renewed use.
        lost = replay.restrict(outcome, history) or replay.loss.get(preview or view)
    if writing and (commands[-1].partition(" ")[0] in
                    ("predict", "learn", "plan", "act", "execute", "renew", "apply", "scope")):
        if lost or (state["answer"] and outcome.veto):
            raise ValueError("Conflicting evidence prevents this use")
    if preview and (lost or outcome.veto):
        raise ValueError("Conflicting evidence prevents this preview")
    proofs.current = outcome
    proofs.original = replay.original
    proofs.recorded = replay.states
    proofs.without = None
    if study is not None:
        proofs.pop()
    ref = probe[0] if probe else view
    if ref and commands[ref - 1].split()[0] not in ("predict", "apply", "renew"):
        raise ValueError("Expected a prediction")
    if view is not None:
        details = _view(trailer, view, commands)
        if view:
            if (details["changes"] != history.revisions(proofs[view], view)
                    or details["usable"] != (details["freshness"] == "current" and proofs[view]["act"])):
                raise ValueError("Inconsistent prediction authority")
        else:
            for op, field in (("learn", "lessons"), ("plan", "plans")):
                expected = [n for n, command in enumerate(commands, 1) if command.startswith(op + " ")
                            and n not in history.executed and not history.revisions(proofs[n], n)]
                if details[field] != expected:
                    raise ValueError("Invalid profile authority")
        if audit:
            details.update(_audit(audit_row, details, view, proofs[view], proofs[-1], history))
            strategy = details.get("strategy")
            if strategy and any(n in replay.loss for group in strategy["sources"] for n in group):
                # Its historical costs would include a disqualified lesson.
                del details["strategy"]
                details["challenge"] = None
            elif strategy:
                _practice(details, history, native)
            required = {n for n in proofs[-1]["active"]
                        if history.versions.get(history.active[n]) in (DISCOVERY, CYCLE)}
            for ids in details["support"].values():
                if ids and not required.issubset(ids):
                    raise ValueError("Missing evidence for a discovery or cycle stage")
            barriers = history.revisions(proofs[view], view, hard=True)
            if barriers and (not details["lost"]["answer"] or details["lost"]["answer"] > barriers[0]):
                raise ValueError("Inconsistent answer continuity")
        if view and (lost or (outcome.veto and state["answer"])):
            details["usable"] = False
            if lost and lost > view:
                details["freshness"] = "stale"
                details["changes"] = sorted(set(details["changes"]) | {lost})
            if audit:
                details["permissions"] = dict(answer=False, lesson=False, act=False)
                if outcome.veto:
                    details["support"] = dict(answer=[], lesson=[])
                for gate in details["lost"]:
                    prior = details["lost"][gate] or len(commands)
                    details["lost"][gate] = min(prior, max(view, lost or len(commands)))
        if not view:
            for field in ("lessons", "plans"):
                details[field] = [n for n in details[field] if n not in replay.loss]
        proofs.append(details)
    if probe is not None:
        branch = _probe(trailer, len(commands), proofs, probe[1], history, outcome)
        proofs.without = replay.decide(branch, history, len(commands), omitted=probe[1])
        replay.restrict(proofs.without, history)
        proofs.append(proofs.without.state)
    if study is not None:
        proofs.append(_study(trailer, study, history))
    if preview is not None:
        _check_use("preview", commands[preview - 1], proofs[preview], proofs[-1])
        projected = _proof(trailer, len(commands) + 1)
        if projected != dict(proofs[-1], ticks=proofs[-1]["ticks"] + 1):
            raise ValueError("Inconsistent action preview")
        proofs.append(projected)
    if request is not None:
        proofs[len(commands) + 1] = outcome.state
    if consult:
        # This optional wire projection has no effect on the decision.
        proofs.append(outcome.evidence or {})
    return proofs
