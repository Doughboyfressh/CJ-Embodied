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
_SOURCE = _ROOT / "examples/stream.ori"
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
            binary = Path(work) / "stream"
            _execute([_DRIVER, "compile", _SOURCE, binary])
            if target != _native_path():
                raise ValueError("Origin inputs changed during compilation")
            binary.replace(target)
    return target


def _number(token: str, limit: int) -> int:
    if not re.fullmatch(r"0|[1-9][0-9]{0,2}", token) or int(token) > limit:
        raise ValueError("Invalid proof counter or reference")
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


def _proof(line: str, revision: int) -> dict:
    fields = line.split("|")
    if len(fields) != 12:
        raise ValueError("Invalid proof field count")
    catalog, generation, epoch, verdict, rules, floating, active = fields[:7]
    answer, act, learn, ticks, score = fields[7:]
    if catalog not in _CATALOGS or verdict not in ("floats", "sinks", "disputed", "conflict"):
        raise ValueError("Unknown catalog or verdict")
    generation = _number(generation, revision)
    rules = _subset(rules, _CATALOGS[catalog])
    ticks = _number(ticks, revision)
    return {
        "catalog": catalog,
        "generation": generation,
        "epoch": _number(epoch, generation),
        "verdict": verdict,
        "rules": rules,
        "floating": _subset(floating, rules),
        "active": _event_ids(active, generation),
        "answer": bool(_number(answer, 1)),
        "act": bool(_number(act, 1)),
        "learn": bool(_number(learn, 1)),
        "ticks": ticks,
        "score": _number(score, ticks),
    }


def _view(line: str, number: int, commands: list[str]) -> dict:
    if number:
        if line not in ("current|1", "current|0", "stale|0"):
            raise ValueError("Invalid prediction view")
        freshness, usable = line.split("|")
        return {"freshness": freshness, "usable": usable == "1"}

    if line.count("|") != 1:
        raise ValueError("Invalid profile view")
    plans, lessons = (_event_ids(field, len(commands)) for field in line.split("|"))
    for kind, ids in (("plan", plans), ("learn", lessons)):
        if any(not commands[n - 1].startswith(kind + " ") for n in ids):
            raise ValueError("Invalid event type in profile view")
    return {"plans": plans, "lessons": lessons}


def run(commands: list[str], native: bool = False, preview: Optional[int] = None,
        view: Optional[int] = None) -> list[dict]:
    """Return initial and per-command proofs, then an optional preview or view."""
    # Check framing here. Origin validates each command and authorizes uses.
    if not isinstance(commands, list) or len(commands) > 256:
        raise ValueError("Expected a journal of at most 256 events")
    for command in commands:
        if not isinstance(command, str) or not re.fullmatch(r"[a-z0-9 ]{1,32}", command):
            raise ValueError("Invalid journal line")
    payload = "".join(command + "\n" for command in commands).encode("ascii")
    args = ["--engine"]
    if view is not None:
        if preview is not None:
            raise ValueError("Choose either a preview or a view")
        if type(view) is not int or not 0 <= view <= len(commands):
            raise ValueError("Expected 0 for status or an earlier prediction ID")
        args.extend(["--view", str(view)])
    if preview is not None:
        if type(preview) is not int or not 1 <= preview <= len(commands):
            raise ValueError("Expected an earlier prediction ID")
        args.extend(["--preview", str(preview)])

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
    count = len(commands) + 1 + (preview is not None or view is not None)
    if not output.endswith(b"\n") or output.count(b"\n") != count:
        raise ValueError("Missing or extra proof records")
    lines = output[:-1].decode("ascii").split("\n")
    result = _view(lines.pop(), view, commands) if view is not None else None
    proofs = [_proof(line, index) for index, line in enumerate(lines)]
    if result is not None:
        proofs.append(result)
    return proofs
