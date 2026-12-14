"""Run the same Origin decision program for live requests and history checks."""

import hashlib
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

_ROOT = Path(__file__).resolve().parents[1]
_DRIVER = _ROOT / "origin.sh"
_SOURCE = _ROOT / "cj/axiom.ori"
_BUILD = _ROOT / "build"

_V1 = ["red-v1", "round-v1", "light-v1", "density-v1"]
_CATALOGS = {"v1": _V1, "v2": _V1 + ["light-red-v1"]}
DISCOVERY = "discovery-v1"
DISCOVERY_LIMIT = 4
_MODES = {"v1": "affine-v1", "v2": "curve-v1", "v3": DISCOVERY}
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


def _pairs(encoded: str, scope: list[int]) -> list[dict]:
    # The recipe names lesson IDs in execution order. An out-of-domain
    # intermediate has no outer result, even for a constant outer rule.
    pairs = []
    previous = (0, 0)
    for record in encoded.split("/") if encoded else []:
        a, b, mid, end = record.split(",")
        first, second = _number(a, 256, 1), _number(b, 256, 1)
        if (first not in scope or second not in scope or first == second
                or (first, second) <= previous):
            raise ValueError("Invalid discovery lesson pair")
        previous = first, second
        intermediate = _number(mid, 1016991, -1006992)
        if bool(end) != (0 <= intermediate <= 999):
            raise ValueError("Invalid discovery intermediate")
        value = _number(end, 1016991, -1006992) if end else None
        pairs.append(dict(first=first, second=second, intermediate=intermediate, value=value))
    return pairs


def _stage(encoded: str, expected: str, mode: str, generation: int) -> dict:
    name, argument, direct, *extension = encoded.split(":")
    curved = mode != "affine-v1"
    if name != expected:
        raise ValueError("Unexpected numeric stage")
    rules = []
    # Tags encode 10 * square + slope, ordered by the catalog.
    minimum = 0
    for pair in direct.split("/") if direct else []:
        token, intercept = pair.split(",")
        tag = _number(token, 19 if curved else 9, minimum)
        minimum = tag + 1
        lower = -1006992 if tag >= 10 else -8991
        rule = dict(slope=tag % 10, intercept=_number(intercept, 9999, lower))
        if tag >= 10:
            rule["square"] = 1
        rules.append(rule)
    stage = dict(name=name, input=_number(argument, 999), rules=rules)
    if mode == DISCOVERY:
        sources, recipes = extension
        scope = _event_ids(sources, generation)
        if len(scope) > DISCOVERY_LIMIT + 1 or (len(scope) > DISCOVERY_LIMIT and (rules or recipes)):
            raise ValueError("Invalid discovery search limit")
        stage.update(scope=scope, pairs=_pairs(recipes, scope))
    elif extension:
        raise ValueError("Unexpected discovery data")
    return stage


def _count(stage: dict) -> int:
    return len(stage["rules"]) + len(stage.get("pairs", ()))


def _numeric(catalog: str, verdict: str, subject: str, argument: str, value: str, encoded: str,
             generation: int) -> dict:
    # Validate the wire shape. Origin alone fits rules and evaluates them.
    names = subjects(subject)
    modes = numeric_modes(catalog, names)
    parts = encoded.split(";")
    if (verdict not in ("value", "disputed", "missing", "conflict", "range", "limit")
            or (verdict == "value") != bool(value) or len(parts) > len(names)
            or (value and len(parts) != len(names))):
        raise ValueError("Invalid numeric verdict or stage count")
    stages = [_stage(part, name, mode, generation)
              for part, name, mode in zip(parts, reversed(names), reversed(modes))]
    x = _number(argument, 999)
    low, high = (-8991, 18990) if modes[0] == "affine-v1" else (-1006992, 1016991)
    if stages[0]["input"] != x or any(not _count(stage) for stage in stages[:-1]):
        raise ValueError("Invalid numeric stage data")
    last = stages[-1]
    limited = len(last.get("scope", [])) == DISCOVERY_LIMIT + 1
    bad_mid = any(pair["value"] is None for pair in last.get("pairs", []))
    if (limited != (verdict == "limit")
            or (not _count(last)) != (verdict in ("missing", "conflict", "limit"))
            or (bad_mid and verdict != "range")
            or (verdict == "range" and not bad_mid and len(stages) == len(names))
            or (verdict == "disputed" and _count(last) < 2)):
        raise ValueError("Inconsistent numeric alternatives")
    # A surviving composition must agree with the recorded output of an
    # answered stage. Check the receipt itself, without evaluating any rule.
    if len(stages) > 1 and any(pair["value"] != last["input"] for pair in stages[0].get("pairs", [])):
        raise ValueError("Invalid discovery stage binding")
    result = _number(value, high, low) if value else None
    if value and any(pair["value"] != result for pair in last.get("pairs", [])):
        raise ValueError("Invalid discovery result")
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
    if DISCOVERY in catalog:
        # Point agreement across several recipes never identifies a
        # procedure. Ordinary stages retain their original action policy.
        unique = all(_count(stage) == 1 for stage in data["stages"])
        definite = all(_count(stage) == 1 for stage in data["stages"] if "scope" in stage)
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
        return None
    name, x, first, second, *kind = field.split(":")
    if kind and kind != ["first"]:
        raise ValueError("Invalid challenge kind")
    limit = 999 if kind else 9999
    outputs = [_number(first, limit), _number(second, limit)]
    stage = next((s for s in current.get("stages", []) if s["name"] == name), None)
    if (outputs[0] == outputs[1] or not stage or _count(stage) < 2
            or (kind and len(stage.get("pairs", [])) < 2)):
        raise ValueError("Invalid challenge for current stages")
    result = dict(name=name, input=_number(x, 999), outputs=outputs)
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
        if old.get("scope") != new.get("scope"):
            raise ValueError("Inconsistent discovery scope continuity")
        if old.get("pairs") and _count(old) == 1:
            if _count(new) != 1 or new["pairs"] != old["pairs"]:
                raise ValueError("Inconsistent discovery recipe continuity")
    if lesson and any(original.get(key) != current.get(key) for key in ("rules", "stages")):
        raise ValueError("Inconsistent lesson continuity")


def _audit(line: str, view: dict, number: int, original: dict, current: dict) -> dict:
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
    return dict(permissions=permissions, lost=lost, support=support,
                challenge=_challenge(challenge, current))


def _target(proof: dict) -> str:
    if "subject" in proof:
        return f'{proof["subject"]} {proof["input"]}'
    return "cube"


def _check_scope(proof: dict, lessons: dict) -> None:
    for stage in proof.get("stages", []):
        if "scope" in stage and stage["scope"] != list(lessons.values())[:DISCOVERY_LIMIT + 1]:
            raise ValueError("Wrong lesson references in discovery stage")


def _check_use(op: str, command: str, source: dict, current: dict) -> None:
    # A successful replay must point back to a receipt that actually
    # granted the requested use under the same evidence revision.
    kinds = {"execute": ("plan",), "apply": ("learn",)}.get(op, ("predict", "apply", "renew"))
    gate = "learn" if op in ("learn", "apply") else "act"
    if command.partition(" ")[0] not in kinds or not source[gate]:
        raise ValueError("Invalid source permission")
    if any(source[key] != current[key] for key in ("generation", "epoch", "catalog")):
        raise ValueError("Stale source receipt")
    # An application may legitimately encounter an out-of-range stage
    # at a new input. Other uses cannot change the bound decision.
    if op != "apply" and dict(source, ticks=current["ticks"], score=current["score"]) != current:
        raise ValueError("Changed source decision")


def _check_targets(commands: list[str], proofs: list[dict], request: Optional[str]) -> dict:
    # Check the identity of each receipt against its request. A valid proof
    # from another question or catalog cannot be substituted for this one.
    versions = {"cube": "v1"}
    # Keep just the first live scalar lesson reference per subject, in
    # journal order. Receipts may never substitute a duplicate or retired ID.
    lessons = {}
    targets = []

    def check(target: str) -> None:
        proof = proofs[len(targets)]
        if _target(proof) != target:
            raise ValueError("Origin returned a proof for a different question")
        if target == "cube":
            if proof["catalog"] != versions["cube"]:
                raise ValueError("Wrong cube catalog in proof")
        else:
            names = subjects(proof["subject"])
            expected = [versions.get(name, "affine-v1") for name in names]
            if numeric_modes(proof["catalog"], names) != expected:
                raise ValueError("Wrong numeric catalog in proof")
            _check_scope(proof, lessons)
        targets.append(target)

    check("cube")
    for command in commands:
        op, *words = command.split(" ")
        if op in ("teach", "trace", "predict") and words:
            if op == "trace" and versions.get(words[0]) != DISCOVERY:
                raise ValueError("Expected a discovery trace")
            target = " ".join(words[:2])
        elif op == "catalog" and len(words) == 2:
            target = f"{words[0]} 0"
            if words[1] not in _MODES:
                raise ValueError("Unknown numeric catalog version")
            versions[words[0]] = _MODES[words[1]]
        elif op == "catalog" and len(words) == 1:
            target = "cube"
            versions["cube"] = words[0]
        elif op in ("withdraw", "correct", "learn", "apply", "plan", "act", "execute", "renew") and words:
            source = _number(words[0], len(targets) - 1, 1)
            target = targets[source]
            if op in ("learn", "apply", "plan", "act", "execute"):
                _check_use(op, commands[source - 1], proofs[source], proofs[len(targets)])
            if op == "learn":
                name = target.partition(" ")[0]
                if name != "cube" and "/" not in name and versions.get(name) != DISCOVERY:
                    lessons.setdefault(name, len(targets))
            if op == "renew":
                # Only the answer carries over. A renewed prediction may
                # now have a different lesson or no unique lesson at all.
                _check_continuity(proofs[source], proofs[len(targets)])
            if op == "apply" and len(words) == 2:
                target = target.partition(" ")[0] + " " + words[1]
        else:
            target = "cube"
        if op == "recover":
            lessons.clear()
        elif op in ("teach", "trace", "correct", "withdraw", "catalog"):
            lessons.pop(target.partition(" ")[0], None)
        check(target)
    if request is not None:
        check(targets[int(request[1:])] if request.startswith("@") else request)
    return lessons


def _probe(line: str, revision: int, proofs: list[dict], omitted: int, lessons: dict) -> dict:
    current = proofs[-1]
    without = _proof(line, revision)
    # An indirect report must belong to a lesson in an attempted stage.
    # Its original lesson receipt establishes the report's identity.
    name = proofs[omitted].get("subject")
    source = lessons.get(name)
    if omitted not in current["active"] and not (
            source and omitted in proofs[source]["active"]
            and any(source in stage.get("scope", []) for stage in current.get("stages", []))):
        raise ValueError("Unrelated evidence probe")
    unchanged = ("catalog", "generation", "epoch", "ticks", "score")
    if (_target(without) != _target(current)
            or without["active"] != [n for n in current["active"] if n != omitted]
            or any(without[key] != current[key] for key in unchanged)):
        raise ValueError("Inconsistent evidence probe")
    # Omitting a source report retires its saved lesson in every stage of
    # this branch. Keep the full index so the next eligible ID can enter.
    _check_scope(without, {key: ref for key, ref in lessons.items() if key != name})
    return without


def run(commands: list[str], native: bool = False, preview: Optional[int] = None,
        view: Optional[int] = None, query: Optional[str] = None, audit: bool = False,
        probe: Optional[tuple[int, int]] = None) -> list[dict]:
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
    if sum(x is not None for x in (view, preview, query, probe)) > 1:
        raise ValueError("Choose only one query, view, preview or probe")
    if type(audit) is not bool or (audit and not view):
        raise ValueError("Expected an audit flag for a prediction view")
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
        args.extend(["--probe", str(probe[0]), str(probe[1])])
    if preview is not None:
        if type(preview) is not int or not 1 <= preview <= len(commands):
            raise ValueError("Expected an earlier prediction ID")
        request = f"@{preview}"
        args.extend(["--preview", str(preview), "--current"])

    try:
        # The two targets execute the same Origin source. Compare the complete
        # response, including every earlier proof and the optional read view.
        def evaluate(use_native):
            program = [_native()] if use_native else [_DRIVER, "run-fabric", _SOURCE]
            return _execute([*program, *args], payload)

        output = evaluate(native)
        if output != evaluate(not native):
            raise ValueError("Fabric and native Origin disagree on this request")
    except OSError as exc:
        raise ValueError(f"Cannot run Origin: {exc}") from exc
    detail = preview is not None or view is not None or probe is not None
    count = len(commands) + 1 + (query is not None) + 2 * detail + audit
    if not output.endswith(b"\n") or output.count(b"\n") != count:
        raise ValueError("Missing or extra proof records")
    lines = output[:-1].decode("ascii").split("\n")
    audit_row = lines.pop() if audit else None
    trailer = lines.pop() if detail else None
    proofs = [_proof(line, min(index, len(commands))) for index, line in enumerate(lines)]
    lessons = _check_targets(commands, proofs, request)
    if view is not None:
        details = _view(trailer, view, commands)
        if view and details["usable"] != (details["freshness"] == "current" and proofs[view]["act"]):
            raise ValueError("Inconsistent prediction authority")
        if audit:
            details.update(_audit(audit_row, details, view, proofs[view], proofs[-1]))
        proofs.append(details)
    if probe is not None:
        proofs.append(_probe(trailer, len(commands), proofs, probe[1], lessons))
    if preview is not None:
        _check_use("preview", commands[preview - 1], proofs[preview], proofs[-1])
        projected = _proof(trailer, len(commands) + 1)
        if projected != dict(proofs[-1], ticks=proofs[-1]["ticks"] + 1):
            raise ValueError("Inconsistent action preview")
        proofs.append(projected)
    return proofs
