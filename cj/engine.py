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
    if not re.fullmatch(r"0|-?[1-9][0-9]{0,4}", token) or not minimum <= int(token) <= limit:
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


def _stage(encoded: str, expected: str) -> dict:
    name, argument, pairs = encoded.split(":")
    if name != expected:
        raise ValueError("Unexpected numeric stage")
    rules = []
    # One point (X <= 999, Y <= 9999) anchors each slope in 0..9.
    # Thus intercepts are in [-8991, 9999] and results in [-8991, 18990].
    for pair in pairs.split("/") if pairs else []:
        slope, intercept = pair.split(",")
        minimum = rules[-1]["slope"] + 1 if rules else 0
        rules.append(dict(slope=_number(slope, 9, minimum),
                          intercept=_number(intercept, 9999, -8991)))
    return dict(name=name, input=_number(argument, 999), rules=rules)


def _numeric(verdict: str, subject: str, argument: str, value: str, encoded: str) -> dict:
    # Validate the wire shape. Origin alone fits rules and evaluates them.
    names = subjects(subject)
    parts = encoded.split(";")
    if (verdict not in ("value", "disputed", "missing", "conflict", "range")
            or (verdict == "value") != bool(value) or len(parts) > len(names)
            or (value and len(parts) != len(names))
            or (verdict == "range" and (len(names) != 2 or len(parts) != 1))):
        raise ValueError("Invalid numeric verdict or stage count")
    stages = [_stage(part, name) for part, name in zip(parts, reversed(names))]
    x = _number(argument, 999)
    empty = not stages[-1]["rules"]
    if (stages[0]["input"] != x or any(not stage["rules"] for stage in stages[:-1])
            or empty != (verdict in ("missing", "conflict"))):
        raise ValueError("Invalid numeric stage data")
    return dict(subject=subject, input=x, stages=stages,
                value=_number(value, 18990, -8991) if value else None)


def _proof(line: str, revision: int) -> dict:
    fields = line.split("|")
    catalog, generation, epoch, verdict = fields[:4]
    if catalog == "affine-v1":
        subject, argument, value, active, answer, act, learn, ticks, score, stages = fields[4:]
        data = _numeric(verdict, subject, argument, value, stages)
        if bool(value) != (answer == "1"):
            raise ValueError("Inconsistent answer and numeric value")
    else:
        if catalog not in _CATALOGS or verdict not in ("floats", "sinks", "disputed", "conflict"):
            raise ValueError("Unknown catalog or verdict")
        rules, floating, active, answer, act, learn, ticks, score = fields[4:]
        rules = _subset(rules, _CATALOGS[catalog])
        data = dict(rules=rules, floating=_subset(floating, rules))
    if act != answer or (learn == "1" and answer != "1"):
        raise ValueError("Inconsistent permission fields")
    generation = _number(generation, revision)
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


def _target(proof: dict) -> str:
    if "subject" in proof:
        return f'{proof["subject"]} {proof["input"]}'
    return "cube"


def _check_targets(commands: list[str], proofs: list[dict], request: Optional[str]) -> None:
    # Check the identity of each receipt against its request. A valid proof
    # about another subject or input cannot be substituted for this one.
    targets = ["cube"]
    for command in commands:
        op, *words = command.split(" ")
        if op in ("teach", "predict") and words:
            target = " ".join(words[:2])
        elif op in ("withdraw", "correct", "learn", "apply", "plan", "act", "execute") and words:
            target = targets[_number(words[0], len(targets) - 1, 1)]
            if op == "apply" and len(words) == 2:
                target = target.partition(" ")[0] + " " + words[1]
        else:
            target = "cube"
        targets.append(target)
    if request is not None:
        targets.append(targets[int(request[1:])] if request.startswith("@") else request)
    if [_target(proof) for proof in proofs] != targets:
        raise ValueError("Origin returned a proof for a different question")


def run(commands: list[str], native: bool = False, preview: Optional[int] = None,
        view: Optional[int] = None, query: Optional[str] = None) -> list[dict]:
    """Return initial and event proofs. Reads add a current proof, then any view or preview."""
    # Check framing here. Origin validates each command and authorizes uses.
    if not isinstance(commands, list) or len(commands) > 256:
        raise ValueError("Expected a journal of at most 256 events")
    for command in commands:
        if not isinstance(command, str) or not re.fullmatch(r"[a-z0-9 /]{1,32}", command):
            raise ValueError("Invalid journal line")
    payload = "".join(command + "\n" for command in commands).encode("ascii")
    args = ["--engine"]
    request = query
    if sum(x is not None for x in (view, preview, query)) > 1:
        raise ValueError("Choose only one query, view or preview")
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
        args.extend(["--view", str(view), "--current"])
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
    detail = preview is not None or view is not None
    count = len(commands) + 1 + (query is not None) + 2 * detail
    if not output.endswith(b"\n") or output.count(b"\n") != count:
        raise ValueError("Missing or extra proof records")
    lines = output[:-1].decode("ascii").split("\n")
    trailer = lines.pop() if detail else None
    proofs = [_proof(line, min(index, len(commands))) for index, line in enumerate(lines)]
    _check_targets(commands, proofs, request)
    if view is not None:
        proofs.append(_view(trailer, view, commands))
    if preview is not None:
        projected = _proof(trailer, len(commands) + 1)
        if projected != dict(proofs[-1], ticks=proofs[-1]["ticks"] + 1):
            raise ValueError("Inconsistent action preview")
        proofs.append(projected)
    return proofs
